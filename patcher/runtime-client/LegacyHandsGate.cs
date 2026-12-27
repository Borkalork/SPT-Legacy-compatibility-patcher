using System;
using System.Collections.Generic;
using System.Collections.Concurrent;
using System.Reflection;
using System.IO;
using System.Security.Cryptography;
using BepInEx.Logging;
using HarmonyLib;

namespace SptWttPreviewCompat
{
    // The verified SPT 5.0 build checks layer 0 in FirearmsAnimator.IsIdling.
    // The old controller deliberately has an empty layer 0 and active Hands at 1.
    // Keep the original state names and the game's own boolean checks: only
    // redirect the layer argument during this exact native idle predicate.
    internal static class LegacyHandsGate
    {
        private const string VerifiedAssembly="7bf233e173ea5b936fd1e8a78124ac1795784d9b28ed530b18f72d0fc834396f";
        private static ManualLogSource Log;
        private static Harmony Hooks;
        private static Dictionary<string,string> Models;
        private static readonly ConcurrentDictionary<IntPtr,string> Registered=new ConcurrentDictionary<IntPtr,string>();
        private static readonly HashSet<string> Seen=new HashSet<string>();
        [ThreadStatic] private static IntPtr GateOwner;
        private static readonly BindingFlags Instance=BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance;
        private static readonly BindingFlags Static=BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Static;
        private static void Once(string line){lock(Seen){if(Seen.Count<1024&&Seen.Add(line))Log.LogInfo(line);}}
        private static object Property(object obj,string name)
        {
            if(obj==null)return null;
            try{return AccessTools.Property(obj.GetType(),name)?.GetValue(obj);}catch{return null;}
        }
        private static IntPtr Pointer(object obj)
        {
            return Property(obj,"Pointer") is IntPtr p?p:IntPtr.Zero;
        }
        private static string Clean(string s)
        {
            s=(s??"").Trim();
            while(s.EndsWith("(Clone)",StringComparison.Ordinal))s=s.Substring(0,s.Length-7).Trim();
            return s;
        }
        private static MethodInfo Checked(Type t,string name,Type result,params Type[] args)
        {
            var m=t==null?null:AccessTools.DeclaredMethod(t,name,args);
            if(m==null||m.ReturnType!=result)throw new MissingMethodException((t?.FullName??"null")+"."+name);
            return m;
        }
        private static void VerifyNative(Type t,string field,long rva,long image)
        {
            var f=t.GetField(field,Static);
            if(f==null||Plugin.MethodAddress(f).ToInt64()-image!=rva)
                throw new InvalidOperationException("native signature/RVA differs: "+t.Name+"."+field);
        }
        internal static void Install(ManualLogSource log,Dictionary<string,string> models)
        {
            Log=log;Models=models;
            if(Models.Count==0){Log.LogInfo("HANDS-GATE REVIEW: no verified empty-base legacy controller targets.");return;}
            try
            {
                long image=0;string file=null;
                foreach(System.Diagnostics.ProcessModule m in System.Diagnostics.Process.GetCurrentProcess().Modules)
                    if(string.Equals(m.ModuleName,"GameAssembly.dll",StringComparison.OrdinalIgnoreCase))
                    {image=m.BaseAddress.ToInt64();file=m.FileName;break;}
                if(image==0||file==null)throw new InvalidOperationException("GameAssembly not found");
                using(var stream=File.OpenRead(file))
                    if(!string.Equals(Convert.ToHexString(SHA256.HashData(stream)),VerifiedAssembly,StringComparison.OrdinalIgnoreCase))
                        throw new InvalidOperationException("GameAssembly build differs; native checks preserved");
                var c=typeof(EFT.Player.FirearmController);
                var idle=c.GetNestedType("Idling",BindingFlags.Public|BindingFlags.NonPublic);
                var firearms=typeof(EFT.Player).Assembly.GetType("FirearmsAnimator");
                var baseAnimator=typeof(EFT.Player).Assembly.GetType("ObjectInHandsAnimator");
                var isIdle=Checked(firearms,"IsIdling",typeof(bool));
                var current=Checked(baseAnimator,"CurrentStateNameIs",typeof(bool),typeof(int),typeof(string));
                var aim=Checked(idle,"SetAiming",typeof(void),typeof(bool));
                var bipod=Checked(c,"ToggleBipod",typeof(bool));
                VerifyNative(firearms,"NativeMethodInfoPtr_IsIdling_Public_Boolean_0",0x1D2F9B0,image);
                VerifyNative(baseAnimator,"NativeMethodInfoPtr_CurrentStateNameIs_Public_Boolean_Int32_String_0",0x1D15450,image);
                VerifyNative(c,"NativeMethodInfoPtr_ToggleBipod_Public_Virtual_New_Boolean_0",0x781460,image);
                VerifyNative(idle,"NativeMethodInfoPtr_SetAiming_Public_Virtual_Void_Boolean_0",0x799A30,image);
                Hooks=new Harmony("local.wtt.previewcompat.handsgate");
                Hooks.Patch(aim,prefix:HM("AimPrefix"));
                Hooks.Patch(bipod,prefix:HM("BipodPrefix"),postfix:HM("BipodPostfix"));
                Hooks.Patch(isIdle,prefix:HM("IdlePrefix"),postfix:HM("IdlePostfix"));
                Hooks.Patch(current,prefix:HM("StatePrefix"),postfix:HM("StatePostfix"));
                Log.LogInfo("HANDS-GATE installed: "+Models.Count+" verified legacy controller(s); exact SPT 5.0 build; native idle conditions preserved.");
            }
            catch(Exception e)
            {
                try{Hooks?.UnpatchSelf();}catch{}
                Log.LogWarning("HANDS-GATE REVIEW: "+e.Message+"; no idle-check changes installed.");
            }
        }
        private static HarmonyMethod HM(string name)=>new HarmonyMethod(AccessTools.Method(typeof(LegacyHandsGate),name));
        private static void Register(EFT.Player.FirearmController fc)
        {
            GateOwner=IntPtr.Zero;
            try
            {
                if(fc==null)return;
                object fa=Property(fc,"FirearmsAnimator");
                IntPtr ptr=Pointer(fa);
                if(ptr==IntPtr.Zero)return;
                Registered.TryRemove(ptr,out _);
                var wp=fc._weaponPrefab;
                if(!wp||!wp._weaponObject)return;
                string key=Clean(wp.gameObject.name)+"\t"+Clean(wp._weaponObject.name);
                if(!Models.TryGetValue(key,out string expected))return;

                // The stored evidence was parsed from this exact weapon's bundle.
                // Also check the live controller name, or the live layer layout
                // if the fast animator has no Unity controller object.
                object controller=Property(wp,"AnimatorController");
                string actual=Clean(Property(controller,"name") as string);
                if(actual.Length>0 && !string.Equals(actual,expected,StringComparison.OrdinalIgnoreCase))
                {Once("HANDS-GATE REVIEW "+key+": controller name differs ("+actual+").");return;}
                object animator=Property(fa,"Animator");
                bool liveLayout=false;
                if(animator!=null)
                {
                    var layerName=AccessTools.Method(animator.GetType(),"GetLayerName",new[]{typeof(int)});
                    if(layerName!=null&&layerName.ReturnType==typeof(string))
                    {
                        try
                        {
                            string first=layerName.Invoke(animator,new object[]{0}) as string;
                            string second=layerName.Invoke(animator,new object[]{1}) as string;
                            if(first!=null&&second!=null)
                            {
                                if(first!="Base Layer"||second!="Hands")
                                {Once("HANDS-GATE REVIEW "+key+": live layout differs.");return;}
                                liveLayout=true;
                            }
                        }catch(Exception e){Once("HANDS-GATE REVIEW optional live layer lookup: "+e.Message);}
                    }
                }
                if(actual.Length==0&&!liveLayout)
                {Once("HANDS-GATE REVIEW "+key+": live controller identity unavailable.");return;}
                if(Registered.Count>=256)Registered.Clear();
                Registered[ptr]=key;
                Once("HANDS-GATE VERIFIED "+key+" | "+expected+" | empty Base Layer 0; Hands 1");
            }
            catch(Exception e){Once("HANDS-GATE REVIEW controller identity: "+e.Message);}
        }
        private static void AimPrefix(object __instance)
        {
            try{Register(Property(__instance,"Controller") as EFT.Player.FirearmController);}
            catch(Exception e){Once("HANDS-GATE REVIEW ADS operation: "+e.Message);}
        }
        private static void BipodPrefix(EFT.Player.FirearmController __instance)=>Register(__instance);
        private static void BipodPostfix(EFT.Player.FirearmController __instance,bool __result)
        {
            try
            {
                var ptr=Pointer(Property(__instance,"FirearmsAnimator"));
                if(Registered.TryGetValue(ptr,out string key))Once("HANDS-GATE BIPOD "+key+" | native ToggleBipod result="+__result);
            }catch{}
        }
        private static void IdlePrefix(object __instance,out IntPtr __state)
        {
            __state=GateOwner;GateOwner=IntPtr.Zero;
            try
            {
                var ptr=Pointer(__instance);
                if(ptr!=IntPtr.Zero&&Registered.ContainsKey(ptr))GateOwner=ptr;
            }catch{}
        }
        private static void IdlePostfix(object __instance,bool __result,IntPtr __state)
        {
            try
            {
                var ptr=Pointer(__instance);
                if(GateOwner==ptr&&Registered.TryGetValue(ptr,out string key))
                    Once("HANDS-GATE IDLE "+key+" | native IsIdling result="+__result);
            }catch{}
            finally{GateOwner=__state;}
        }
        private static void StatePrefix(object __instance,ref int __0,string __1)
        {
            if(__0!=0||GateOwner==IntPtr.Zero)return;
            try
            {
                if(Pointer(__instance)!=GateOwner||!Registered.TryGetValue(GateOwner,out string key))return;
                __0=1;
                Once("HANDS-GATE REDIRECT "+key+" | native state query "+__1+" | layer 0 -> 1");
            }catch(Exception e){Once("HANDS-GATE REVIEW state query: "+e.Message);}
        }
        private static void StatePostfix(object __instance,int __0,string __1,bool __result)
        {
            if(GateOwner==IntPtr.Zero)return;
            try
            {
                if(Pointer(__instance)==GateOwner&&Registered.TryGetValue(GateOwner,out string key))
                    Once("HANDS-GATE STATE "+key+" | "+__1+" | native match="+__result);
            }catch{}
        }
    }
}
