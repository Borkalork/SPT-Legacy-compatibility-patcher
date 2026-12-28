using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using BepInEx.Logging;
using HarmonyLib;
using UnityEngine;
using EFT.InventoryLogic;
using EFT.UI.WeaponModding;

namespace SptWttPreviewCompat
{
    // Independent, session-only recovery. Never writes Unity assets, and never
    // replaces a working material. Only exact installed-mod names or item IDs.
    internal static class MaterialCompat
    {
        private static readonly HashSet<string> Prefabs = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        private static readonly HashSet<string> BundleKeys = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        private static readonly HashSet<string> Ids = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        private static readonly HashSet<string> SourceNames = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        private static readonly Dictionary<string,string> VerifiedShaders = new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        private static readonly Dictionary<int,Material> Observed = new Dictionary<int,Material>();
        private static readonly Dictionary<int,GameObject> VerifiedRoots = new Dictionary<int,GameObject>();
        private static readonly Dictionary<int,GameObject> Assemblies = new Dictionary<int,GameObject>();
        private static readonly HashSet<string> Seen = new HashSet<string>();
        private static readonly Dictionary<int,Material> Originals = new Dictionary<int,Material>();
        private static readonly Dictionary<int,Material> Copies = new Dictionary<int,Material>();
        private static ManualLogSource Log;
        private static Harmony Hooks;
        private static readonly string[] Albedo = {"_MainTex","_BaseMap","_BaseColorMap","_AlbedoMap","_Albedo","_BaseColorTex","_DiffuseMap","_DiffuseTex"};
        private static readonly string[] Normals = {"_BumpMap","_NormalMap","_NormalTex"};
        private static readonly string[] Metals = {"_MetallicGlossMap","_MetallicMap"};
        // These exact names exist in the user's supplied SPT 5.0 shader catalog.
        private static readonly string[] Stock = {"Standard","Legacy Shaders/Bumped Diffuse","Legacy Shaders/Diffuse"};

        internal static void Install(string dir, ManualLogSource log)
        {
            Log=log;
            try
            {
                foreach(string line in File.ReadAllLines(Path.Combine(dir,"targets.tsv")))
                {
                    var f=line.Split('\t');
                    if(f.Length==3 && f[0]=="R" && !string.IsNullOrWhiteSpace(f[1]))
                    {
                        SourceNames.Add(f[1]);
                        if(!string.IsNullOrWhiteSpace(f[2]))VerifiedShaders[f[1]]=f[2];
                        continue;
                    }
                    if(f.Length!=2)continue;
                    if(f[0]=="P" && f[1].Length>=5)Prefabs.Add(f[1]);
                    if(f[0]=="S" && f[1].Length==24)Ids.Add(f[1]);
                    if(f[0]=="K")BundleKeys.Add(f[1]);
                }
                if(Prefabs.Count==0 && Ids.Count==0){Log.LogInfo("MATERIAL REVIEW no verified mod material targets");return;}
                Hooks=new Harmony("local.wtt.previewcompat.material");
                InstallFactoryHooks();
                var icon=AccessTools.TypeByName("ItemIconCreator");
                if(icon!=null)
                {
                    PatchScene(icon.BaseType,"SetupScene",3);
                    PatchScene(icon,"PoseModelByPivot",4);
                    PatchScene(icon,"PoseModelByBounds",3);
                }
                PatchScene(typeof(WeaponPreview),"PositionGameObject",2);
                try
                {
                    var hashType=AccessTools.TypeByName("IconsHash");
                    var hash=hashType==null?null:AccessTools.Method(hashType,"GetItemHash",new Type[]{typeof(Item)});
                    if(hash!=null && hash.ReturnType==typeof(int))
                        Hooks.Patch(hash,postfix:Hook("HashPostfix",Priority.Last));
                    else Log.LogWarning("MATERIAL REVIEW icon hash hook unavailable");
                }catch(Exception e){Log.LogWarning("MATERIAL REVIEW icon hash hook: "+e.Message);}
                Log.LogInfo("MATERIAL targets: "+Prefabs.Count+" exact prefab names; "+Ids.Count+" custom item IDs; "+BundleKeys.Count+" exact bundle keys; "+SourceNames.Count+" original material names; "+VerifiedShaders.Count+" verified shader identities. Runtime copies only.");
            }
            catch(Exception e){Log.LogWarning("MATERIAL REVIEW initialization: "+e.Message);}
        }

