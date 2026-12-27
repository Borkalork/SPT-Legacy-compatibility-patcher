using System;
using System.IO;
using System.Reflection;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using BepInEx;
using BepInEx.Logging;
using HarmonyLib;
using EFT;
using EFT.InventoryLogic;

namespace SptWttPreviewCompat
{
    // Read-only evidence from the user's actual stock client registry. This
    // writes a small local reference only: no templates/weapon state changed.
    internal static class CategoryReference
    {
        private const string M60="65fb023261d5829b2d090755";
        private const string OldCategory="5447bed64bdc2d97278b4568";
        private const string StockPrefab="weapon_usord_m60e4_v1_762x51_container";
        private const string ReferenceName="local.wtt.previewcompat.category-reference.tsv";
        private static ManualLogSource Log;
        private static bool Saved, Reported;
        private static Harmony Hooks;

        internal static void Install(ManualLogSource log)
        {
            Log=log;
            try
            {
                Hooks=new Harmony("local.wtt.previewcompat.category");
                // Init() and ObjectsFactory(IEasyAssets,ItemTemplates,IRaidCounter)
                // are verified against the supplied SPT 5.0 interop metadata.
                var t=typeof(JsonType.ItemTemplates);
                var init=AccessTools.DeclaredMethod(t,"Init",Type.EmptyTypes);
                if(init!=null && init.ReturnType==typeof(void))
                    Hooks.Patch(init,postfix:new HarmonyMethod(AccessTools.Method(typeof(CategoryReference),"RegistryPostfix")));
                foreach(var ctor in typeof(EFT.ObjectsFactory).GetConstructors(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance))
                {
                    var p=ctor.GetParameters();
                    if(p.Length==3 && p[1].ParameterType==t &&
                       p[0].ParameterType.FullName=="Diz.Resources.IEasyAssets" &&
                       p[2].ParameterType.FullName=="EFT.Utilities.IRaidCounter")
                    {
                        Hooks.Patch(ctor,postfix:new HarmonyMethod(AccessTools.Method(typeof(CategoryReference),"FactoryPostfix")));
                        break;
                    }
                }
                Log.LogInfo("CATEGORY installed stock-template reference capture; all aiming restrictions remain native.");
            }
            catch(Exception e){Log.LogWarning("CATEGORY REVIEW reference capture hook: "+e.Message);}
        }
        private static void RegistryPostfix(JsonType.ItemTemplates __instance){InspectRegistry(__instance);}
        private static void FactoryPostfix(JsonType.ItemTemplates __1){InspectRegistry(__1);}