        private static HarmonyMethod Hook(string name,int priority=Priority.First)
        {
            return new HarmonyMethod(AccessTools.Method(typeof(MaterialCompat),name)){priority=priority};
        }
        private static void PatchScene(Type type,string name,int count)
        {
            if(type==null)return;
            try
            {
                MethodInfo found=null;
                foreach(var m in type.GetMethods(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.Static|BindingFlags.DeclaredOnly))
                {
                    var p=m.GetParameters();
                    if(m.Name!=name||p.Length!=count||p[0].ParameterType!=typeof(GameObject)||m.ReturnType!=typeof(void))continue;
                    if(found!=null)throw new InvalidOperationException("ambiguous signature");
                    found=m;
                }
                if(found==null)throw new InvalidOperationException("signature unavailable");
                Hooks.Patch(found,prefix:Hook("ScenePrefix"),postfix:Hook("ScenePostfix",Priority.Last));
                Log.LogInfo("MATERIAL hook: "+type.Name+"."+name);
            }catch(Exception e){Log.LogWarning("MATERIAL REVIEW "+name+": "+e.Message);}
        }
        private static void ScenePrefix(GameObject __0)
        {
            Repair(__0,false);
        }
        private static void ScenePostfix(GameObject __0)
        {
            Repair(__0,false);
        }
        private static void HashPostfix(Item item,ref int __result)
        {
            try{if(ContainsTarget(item))__result^=unchecked((int)0x6A400A1D);}
            catch(Exception e){Once("hash","MATERIAL REVIEW hash: "+e.Message);}
        }
        private static bool ResourceTarget(EFT.ResourceKey key)
        {
            try{return key!=null && !string.IsNullOrEmpty(key.path) &&
                BundleKeys.Contains(key.path.Replace('\\','/').TrimStart('/'));}
            catch{return false;}
        }
        private static bool ItemTarget(Item item)
        {
            try{return item!=null && (Ids.Contains((string)item.TemplateId)||ResourceTarget(item.Prefab));}
            catch{return false;}
        }
        // Slot trees cover assembled equipment, including an otherwise vanilla
        // receiver with a custom scope, magazine or handguard.
        private static bool ContainsTarget(Item item)
        {
            if(ItemTarget(item))return true;
            try
            {
                if(item==null)return false;
                // This exact public static method is present in the supplied
                // client metadata; no casts to private or obfuscated item types.
                var children=EFT.InventoryLogic.ItemExtensions.GetAllItems(item);
                if(children==null)return false;
                var iterator=children.GetEnumerator();
                if(iterator==null)return false;
                int visited=0;
                while(visited++<512 && iterator.MoveNext())
                    if(ItemTarget(iterator.Current))return true;
            }
            catch(Exception e){Once("slot-tree","MATERIAL REVIEW attachment traversal: "+e.Message);}
            return false;
        }
        // Exact signatures verified against the supplied SPT 5.0 Assembly-CSharp
        // metadata. The synchronous pool/resource methods also cover async paths
        // when the game's async creation requests an object from its native pool.
        private static void InstallFactoryHooks()
        {
            Type type=typeof(EFT.ObjectsFactory);
            foreach(var m in type.GetMethods(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.Static|BindingFlags.DeclaredOnly))
            {
                try
                {
                    if(m.ReturnType!=typeof(GameObject))continue;
                    var p=m.GetParameters();
                    if(p.Length==0)continue;
                    string hook=null;
                    if(m.Name=="PopOrCreate" && p.Length==2 && p[0].ParameterType==typeof(EFT.ResourceKey) && p[1].ParameterType.Name=="PoolsCategory")
                        hook="ResourcePostfix";
                    else if(m.Name=="InstantiateWithoutPool" && (p.Length==2||p.Length==3) && p[0].ParameterType.FullName=="Diz.Resources.IEasyAssets" && p[1].ParameterType==typeof(EFT.ResourceKey))
                        hook="InstantiatePostfix";
                    else if((m.Name=="CreateItem" && (p.Length==2||p.Length==4) ||
                        m.Name=="CreateItemUsablePrefab" && p.Length==2 ||
                        (m.Name=="CreateCleanLootPrefab"||m.Name=="CreateLootPrefab") && p.Length==3) && p[0].ParameterType==typeof(Item))
                        hook="ItemPostfix";
                    if(hook==null)continue;
                    Hooks.Patch(m,postfix:Hook(hook,Priority.Last));
                    Log.LogInfo("MATERIAL factory hook: "+m.Name+"/"+p.Length);
                }
                catch(Exception e){Log.LogWarning("MATERIAL REVIEW factory "+m.Name+": "+e.Message);}
            }
        }
        private static void ResourcePostfix(EFT.ResourceKey __0,GameObject __result)
        { if(ResourceTarget(__0))Repair(__result,true); }
        private static void InstantiatePostfix(EFT.ResourceKey __1,GameObject __result)
        { if(ResourceTarget(__1))Repair(__result,true); }
        private static void ItemPostfix(Item __0,GameObject __result)
        {
            if(!__result)return;
            if(ItemTarget(__0)){Repair(__result,true);return;}
            if(!ContainsTarget(__0))return;
            if(Assemblies.Count>=2048)Assemblies.Clear();
            Assemblies[__result.GetInstanceID()]=__result;
            Repair(__result,false,true);
        }
        private static string Clean(string n)
        {
            if(string.IsNullOrEmpty(n))return "";
            const string clone="(Clone)";
            while(n.EndsWith(clone,StringComparison.OrdinalIgnoreCase))n=n.Substring(0,n.Length-clone.Length).TrimEnd();
            return n.Trim();
        }
        private static bool Matched(Transform t,Transform root)
        {
            while(t)
            {
                if(Prefabs.Contains(Clean(t.name)))return true;
                if(t==root)break;
                t=t.parent;
            }
            return false;
        }
        private static string SourceName(string n)
        {
            n=Clean(n);
            const string suffix="(Instance)";
            while(n.EndsWith(suffix,StringComparison.OrdinalIgnoreCase))n=n.Substring(0,n.Length-suffix.Length).TrimEnd();
            return n;
        }
        private static bool PreviouslyObserved(Material m)
        {
            if(!m)return false;
            return Observed.TryGetValue(m.GetInstanceID(),out Material original) && original==m;
        }
        internal static void Repair(GameObject root,bool verifiedItem,bool customAssembly=false)
        {
            if(!root)return;
            try
            {
                int rootId=root.GetInstanceID();
                if(verifiedItem)
                {
                    if(VerifiedRoots.Count>=4096)VerifiedRoots.Clear();
                    VerifiedRoots[rootId]=root;
                }
                else if(VerifiedRoots.TryGetValue(rootId,out GameObject verified) && verified==root)
                    verifiedItem=true;
                if(!customAssembly && Assemblies.TryGetValue(rootId,out GameObject known) && known==root)
                    customAssembly=true;
                int defects=0,repairs=0;
                foreach(Renderer r in root.GetComponentsInChildren<Renderer>(true))
                {
                    if(!r)continue;
                    bool targetRenderer=verifiedItem || Matched(r.transform,root.transform);
                    var mats=r.sharedMaterials;
                    if(mats==null)continue;
                    bool changed=false;
                    for(int i=0;i<mats.Length;i++)
                    {
                        var mat=mats[i];
                        if(!mat && !targetRenderer)continue;
                        if(!mat){defects++;Once("null:"+root.name+":"+r.name+":"+i,"MATERIAL REVIEW "+root.name+" / "+r.name+": missing original material slot "+i);continue;}
                        if(!targetRenderer && !PreviouslyObserved(mat) && !(customAssembly && SourceNames.Contains(SourceName(mat.name))))continue;
                        string shaderName;
                        if(!Broken(mat,out shaderName))continue;
                        Once("defect:"+root.name+":"+r.name+":"+mat.name+":"+i,
                            "MATERIAL DEFECT "+root.name+" / "+r.name+" / slot "+i+" / "+mat.name+" | shader="+shaderName);
                        defects++;
                        if(Observed.Count<8192)Observed[mat.GetInstanceID()]=mat;
                        Material replacement=Recover(mat,shaderName,root.name,r.name,targetRenderer||customAssembly);
                        if(replacement){mats[i]=replacement;changed=true;repairs++;}
                    }
                    if(changed)r.sharedMaterials=mats;
                }
                if(verifiedItem && defects==0)Once("checked:"+root.name,"MATERIAL CHECKED "+root.name+": no unsupported shader detected.");
                if(customAssembly && repairs>0)Once("assembly:"+root.name,"MATERIAL REPAIRED assembled item "+root.name+": "+repairs+" attachment material slots recovered.");
                if(defects>0)Once("root:"+root.name+":"+defects+":"+repairs,
                    "MATERIAL "+(repairs==defects?"REPAIRED":"REVIEW")+" "+root.name+": "+repairs+"/"+defects+" failed renderer material slots recovered.");
            }
            catch(Exception e){Once("rooterror:"+e.Message,"MATERIAL REVIEW runtime renderer: "+e.Message);}
        }
        private static bool Broken(Material m,out string name)
        {
            name="<missing>";
            try
            {
                var s=m.shader;
                if(!s)return true;
                name=s.name??"";
                return name.IndexOf("InternalErrorShader",StringComparison.OrdinalIgnoreCase)>=0 ||
                    name.IndexOf("Hidden/Error",StringComparison.OrdinalIgnoreCase)>=0 || !s.isSupported;
            }
            catch{return true;}
        }
        private static bool Protected(string name)
        {
            name=(name??"").ToLowerInvariant();
            foreach(string x in new[]{"transparent","translucent","glass","lens","reticle","collimator","thermal","hologra","particle","smoke","water","decal","tracer","emissive","alpha clip","cutout","aclip"})
                if(name.Contains(x))return true;
            return false;
        }
        private static Texture TextureFor(Material m,string[] names)
        {
            foreach(string n in names)
                try
                {
                    if(!m.HasProperty(n))continue;
                    var t=m.GetTexture(n);
                    if(t && t!=Texture2D.whiteTexture && t!=Texture2D.blackTexture &&
                       !string.IsNullOrEmpty(t.name) && !t.name.Equals("white",StringComparison.OrdinalIgnoreCase) &&
                       !t.name.Equals("black",StringComparison.OrdinalIgnoreCase))return t;
                }catch{}
            return null;
        }
        private static void Map(Material m,string dest,Texture t)
        {
            if(t && m.HasProperty(dest))m.SetTexture(dest,t);
        }
        private static bool IsOpaque(Material m)
        {
            try
            {
                if(m.renderQueue>2500)return false;
                if(m.HasProperty("_Mode") && m.GetFloat("_Mode")>.1f)return false;
                if(m.HasProperty("_Surface") && m.GetFloat("_Surface")>.1f)return false;
                if(m.HasProperty("_AlphaClip") && m.GetFloat("_AlphaClip")>.1f)return false;
                return true;
            }
            catch{return false;}
        }
        private static bool HasAll(Material material,params string[] properties)
        {
            foreach(string property in properties)if(!material.HasProperty(property))return false;
            return true;
        }
        private static bool VerifyOpticShader(Material material,string shaderName)
        {
            // SPT 5.0.x stock HHS-1/G33 and EXPS3 prove separate native roles.
            // Glass may have deliberately unassigned maps; reticles must
            // retain a real original mark. Do not synthesize texture data.
            switch(shaderName)
            {
                case "CW FX/OpticSight":
                    return HasAll(material,"_MarkLightness","_MarkTex","_MaskTex","_MaskTex2","_Shifts","_Scales","_ShiftDirection","_NormalHideness")
                        && TextureFor(material,new[]{"_MarkTex"})!=null;
                case "CW FX/Collimator":
                    return HasAll(material,"_Color","_MarkShift","_MarkScale","_HDR","_MarkTex","_FadeTex","_NoiseTex")
                        && TextureFor(material,new[]{"_MarkTex"})!=null;
                case "Custom/OpticGlass":
                    return HasAll(material,"_Color","_ReflectColor","_SpecColor","_FresPow","_FresAdd","_NormalHideness","_Shininess","_SpecPower","_SwitchToSightMultiplier","_Cube","_MainTex","_SpecTex");
                case "CW FX/OpticLens":
                    // The actual Unity 6 shader exposes the new names, not
                    // the obsolete _FresPow/_SpecPower pair.
                    return HasAll(material,"_EnvTex","_MainColor","_FresnelColor","_FresnelPower","_SwitchToSight")
                        && TextureFor(material,new[]{"_EnvTex"})!=null;
                case "CW FX/BackLens":
                    return HasAll(material,"_Color","_Offset");
                default:
                    return true;
            }
        }
        private static Material RecoverExact(Material original,string label,int id)
        {
            if(!VerifiedShaders.TryGetValue(SourceName(original.name),out string shaderName))
            {
                if(Protected(label))Once("no-evidence:"+label,"MATERIAL REVIEW no unique verified optical shader identity: "+label);
                return null;
            }
            Material copy=null;
            try
            {
                Shader shader=Shader.Find(shaderName);
                if(!shader || !shader.isSupported)
                {
                    Once("exact-unavailable:"+label,"MATERIAL REVIEW verified shader unavailable in this session: "+label+" => "+shaderName);
                    return null;
                }
                copy=new Material(original);
                copy.shader=shader;
                if(!VerifyOpticShader(copy,shaderName))
                {
                    Once("exact-schema:"+label,"MATERIAL REVIEW verified optical shader layout or original texture unavailable: "+label+" => "+shaderName);
                    return null;
                }
                if(Broken(copy,out _))return null;
                if(!Protected(shaderName) && !Protected(label) && IsOpaque(copy) && copy.HasProperty("_MainTex") &&
                   !TextureFor(copy,Albedo))
                {
                    Once("exact-texture:"+label,"MATERIAL REVIEW verified shader has no recoverable original albedo: "+label);
                    return null;
                }
                copy.name=original.name+" [SPT legacy material]";
                Originals[id]=original;Copies[id]=copy;
                Once("exact:"+label,"MATERIAL REPAIRED verified shader "+label+" => "+shaderName);
                var result=copy;copy=null;return result;
            }
            catch(Exception e){Once("exacterror:"+label,"MATERIAL REVIEW verified shader "+label+": "+e.Message);return null;}
            finally{if(copy)UnityEngine.Object.Destroy(copy);}
        }
        private static bool ClearMagazine(string material,string root,string renderer,bool verifiedTarget)
        {
            if(!verifiedTarget)return false;
            string mat=(material??"").ToLowerInvariant();
            string combined=(mat+" "+root+" "+renderer).ToLowerInvariant();
            // Only transparent magazine shells; never scope glass, reticles,
            // thermal screens, particles, or generic translucent surfaces.
            foreach(string token in new[]{"optic","scope","lens","reticle","collimator","thermal","hologra","magnifier","particle","smoke","tracer","decal","cutout","alphaclip"})
                if(combined.Contains(token))return false;
            bool clear=mat.Contains("transparent")||mat.Contains("translucent")||mat.Contains("clear");
            bool magazine=combined.Contains("magazine")||combined.Contains(" mag ")||
                combined.Contains(" mag_")||combined.Contains("_mag_")||combined.EndsWith(" mag");
            return clear&&magazine;
        }
        private static Material RecoverClearMagazine(Material original,string label,int id,string root,string renderer,bool verifiedTarget)
        {
            if(!ClearMagazine(original.name,root,renderer,verifiedTarget))return null;
            Material copy=null;
            try
            {
                Shader shader=Shader.Find("Standard");
                if(!shader||!shader.isSupported)return null;
                Texture sourceAlbedo=TextureFor(original,Albedo);
                copy=new Material(original);copy.shader=shader;
                if(!HasAll(copy,"_Mode","_Color","_MainTex","_SrcBlend","_DstBlend","_ZWrite")||Broken(copy,out _))return null;
                Texture a=sourceAlbedo?sourceAlbedo:TextureFor(copy,Albedo);
                if(a)Map(copy,"_MainTex",a);
                Texture normal=TextureFor(copy,Normals);Map(copy,"_BumpMap",normal);
                if(normal)copy.EnableKeyword("_NORMALMAP");
                Color color=copy.GetColor("_Color");
                // Preserve usable original tint and opacity. If the incompatible
                // shader hid its opacity, use a conservative generic translucent
                // shell rather than an opaque/pink magazine. This is an
                // approximation, not a reconstructed original shader.
                bool approximate=!float.IsFinite(color.a)||color.a<=.02f||color.a>=.95f;
                if(!float.IsFinite(color.r)||!float.IsFinite(color.g)||!float.IsFinite(color.b))color=new Color(.7f,.7f,.7f,.38f);
                if(approximate)color.a=.38f;
                copy.SetColor("_Color",color);
                copy.SetFloat("_Mode",2f);copy.SetFloat("_SrcBlend",5f);copy.SetFloat("_DstBlend",10f);copy.SetFloat("_ZWrite",0f);
                copy.DisableKeyword("_ALPHATEST_ON");copy.EnableKeyword("_ALPHABLEND_ON");copy.DisableKeyword("_ALPHAPREMULTIPLY_ON");
                copy.SetOverrideTag("RenderType","Transparent");copy.renderQueue=3000;
                copy.name=original.name+" [SPT clear magazine compatibility]";
                Originals[id]=original;Copies[id]=copy;
                Once("clear-mag:"+label,"MATERIAL REPAIRED V40 verified clear magazine "+label+" => Standard transparent | "+(approximate?"approximate opacity":"original opacity")+" | albedo="+(a?a.name:"original tint only"));
                Material result=copy;copy=null;return result;
            }
            catch(Exception e){Once("clear-mag-error:"+label,"MATERIAL REVIEW V40 clear magazine "+label+": "+e.Message);return null;}
            finally{if(copy)UnityEngine.Object.Destroy(copy);}
        }
        private static Material Recover(Material original,string name,string root,string renderer,bool verifiedTarget)
        {
            int id=original.GetInstanceID();
            if(Copies.TryGetValue(id,out var existing) && Originals.TryGetValue(id,out var prior) && prior==original && existing)return existing;
            string label=original.name+" | "+name;
            if(Copies.Count>=4096)
            {
                var stale=new List<int>();
                foreach(var pair in Copies)
                    if(!pair.Value || !Originals.TryGetValue(pair.Key,out Material source) || !source)stale.Add(pair.Key);
                foreach(int key in stale){Copies.Remove(key);Originals.Remove(key);}
                if(Copies.Count>=4096)
                {Once("limit","MATERIAL REVIEW copy limit reached; additional materials left unchanged.");return null;}
            }
            Material exact=RecoverExact(original,label,id);
            if(exact)return exact;
            Material clearMagazine=RecoverClearMagazine(original,label,id,root,renderer,verifiedTarget);
            if(clearMagazine)return clearMagazine;
            // An error shader may hide its serialized properties. Check again
            // after switching a clone, never change the source shared material.
            if((VerifiedShaders.TryGetValue(SourceName(original.name),out string expected) && Protected(expected))||Protected(label)||!IsOpaque(original) || (label.IndexOf("masked",StringComparison.OrdinalIgnoreCase)>=0 && name.IndexOf("/Opaque/",StringComparison.OrdinalIgnoreCase)<0))
            {
                Once("skip:"+label,"MATERIAL REVIEW special/translucent material preserved: "+label);return null;
            }
            var baseTex=TextureFor(original,Albedo);
            var normal=TextureFor(original,Normals);
            var metal=TextureFor(original,Metals);
            foreach(string shaderName in Stock)
            {
                Material copy=null;
                try
                {
                    Shader s=Shader.Find(shaderName);
                    if(!s||!s.isSupported)continue;
                    copy=new Material(original);
                    copy.shader=s;
                    // Preserve the original stored diffuse map; never fabricate one.
                    Texture a=baseTex ? baseTex : TextureFor(copy,Albedo);
                    if(!a || !copy.HasProperty("_MainTex") || !IsOpaque(copy))continue;
                    if(!normal)normal=TextureFor(copy,Normals);
                    if(!metal)metal=TextureFor(copy,Metals);
                    Map(copy,"_MainTex",a);Map(copy,"_BumpMap",normal);Map(copy,"_MetallicGlossMap",metal);
                    if(normal)copy.EnableKeyword("_NORMALMAP");
                    if(metal)copy.EnableKeyword("_METALLICGLOSSMAP");
                    if(shaderName=="Standard")
                    {
                        // Standard opaque blend state. Do not carry over incompatible legacy blend settings.
                        if(copy.HasProperty("_Mode"))copy.SetFloat("_Mode",0);
                        if(copy.HasProperty("_SrcBlend"))copy.SetFloat("_SrcBlend",1);
                        if(copy.HasProperty("_DstBlend"))copy.SetFloat("_DstBlend",0);
                        if(copy.HasProperty("_ZWrite"))copy.SetFloat("_ZWrite",1);
                        copy.DisableKeyword("_ALPHATEST_ON");copy.DisableKeyword("_ALPHABLEND_ON");copy.DisableKeyword("_ALPHAPREMULTIPLY_ON");
                        copy.SetOverrideTag("RenderType","Opaque");
                    }
                    copy.renderQueue=-1;
                    copy.name=original.name+" [SPT legacy material]";
                    Originals[id]=original;Copies[id]=copy;
                    Once("ok:"+label,"MATERIAL REPAIRED "+label+" => "+shaderName+" | original albedo="+a.name);
                    var result=copy;copy=null;return result;
                }
                catch(Exception e){Once("exception:"+label+":"+shaderName,"MATERIAL REVIEW "+label+": "+e.Message);}
                finally{if(copy)UnityEngine.Object.Destroy(copy);}
            }
            Once("missing:"+label,"MATERIAL REVIEW no supported opaque shader with recoverable original albedo: "+label);
            return null;
        }
        private static void Once(string key,string message)
        {
            if(Seen.Count<3500 && Seen.Add(key))Log.LogInfo(message);
        }
    }
}