        private static void InspectRegistry(JsonType.ItemTemplates registry)
        {
            if(Saved || registry==null)return;
            try
            {
                var type=registry.GetType();
                // Resolve the exact string overload at runtime. A direct C# constructor
                // call makes Roslyn resolve the unrelated IBitStream overload too.
                var ctor=typeof(EFT.MongoID).GetConstructor(new[]{typeof(string)});
                if(ctor==null)throw new MissingMethodException("EFT.MongoID(string)");
                object id=ctor.Invoke(new object[]{M60});
                if(id==null)throw new InvalidOperationException("Stock ID construction returned null");
                // Lookup the one exact stock item; never enumerate or export the game database.
                var get=AccessTools.Method(type,"get_Item",new[]{typeof(EFT.MongoID)});
                if(get!=null && typeof(ItemTemplate).IsAssignableFrom(get.ReturnType))
                {
                    if(get.Invoke(registry,new object[]{id}) is ItemTemplate tpl)Observe(tpl);
                }
                if(!Saved)
                {
                    var tryGet=AccessTools.Method(type,"TryGetValue",new[]{typeof(EFT.MongoID),typeof(ItemTemplate).MakeByRefType()});
                    if(tryGet!=null && tryGet.ReturnType==typeof(bool))
                    {
                        object[] args=new object[]{id,null};
                        if(tryGet.Invoke(registry,args) is bool ok && ok && args[1] is ItemTemplate tpl)Observe(tpl);
                    }
                }
                if(!Saved && !Reported){Reported=true;Log.LogInfo("CATEGORY REVIEW stock registry lookup not yet verified. Equip the vanilla M60 once to capture the stock category.");}
            }
            catch(Exception e){if(!Reported){Reported=true;Log.LogWarning("CATEGORY REVIEW stock registry lookup: "+e.Message+"; stock M60 controller capture remains available.");}}
        }
        // Called from the existing stock M60 comparison, if registry lookup
        // is unavailable or the stock template is initialized later.
        internal static void Observe(ItemTemplate tpl)
        {
            if(Saved||tpl==null)return;
            try
            {
                if(tpl.StringId!=M60)return;
                string type=tpl.GetType().FullName;
                // IL2CPP may return a base managed wrapper for a derived native
                // object. Prefer the actual native type when accessible.
                if(type!="EFT.InventoryLogic.LmgTemplate")
                {
                    var method=AccessTools.Method(tpl.GetType(),"GetIl2CppType",Type.EmptyTypes);
                    var native=method?.Invoke(tpl,null);
                    if(native!=null)
                        type=AccessTools.Property(native.GetType(),"FullName")?.GetValue(native)?.ToString()??type;
                }
                var parent=tpl.Parent;
                string parentId=parent==null?null:parent.StringId;
                string prefab=tpl.Prefab==null?null:tpl.Prefab.path;
                string node=parent==null?"":parent._type.ToString();
                if(type!="EFT.InventoryLogic.LmgTemplate" || string.IsNullOrEmpty(parentId) ||
                   !Regex.IsMatch(parentId,"^[0-9a-fA-F]{24}$") || parentId==OldCategory ||
                   string.IsNullOrEmpty(prefab) || prefab.IndexOfAny(new[]{'\t','\r','\n'})>=0 ||
                   !string.Equals(Path.GetFileNameWithoutExtension(prefab.Replace('\\','/')),StockPrefab,StringComparison.OrdinalIgnoreCase) ||
                   !string.Equals(node,"Node",StringComparison.OrdinalIgnoreCase))
                {
                    if(!Reported){Reported=true;Log.LogWarning("CATEGORY REVIEW stock identity: template="+type+" parent="+parentId+" node="+node+" prefab="+prefab);}
                    return;
                }
                // The launcher reads BepInEx/config beside the same interop DLL.
                // Derive that directory from the loaded DLL rather than using a
                // BepInEx Paths property unavailable in this game's build.
                string assemblyPath=typeof(ItemTemplate).Assembly.Location;
                var interop=new FileInfo(assemblyPath).Directory;
                var bepInEx=interop?.Parent;
                if(interop==null || bepInEx==null ||
                   !string.Equals(interop.Name,"interop",StringComparison.OrdinalIgnoreCase) ||
                   !string.Equals(bepInEx.Name,"BepInEx",StringComparison.OrdinalIgnoreCase))
                    throw new InvalidOperationException("Cannot verify the loaded BepInEx/interop location");
                string configDirectory=Path.Combine(bepInEx.FullName,"config");
                string digest;
                using(var stream=File.OpenRead(assemblyPath))
                    digest=Convert.ToHexString(SHA256.HashData(stream)).ToLowerInvariant();
                string file=Path.Combine(configDirectory,ReferenceName);
                string row=string.Join("\t",new[]{"WTT-CATEGORY-V1",digest,M60,parentId,type,prefab,node})+"\n";
                Directory.CreateDirectory(configDirectory);
                string temp=file+".tmp";
                try {File.WriteAllText(temp,row);File.Move(temp,file,true);}
                finally {if(File.Exists(temp))File.Delete(temp);}
                Saved=true;
                Log.LogInfo("CATEGORY VERIFIED stock M60 LmgTemplate parent="+parentId+"; local reference saved for launcher. No weapon behavior changed.");
            }
            catch(Exception e){if(!Reported){Reported=true;Log.LogWarning("CATEGORY REVIEW stock capture: "+e.Message);}}
        }
    }
}
