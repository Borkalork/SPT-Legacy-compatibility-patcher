using System;
using System.Collections.Generic;
using System.IO;
using System.Globalization;
using System.Reflection;
using BepInEx;
using BepInEx.Unity.IL2CPP;
using HarmonyLib;
using UnityEngine;
using EFT.InventoryLogic;
using EFT.Animations;
using EFT.UI.WeaponModding;

namespace SptWttPreviewCompat
{
    [BepInPlugin("local.wtt.previewcompat", "WTT Legacy Preview Compatibility", "1.22.0")]
    public sealed class Plugin : BasePlugin
    {
        private static Plugin Self;
        private static readonly Dictionary<string,string> LegacyHands = new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        private static readonly Dictionary<string, Vector3?> Models = new Dictionary<string, Vector3?>(StringComparer.OrdinalIgnoreCase);
        private static readonly Dictionary<string, Vector3?> Uprights = new Dictionary<string, Vector3?>(StringComparer.OrdinalIgnoreCase);
        private static readonly Dictionary<string,string> SimpleModels=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        private static readonly Dictionary<string,string> UniqueCustomModels=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        private static readonly Dictionary<string,string> ItemModels = new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        private static readonly HashSet<string> ItemIds = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        private static readonly HashSet<string> Seen = new HashSet<string>();
        private static bool CacheLogged;
        private static Vector3? StockForward,StockUp;
        private const int Salt = unchecked((int)0x57410091);
        private const int RecoveredPreviewSalt=unchecked((int)0x4200A6D7);
        private const int NativeIconRefreshSalt=unchecked((int)0x4300C891);
        private const int Rp46IconRefreshSalt=unchecked((int)0x4300DEF6);
        private const string Rp46Pair="weapon_zid_pkm_762x54r_container\tRP46";
        // Cache invalidation only: these exact pair identities were confirmed
        // in the two uploaded prefabs. The hierarchy repair itself is generic.
        private static readonly HashSet<string> RefreshPreviewPairs=new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "weapon_fn_mk16_556x45_fde_container\tu100",
            "weapon_zid_pkm_762x54r_container\tRP46"
        };
        private static readonly Dictionary<IntPtr,string> AimTargets = new Dictionary<IntPtr,string>();
        private static readonly HashSet<IntPtr> AimBusy = new HashSet<IntPtr>();
        private static readonly HashSet<IntPtr> AimRequestTried = new HashSet<IntPtr>();
        private Harmony harmony;

        public override void Load()
        {
            Self = this;
            try
            {
                string dir = Path.GetDirectoryName(typeof(Plugin).Assembly.Location);
                foreach (string line in File.ReadAllLines(Path.Combine(dir, "targets.tsv")))
                {
                    string[] f = line.Split('\t');
                    if ((f.Length == 2 || f.Length==3) && f[0] == "I" && f[1].Length == 24) { ItemIds.Add(f[1]); if(f.Length==3)ItemModels[f[1]]=f[2]; }
                    if (f.Length==3 && f[0]=="D") RefreshPreviewPairs.Add(f[1]+"\t"+f[2]);
                    if (f.Length==4 && f[0]=="H") LegacyHands[f[1]+"\t"+f[2]]=f[3];
                    if (f.Length==4 && f[0]=="S") SimpleModels[f[1]+"\t"+f[2]]=f[3];
                    if (f.Length==7 && f[0]=="C") { StockForward=ParseDirection(f,1); StockUp=ParseDirection(f,4); }
                    if ((f.Length==9 || f.Length==6) && f[0]=="M")
                    {
                        string key=f[1]+"\t"+f[2];
                        Models[key]=ParseDirection(f,3);
                        Uprights[key]=f.Length==9?ParseDirection(f,6):null;
                    }
                }
                Log.LogInfo(StockForward.HasValue&&StockUp.HasValue?"V43 stock weapon reference frame loaded":"REVIEW V43 stock weapon reference frame unavailable; geometry fallback active");
                var customNames=new HashSet<string>(ItemModels.Values,StringComparer.OrdinalIgnoreCase);
                var collisions=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
                foreach(string verifiedPair in Models.Keys)
                {
                    string innerName=verifiedPair.Split('\t')[1];
                    if(!customNames.Contains(innerName))continue;
                    if(UniqueCustomModels.ContainsKey(innerName))collisions.Add(innerName);
                    else UniqueCustomModels[innerName]=verifiedPair;
                }
                foreach(string collision in collisions)UniqueCustomModels.Remove(collision);
                MaterialCompat.Install(dir,Log);
                CategoryReference.Install(Log);
                LegacyHandsGate.Install(Log,LegacyHands);
                if (Models.Count == 0) { Log.LogWarning("No verified legacy weapon model targets; orientation/ADS hooks are inert."); return; }
                // These exact methods were checked in the user's SPT 5.0 interop assembly.
                Type iconType = AccessTools.TypeByName("ItemIconCreator");
                Type hashType = AccessTools.TypeByName("IconsHash");
                MethodInfo icon = null;
                if (iconType != null)
                {
                    foreach (MethodInfo m in iconType.GetMethods(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly))
                    {
                        var p=m.GetParameters();
                        if (m.Name=="PoseModelByPivot" && p.Length==4 && p[0].ParameterType==typeof(GameObject) &&
                            p[1].ParameterType==typeof(Camera) && p[2].ParameterType==typeof(float) && p[3].ParameterType.Name=="IconSettings")
                        { if (icon!=null) throw new InvalidOperationException("ambiguous icon pose method"); icon=m; }
                    }
                }
                MethodInfo hash=hashType==null?null:AccessTools.Method(hashType,"GetItemHash",new Type[]{typeof(Item)});
                MethodInfo preview = AccessTools.Method(typeof(WeaponPreview), "PositionGameObject");
                if (icon == null || hash == null || preview == null || preview.GetParameters().Length != 2 ||
                    preview.GetParameters()[0].ParameterType != typeof(GameObject))
                { Log.LogError("Unsupported client method signature. No hooks installed."); return; }
                harmony = new Harmony("local.wtt.previewcompat");
                try
                {
                    harmony.Patch(icon, prefix:FirstTrace("IconPosePrefix"),postfix: Last("IconPostfix"));
                    harmony.Patch(preview, postfix: Last("PreviewPostfix"));
                    harmony.Patch(hash, postfix: Last("HashPostfix"));
                    Log.LogInfo("Preview hooks installed; " + Models.Count + " exact legacy model pairs; " + ItemIds.Count + " custom item IDs.");
                }
                catch { harmony.UnpatchSelf(); throw; }
                // ADS is independent from the preview hooks. A signature mismatch must not undo icon fixes.
                InstallExtraIconHooks(iconType);
                InstallLivePreviewDriver();
                InstallFinalGunsmithHook();
                InstallFinalIconHooks(iconType);
                InstallGridIconHooks();
                InstallAimHooks();
                InstallControllerTrace();
            }
            catch (Exception e) { Log.LogError("Preview compatibility initialization failed: " + e); }
        }

        private void InstallExtraIconHooks(Type iconType)
        {
            foreach(string name in new[]{"PoseModelByBounds","CenterByBounds"})
            {
                try
                {
                    MethodInfo method=null;
                    foreach(MethodInfo m in iconType.GetMethods(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.Static|BindingFlags.DeclaredOnly))
                    {
                        var p=m.GetParameters();
                        if(m.Name==name && p.Length==(name=="PoseModelByBounds"?3:4) &&
                           p[0].ParameterType==typeof(GameObject) && p[1].ParameterType==typeof(Camera))
                        { if(method!=null)throw new InvalidOperationException("ambiguous "+name);method=m; }
                    }
                    if(method==null)throw new InvalidOperationException("no matching method");
                    harmony.Patch(method,prefix:FirstTrace("IconPosePrefix"),postfix:Last(name=="PoseModelByBounds"?"BoundsIconPostfix":"CenterIconPostfix"));
                    Log.LogInfo("Additional icon hook installed: "+name);
                }
                catch(Exception e) { Log.LogWarning("REVIEW optional icon hook "+name+": "+e.Message); }
            }
        }

        // PoseModelByPivot and CenterByBounds run inside the render setup;
        // the user log confirms a correct pose there but a wrong final icon.
        // Check the final native setup boundary, before texture capture, too.
        private void InstallFinalIconHooks(Type iconType)
        {
            Type baseType=iconType.BaseType;
            if(baseType==null)return;
            foreach(string name in new[]{"SetupScene"})
            {
                try
                {
                    MethodInfo method=null;
                    foreach(var m in baseType.GetMethods(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly))
                    {
                        var p=m.GetParameters();
                        if(m.Name!=name||p.Length!=3||p[0].ParameterType!=typeof(GameObject)||
                           !p[1].ParameterType.IsByRef||p[2].ParameterType.Name!="PreviewPivot")continue;
                        if(method!=null)throw new InvalidOperationException("ambiguous signature");
                        method=m;
                    }
                    if(method==null || (name=="SetupScene"?method.ReturnType!=typeof(void):method.ReturnType!=typeof(Sprite)))
                        throw new InvalidOperationException("signature mismatch");
                    harmony.Patch(method,prefix:FirstTrace("IconScenePrefix"),postfix:Last("FinalScenePostfix"));
                    Log.LogInfo("V19 final icon hook installed: "+name);
                }
                catch(Exception e){Log.LogWarning("REVIEW V19 final icon hook "+name+": "+e.Message);}
            }
        }
        // Native icon rendering reuses the camera and pooled hierarchy. Keep
        // changes only until the next native scene starts. Restore individual
        // fields only if the game has not overwritten our last applied value.
        private sealed class IconCaptureLease
        {
            public Camera Camera;
            public Transform Root;
            public Vector3 OriginalCamera,AppliedCamera,OriginalPosition,AppliedPosition;
            public Quaternion OriginalRotation,AppliedRotation;
            public float OriginalSize,AppliedSize;
            public bool CameraChanged,SizeChanged,PositionChanged,RotationChanged;
        }
        private static readonly Dictionary<int,IconCaptureLease> IconLeases=new Dictionary<int,IconCaptureLease>();
        private static bool SamePosition(Vector3 a,Vector3 b)=>(a-b).sqrMagnitude<1e-8f;
        private static void RestoreIconLease(int id)
        {
            if(!IconLeases.TryGetValue(id,out var lease))return;
            IconLeases.Remove(id);
            try
            {
                if(lease.Camera)
                {
                    if(lease.CameraChanged&&SamePosition(lease.Camera.transform.position,lease.AppliedCamera))lease.Camera.transform.position=lease.OriginalCamera;
                    if(lease.SizeChanged&&Mathf.Abs(lease.Camera.orthographicSize-lease.AppliedSize)<.0001f)lease.Camera.orthographicSize=lease.OriginalSize;
                }
                if(lease.Root)
                {
                    if(lease.RotationChanged&&Quaternion.Angle(lease.Root.localRotation,lease.AppliedRotation)<.1f)lease.Root.localRotation=lease.OriginalRotation;
                    if(lease.PositionChanged&&SamePosition(lease.Root.localPosition,lease.AppliedPosition))lease.Root.localPosition=lease.OriginalPosition;
                }
                Once("icon-capture-restore","V43 restored prior custom capture state before native item setup");
            }
            catch(Exception e){Once("icon-lease-error:"+e.Message,"REVIEW V43 icon capture restoration: "+e.Message);}
        }
        private static void IconScenePrefix(GameObject __0)
        {
            // Runs even for stock items and attachments. No target gate here.
            foreach(int id in new List<int>(IconLeases.Keys))RestoreIconLease(id);
        }
        private static void IconPosePrefix(GameObject __0,Camera __1)
        {
            if(!__0||!__1)return;
            int id=__1.GetInstanceID();
            if(IconLeases.TryGetValue(id,out var p)&&p.Root!=__0.transform)RestoreIconLease(id);
        }
        private static void RememberIconCapture(GameObject root,Camera cam,Vector3 cp,float size,Vector3 pos,Quaternion rot)
        {
            int id=cam.GetInstanceID();Transform tr=root.transform;
            bool cameraChanged=!SamePosition(cp,cam.transform.position),sizeChanged=Mathf.Abs(size-cam.orthographicSize)>.0001f;
            bool positionChanged=!SamePosition(pos,tr.localPosition),rotationChanged=Quaternion.Angle(rot,tr.localRotation)>.1f;
            if(!cameraChanged&&!sizeChanged&&!positionChanged&&!rotationChanged)return;
            if(!IconLeases.TryGetValue(id,out var lease))
            {
                if(IconLeases.Count>=16)foreach(int old in new List<int>(IconLeases.Keys))RestoreIconLease(old);
                IconLeases[id]=lease=new IconCaptureLease{Camera=cam,Root=tr};
            }
            // A native nested setup call may change one field between our
            // callbacks. In that case the latest native value is the baseline.
            if(cameraChanged){if(!lease.CameraChanged||!SamePosition(cp,lease.AppliedCamera))lease.OriginalCamera=cp;lease.AppliedCamera=cam.transform.position;lease.CameraChanged=true;}
            if(sizeChanged){if(!lease.SizeChanged||Mathf.Abs(size-lease.AppliedSize)>.0001f)lease.OriginalSize=size;lease.AppliedSize=cam.orthographicSize;lease.SizeChanged=true;}
            if(positionChanged){if(!lease.PositionChanged||!SamePosition(pos,lease.AppliedPosition))lease.OriginalPosition=pos;lease.AppliedPosition=tr.localPosition;lease.PositionChanged=true;}
            if(rotationChanged){if(!lease.RotationChanged||Quaternion.Angle(rot,lease.AppliedRotation)>.1f)lease.OriginalRotation=rot;lease.AppliedRotation=tr.localRotation;lease.RotationChanged=true;}
        }
        private static readonly Dictionary<int,Camera> IconCameras=new Dictionary<int,Camera>();
        private static void IconGeometry(GameObject root,Camera cam,float aspect,string mode)
        {
            if(!cam||!root||!Target(root,out Transform full,out Vector3? measured,out string key))return;
            if(key.Equals("weapon_m135_arges_container\targes_full",StringComparison.OrdinalIgnoreCase))return;
            IconPosePrefix(root,cam);
            Vector3 captureCamera=cam.transform.position,capturePosition=root.transform.localPosition;
            float captureSize=cam.orthographicSize;
            Quaternion captureRotation=root.transform.localRotation;
            try
            {
            if(IconCameras.Count>=256)IconCameras.Clear();
            IconCameras[root.GetInstanceID()]=cam;
            IconCameras[full.gameObject.GetInstanceID()]=cam;
            ForcePreviewDetail(root,key);
            ProjectedMesh before=MeasureIconMesh(root,cam,full);
            if(before==null||RigAgreesWithMesh(before,cam,full,measured,key)||TryPhysicalFrame(full,key,out _,out _))
            {
                Repair(root,cam,aspect,mode);
                before=MeasureIconMesh(root,cam,full);
            }
            if(before!=null)
            {
                FixLiveMesh(root,full,measured,key,cam,before,true);
                before=MeasureIconMesh(root,cam,full)??before;
                // Capture an actual signed reference only when projected rig
                // direction agrees with the physical mesh, including the top.
                if(mode=="icon-final-scene")RecordIconReference(key,full,measured,cam,before);
                Once("icon-geometry:"+mode+key,"V43 native icon geometry checked "+key+" | "+mode+" | meshes="+before.Renderers);
            }
            else Once("icon-no-geometry:"+mode+key,"REVIEW V43 native icon geometry unavailable "+key+" | "+mode);
            }
            finally { if(root&&cam)RememberIconCapture(root,cam,captureCamera,captureSize,capturePosition,captureRotation); }
        }
        private static void FinalScenePostfix(object __instance,GameObject __0)
        {
            try
            {
                if(!__0)return;
                var prop=AccessTools.Property(__instance.GetType(),"RenderCamera");
                var cam=prop?.GetValue(__instance) as Camera;
                // Final scene may expose the camera through its native base
                // class rather than the concrete icon creator reflection type.
                if(!cam)IconCameras.TryGetValue(__0.GetInstanceID(),out cam);
                if(!cam&&Target(__0,out Transform finalModel,out _,out _))IconCameras.TryGetValue(finalModel.gameObject.GetInstanceID(),out cam);
                if(cam)IconGeometry(__0,cam,cam.aspect,"icon-final-scene");
                else if(Target(__0,out _,out _,out string key))
                    Once("icon-camera:"+key,"REVIEW V43 final icon camera unavailable "+key);
            }
            catch(Exception e){Once("final-icon:"+e.Message,"REVIEW final icon scene: "+e.Message);}
        }

        // CaptureSpriteOfModel is inlined in this native build. Work on the actual
        // delivered UI sprite instead. No game assets, ItemRotation, drag location,
        // dimensions or first person rig are changed.
        private static readonly Dictionary<string,Sprite> FixedIcons=new Dictionary<string,Sprite>();
        private static readonly HashSet<string> CheckedIcons=new HashSet<string>();
        private static readonly HashSet<int> HorizontalIcons=new HashSet<int>();
        private static readonly HashSet<int> GeneratedIcons=new HashSet<int>();
        private static long GeneratedIconBytes;
        private static readonly Dictionary<IntPtr,string> IconIdentities=new Dictionary<IntPtr,string>();
        private sealed class GridPose
        {
            public RectTransform Image;
            public Quaternion Before,After;
            public Vector3 BeforeScale,AfterScale,BeforePosition,AfterPosition;
            public Vector2 BeforeSize,AfterSize;
            public bool Portrait;
            public Component Graphic;
            public Sprite Original,Replacement;
            public string Id;public int References;
        }
        private static readonly Dictionary<int,GridPose> GridPoses=new Dictionary<int,GridPose>();
        private static string ModelName(string id)=>ItemModels.TryGetValue(id,out string n)?n:id;
        private static bool Eligible(string id)=>ItemIds.Contains(id) &&
            id!="686a13500000000000000001" && id!="686a13500000000000000011";
        private static Sprite ReadSprite(Component graphic)
        { return AccessTools.Property(graphic.GetType(),"sprite")?.GetValue(graphic) as Sprite; }
        private static void WriteSprite(Component graphic,Sprite s)
        {
            var p=AccessTools.Property(graphic.GetType(),"sprite");
            if(p==null||!p.CanWrite)throw new InvalidOperationException("UI sprite setter unavailable");
            p.SetValue(graphic,s);
        }
        // Returns signed direction and alpha bounds. Only process standalone
        // generated transparent sprites; a texture atlas or opaque image is not a weapon silhouette.
        private static Color32 SampleIcon(Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppStructArray<Color32> pixels,int w,int h,double x,double y)
        {
            int ix=(int)Math.Floor(x),iy=(int)Math.Floor(y);
            double a=0,r=0,g=0,b=0;
            for(int j=0;j<2;j++)for(int i=0;i<2;i++)
            {
                int px=ix+i,py=iy+j;if(px<0||px>=w||py<0||py>=h)continue;
                double weight=(i==0?1-(x-ix):x-ix)*(j==0?1-(y-iy):y-iy);
                var c=pixels[py*w+px];double alpha=c.a*weight;
                a+=alpha;r+=c.r*alpha;g+=c.g*alpha;b+=c.b*alpha;
            }
            if(a<.5)return new Color32(0,0,0,0);
            return new Color32((byte)Math.Min(255,Math.Round(r/a)),(byte)Math.Min(255,Math.Round(g/a)),(byte)Math.Min(255,Math.Round(b/a)),(byte)Math.Min(255,Math.Round(a)));
        }
        private const int ProfileW=24,ProfileH=12;
        private sealed class IconReference
        {
            public float Aspect;
            public readonly float[] Cells=new float[ProfileW*ProfileH];
        }
        private static readonly Dictionary<string,List<IconReference>> IconReferences=new Dictionary<string,List<IconReference>>(StringComparer.OrdinalIgnoreCase);
        private static int ReferenceCount(string id)
        {
            return ItemModels.TryGetValue(id,out string model)&&UniqueCustomModels.TryGetValue(model,out string key)&&
                IconReferences.TryGetValue(key,out var list)?list.Count:0;
        }
        private static float ProfileScore(float[] a,float[] b)
        {
            float overlap=0,total=0;
            for(int i=0;i<a.Length;i++){overlap+=Mathf.Min(a[i],b[i]);total+=a[i]+b[i];}
            return total>.01f?2f*overlap/total:0f;
        }
        private static float Cross2(Vector2 u,Vector2 v)=>u.x*v.y-u.y*v.x;
        private static bool BoxHullContains(Vector2[] box,Vector2 p)
        {
            // Every supporting edge of the projected convex hull must contain
            // p on the same side; no reliance on the winding of mesh corners.
            for(int i=0;i<box.Length;i++)for(int j=i+1;j<box.Length;j++)
            {
                Vector2 d=box[j]-box[i];if(d.sqrMagnitude<1e-12f)continue;
                bool pos=false,neg=false;
                foreach(Vector2 v in box)
                {
                    float c=Cross2(d,v-box[i]);
                    if(c>1e-7f)pos=true;else if(c< -1e-7f)neg=true;
                }
                if(pos&&neg)continue;
                float q=Cross2(d,p-box[i]);
                if((pos&&q< -1e-7f)||(neg&&q>1e-7f))return false;
            }
            return true;
        }
        private static void RasterTriangle(IconReference profile,Vector2 a,Vector2 b,Vector2 c)
        {
            float area=Cross2(b-a,c-a);
            if(Mathf.Abs(area)<1e-7f)return;
            int x0=Math.Max(0,(int)Math.Floor(Math.Min(a.x,Math.Min(b.x,c.x))-.5f));
            int y0=Math.Max(0,(int)Math.Floor(Math.Min(a.y,Math.Min(b.y,c.y))-.5f));
            int x1=Math.Min(ProfileW-1,(int)Math.Ceiling(Math.Max(a.x,Math.Max(b.x,c.x))));
            int y1=Math.Min(ProfileH-1,(int)Math.Ceiling(Math.Max(a.y,Math.Max(b.y,c.y))));
            for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++)
            {
                Vector2 pt=new Vector2(x+.5f,y+.5f);
                float d=Cross2(b-a,pt-a)/area,e=Cross2(c-b,pt-b)/area,g=Cross2(a-c,pt-c)/area;
                if(d>=-.04f&&e>=-.04f&&g>=-.04f)profile.Cells[y*ProfileW+x]=1f;
            }
        }
        // Prefer readable mesh triangles over sub-bounds on the native clone.
        // A non-readable mesh remains a bounds-only reference: no GPU readback,
        // activation, asset rewriting or copying game assets.
        private static bool RasterReadable(IconReference profile,Renderer r,Camera cam,ProjectedMesh projected,float w,float h,ref int budget)
        {
            if(!r||budget<=0||!(r is MeshRenderer))return false;
            try
            {
                var filter=r.GetComponent<MeshFilter>();
                if(!filter||!filter.sharedMesh||!filter.sharedMesh.isReadable)return false;
                var mesh=filter.sharedMesh;
                if(mesh.vertexCount<3||mesh.vertexCount>120000)return false;
                var vertices=mesh.vertices;var triangles=mesh.triangles;
                if(vertices==null||triangles==null||vertices.Length<3||triangles.Length<3||triangles.Length>900000)return false;
                int count=triangles.Length/3,step=Math.Max(1,(count+budget-1)/budget);
                var mapped=new Dictionary<int,Vector2>();
                for(int t=0;t<count&&budget>0;t+=step)
                {
                    budget--;
                    int i=triangles[t*3],j=triangles[t*3+1],k=triangles[t*3+2];
                    if(i<0||j<0||k<0||i>=vertices.Length||j>=vertices.Length||k>=vertices.Length)continue;
                    foreach(int p in new[]{i,j,k})
                    {
                        if(mapped.ContainsKey(p))continue;
                        Vector2 v=ScreenPoint(cam,r.transform.TransformPoint(vertices[p]));
                        mapped[p]=new Vector2((v.x-projected.Min.x)*ProfileW/w,(v.y-projected.Min.y)*ProfileH/h);
                    }
                    Vector2 a=mapped[i],b=mapped[j],c=mapped[k];
                    if(!float.IsFinite(a.x)||!float.IsFinite(a.y)||!float.IsFinite(b.x)||!float.IsFinite(b.y)||!float.IsFinite(c.x)||!float.IsFinite(c.y))continue;
                    RasterTriangle(profile,a,b,c);
                }
                return true;
            }
            catch{return false;}
        }
        private static void RecordIconReference(string key,Transform full,Vector3? measured,Camera cam,ProjectedMesh mesh)
        {
            if(mesh==null||mesh.Anisotropy<.52f||Mathf.Abs(mesh.Major.x)<.86f||
               !RealAxis(full,measured,out Vector3 front,key)||!RealUp(full,front,key,out Vector3 top))return;
            Vector2 f=Project(cam,mesh.World.center,front),u=Project(cam,mesh.World.center,top);
            if(f.x>-.86f||u.y<.8f||Mathf.Abs(Vector2.Dot(f,mesh.Major))<.88f)return;
            // A reference exists only for a unique exact custom model identity.
            string model=key.Split('\t')[1];
            if(!UniqueCustomModels.TryGetValue(model,out string exact)||!key.Equals(exact,StringComparison.OrdinalIgnoreCase))return;
            float w=mesh.Max.x-mesh.Min.x,h=mesh.Max.y-mesh.Min.y;
            if(w<.02f||h<.005f||w/h<1.15f||w/h>16f||mesh.Boxes.Count>256)return;
            var profile=new IconReference{Aspect=w/h};
            // Rasterize the convex projected mesh sub-bounds in normalized
            // image space. A top-mounted magazine stays above the receiver.
            int budget=18000;
            for(int bi=0;bi<mesh.Boxes.Count;bi++)
            {
                Vector2[] box=mesh.Boxes[bi];
                if(bi<mesh.Sources.Count&&RasterReadable(profile,mesh.Sources[bi],cam,mesh,w,h,ref budget))continue;
                Vector2 lo=new Vector2(float.PositiveInfinity,float.PositiveInfinity),hi=new Vector2(float.NegativeInfinity,float.NegativeInfinity);
                foreach(Vector2 v in box){lo=Vector2.Min(lo,v);hi=Vector2.Max(hi,v);}
                for(int y=0;y<ProfileH;y++)for(int x=0;x<ProfileW;x++)
                {
                    int i=y*ProfileW+x;if(profile.Cells[i]>=1f)continue;
                    Vector2 pt=mesh.Min+new Vector2((x+.5f)*w/ProfileW,(y+.5f)*h/ProfileH);
                    if(pt.x<lo.x||pt.x>hi.x||pt.y<lo.y||pt.y>hi.y)continue;
                    if(BoxHullContains(box,pt))profile.Cells[i]=1f;
                }
            }
            float n=0;foreach(float cell in profile.Cells)n+=cell;
            if(n<12||n>ProfileW*ProfileH*.90f)return;
            if(!IconReferences.TryGetValue(key,out var refs))
            {
                if(IconReferences.Count>=256)return;
                refs=new List<IconReference>();IconReferences[key]=refs;
            }
            if(refs.Count>=6)return;
            foreach(var previous in refs)if(ProfileScore(previous.Cells,profile.Cells)>.96f&&Mathf.Abs(previous.Aspect-profile.Aspect)<.2f)return;
            refs.Add(profile);
            Once("icon-reference:"+key+":"+refs.Count,"V43 signed native icon reference "+key+" | aspect="+profile.Aspect.ToString("F2")+" | "+mesh.Renderers+" meshes");
        }
        private static bool MatchIconReference(Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppStructArray<Color32> pixels,int w,int h,
            string id,double cx,double cy,double dx,double dy,out int sign,out float normal,out float inverted)
        {
            sign=0;normal=0;inverted=0;
            if(!ItemModels.TryGetValue(id,out string model)||!UniqueCustomModels.TryGetValue(model,out string key)||
                !IconReferences.TryGetValue(key,out var profiles)||profiles.Count==0)return false;
            // Candidate with positive screen X of the PCA axis keeps its natural
            // direction; its exact 180-degree counterpart is assessed separately.
            double minx=1e9,miny=1e9,maxx=-1e9,maxy=-1e9;
            var points=new List<Vector2>();
            for(int y=0;y<h;y++)for(int x=0;x<w;x++)if(pixels[y*w+x].a>=48)
            {
                double a=(x-cx)*dx+(y-cy)*dy,b=-(x-cx)*dy+(y-cy)*dx;
                minx=Math.Min(minx,a);maxx=Math.Max(maxx,a);miny=Math.Min(miny,b);maxy=Math.Max(maxy,b);
                points.Add(new Vector2((float)a,(float)b));
            }
            double bw=maxx-minx,bh=maxy-miny;if(bw<15||bh<4)return false;
            float[] cells=new float[ProfileW*ProfileH],rev=new float[cells.Length];
            foreach(Vector2 v in points)
            {
                int col=Math.Min(ProfileW-1,Math.Max(0,(int)((v.x-minx)/bw*ProfileW)));
                int row=Math.Min(ProfileH-1,Math.Max(0,(int)((v.y-miny)/bh*ProfileH)));
                cells[row*ProfileW+col]++;
            }
            // Convert coverage to occupancy, with a modest anti-alias tolerance.
            float perCell=(float)(bw*bh/(ProfileW*ProfileH));
            for(int i=0;i<cells.Length;i++)cells[i]=Mathf.Clamp01(cells[i]/Mathf.Max(1f,perCell*.45f));
            for(int i=0;i<cells.Length;i++)rev[i]=cells[cells.Length-1-i];
            foreach(var reference in profiles)
            {
                float ratio=(float)(bw/bh)/reference.Aspect;
                if(ratio<.67f||ratio>1.5f)continue;
                normal=Mathf.Max(normal,ProfileScore(cells,reference.Cells));
                inverted=Mathf.Max(inverted,ProfileScore(rev,reference.Cells));
            }
            // An ambiguous, symmetric, changed-configuration or poorly matching
            // silhouette cannot authorize a flip. No magazine position heuristic.
            if(Mathf.Max(normal,inverted)<.60f||Mathf.Abs(normal-inverted)<.13f)return false;
            sign=normal>inverted?-1:1;
            return true;
        }
        private static Sprite CorrectBitmap(Sprite sprite,string id,bool nativeImageUpright,float slotAspect=0f,bool canonicalLandscape=false)
        {
            if(!sprite || GeneratedIcons.Contains(sprite.GetInstanceID()))return sprite;
            string cache=id+":"+sprite.GetInstanceID()+":"+nativeImageUpright+":"+Mathf.RoundToInt(slotAspect*10)+":"+canonicalLandscape+":"+ReferenceCount(id);
            if(FixedIcons.TryGetValue(cache,out Sprite fixedSprite))return fixedSprite?fixedSprite:sprite;
            if(CheckedIcons.Contains(cache))return sprite;
            if(CheckedIcons.Count>=8000||FixedIcons.Count>=768||GeneratedIconBytes>=96L*1024*1024)
            {Once("sprite-budget","REVIEW V43 icon session safety budget reached; remaining icons use native capture");return sprite;}
            Texture2D readback=null,outTex=null;
            RenderTexture rt=null,previous=null;
            try
            {
                Texture2D tex=sprite.texture;
                Rect r=sprite.rect;
                if(!tex || tex.width<24 || tex.height<16 || tex.width>1024 || tex.height>1024 ||
                   Mathf.Abs(r.x)>.1f || Mathf.Abs(r.y)>.1f || Mathf.Abs(r.width-tex.width)>.1f ||
                   Mathf.Abs(r.height-tex.height)>.1f || (slotAspect<1.25f && r.width<1.25f*r.height))
                { CheckedIcons.Add(cache);Once("sprite-unsupported:"+id,"REVIEW V19 final sprite "+ModelName(id)+": non-wide or non-standalone image");return sprite; }
                int w=tex.width,h=tex.height;
                if(slotAspect>=1.25f&&w<=80&&h<=80){CheckedIcons.Add(cache);return sprite;}
                if(!tex.isReadable)
                {
                    previous=RenderTexture.active;rt=RenderTexture.GetTemporary(w,h,0,RenderTextureFormat.ARGB32);
                    Graphics.Blit(tex,rt);RenderTexture.active=rt;
                    readback=new Texture2D(w,h,TextureFormat.RGBA32,false);
                    readback.ReadPixels(new Rect(0,0,w,h),0,0,false);
                    tex=readback;
                }
                var pixels=tex.GetPixels32(0);
                if(pixels==null||pixels.Length!=w*h)return sprite;
                int n=0;double sx=0,sy=0,xx=0,yy=0,xy=0;
                for(int y=0;y<h;y++)for(int x=0;x<w;x++)
                {
                    if(pixels[y*w+x].a<48)continue;
                    n++;sx+=x;sy+=y;xx+=x*(double)x;yy+=y*(double)y;xy+=x*(double)y;
                }
                CheckedIcons.Add(cache);
                if(n<40||n<w*h*.008||n>w*h*.85)return sprite;
                double cx=sx/n,cy=sy/n;xx=xx/n-cx*cx;yy=yy/n-cy*cy;xy=xy/n-cx*cy;
                double anis=Math.Sqrt((xx-yy)*(xx-yy)+4*xy*xy)/(xx+yy);
                if(!double.IsFinite(anis)||anis<.5)return sprite;
                double theta=.5*Math.Atan2(2*xy,xx-yy),dx=Math.Cos(theta),dy=Math.Sin(theta);
                Once("sprite-shape:"+id+":"+Mathf.RoundToInt((float)(theta*180/Math.PI)),"CHECKED V19 actual sprite "+ModelName(id)+" | "+w+"x"+h+" axis="+(theta*180/Math.PI).ToString("F1")+"° anisotropy="+anis.ToString("F2"));
                bool recanvas=canonicalLandscape&&Math.Abs(dx)>.92&&w<1.25f*h;
                bool vertical=Math.Abs(dx)<.86;
                bool signed=MatchIconReference(pixels,w,h,id,cx,cy,dx,dy,out int sign,out float normal,out float inverted);
                bool upside=!vertical&&signed&&sign==1;
                Once("sprite-directions:"+id+":"+Mathf.RoundToInt((float)(theta*180/Math.PI))+":"+ReferenceCount(id),
                    "V43 icon direction "+ModelName(id)+" | native reference="+signed+" normal="+normal.ToString("F2")+" inverted="+inverted.ToString("F2")+" 180="+upside);
                if(!vertical&&!recanvas&&!upside)
                {
                    if(Math.Abs(dx)>.92)HorizontalIcons.Add(sprite.GetInstanceID());
                    return sprite;
                }
                string evidence=signed?"same-model signed native mesh profile":"unsigned axis; shortest roll";
                if(!signed)
                {
                    sign=-1;
                    if(vertical)Once("sprite-unsigned:"+id,"REVIEW V43 sprite "+ModelName(id)+": no signed native reference; shortest horizontal roll only");
                }
                if(sign<0){dx=-dx;dy=-dy;}
                if(recanvas&&!vertical&&!upside){dx=-1;dy=0;evidence="horizontal silhouette in portrait source canvas";}
                // Rotate around the silhouette, not the texture. Signed muzzle
                // vector is mapped left, using a proper rotation (never a mirror).
                double c=-dx,si=dy;
                double x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
                for(int y=0;y<h;y++)for(int x=0;x<w;x++)if(pixels[y*w+x].a>=12)
                {
                    double X=c*(x-cx)-si*(y-cy),Y=si*(x-cx)+c*(y-cy);
                    x0=Math.Min(x0,X);x1=Math.Max(x1,X);y0=Math.Min(y0,Y);y1=Math.Max(y1,Y);
                }
                int ow=w,oh=h;
                if(w<1.25f*h&&slotAspect>=1.25f&&slotAspect<=12f)
                { ow=Math.Max(w,h);oh=Math.Max(16,Mathf.RoundToInt(ow/slotAspect)); }
                double scale=Math.Min((ow*.92)/(x1-x0+2),(oh*.92)/(y1-y0+2));
                if(!double.IsFinite(scale)||scale<.2||scale>8)return sprite;
                double midx=(x0+x1)/2,midy=(y0+y1)/2;
                var output=new Il2CppInterop.Runtime.InteropTypes.Arrays.Il2CppStructArray<Color32>(ow*oh);
                double osx=0,osy=0,osxx=0,osyy=0,osxy=0;int on=0;
                for(int y=0;y<oh;y++)for(int x=0;x<ow;x++)
                {
                    double X=(x-(ow-1)*.5)/scale+midx,Y=(y-(oh-1)*.5)/scale+midy;
                    double ox=c*X+si*Y+cx,oy=-si*X+c*Y+cy;
                    if(ox>=0&&ox<w&&oy>=0&&oy<h)
                    {
                        var v=SampleIcon(pixels,w,h,ox,oy);output[y*ow+x]=v;
                        if(v.a>=48){on++;osx+=x;osy+=y;osxx+=x*(double)x;osyy+=y*(double)y;osxy+=x*(double)y;}
                    }
                }
                if(on<40)return sprite;
                double oxv=osxx/on-osx/on*osx/on,oyv=osyy/on-osy/on*osy/on,ocov=osxy/on-osx/on*osy/on;
                double outputTheta=.5*Math.Atan2(2*ocov,oxv-oyv);
                if(Math.Abs(Math.Cos(outputTheta))<.94 || oxv<oyv)
                {Once("output-verify:"+id,"REVIEW V19 actual sprite "+ModelName(id)+": output silhouette check failed");return sprite;}
                if(GeneratedIconBytes+4L*ow*oh>96L*1024*1024)return sprite;
                outTex=new Texture2D(ow,oh,TextureFormat.RGBA32,false);
                outTex.SetPixels32(output);outTex.Apply(false,false);
                outTex.filterMode=FilterMode.Bilinear;
                Sprite replacement=Sprite.Create(outTex,new Rect(0,0,ow,oh),new Vector2(.5f,.5f),sprite.pixelsPerUnit);
                if(!replacement)return sprite;
                // Keep the independent texture alive for the session, never edit the source.
                FixedIcons[cache]=replacement;GeneratedIcons.Add(replacement.GetInstanceID());GeneratedIconBytes+=4L*ow*oh;outTex=null;
                Once("sprite-fixed:"+cache,"REPAIRED V19 actual sprite "+ModelName(id)+" | "+evidence+"; rotated, fitted and verified output silhouette");
                return replacement;
            }
            catch(Exception e){CheckedIcons.Add(cache);Once("sprite-error:"+id,"REVIEW V19 actual sprite "+ModelName(id)+": "+e.Message);return sprite;}
            finally
            {
                if(rt){RenderTexture.active=previous;RenderTexture.ReleaseTemporary(rt);}
                if(readback)UnityEngine.Object.Destroy(readback);
                if(outTex)UnityEngine.Object.Destroy(outTex);
            }
        }
        private void InstallGridIconHooks()
        {
            Type t=typeof(EFT.UI.DragAndDrop.ItemView);
            foreach(string name in new[]{"IconChangedHandler","UpdateScale","Update","Rotate","Kill","NewItemView"})
            {
                try
                {
                    MethodInfo m=null;
                    foreach(var candidate in t.GetMethods(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.DeclaredOnly))
                        if(candidate.Name==name && candidate.GetParameters().Length==(name=="NewItemView"?7:0))
                        {if(m!=null)throw new InvalidOperationException("ambiguous signature");m=candidate;}
                    if(m==null||m.ReturnType!=typeof(void))throw new InvalidOperationException("signature mismatch");
                    bool repair=name=="IconChangedHandler"||name=="UpdateScale"||name=="Update";
                    harmony.Patch(m,prefix: name=="Update"?null:FirstTrace("GridRestorePrefix"),postfix:repair?Last("GridCheckPostfix"):null);
                    Log.LogInfo("V19 displayed grid icon hook installed: "+name);
                }
                catch(Exception e){Log.LogWarning("REVIEW V19 grid icon hook "+name+": "+e.Message);}
            }
            // Also cover compact item icons outside inventory grids (flea, builds and lists).
            try
            {
                Type tIcon=AccessTools.TypeByName("ItemIconCreator");
                MethodInfo m=null;
                foreach(var q in tIcon.GetMethods(BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.DeclaredOnly))
                    if(q.Name=="GetItemIcon"&&q.GetParameters().Length==3&&q.GetParameters()[0].ParameterType==typeof(Item))m=q;
                if(m!=null)harmony.Patch(m,postfix:Last("IconIdentityPostfix"));
                Type v=AccessTools.TypeByName("EFT.UI.ItemIconView");
                foreach(string n in new[]{"OnIconChanged","UpdateScale"})
                {
                    var q=AccessTools.DeclaredMethod(v,n,Type.EmptyTypes);
                    if(q!=null&&q.ReturnType==typeof(void))harmony.Patch(q,postfix:Last("ListIconPostfix"));
                }
                Log.LogInfo("V19 compact icon observation hooks installed");
            }
            catch(Exception e){Log.LogWarning("REVIEW V19 compact icon hooks: "+e.Message);}
        }
        private static void IconIdentityPostfix(Item __0,object __result)
        {
            try
            {
                if(__0==null||!Eligible(__0.TemplateId)||!(__result is Il2CppInterop.Runtime.InteropTypes.Il2CppObjectBase icon))return;
                if(IconIdentities.Count>=4096)IconIdentities.Clear();
                IconIdentities[icon.Pointer]=__0.TemplateId;
            }
            catch(Exception e){Once("icon-identity:"+e.Message,"REVIEW compact icon identity: "+e.Message);}
        }
        private static void ListIconPostfix(Component __instance)
        {
            try
            {
                if(!__instance)return;
                var icon=AccessTools.Property(__instance.GetType(),"ItemIcon")?.GetValue(__instance) as Il2CppInterop.Runtime.InteropTypes.Il2CppObjectBase;
                if(icon==null||!IconIdentities.TryGetValue(icon.Pointer,out string id)||!Eligible(id))return;
                var image=AccessTools.Property(__instance.GetType(),"MainImage")?.GetValue(__instance) as Component;
                if(!image)return;
                var sprite=ReadSprite(image);var corrected=CorrectBitmap(sprite,id,false);
                if(corrected&&corrected!=sprite)WriteSprite(image,corrected);
            }
            catch(Exception e){Once("list-icon:"+e.Message,"REVIEW compact icon: "+e.Message);}
        }
        private static void RestoreGrid(int view)
        {
            if(!GridPoses.TryGetValue(view,out GridPose p))return;
            GridPoses.Remove(view);
            if(p.Image)
            {
                if(Quaternion.Angle(p.Image.localRotation,p.After)<.2f)p.Image.localRotation=p.Before;
                if(p.Portrait)
                {
                    if((p.Image.sizeDelta-p.AfterSize).sqrMagnitude<.01f)p.Image.sizeDelta=p.BeforeSize;
                    if((p.Image.localScale-p.AfterScale).sqrMagnitude<.0001f)p.Image.localScale=p.BeforeScale;
                    if((p.Image.localPosition-p.AfterPosition).sqrMagnitude<.01f)p.Image.localPosition=p.BeforePosition;
                }
            }
            if(p.Graphic&&p.Replacement&&ReadSprite(p.Graphic)==p.Replacement)WriteSprite(p.Graphic,p.Original);
        }
        private static void GridRestorePrefix(EFT.UI.DragAndDrop.ItemView __instance)
        {
            try { if(__instance)RestoreGrid(__instance.GetInstanceID()); }
            catch(Exception e){Once("grid-restore:"+e.Message,"REVIEW grid restoration: "+e.Message);}
        }
        private static readonly Dictionary<int,int> ObservedFrame=new Dictionary<int,int>();
        private static void GridCheckPostfix(EFT.UI.DragAndDrop.ItemView __instance)
        {
            try
            {
                if(!__instance)return;
                int view=__instance.GetInstanceID();
                var item=__instance.Item;
                if(item==null||!Eligible(item.TemplateId)){RestoreGrid(view);return;}
                string id=item.TemplateId;
                if(__instance.BeingDragged){RestoreGrid(view);return;}
                RectTransform slot=__instance.RectTransform;
                if(!slot||slot.rect.height<4f||slot.rect.width<4f){RestoreGrid(view);return;}
                bool portrait=slot.rect.height>=1.25f*slot.rect.width;
                if(!portrait&&slot.rect.width<1.25f*slot.rect.height){RestoreGrid(view);return;}
                if(GridPoses.TryGetValue(view,out GridPose g))
                {
                    if(g.Id==id&&g.References==ReferenceCount(id)&&g.Graphic&&(!g.Replacement||ReadSprite(g.Graphic)==g.Replacement)&&g.Image&&g.Portrait==portrait&&Quaternion.Angle(g.Image.localRotation,g.After)<.2f&&
                       (!g.Portrait||((g.Image.sizeDelta-g.AfterSize).sqrMagnitude<.01f&&
                        (g.Image.localScale-g.AfterScale).sqrMagnitude<.0001f&&
                        (g.Image.localPosition-g.AfterPosition).sqrMagnitude<.01f)))return;
                    RestoreGrid(view);
                }
                if(ObservedFrame.TryGetValue(view,out int frame)&&Time.frameCount-frame<10)return;
                if(ObservedFrame.Count>=4096)ObservedFrame.Clear();ObservedFrame[view]=Time.frameCount;
                var graphic=AccessTools.Property(__instance.GetType(),"MainImage")?.GetValue(__instance) as Component;
                if(!graphic)return;
                RectTransform image=graphic.GetComponent<RectTransform>();
                if(!image)return;
                var sprite=ReadSprite(graphic);if(!sprite)return;
                Vector3 x=slot.InverseTransformVector(image.TransformVector(Vector3.right)).normalized;
                Vector3 y=slot.InverseTransformVector(image.TransformVector(Vector3.up)).normalized;
                if(!Finite(x)||!Finite(y))return;
                bool upright=x.x>.9f&&y.y>.9f;
                Once("grid-observe:"+id,"CHECKED V19 displayed grid "+ModelName(id)+" | slot="+slot.rect.width+"x"+slot.rect.height+" item rotation="+__instance.ItemRotation+" image axes="+x+","+y);
                Sprite replacement=CorrectBitmap(sprite,id,upright,portrait?slot.rect.height/slot.rect.width:slot.rect.width/slot.rect.height,portrait);
                if(portrait)
                {
                    RepairPortraitGrid(view,id,slot,image,graphic,sprite,replacement);
                    return;
                }
                Quaternion before=image.localRotation;
                // Wide physical slot, but image rotated or inverted by UI. Correct only
                // its child image, never the actual grid view/drag rotation.
                if(!upright&&image!=slot&&image.IsChildOf(slot)&&
                   (Mathf.Abs(x.y)>.9f||x.x<-.9f)&&(HorizontalIcons.Contains(sprite.GetInstanceID())||replacement!=sprite))
                {
                    image.rotation=slot.rotation;
                    Vector3 ax=slot.InverseTransformVector(image.TransformVector(Vector3.right)).normalized;
                    Vector3 uy=slot.InverseTransformVector(image.TransformVector(Vector3.up)).normalized;
                    if(ax.x<.9f||uy.y<.9f)image.localRotation=before;
                }
                if(replacement&&replacement!=sprite)
                {try{WriteSprite(graphic,replacement);}catch{image.localRotation=before;throw;}}
                bool rotated=Quaternion.Angle(before,image.localRotation)>.2f;
                if(rotated||replacement!=sprite)
                {
                    GridPoses[view]=new GridPose{Image=image,Before=before,After=image.localRotation,Graphic=graphic,Original=sprite,Replacement=replacement!=sprite?replacement:null,Id=id,References=ReferenceCount(id)};
                    Once("grid-fixed:"+id,"REPAIRED V19 displayed grid "+ModelName(id)+": final UI image adjusted; inventory position unchanged");
                }
            }
            catch(Exception e){Once("grid-error:"+e.Message,"REVIEW V19 displayed grid: "+e.Message);}
        }

        // Portrait slots are real rotated inventory footprints. Correct the child
        // artwork, not ItemRotation or server dimensions. Native layout stays intact.
        private static void RepairPortraitGrid(int view,string id,RectTransform slot,RectTransform image,
            Component graphic,Sprite sprite,Sprite replacement)
        {
            if(image==slot||!image.IsChildOf(slot)||!replacement||
                !(HorizontalIcons.Contains(sprite.GetInstanceID())||GeneratedIcons.Contains(sprite.GetInstanceID())||replacement!=sprite))return;
            float aspect=replacement.rect.width/replacement.rect.height;
            if(aspect<1.15f||aspect>14f)return;
            GridPose p=new GridPose{Image=image,Graphic=graphic,Original=sprite,
                Replacement=replacement!=sprite?replacement:null,Id=id,References=ReferenceCount(id),Portrait=true,
                Before=image.localRotation,BeforeScale=image.localScale,BeforePosition=image.localPosition,BeforeSize=image.sizeDelta};
            try
            {
                // Preserve native portrait direction if it is already a quarter-turn.
                Vector3 x=slot.InverseTransformVector(image.TransformVector(Vector3.right)).normalized;
                float angle=x.y<-.9f?-90f:90f;
                image.rotation=slot.rotation*Quaternion.AngleAxis(angle,Vector3.forward);
                float width=Mathf.Max(4f,image.rect.width);
                image.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal,width);
                image.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical,width/aspect);
                Vector3 u=slot.InverseTransformVector(image.TransformVector(Vector3.right*image.rect.width));
                Vector3 v=slot.InverseTransformVector(image.TransformVector(Vector3.up*image.rect.height));
                float w=Mathf.Abs(u.x)+Mathf.Abs(v.x),h=Mathf.Abs(u.y)+Mathf.Abs(v.y);
                float scale=.94f*Mathf.Min(slot.rect.width/w,slot.rect.height/h);
                if(!Finite(u)||!Finite(v)||!float.IsFinite(scale)||scale<.15f||scale>7f)
                    throw new InvalidOperationException("unverified portrait fit");
                image.localScale*=scale;
                image.position+=slot.TransformPoint(slot.rect.center)-image.TransformPoint(image.rect.center);
                if(p.Replacement)WriteSprite(graphic,replacement);
                p.After=image.localRotation;p.AfterScale=image.localScale;p.AfterPosition=image.localPosition;p.AfterSize=image.sizeDelta;
                GridPoses[view]=p;
                Once("portrait-fixed:"+id,"REPAIRED V19 portrait grid "+ModelName(id)+" | artwork fitted to actual tall slot; dimensions unchanged");
            }
            catch
            {
                image.localRotation=p.Before;image.localScale=p.BeforeScale;
                image.sizeDelta=p.BeforeSize;image.localPosition=p.BeforePosition;
                if(p.Replacement&&ReadSprite(graphic)==p.Replacement)WriteSprite(graphic,sprite);
                throw;
            }
        }

        private static Vector3? ParseDirection(string[] row,int offset)
        {
            float x,y,z;
            if(float.TryParse(row[offset],NumberStyles.Float,CultureInfo.InvariantCulture,out x) &&
               float.TryParse(row[offset+1],NumberStyles.Float,CultureInfo.InvariantCulture,out y) &&
               float.TryParse(row[offset+2],NumberStyles.Float,CultureInfo.InvariantCulture,out z))
            {
                Vector3 a=new Vector3(x,y,z);
                if(a.sqrMagnitude>.5f && a.sqrMagnitude<1.5f)return a.normalized;
            }
            return null;
        }
        private static HarmonyMethod Last(string name)
        {
            return new HarmonyMethod(AccessTools.Method(typeof(Plugin), name)) { priority = Priority.Last };
        }
        private static void Once(string key, string msg)
        {
            lock (Seen) { if (Seen.Count < 3000 && Seen.Add(key)) Self.Log.LogInfo(msg); }
        }
        // Mod-specific icon hash salt. Never clear the backend image cache.
        private static void HashPostfix(Item item, ref int __result)
        {
            try
            {
                if (!CacheLogged)
                {
                    CacheLogged = true;
                    try {
                        Type cache=AccessTools.TypeByName("ItemIconCache");
                        var path=cache==null?null:AccessTools.Property(cache,"Path");
                        Self.Log.LogInfo("Actual ItemIconCache.Path: " + (path==null?"unavailable":path.GetValue(null)?.ToString()));
                    }
                    catch (Exception e) { Self.Log.LogWarning("Could not query native item cache: " + e.Message); }
                }
                if (item == null) return;
                string id = item.TemplateId;
                if (ItemIds.Contains(id))
                {
                    __result ^= Salt;
                    if(ItemModels.TryGetValue(id,out string model)&&UniqueCustomModels.TryGetValue(model,out string key)&&RefreshPreviewPairs.Contains(key))
                    {
                        __result ^= RecoveredPreviewSalt;
                        if(key.Equals(Rp46Pair,StringComparison.OrdinalIgnoreCase))__result ^= Rp46IconRefreshSalt;
                        Once("refresh-preview:"+id,"V43 regenerated previously missed custom preview "+key);
                    }
                    Once("hash:"+id,"CHECKED icon cache: versioned custom item hash "+id);
                }
                else
                {
                    // V42's shared capture camera could have polluted any
                    // subsequent native/attachment image. Re-key non-legacy
                    // images once; leave their old files and legacy weapons intact.
                    __result ^= NativeIconRefreshSalt;
                    Once("refresh-native-icons","V43 native/attachment icons use a fresh cache namespace; verified legacy weapon cache retained");
                }
            }
            catch (Exception e) { Once("hash-error", "Item hash hook skipped: " + e.Message); }
        }

        private static string Clean(string x)
        {
            if (x == null) return "";
            while (x.EndsWith("(Clone)", StringComparison.OrdinalIgnoreCase))
                x = x.Substring(0, x.Length - 7).TrimEnd();
            return x;
        }
        private static Transform UniqueChild(GameObject root,string name)
        {
            Transform found=null;
            foreach (Transform t in root.GetComponentsInChildren<Transform>(true))
            {
                if (!t || !string.Equals(Clean(t.name),name,StringComparison.OrdinalIgnoreCase))continue;
                if (found) return null;
                found=t;
            }
            return found;
        }
        // The full model and a visible leaf mesh can share a name (even
        // case-insensitively). A leaf cannot be the actual full cloned rig.
        // Verify the unique directly parented Weapon_root and unique chamber
        // below that root; never choose a candidate only by spelling or size.
        private static bool FullRigIdentity(Transform candidate)
        {
            if(!candidate)return false;
            Transform rig=null;
            foreach(Transform child in candidate.GetComponentsInChildren<Transform>(true))
            {
                if(!child||child.parent!=candidate||!string.Equals(Clean(child.name),"Weapon_root",StringComparison.OrdinalIgnoreCase))continue;
                if(rig)return false;
                rig=child;
            }
            if(!rig||!UniqueChild(rig.gameObject,"patron_in_weapon"))return false;
            foreach(MeshRenderer r in rig.GetComponentsInChildren<MeshRenderer>(true))
            {
                if(!r)continue;
                var mf=r.GetComponent<MeshFilter>();if(mf&&mf.sharedMesh)return true;
            }
            foreach(SkinnedMeshRenderer r in rig.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if(r&&r.sharedMesh)return true;
            return false;
        }
        private static Transform FindLoadedFullModel(GameObject root,string name)
        {
            if(!root||string.IsNullOrWhiteSpace(name))return null;
            var matches=new List<Transform>();
            foreach(Transform t in root.GetComponentsInChildren<Transform>(true))
                if(t&&string.Equals(Clean(t.name),name,StringComparison.OrdinalIgnoreCase))matches.Add(t);
            // Preserve V41's existing behavior when there is exactly one match.
            if(matches.Count==1)return matches[0];
            Transform rig=null;int rigs=0;
            foreach(Transform t in matches)
                if(FullRigIdentity(t)){rig=t;rigs++;}
            if(matches.Count>1&&rigs==1)
            {
                Once("rig-name-collision:"+name,"V43 resolved duplicate full-model name "+name+" | "+matches.Count+" candidates, one verified full weapon rig");
                return rig;
            }
            if(matches.Count>1)Once("rig-name-ambiguous:"+name,"REVIEW V43 duplicate full-model name "+name+" | "+rigs+" verified rigs; preserved");
            return null;
        }
        private static bool HasEnabledGeometry(Transform t)
        {
            if(!t||!t.gameObject.activeInHierarchy)return false;
            foreach(MeshRenderer r in t.GetComponentsInChildren<MeshRenderer>(false))
                if(r&&r.enabled)return true;
            foreach(SkinnedMeshRenderer r in t.GetComponentsInChildren<SkinnedMeshRenderer>(false))
                if(r&&r.enabled)return true;
            return false;
        }
        private static bool UniqueCustomInner(string name,out string key)
        {
            key=null;
            if(string.IsNullOrWhiteSpace(name)||name.Length<3||
                string.Equals(name,"weapon",StringComparison.OrdinalIgnoreCase)||
                string.Equals(name,"model",StringComparison.OrdinalIgnoreCase)||
                name.EndsWith(".generated",StringComparison.OrdinalIgnoreCase))return false;
            // A short name is safe only with exact scanned custom-item identity,
            // a unique full model, and a referenced or rig-proven loaded clone.
            return UniqueCustomModels.TryGetValue(name,out key);
        }
        private static bool Target(GameObject root, out Transform full, out Vector3? axis, out string key)
        {
            full=null;axis=null;key="";
            if (!root) return false;
            WeaponPrefab wp=root.GetComponent<WeaponPrefab>();
            if (!wp)
            {
                foreach (WeaponPrefab candidate in root.GetComponentsInChildren<WeaponPrefab>(true))
                {
                    if (!candidate) continue;
                    if (wp) return false;
                    wp=candidate;
                }
            }
            if (wp && wp._weaponObject)
            {
                key=Clean(wp.gameObject.name)+"\t"+Clean(wp._weaponObject.name);
                if (!Models.TryGetValue(key,out axis))
                {
                    if(!UniqueCustomInner(Clean(wp._weaponObject.name),out string verifiedKey))return false;
                    Transform referenced=wp._weaponObject.transform;
                    if(!referenced||(referenced!=root.transform&&!referenced.IsChildOf(root.transform)))
                        referenced=FindLoadedFullModel(root,Clean(wp._weaponObject.name));
                    if(!HasEnabledGeometry(referenced)&&!FullRigIdentity(referenced))return false;
                    full=referenced;key=verifiedKey;axis=Models[key];
                    Once("renamed-wrapper:"+key,"V43 verified custom model in renamed preview wrapper "+key);
                    return true;
                }
                // Prefer the loaded, rendered copy rather than an unparented original asset.
                full=wp._weaponObject.transform;
                if(!full||(full!=root.transform&&!full.IsChildOf(root.transform)))
                    full=FindLoadedFullModel(root,Clean(wp._weaponObject.name));
                if(HasEnabledGeometry(full))return true;
                // A separate low-detail/simple prefab is not a full rig.
                // Accept only its exact identity under the already verified
                // WeaponPrefab pair; don't apply the full model's stored axes.
                if(SimpleModels.TryGetValue(key,out string simpleName))
                {
                    Transform simple=UniqueChild(root,simpleName);
                    if(HasEnabledGeometry(simple)){full=simple;axis=null;return true;}
                }
                if(full)return true;
            }
            // Some preview clones omit the WeaponPrefab wrapper but preserve both names.
            // Still require the exact container + model pair in this temporary hierarchy.
            foreach (var candidate in Models)
            {
                string[] names=candidate.Key.Split('\t');
                if (!string.Equals(Clean(root.name),names[0],StringComparison.OrdinalIgnoreCase)) continue;
                Transform match=FindLoadedFullModel(root,names[1]);
                if (!match)continue;
                if (full)return false;
                full=match;axis=candidate.Value;key=candidate.Key;
            }
            if (full)return true;
            // UI factories can strip the container and pass only its full model.
            // Accept an exact, unique, non-generic model identity only in the preview
            // hooks, never as a fallback for a mismatched real WeaponPrefab.
            if(!wp||!wp._weaponObject)
            {
                string name=Clean(root.name);
                if(UniqueCustomInner(name,out string customKey)&&
                   (FullRigIdentity(root.transform)||(HasEnabledGeometry(root.transform)&&UniqueChild(root,"patron_in_weapon")&&UniqueChild(root,"Weapon_root"))))
                {
                    full=root.transform;key=customKey;axis=Models[key];
                    Once("short-detached:"+key,"V43 exact custom detached preview "+key);
                    return true;
                }
                // A native preview can add its own anonymous wrapper. Require
                // exact custom identity plus the two real rig anchors.
                Transform found=null;string foundKey=null;
                foreach(Transform nested in root.GetComponentsInChildren<Transform>(true))
                {
                    if(!nested||!UniqueCustomInner(Clean(nested.name),out string uniqueKey))continue;
                    if(!FullRigIdentity(nested)&&(!HasEnabledGeometry(nested)||!UniqueChild(nested.gameObject,"patron_in_weapon")||
                        !UniqueChild(nested.gameObject,"Weapon_root")))continue;
                    if(found&&found!=nested){found=null;foundKey=null;break;}
                    found=nested;foundKey=uniqueKey;
                }
                if(found&&foundKey!=null)
                {
                    full=found;key=foundKey;axis=Models[key];
                    Once("nested-detached:"+key,"V43 verified custom model inside native preview hierarchy "+key);
                    return true;
                }
                if(name.Length>=6 && !string.Equals(name,"weapon",StringComparison.OrdinalIgnoreCase) &&
                   !string.Equals(name,"model",StringComparison.OrdinalIgnoreCase))
                {
                    string match=null;
                    foreach(string candidate in Models.Keys)
                    {
                        string inner=candidate.Split('\t')[1];
                        if(!string.Equals(name,inner,StringComparison.OrdinalIgnoreCase))continue;
                        if(match!=null){match=null;break;}
                        match=candidate;
                    }
                    if(match!=null && UniqueChild(root,"patron_in_weapon") && UniqueChild(root,"Weapon_root"))
                    {
                        full=root.transform;key=match;axis=Models[match];
                        Once("detached-match:"+key,"CHECKED detached exact legacy preview "+key);
                        return true;
                    }
                }
            }
            foreach (string candidate in Models.Keys)
            {
                string[] names=candidate.Split('\t');
                if (string.Equals(Clean(root.name),names[0],StringComparison.OrdinalIgnoreCase) ||
                    string.Equals(Clean(root.name),names[1],StringComparison.OrdinalIgnoreCase))
                { Once("detached:"+candidate,"REVIEW known legacy preview "+root.name+" has no verified loaded model/container pair; preserved.");break; }
            }
            return false;
        }
        private static Vector3? Marker(Transform full,string name)
        {
            Transform t=UniqueChild(full.gameObject,name);
            return t && Finite(t.position)?(Vector3?)t.position:null;
        }
        private static Vector3? Direction(Vector3? from,Vector3? to,float min=.035f)
        {
            if(!from.HasValue || !to.HasValue)return null;
            Vector3 d=to.Value-from.Value;
            return Finite(d) && d.magnitude>=min && d.magnitude<=2f?(Vector3?)d.normalized:null;
        }
        private static Vector3? Consensus(List<Vector3> v,float threshold,int min)
        {
            if(v.Count<min)return null;
            int best=0;Vector3 result=Vector3.zero;bool conflict=false;
            foreach(Vector3 a in v)
            {
                int count=0;Vector3 sum=Vector3.zero;
                foreach(Vector3 b in v)if(Vector3.Dot(a,b)>=threshold){count++;sum+=b;}
                if(count>best){best=count;result=sum.normalized;conflict=false;}
                else if(count==best && Vector3.Dot(result,sum.normalized)<.98f)conflict=true;
            }
            return !conflict && best>=min && best*2>v.Count?(Vector3?)result:null;
        }
        private static void AddVector(List<Vector3> list,Vector3? v)
        { if(v.HasValue)list.Add(v.Value); }
        // The supplied RP46 asset has a unique same-name leaf MeshFilter:
        // its local +Z follows the measured forward direction and +Y the
        // sight/chamber upright direction. The visible mesh is elongated along
        // Z. The V42 native log proves the full rig frame disagrees at capture.
        // Use the actual leaf transform, not the animated full-rig transform.
        // Keep this verified exception strictly scoped; Ultimax stays unchanged.
        private static bool TryPhysicalFrame(Transform full,string key,out Vector3 front,out Vector3 top)
        {
            front=Vector3.zero;top=Vector3.zero;
            if(!full||!string.Equals(key,Rp46Pair,StringComparison.OrdinalIgnoreCase))return false;
            MeshFilter found=null;
            foreach(MeshFilter filter in full.GetComponentsInChildren<MeshFilter>(true))
            {
                if(!filter||filter.transform==full||!filter.sharedMesh||!filter.GetComponent<MeshRenderer>()||
                    !string.Equals(Clean(filter.name),"rp46",StringComparison.OrdinalIgnoreCase)||
                    !string.Equals(Clean(filter.sharedMesh.name),"rp46",StringComparison.OrdinalIgnoreCase))continue;
                Vector3 e=filter.sharedMesh.bounds.extents;
                if(!Finite(e)||e.z<.1f||e.z<3f*Mathf.Max(e.x,e.y))continue;
                if(found)return false;
                found=filter;
            }
            if(!found)return false;
            front=found.transform.TransformVector(Vector3.forward).normalized;
            top=Vector3.ProjectOnPlane(found.transform.TransformVector(Vector3.up),front).normalized;
            if(!Finite(front)||!Finite(top)||front.sqrMagnitude<.9f||top.sqrMagnitude<.9f)return false;
            Once("physical-frame:"+key,"V43 verified signed physical mesh frame "+key+" | unique elongated leaf; native rig rotation ignored");
            return true;
        }
        private static bool PhysicalFrameCorrect(Transform full,string key,Camera cam,Vector3 pivot)
        {
            if(!TryPhysicalFrame(full,key,out Vector3 f,out Vector3 u))return false;
            Vector2 forward=Project(cam,pivot,f),up=Project(cam,pivot,u);
            return forward.sqrMagnitude>.5f&&up.sqrMagnitude>.5f&&forward.x<-.86f&&up.y>.75f;
        }
        private static bool RealAxis(Transform full, Vector3? measured, out Vector3 axis,string key=null)
        {
            axis=Vector3.zero;
            if(TryPhysicalFrame(full,key,out axis,out _))return true;
            if(measured.HasValue)
            {
                axis=full.TransformVector(measured.Value).normalized;
                if(Finite(axis) && axis.sqrMagnitude>.9f)return true;
            }
            Vector3? chamber=Marker(full,"patron_in_weapon");
            var v=new List<Vector3>();
            foreach(string name in new[]{"fireport","mod_muzzle","muzzle","muzzleflash_000","muzzle_flash"})
                AddVector(v,Direction(chamber,Marker(full,name)));
            Vector3? a=Consensus(v,.96f,1);
            if(!a.HasValue)a=Direction(Marker(full,"mod_sight_rear"),Marker(full,"mod_sight_front"));
            if(!a.HasValue)
            {
                v.Clear();
                AddVector(v,Direction(Marker(full,"Weapon_root")??Marker(full,"weapon"),chamber));
                AddVector(v,Direction(Marker(full,"mod_stock"),chamber));
                AddVector(v,Direction(Marker(full,"aim_camera"),chamber));
                a=Consensus(v,.92f,2);
            }
            if(!a.HasValue)return false;
            axis=a.Value;return true;
        }
        private static Vector3? TopVector(Vector3? high,Vector3? low,Vector3 axis)
        {
            if(!high.HasValue || !low.HasValue)return null;
            Vector3 v=Vector3.ProjectOnPlane(high.Value-low.Value,axis);
            return Finite(v) && v.magnitude>=.006f && v.magnitude<=.6f?(Vector3?)v.normalized:null;
        }
        private static bool RealUp(Transform full,Vector3 axis,string key,out Vector3 up)
        {
            up=Vector3.zero;
            if(TryPhysicalFrame(full,key,out _,out Vector3 physicalTop))
            {
                up=Vector3.ProjectOnPlane(physicalTop,axis).normalized;
                if(Finite(up)&&up.sqrMagnitude>.9f)return true;
            }
            if(string.Equals(Clean(full.name),key.Split('\t')[1],StringComparison.OrdinalIgnoreCase)&&Uprights.TryGetValue(key,out Vector3? measured) && measured.HasValue)
            {
                up=Vector3.ProjectOnPlane(full.TransformVector(measured.Value),axis).normalized;
                if(Finite(up) && up.sqrMagnitude>.9f)return true;
            }
            var upper=new List<Vector3>();
            foreach(string n in new[]{"aim_camera","mod_scope","mod_sight_front","mod_sight_rear"})
                AddVector(upper,Marker(full,n));
            foreach(string low in new[]{"mod_pistol_grip","patron_in_weapon","mod_foregrip"})
            {
                Vector3? bottom=Marker(full,low);
                if(!bottom.HasValue)continue;
                var v=new List<Vector3>();
                foreach(Vector3 high in upper)AddVector(v,TopVector(high,bottom,axis));
                Vector3? value=Consensus(v,.76f,1);
                if(value.HasValue){up=value.Value;return true;}
            }
            Transform weapon=UniqueChild(full.gameObject,"weapon");
            if(weapon && UniqueChild(full.gameObject,"Weapon_root") &&
               Vector3.Dot(weapon.TransformDirection(Vector3.down).normalized,axis)>.96f)
            {
                var hint=TopVector(Marker(full,"aim_camera"),Marker(full,"patron_in_weapon"),axis);
                Vector3 candidate=Vector3.ProjectOnPlane(weapon.forward,axis).normalized;
                if(hint.HasValue && candidate.sqrMagnitude>.9f && Vector3.Dot(candidate,hint.Value)>.72f)
                { up=candidate;return true; }
            }
            return false;
        }
        // Keep geometry on the actual temporary preview hierarchy. Force LOD0
        // for a short capture window; never edit global LOD bias or game assets.
        private sealed class DetailLease
        {
            public LODGroup Group;
            public int Expires;
        }
        private static readonly Dictionary<int,DetailLease> DetailLeases=new Dictionary<int,DetailLease>();
        private sealed class NativeFrameLease
        {
            public Transform Model;
            public Quaternion Original,Applied;
            public Vector3 OriginalPosition,AppliedPosition;
            public int Expires;
        }
        private static readonly Dictionary<int,NativeFrameLease> FrameLeases=new Dictionary<int,NativeFrameLease>();
        private static void RefreshNativeFrame(Transform full)
        {
            if(full&&FrameLeases.TryGetValue(full.GetInstanceID(),out var lease))lease.Expires=Time.frameCount+3;
        }
        private static void TickFrameLeases()
        {
            foreach(int id in new List<int>(FrameLeases.Keys))
            {
                var lease=FrameLeases[id];
                if(lease.Model&&lease.Model.gameObject.activeInHierarchy&&Time.frameCount<=lease.Expires)continue;
                try
                {
                    if(lease.Model)
                    {
                        if(Quaternion.Angle(lease.Model.localRotation,lease.Applied)<.2f)lease.Model.localRotation=lease.Original;
                        if((lease.Model.localPosition-lease.AppliedPosition).sqrMagnitude<1e-8f)lease.Model.localPosition=lease.OriginalPosition;
                    }
                }
                catch{}
                FrameLeases.Remove(id);
            }
        }
        private static void RememberFrame(Transform full,Quaternion original,Vector3 originalPosition)
        {
            int id=full.GetInstanceID();
            if(!FrameLeases.TryGetValue(id,out var lease))
                FrameLeases[id]=lease=new NativeFrameLease{Model=full,Original=original,OriginalPosition=originalPosition};
            lease.Applied=full.localRotation;lease.AppliedPosition=full.localPosition;lease.Expires=Time.frameCount+3;
        }
        private static bool ChildOwnsVisibleMeshes(GameObject root,Transform full,Camera cam)
        {
            if(!root||!full||full==root.transform||!full.IsChildOf(root.transform))return false;
            int n=0;
            foreach(Renderer r in root.GetComponentsInChildren<Renderer>(false))
            {
                if(!r||!r.enabled||!r.gameObject.activeInHierarchy||(cam.cullingMask&(1<<r.gameObject.layer))==0)continue;
                if(r.transform!=full&&!r.transform.IsChildOf(full))return false;
                n++;
            }
            return n>0;
        }
        private static void ForcePreviewDetail(GameObject root,string key)
        {
            if(!LiveDriverReady || !root || key.Equals("weapon_m135_arges_container\targes_full",StringComparison.OrdinalIgnoreCase))return;
            try
            {
                int n=0;
                foreach(LODGroup group in root.GetComponentsInChildren<LODGroup>(false))
                {
                    if(!group || !group.gameObject.activeInHierarchy || group.lodCount<2)continue;
                    int id=group.GetInstanceID();
                    if(DetailLeases.Count>=512&&!DetailLeases.ContainsKey(id))continue;
                    if(!DetailLeases.ContainsKey(id))group.ForceLOD(0);
                    DetailLeases[id]=new DetailLease{Group=group,Expires=Time.frameCount+3};n++;
                }
                if(n>0)Once("detail:"+key,"V43 PREVIEW LOD0 "+key+" | "+n+" visible LOD groups; local capture only.");
            }
            catch(Exception e){Once("detail-error:"+key,"REVIEW V43 preview detail "+key+": "+e.Message);}
        }
        private static void TickDetailLeases()
        {
            foreach(int id in new List<int>(DetailLeases.Keys))
            {
                var lease=DetailLeases[id];
                if(lease.Group && lease.Group.gameObject.activeInHierarchy && Time.frameCount<=lease.Expires)continue;
                try{if(lease.Group)lease.Group.ForceLOD(-1);}catch{}
                DetailLeases.Remove(id);
            }
        }
        // The game's own rotator keeps its original parent/root axes. Match the
        // physical model's local forward/up to the measured stock container
        // frame, ONLY when all visible renderers belong to this verified child.
        // Otherwise the ordinary camera-space repair remains the safe fallback.
        private static bool CanonicalizeNativeFrame(GameObject root,Transform full,Vector3? measured,string key)
        {
            if(!StockForward.HasValue||!StockUp.HasValue||!root||!full||full==root.transform||!full.IsChildOf(root.transform))return false;
            if(!string.Equals(Clean(full.name),key.Split('\t')[1],StringComparison.OrdinalIgnoreCase))return false;
            if(!string.Equals(Clean(root.name),key.Split('\t')[0],StringComparison.OrdinalIgnoreCase))return false;
            if(!full.gameObject.activeInHierarchy){Once("native-full-inactive:"+key,"REVIEW V43 preview "+key+": full model is inactive; native simple-model selection retained.");return false;}
            int renderers=0;
            foreach(Renderer r in root.GetComponentsInChildren<Renderer>(false))
            {
                if(!r||!r.enabled||!r.gameObject.activeInHierarchy)continue;
                if(r.transform!=full&&!r.transform.IsChildOf(full)){Once("native-split:"+key,"REVIEW V43 native frame "+key+": active renderers outside full-model child; using screen-space correction.");return false;}
                renderers++;
            }
            if(renderers==0||!RealAxis(full,measured,out Vector3 front,key)||!RealUp(full,front,key,out Vector3 top))return false;
            Vector3 want=root.transform.TransformDirection(StockForward.Value).normalized;
            Vector3 wantTop=Vector3.ProjectOnPlane(root.transform.TransformDirection(StockUp.Value),want).normalized;
            if(want.sqrMagnitude<.9f||wantTop.sqrMagnitude<.9f)return false;
            if(Vector3.Dot(front,want)>.995f&&Vector3.Dot(top,wantTop)>.995f){RefreshNativeFrame(full);return true;}
            Quaternion before=full.rotation,oldLocal=full.localRotation;Vector3 old=full.position,oldLocalPosition=full.localPosition;
            try
            {
                // Rotate about the full-model origin, not the rotator root.
                full.rotation=Quaternion.LookRotation(want,wantTop)*Quaternion.Inverse(Quaternion.LookRotation(front,top))*before;
                if(!RealAxis(full,measured,out Vector3 a,key)||!RealUp(full,a,key,out Vector3 u)||Vector3.Dot(a,want)<.98f||Vector3.Dot(u,wantTop)<.98f)
                    throw new InvalidOperationException("stock frame verification failed");
                RememberFrame(full,oldLocal,oldLocalPosition);
                Once("native-frame:"+key,"V43 NATIVE PREVIEW FRAME "+key+" | verified barrel/top share the locally measured stock rotator axes.");
                return true;
            }
            catch(Exception e)
            {
                full.rotation=before;full.position=old;
                Once("native-frame-review:"+key,"REVIEW V43 native frame "+key+": "+e.Message);
                return false;
            }
        }
        // Pixel-space measurements use the actual camera matrices, including projection roll.
        private static Vector2 Project(Camera cam,Vector3 p,Vector3 direction)
        {
            Vector3 a=cam.WorldToViewportPoint(p-direction*.025f),b=cam.WorldToViewportPoint(p+direction*.025f);
            if(!Finite(a)||!Finite(b)||a.z<=0||b.z<=0)return Vector2.zero;
            return new Vector2((b.x-a.x)*cam.aspect,b.y-a.y).normalized;
        }
        private static void ScreenBasis(Camera cam,Vector3 p,out Vector3 right,out Vector3 up)
        {
            // Unity's view transform is not necessarily Camera.transform.
            Matrix4x4 world=cam.cameraToWorldMatrix;
            Vector3 x=world.MultiplyVector(Vector3.right).normalized,y=world.MultiplyVector(Vector3.up).normalized;
            Vector2 a=Project(cam,p,x),b=Project(cam,p,y);
            // Invert local screen-space Jacobian, preserving the actual projection's signs.
            float det=a.x*b.y-a.y*b.x;
            if(Mathf.Abs(det)>.1f)
            {
                right=((b.y*x-a.y*y)/det).normalized;
                up=((-b.x*x+a.x*y)/det).normalized;
            }
            else {right=cam.transform.right;up=cam.transform.up;}
        }
        private static bool Usable(Bounds b)
        {
            return Finite(b.center) && Finite(b.extents) && b.extents.sqrMagnitude > .00000001f && b.extents.magnitude < 20f;
        }

        private static void Add(Bounds a, ref Bounds b, ref bool found)
        {
            if (!Usable(a)) return;
            if (!found) { b=a; found=true; } else b.Encapsulate(a);
        }

        private static void AddLocal(Transform tr, Bounds local, ref Bounds b, ref bool found)
        {
            if (!tr || !Usable(local)) return;
            Bounds world=new Bounds(); bool started=false;
            // Mesh.bounds is local geometry. Transform each corner, including non-uniform scale.
            // This works while the icon renderer or a pooled hierarchy is disabled.
            for (int i=0;i<8;i++)
            {
                Vector3 corner=local.center+Vector3.Scale(local.extents,
                    new Vector3((i&1)==0?-1:1,(i&2)==0?-1:1,(i&4)==0?-1:1));
                Vector3 v=tr.TransformPoint(corner);
                if (!Finite(v))return;
                if (!started) { world=new Bounds(v,Vector3.zero);started=true; } else world.Encapsulate(v);
            }
            Add(world,ref b,ref found);
        }

        private static bool BoundsFor(GameObject root,Transform full,out Bounds b,out string source)
        {
            Transform branch=full?UniqueChild(full.gameObject,"weapon"):null;
            if(branch && BoundsForPhysical(branch.gameObject,out b,out source))
            { source="weapon-branch/"+source;return true; }
            return BoundsForPhysical(full?full.gameObject:root,out b,out source);
        }
        private static bool BoundsForPhysical(GameObject physical,out Bounds b,out string source)
        {
            b=new Bounds();bool found=false;source="active-renderers";
            foreach (MeshRenderer r in physical.GetComponentsInChildren<MeshRenderer>(true))
                if (r && r.enabled && r.gameObject.activeInHierarchy) Add(r.bounds,ref b,ref found);
            foreach (SkinnedMeshRenderer r in physical.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                if (r && r.enabled && r.gameObject.activeInHierarchy) Add(r.bounds,ref b,ref found);
            if (found && Usable(b))return true;

            // Trader previews can be posed BEFORE any renderer is enabled. Do not require
            // activeInHierarchy, Renderer.enabled or a populated Renderer.bounds at that stage.
            // Limit the fallback to the verified full weapon model, never unrelated arms or camera objects.
            source="local-mesh-bounds";b=new Bounds();found=false;
            if (!physical)return false;
            foreach (MeshFilter filter in physical.GetComponentsInChildren<MeshFilter>(true))
            {
                if (!filter || !filter.GetComponent<MeshRenderer>())continue;
                Mesh mesh=filter.sharedMesh;
                if (mesh)AddLocal(filter.transform,mesh.bounds,ref b,ref found);
            }
            foreach (SkinnedMeshRenderer r in physical.GetComponentsInChildren<SkinnedMeshRenderer>(true))
            {
                if (!r || !r.sharedMesh)continue;
                Bounds local=r.localBounds;
                if (!Usable(local))local=r.sharedMesh.bounds;
                AddLocal(r.transform,local,ref b,ref found);
            }
            return found && Usable(b);
        }
        private static bool Finite(Vector3 v) =>
            float.IsFinite(v.x) && float.IsFinite(v.y) && float.IsFinite(v.z);
        private static bool WrongFrame(Camera cam, Bounds b)
        {
            Vector3 center = cam.WorldToViewportPoint(b.center);
            if (!Finite(center) || center.z <= 0 || center.x < .12f || center.x > .88f || center.y < .12f || center.y > .88f) return true;
            float minx=1e6f,miny=1e6f,maxx=-1e6f,maxy=-1e6f;
            for (int i=0;i<8;i++)
            {
                Vector3 corner = b.center + Vector3.Scale(b.extents, new Vector3((i&1)==0?-1:1,(i&2)==0?-1:1,(i&4)==0?-1:1));
                Vector3 v=cam.WorldToViewportPoint(corner);
                if (!Finite(v) || v.z<=0) return true;
                minx=Mathf.Min(minx,v.x);maxx=Mathf.Max(maxx,v.x);miny=Mathf.Min(miny,v.y);maxy=Mathf.Max(maxy,v.y);
            }
            return minx<-.08f || maxx>1.08f || miny<-.08f || maxy>1.08f ||
                (maxx-minx<.14f && maxy-miny<.14f);
        }
        // A camera fitted from the actual rendered mesh bounds, not a guessed weapon length.
        private static bool Fit(Camera cam, Bounds b, float aspect)
        {
            if (!(aspect>.05f && aspect<20f)) aspect=cam.aspect;
            if (!(aspect>.05f && aspect<20f)) return false;
            Transform ct=cam.transform;
            float tan=Mathf.Tan(cam.fieldOfView*Mathf.Deg2Rad*.5f);
            if (!cam.orthographic && !(tan>.001f && tan<50f)) return false;
            float maxx=0,maxy=0,distance=Mathf.Max(.08f,cam.nearClipPlane+.02f);
            for (int i=0;i<8;i++)
            {
                Vector3 offset=Vector3.Scale(b.extents,new Vector3((i&1)==0?-1:1,(i&2)==0?-1:1,(i&4)==0?-1:1));
                float x=Mathf.Abs(Vector3.Dot(offset,ct.right)), y=Mathf.Abs(Vector3.Dot(offset,ct.up)), z=Vector3.Dot(offset,ct.forward);
                maxx=Mathf.Max(maxx,x);maxy=Mathf.Max(maxy,y);
                distance=Mathf.Max(distance,cam.nearClipPlane+.03f-z);
                if (!cam.orthographic) distance=Mathf.Max(distance, Mathf.Max(x/(tan*aspect),y/tan)*1.15f-z);
            }
            float size=Mathf.Max(maxy,maxx/aspect)*1.15f;
            if (cam.orthographic)
            {
                if (!float.IsFinite(size) || size<.005f || size>30f) return false;
                distance=Mathf.Max(distance,Vector3.Dot(b.center-ct.position,ct.forward));
            }
            // Do not change camera clipping planes, global settings or the actual weapon rig.
            if (!float.IsFinite(distance) || distance<.01f || distance>60f || distance>=cam.farClipPlane*.8f) return false;
            if (cam.orthographic) cam.orthographicSize=size;
            ct.position=b.center-ct.forward*distance;
            return true;
        }

        private static void Repair(GameObject root, Camera cam, float aspect, string mode)
        {
            if (!cam || !root) return;
            Transform full; Vector3? measured; string key;
            if (!Target(root,out full,out measured,out key)) return;
            if(key.Equals("weapon_m135_arges_container\targes_full",StringComparison.OrdinalIgnoreCase) &&
               AccessTools.TypeByName("Hawks.Arges.SpinUp")!=null)
            { Once("special-preview:"+key,"CHECKED specialised Arges preview: native custom plugin preserved.");return; }
            ForcePreviewDetail(root,key);
            Bounds b;string boundsSource;
            bool hasBounds=BoundsFor(root,full,out b,out boundsSource);
            Transform rt=root.transform;
            Quaternion oldRotation=rt.rotation;
            Vector3 oldPosition=rt.position, oldCamera=cam.transform.position;
            float oldSize=cam.orthographicSize;
            bool changed=false;
            try
            {
                Vector3 axis,modelUp=Vector3.zero;
                bool hasAxis=RealAxis(full,measured,out axis,key);
                bool hasUp=hasAxis && RealUp(full,axis,key,out modelUp);
                bool badFrame=hasBounds && WrongFrame(cam,b);
                Vector3 center=hasBounds?b.center:full.position;
                ScreenBasis(cam,center,out Vector3 screenRight,out Vector3 screenUp);
                Vector2 barrelPx=hasAxis?Project(cam,center,axis):Vector2.zero;
                Vector2 topPx=hasUp?Project(cam,center,modelUp):Vector2.zero;
                // Do not guess when the preview camera has not yet been set up.
                bool projected=barrelPx.sqrMagnitude>.5f;
                float right=projected?barrelPx.x:(hasAxis?Vector3.Dot(axis,screenRight):0f);
                float barrelUp=projected?barrelPx.y:(hasAxis?Vector3.Dot(axis,screenUp):0f);
                float top=topPx.sqrMagnitude>.5f?topPx.y:(hasUp?Vector3.Dot(modelUp,screenUp):0f);
                bool longAxisWrong=hasAxis && (Mathf.Abs(right)<.80f || Mathf.Abs(barrelUp)>.32f);
                bool upsideDown=hasUp && top<.70f;
                bool facingWrong=hasUp && right>-.80f;
                // A horizontal barrel alone does not establish upright orientation.
                // Only verified marker geometry may determine which side is top.
                if(longAxisWrong || upsideDown || facingWrong)
                {
                    Vector3 desired=(-screenRight+cam.transform.forward*.12f).normalized;
                    Quaternion delta=hasUp
                        ? Quaternion.LookRotation(desired,screenUp)*Quaternion.Inverse(Quaternion.LookRotation(axis,modelUp))
                        : Quaternion.FromToRotation(axis,desired);
                    Vector3 pivot=hasBounds?b.center:full.position;
                    if (!Finite(pivot))throw new InvalidOperationException("invalid preview pivot");
                    Vector3 localPivot=rt.InverseTransformPoint(pivot);
                    rt.rotation=delta*rt.rotation;
                    rt.position+=pivot-rt.TransformPoint(localPivot);
                    // Confirm actual transformed axes before accepting correction.
                    if(!RealAxis(full,measured,out Vector3 afterAxis,key))
                        throw new InvalidOperationException("could not verify transformed barrel axis");
                    Vector2 corrected=Project(cam,pivot,afterAxis);
                    float afterRight=corrected.sqrMagnitude>.5f?corrected.x:Vector3.Dot(afterAxis,screenRight);
                    Vector3 afterUp=Vector3.zero;
                    bool afterHasUp=hasUp && RealUp(full,afterAxis,key,out afterUp);
                    Vector2 correctedUp=afterHasUp?Project(cam,pivot,afterUp):Vector2.zero;
                    float afterTop=correctedUp.sqrMagnitude>.5f?correctedUp.y:(afterHasUp?Vector3.Dot(afterUp,screenUp):0f);
                    if(afterRight>-.80f || (hasUp && (!afterHasUp || afterTop<.75f)))
                        throw new InvalidOperationException("two-axis orientation verification failed");
                    changed=true;axis=afterAxis;if(afterHasUp)modelUp=afterUp;
                    Once(mode+key+"orientation","REPAIRED "+mode+" "+key+" | barrel right="+right.ToString("F3")+" -> "+afterRight.ToString("F3")+
                        " | upright="+(hasUp?top.ToString("F3")+" -> "+afterTop.ToString("F3"):"not verified")+" | corrected preview pose.");
                    Bounds newBounds;string newSource;
                    if (BoundsFor(root,full,out newBounds,out newSource))
                    { b=newBounds;hasBounds=true;boundsSource=newSource; }
                    else hasBounds=false;
                }
                if (hasBounds && (changed || badFrame))
                {
                    bool fitted=Fit(cam,b,aspect);
                    if(!fitted || WrongFrame(cam,b))
                    {
                        cam.transform.position=oldCamera;cam.orthographicSize=oldSize;
                        Once(mode+key+"fit-review","REVIEW "+mode+" "+key+": actual projected bounds not verified after fit; native camera restored.");
                    }
                    else
                    {
                        Vector2 finalAxis=hasAxis?Project(cam,b.center,axis):Vector2.zero;
                        Once(mode+key+"fixed","REPAIRED "+mode+" "+key+" | bounds="+boundsSource+" | verified projected mesh fit; final axis="+finalAxis);
                        return;
                    }
                }
                if (changed)
                    Once(mode+key+"axis-fixed","REPAIRED "+mode+" "+key+" | verified barrel axis corrected; "+(hasBounds?"native framing retained":"mesh bounds unavailable, rotated around existing pivot")+".");
                else
                    Once(mode+key+"checked","CHECKED "+mode+" "+key+" | bounds="+(hasBounds?boundsSource:"unavailable")+" | barrel axis="+hasAxis+" right="+right.ToString("F3")+" barrel up="+barrelUp.ToString("F3")+" top="+(hasUp?top.ToString("F3"):"unknown")+" | native pose preserved.");
                if (!hasBounds)Once(mode+key+"no-bounds","REVIEW "+mode+" "+key+": mesh bounds unavailable; no guessed camera framing.");
                if (!hasAxis) Once(mode+key+"noaxis","REVIEW "+mode+" "+key+": barrel direction ambiguous; no guessed rotation.");
                else if(!hasUp)Once(mode+key+"noupright","REVIEW "+mode+" "+key+": actual top side ambiguous; no arbitrary roll correction.");
            }
            catch
            {
                rt.rotation=oldRotation; rt.position=oldPosition;
                cam.transform.position=oldCamera;cam.orthographicSize=oldSize;
                throw;
            }
        }
        // A missing scope list is a distinct ADS failure, not a camera rotation issue.
        // For legacy weapons use Tarkov's own no-sight discovery routine when normal
        // scope discovery found nothing. Never overwrite valid optic/sight entries.
        private void InstallAimHooks()
        {
            var aimHarmony=new Harmony("local.wtt.previewcompat.ads");
            try
            {
                Type t=typeof(ProceduralWeaponAnimation);
                MethodInfo data=null;
                foreach (MethodInfo m in t.GetMethods(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic))
                {
                    var p=m.GetParameters();
                    if(m.Name=="InitWeaponData" && p.Length==4 && p[2].ParameterType==typeof(WeaponPrefab))
                    { if(data!=null)throw new InvalidOperationException("ambiguous InitWeaponData");data=m; }
                }
                var planes=AccessTools.Method(t,"InitAimPlanes",new Type[]{typeof(WeaponPrefab)});
                var find=AccessTools.Method(t,"FindAimTransforms",Type.EmptyTypes);
                var fallback=AccessTools.Method(t,"FindAimTransformsWithoutSights",Type.EmptyTypes);
                var clear=AccessTools.Method(t,"ClearPreviousWeapon",Type.EmptyTypes);
                var request=AccessTools.Method(t,"set_IsAiming",new Type[]{typeof(bool)});
                if(data==null || planes==null || find==null || fallback==null || clear==null || request==null)
                    throw new InvalidOperationException("unsupported native ADS signatures");
                aimHarmony.Patch(data,prefix:new HarmonyMethod(AccessTools.Method(typeof(Plugin),"AimDataPrefix")),
                    postfix:Last("AimDataPostfix"));
                aimHarmony.Patch(planes,prefix:new HarmonyMethod(AccessTools.Method(typeof(Plugin),"AimPlanesPrefix")));
                aimHarmony.Patch(find,postfix:Last("AimFindPostfix"));
                aimHarmony.Patch(clear,postfix:Last("AimClearPostfix"));
                aimHarmony.Patch(request,prefix:new HarmonyMethod(AccessTools.Method(typeof(Plugin),"AimRequestPrefix")),postfix:Last("AimRequestPostfix"));
                Log.LogInfo("ADS hooks installed; native empty-sight-list fallback for verified legacy models.");
            }
            catch(Exception e)
            {
                aimHarmony.UnpatchSelf();
                Log.LogWarning("ADS hooks not installed: "+e.Message+"; preview hooks remain installed.");
            }
        }
        // Local diagnostic only. IL2CPP interop assemblies have metadata stubs,
        // not the real Idling.SetAiming implementation. Read a bounded segment
        // of that already loaded native method before our detour is registered.
        // No native memory writes or arbitrary patching.
        [System.Runtime.InteropServices.StructLayout(System.Runtime.InteropServices.LayoutKind.Sequential)]
        private struct MemoryRegion
        {
            public IntPtr BaseAddress,AllocationBase;
            public uint AllocationProtect;
            public ushort PartitionId;
            public UIntPtr RegionSize;
            public uint State,Protect,Type;
        }
        [System.Runtime.InteropServices.DllImport("kernel32.dll")]
        private static extern UIntPtr VirtualQuery(IntPtr address,out MemoryRegion info,UIntPtr size);
        private static bool ReadableNative(IntPtr p,int bytes)
        {
            if(p==IntPtr.Zero||bytes<1||IntPtr.Size!=8)return false;
            if(VirtualQuery(p,out MemoryRegion m,(UIntPtr)(uint)System.Runtime.InteropServices.Marshal.SizeOf<MemoryRegion>())==UIntPtr.Zero)return false;
            long off=p.ToInt64()-m.BaseAddress.ToInt64();
            return m.State==0x1000&&(m.Protect&0x101)==0&&off>=0&&(ulong)off+(uint)bytes<=m.RegionSize.ToUInt64();
        }
        internal static IntPtr MethodAddress(FieldInfo f)
        {
            try
            {
                if(!(f.GetValue(null) is IntPtr ptr)||!ReadableNative(ptr,8))return IntPtr.Zero;
                return System.Runtime.InteropServices.Marshal.ReadIntPtr(ptr);
            }
            catch {return IntPtr.Zero;}
        }
        private static readonly Dictionary<string,List<string>> NativeGateFields=new Dictionary<string,List<string>>();
        // Resolve native layout names from the generated interop metadata.
        // Offsets below follow the exact Idling gate from the user's last log;
        // only managed property values are read, never written.
        private static List<string> GateFields(Type t,int offset)
        {
            string key=t.FullName+":"+offset;
            if(NativeGateFields.TryGetValue(key,out List<string> names))return names;
            names=new List<string>();NativeGateFields[key]=names;
            try
            {
                var getter=AccessTools.Method(typeof(Il2CppInterop.Runtime.IL2CPP),"il2cpp_field_get_offset",new[]{typeof(IntPtr)});
                if(getter==null)return names;
                for(Type c=t;c!=null;c=c.BaseType)
                    foreach(var f in c.GetFields(BindingFlags.Static|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly))
                    {
                        if(!f.Name.StartsWith("NativeFieldInfoPtr_"))continue;
                        try
                        {
                            if(!(f.GetValue(null) is IntPtr ptr)||ptr==IntPtr.Zero)continue;
                            if(Convert.ToInt32(getter.Invoke(null,new object[]{ptr}))==offset)
                                names.Add(f.Name.Substring("NativeFieldInfoPtr_".Length));
                        }
                        catch{}
                    }
            }
            catch{}
            return names;
        }
        private static object ReadNamedProperty(object obj,string name)
        {
            if(obj==null)return null;
            for(Type t=obj.GetType();t!=null;t=t.BaseType)
            {
                foreach(var p in t.GetProperties(BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly))
                    if(p.Name==name&&p.CanRead&&p.GetIndexParameters().Length==0)
                        try{return p.GetValue(obj);}catch{}
            }
            return null;
        }
        private static string DescribeProperty(object obj,string name)
        {
            try{return ReadNamedProperty(obj,name)?.ToString()??"unavailable";}
            catch{return "unavailable";}
        }
        private static string GateValue(object obj,int offset)
        {
            if(obj==null)return "null";
            var names=GateFields(obj.GetType(),offset);
            var values=new List<string>();
            foreach(string n in names)
            {
                try
                {
                    values.Add(n+"="+DescribeProperty(obj,n));
                }
                catch{values.Add(n+"=unavailable");}
            }
            return "0x"+offset.ToString("X")+":"+(values.Count==0?"unmapped":string.Join(",",values));
        }
        private void NativeAimGateSnapshot(Type controller)
        {
            try
            {
                if(!OperatingSystem.IsWindows()||IntPtr.Size!=8)return;
                Type idle=controller.GetNestedType("Idling",BindingFlags.Public|BindingFlags.NonPublic);
                var f=idle?.GetField("NativeMethodInfoPtr_SetAiming_Public_Virtual_Void_Boolean_0",BindingFlags.Static|BindingFlags.Public|BindingFlags.NonPublic);
                if(f==null)
                    foreach(var x in idle?.GetFields(BindingFlags.Static|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly)??Array.Empty<FieldInfo>())
                        if(x.Name.StartsWith("NativeMethodInfoPtr_SetAiming_")&&x.Name.EndsWith("_Boolean_0")){if(f!=null)return;f=x;}
                if(f==null)return;
                var addr=MethodAddress(f);
                long start=0,end=0;
                foreach(System.Diagnostics.ProcessModule m in System.Diagnostics.Process.GetCurrentProcess().Modules)
                    if(string.Equals(m.ModuleName,"GameAssembly.dll",StringComparison.OrdinalIgnoreCase))
                    {start=m.BaseAddress.ToInt64();end=start+m.ModuleMemorySize;break;}
                if(start==0||addr.ToInt64()<start||addr.ToInt64()+832>end||!ReadableNative(addr,832))return;
                byte[] bytes=new byte[832];
                System.Runtime.InteropServices.Marshal.Copy(addr,bytes,0,bytes.Length);
                // Avoid publishing a whole executable; only this small method window plus named RVAs.
                Log.LogInfo("V19 ADS native gate diagnostic: module-relative offset=0x"+(addr.ToInt64()-start).ToString("X")+" bytes="+Convert.ToBase64String(bytes));
                var types=new[]{controller,idle,typeof(Weapon),typeof(Item),typeof(WeaponTemplate),typeof(EFT.Player),typeof(ProceduralWeaponAnimation),
                    AccessTools.TypeByName("EFT.MovementContext"),AccessTools.TypeByName("EFTHardSettings"),
                    AccessTools.TypeByName("EFT.Animations.OneOffWeaponSettings")};
                // The V19 user's exact build exposes the final gate call addresses.
                // Resolve only known relevant interop types, rather than scanning
                // every class or invoking unidentified game methods.
                var targetAddresses=new HashSet<long>{0x7766F0,0x10FBCF0,0x10F45D0,0x1D2F9B0,0x16F6AC0};
                var seenTypes=new HashSet<Type>();
                var entries=new List<string>();
                foreach(var t in types)
                {
                    for(Type c=t;c!=null;c=c.BaseType)
                    {
                        if(!seenTypes.Add(c))continue;
                        foreach(var x in c.GetFields(BindingFlags.Static|BindingFlags.NonPublic|BindingFlags.Public|BindingFlags.DeclaredOnly))
                        {
                            string n=x.Name;
                            if(!n.StartsWith("NativeMethodInfoPtr_"))continue;
                            var a=MethodAddress(x).ToInt64();
                            if(a<start||a>=end)continue;
                            long rva=a-start;
                            if(targetAddresses.Contains(rva))
                                Log.LogInfo("V20 ADS gate symbol "+c.FullName+"."+n.Substring("NativeMethodInfoPtr_".Length)+"=0x"+rva.ToString("X"));
                            string l=n.ToLowerInvariant();
                            if(entries.Count<160&&(l.Contains("aim")||l.Contains("fold")||l.Contains("stock")||l.Contains("bipod")||l.Contains("malfunction")||l.Contains("stationary")||l.Contains("belt")))
                                entries.Add(c.Name+"."+n.Substring("NativeMethodInfoPtr_".Length)+"=0x"+rva.ToString("X"));
                        }
                    }
                }
                foreach(var e in entries)Log.LogInfo("V20 ADS gate RVA "+e);
                foreach(var pair in new[]{
                    (controller,new[]{0xFC,0x170}),
                    (typeof(WeaponTemplate),new[]{0x170}),
                    (typeof(EFT.Player),new[]{0x60}),
                    (AccessTools.TypeByName("EFT.MovementContext"),new[]{0x1E8,0x550}),
                    (AccessTools.TypeByName("EFTHardSettings"),new[]{0x1FC})})
                    if(pair.Item1!=null)foreach(int off in pair.Item2)
                        Log.LogInfo("V19 ADS gate layout "+pair.Item1.FullName+" +0x"+off.ToString("X")+" = "+string.Join(",",GateFields(pair.Item1,off)));
            }
            catch(Exception e){Log.LogWarning("REVIEW V19 native ADS diagnostic: "+e.Message);}
        }
        // V16: read-only diagnostics upstream of procedural aiming. Never force
        // the native gate, set private flags, cancel operations or inject events.
        private void InstallControllerTrace()
        {
            var trace=new Harmony("local.wtt.previewcompat.ads.trace");
            Type controller=typeof(EFT.Player.FirearmController);
            NativeAimGateSnapshot(controller);
            int count=0;
            foreach(string name in new[]{"ToggleAim","ClickAim","PressingAim","UnpressingAim","OnAimReady","IsHandsReadyToAim"})
            {
                try
                {
                    var m=AccessTools.DeclaredMethod(controller,name,Type.EmptyTypes);
                    if(m==null)throw new InvalidOperationException("not found");
                    if(name=="IsHandsReadyToAim")
                    {
                        if(m.ReturnType!=typeof(bool))throw new InvalidOperationException("unexpected result type");
                        trace.Patch(m,postfix:Last("ControllerGatePostfix"));
                    }
                    else
                    {
                        if(m.ReturnType!=typeof(void))throw new InvalidOperationException("unexpected result type");
                        trace.Patch(m,prefix:FirstTrace("ControllerSignalPrefix"),postfix:Last("ControllerSignalPostfix"));
                    }
                    count++;
                }
                catch(Exception e) { Log.LogWarning("REVIEW ADS trace "+name+": "+e.Message); }
            }
            foreach(string name in new[]{"SetAim","set_IsAiming","SetAimingInAnimator"})
            {
                try
                {
                    var m=AccessTools.DeclaredMethod(controller,name,new Type[]{typeof(bool)});
                    if(m==null || m.ReturnType!=typeof(void))throw new InvalidOperationException("signature mismatch");
                    trace.Patch(m,prefix:FirstTrace("ControllerBoolPrefix"),postfix:Last("ControllerBoolPostfix"));count++;
                }
                catch(Exception e) { Log.LogWarning("REVIEW ADS trace "+name+"(bool): "+e.Message); }
            }
            try
            {
                var m=AccessTools.DeclaredMethod(controller,"SetAim",new Type[]{typeof(int)});
                if(m==null || m.ReturnType!=typeof(void))throw new InvalidOperationException("signature mismatch");
                trace.Patch(m,prefix:FirstTrace("ControllerIndexPrefix"),postfix:Last("ControllerIndexPostfix"));count++;
            }
            catch(Exception e) { Log.LogWarning("REVIEW ADS trace SetAim(int): "+e.Message); }
            try
            {
                Type client=AccessTools.TypeByName("EFT.ClientFirearmController");
                if(client!=null && controller.IsAssignableFrom(client))
                {
                    var m=AccessTools.DeclaredMethod(client,"SetAim",new Type[]{typeof(bool)});
                    if(m!=null && m.ReturnType==typeof(void))
                    { trace.Patch(m,prefix:FirstTrace("ControllerBoolPrefix"),postfix:Last("ControllerBoolPostfix"));count++; }
                }
            }
            catch(Exception e) { Log.LogWarning("REVIEW ADS trace client SetAim: "+e.Message); }
            foreach(string name in new[]{"Idling","AutomaticFireOperation"})
            {
                try
                {
                    Type ot=controller.GetNestedType(name,BindingFlags.Public|BindingFlags.NonPublic);
                    var m=ot==null?null:AccessTools.DeclaredMethod(ot,"SetAiming",new Type[]{typeof(bool)});
                    if(m==null || m.ReturnType!=typeof(void))throw new InvalidOperationException("signature mismatch");
                    trace.Patch(m,prefix:FirstTrace("OperationAimPrefix"),postfix:Last("OperationAimPostfix"));count++;
                }
                catch(Exception e){Log.LogWarning("REVIEW ADS trace operation "+name+": "+e.Message);}
            }
            Log.LogInfo("V19 ADS controller diagnostics installed: "+count+" native methods; read-only.");
        }
        private static HarmonyMethod FirstTrace(string name)
        { return new HarmonyMethod(AccessTools.Method(typeof(Plugin),name)){priority=Priority.First}; }
        private static string ControllerFlag(EFT.Player.FirearmController fc,string name)
        {
            try
            {
                var p=AccessTools.Property(typeof(EFT.Player.FirearmController),name);
                return p==null?"unavailable":(p.GetValue(fc)?.ToString()??"null");
            }
            catch { return "unavailable"; }
        }
        private static void ControllerTrace(EFT.Player.FirearmController fc,MethodBase method,string phase,string arg)
        {
            try
            {
                if(fc==null)return;
                var wp=fc._weaponPrefab;
                if(!wp || !wp._weaponObject)return;
                string key=Clean(wp.gameObject.name)+"\t"+Clean(wp._weaponObject.name);
                // Include the exact stock clone ONLY for read-only comparison.
                // No preview or ADS modifications are made to vanilla items.
                bool stockComparison=fc.Weapon!=null&&(fc.Weapon.TemplateId=="65fb023261d5829b2d090755"||(!Models.ContainsKey(key)&&key.IndexOf("m60",StringComparison.OrdinalIgnoreCase)>=0));
                if(!Models.ContainsKey(key)&&!stockComparison)return;
                if(stockComparison)key="STOCK M60 comparison "+key;
                if((method.Name=="SetAim"||method.Name=="SetAiming") && phase=="exit")
                {
                    try
                    {
                        var pi=Harmony.GetPatchInfo(method);
                        if(pi!=null)
                        {
                            var owners=new List<string>();
                            foreach(var patch in pi.Prefixes)owners.Add(patch.owner+":"+patch.PatchMethod.Name);
                            Once("ads-prefixes:"+method.DeclaringType.FullName+":"+method.Name,"CHECKED ADS prefixes "+method.DeclaringType.FullName+"."+method.Name+": "+string.Join(", ",owners));
                        }
                    }catch(Exception) { }
                }
                string template="unavailable",scope="unavailable",aimDevices="unavailable",mouseLook=ControllerFlag(fc,"MouseLookControl");
                try
                {
                    var weapon=fc.Weapon;
                    if(weapon!=null)template=weapon.WithAnimatorAiming.ToString();
                    var devices=fc.AimingDevices;
                    aimDevices=devices==null?"null":devices.Count.ToString();
                    var player=fc._player;
                    if(player!=null && player.ProceduralWeaponAnimation)
                    {
                        var pwa=player.ProceduralWeaponAnimation;
                        scope=pwa.AimIndex+"/"+(pwa.ScopeAimTransforms==null?"null":pwa.ScopeAimTransforms.Count.ToString());
                    }
                }
                catch(Exception) { }
                string gate="";
                if(method.Name=="SetAiming" || method.Name=="SetAim")
                {
                    gate=" nativeGateFields=["+GateValue(fc,0xFC)+";"+GateValue(fc,0x170)+"] stationary="+ControllerFlag(fc,"IsStationaryWeapon")+" hasBipod="+ControllerFlag(fc,"HasBipod")+
                        " bipodState="+ControllerFlag(fc,"BipodState")+" bipodOperation="+ControllerFlag(fc,"IsBipodsOperation");
                    try {
                        var one=AccessTools.Property(typeof(EFT.Player.FirearmController),"_oneOffWeaponSettings")?.GetValue(fc);
                        gate+=" oneOffCanAim="+(one==null?"none":AccessTools.Property(one.GetType(),"CanAim")?.GetValue(one)?.ToString()??"unknown");
                        var weapon=fc.Weapon;
                        if(weapon!=null)
                        {
                            gate+=" weaponTpl="+weapon.TemplateId;
                            foreach(string f in new[]{"Folded","IsBeltMachineGun","IsStationaryWeapon","IsOneOff","IsMountable","WeapClass","WithAnimatorAiming"})
                                gate+=" weapon."+f+"="+DescribeProperty(weapon,f);
                            object tpl=ReadNamedProperty(weapon,"Template");
                            if(tpl!=null)
                            {
                                gate+=" templateType="+tpl.GetType().FullName+" templateNative170=["+GateValue(tpl,0x170)+"]";
                                if(tpl is ItemTemplate itemTemplate)
                                {
                                    gate+=" templateParent="+(itemTemplate.Parent==null?"null":itemTemplate.Parent.StringId)+" weaponRuntimeType="+weapon.GetType().FullName;
                                    if(stockComparison)CategoryReference.Observe(itemTemplate);
                                }
                                foreach(string f in new[]{"WeaponAimSettings","AimPlane","Foldable","FoldedSlot","weapClass","weapUseType","IsStationaryWeapon","IsBeltMachineGun","IsMountable","UseAltMountBone","WithAnimatorAiming"})
                                    gate+=" tpl."+f+"="+DescribeProperty(tpl,f);
                            }
                            else gate+=" template unavailable";
                        }
                        var player=fc._player;
                        if(player!=null)
                        {
                            var movement=ReadNamedProperty(player,"MovementContext");
                            var current=ReadNamedProperty(movement,"CurrentState");
                            gate+=" movement="+(current?.ToString()??"unknown");
                            if(movement!=null)gate+=" movementGate=["+GateValue(movement,0x1E8)+";"+GateValue(movement,0x550)+"]";
                        }
                    }catch(Exception){}
                }
                string state="aiming="+ControllerFlag(fc,"IsAiming")+
                    " withAnimatorAiming="+template+" scopeIndex/count="+scope+" aimingDevices="+aimDevices+" mouseLook="+mouseLook+
                    " animatedTransition="+ControllerFlag(fc,"_inChangeAimingAnimationState")+
                    " inventory="+ControllerFlag(fc,"InventoryOpened")+
                    " blindfire="+ControllerFlag(fc,"Blindfire")+
                    " malfunction="+ControllerFlag(fc,"Malfunction")+
                    " overlap="+ControllerFlag(fc,"AimingInterruptedByOverlap")+
                    " pressing="+ControllerFlag(fc,"_isPressingAim")+
                    " clicked="+ControllerFlag(fc,"_isClickedAim")+
                    " operation="+ControllerFlag(fc,"CurrentOperation")+gate;
                string signal=method.DeclaringType.Name+"."+method.Name+" "+phase+" "+arg;
                Once("ads-controller:"+key+":"+signal+":"+state,"CHECKED ADS controller "+key+" | "+signal+" | "+state);
            }
            catch(Exception e) { Once("ads-controller-error:"+e.Message,"REVIEW ADS controller diagnostic: "+e.Message); }
        }
        private static void ControllerSignalPrefix(EFT.Player.FirearmController __instance,MethodBase __originalMethod)
        { ControllerTrace(__instance,__originalMethod,"enter",""); }
        private static void ControllerSignalPostfix(EFT.Player.FirearmController __instance,MethodBase __originalMethod)
        { ControllerTrace(__instance,__originalMethod,"exit",""); }
        private static void ControllerBoolPrefix(EFT.Player.FirearmController __instance,MethodBase __originalMethod,bool __0)
        { ControllerTrace(__instance,__originalMethod,"enter","requested="+__0); }
        private static void ControllerBoolPostfix(EFT.Player.FirearmController __instance,MethodBase __originalMethod,bool __0,bool __runOriginal)
        { ControllerTrace(__instance,__originalMethod,"exit","requested="+__0+" originalRan="+__runOriginal); }
        private static void ControllerIndexPrefix(EFT.Player.FirearmController __instance,MethodBase __originalMethod,int __0)
        { ControllerTrace(__instance,__originalMethod,"enter","scopeIndex="+__0); }
        private static void ControllerIndexPostfix(EFT.Player.FirearmController __instance,MethodBase __originalMethod,int __0)
        { ControllerTrace(__instance,__originalMethod,"exit","scopeIndex="+__0); }
        private static void ControllerGatePostfix(EFT.Player.FirearmController __instance,MethodBase __originalMethod,bool __result)
        { ControllerTrace(__instance,__originalMethod,"result","ready="+__result); }

        private static void OperationAimPrefix(object __instance,MethodBase __originalMethod,bool __0)
        {
            try
            {
                var prop=AccessTools.Property(__instance.GetType(),"Controller");
                var fc=prop?.GetValue(__instance) as EFT.Player.FirearmController;
                if(fc!=null)ControllerTrace(fc,__originalMethod,"enter","requested="+__0);
            }
            catch(Exception e){Once("ads-operation:"+e.Message,"REVIEW ADS operation trace: "+e.Message);}
        }
        private static void OperationAimPostfix(object __instance,MethodBase __originalMethod,bool __0,bool __runOriginal)
        {
            try
            {
                var prop=AccessTools.Property(__instance.GetType(),"Controller");
                var fc=prop?.GetValue(__instance) as EFT.Player.FirearmController;
                if(fc!=null)ControllerTrace(fc,__originalMethod,"exit","requested="+__0+" originalRan="+__runOriginal);
            }
            catch(Exception e){Once("ads-operation:"+e.Message,"REVIEW ADS operation trace: "+e.Message);}
        }

        private static void RememberAim(ProceduralWeaponAnimation instance, WeaponPrefab wp)
        {
            if (!instance)return;
            IntPtr ptr=instance.Pointer;
            AimTargets.Remove(ptr);
            if (!wp || !wp._weaponObject)return;
            string key=Clean(wp.gameObject.name)+"\t"+Clean(wp._weaponObject.name);
            if(!Models.ContainsKey(key))return;
            Transform aim=UniqueChild(wp._weaponObject,"aim_camera");
            if(!aim || !Finite(aim.position))
            { Once("ads-marker"+key,"REVIEW ADS "+key+": no unique native aim_camera marker; preserved.");return; }
            if(AimTargets.Count>=128) { AimTargets.Clear();AimRequestTried.Clear(); }
            AimTargets[ptr]=key;
        }
        private static void TryAimFallback(ProceduralWeaponAnimation instance)
        {
            if(!instance || !AimTargets.TryGetValue(instance.Pointer,out string key))return;
            IntPtr ptr=instance.Pointer;
            if(!AimBusy.Add(ptr))return;
            try
            {
                var scopes=instance.ScopeAimTransforms;
                if(scopes==null)
                { Once("ads-null"+key,"REVIEW ADS "+key+": native sight list not initialized; preserved.");return; }
                int valid=0;
                for(int i=0;i<scopes.Count;i++)
                {
                    var entry=scopes[i];
                    if(entry!=null && entry.Bone)valid++;
                }
                if(valid>0)
                { Once("ads-valid"+key,"CHECKED ADS "+key+" | native sight count="+scopes.Count+" valid="+valid+" aim index="+instance.AimIndex+"; preserved.");return; }
                // Native list may contain null placeholders. Save it before attempting
                // fallback. If no real bone is recovered, restore the exact former list.
                var old=scopes.ToArray();
                bool committed=false;
                try
                {
                    scopes.Clear();
                    instance.FindAimTransformsWithoutSights();
                    var current=instance.ScopeAimTransforms;
                    int count=0;
                    if(current!=null)
                        for(int i=0;i<current.Count;i++)
                        {
                            var entry=current[i];
                            if(entry!=null && entry.Bone)count++;
                        }
                    if(count>0)
                    {
                        committed=true;
                        Once("ads-fixed"+key,"REPAIRED ADS "+key+" | recovered "+count+" native aim transform(s) through game's no-sight discovery.");
                    }
                    else Once("ads-empty"+key,"REVIEW ADS "+key+": native no-sight discovery still has no valid bone; restoring original sight list.");
                }
                finally
                {
                    if(!committed)
                    {
                        scopes.Clear();
                        foreach(var entry in old)scopes.Add(entry);
                        instance.ScopeAimTransforms=scopes;
                    }
                }
            }
            catch(Exception e) { Once("ads-error"+key,"REVIEW ADS "+key+": "+e.Message); }
            finally { AimBusy.Remove(ptr); }
        }
        private static void AimDataPrefix(ProceduralWeaponAnimation __instance,WeaponPrefab __2)
        { try { if(__instance)AimRequestTried.Remove(__instance.Pointer);RememberAim(__instance,__2); } catch(Exception e) { Once("ads-identify"+e.Message,"REVIEW ADS target identification: "+e.Message); } }
        private static void AimDataPostfix(ProceduralWeaponAnimation __instance,WeaponPrefab __2)
        { try { RememberAim(__instance,__2);TryAimFallback(__instance); } catch(Exception e) { Once("ads-init"+e.Message,"REVIEW ADS initialization: "+e.Message); } }
        private static void AimPlanesPrefix(ProceduralWeaponAnimation __instance,WeaponPrefab __0)
        { try { RememberAim(__instance,__0); } catch(Exception e) { Once("ads-planes"+e.Message,"REVIEW ADS aim planes: "+e.Message); } }
        private static void AimFindPostfix(ProceduralWeaponAnimation __instance)
        { try { TryAimFallback(__instance); } catch(Exception e) { Once("ads-find"+e.Message,"REVIEW ADS sight discovery: "+e.Message); } }
        private static void AimClearPostfix(ProceduralWeaponAnimation __instance)
        { try { if(__instance) { AimTargets.Remove(__instance.Pointer);AimRequestTried.Remove(__instance.Pointer); } } catch(Exception e) { Once("ads-clear"+e.Message,"REVIEW ADS cleanup: "+e.Message); } }

        private static void AimRequestPrefix(ProceduralWeaponAnimation __instance,bool __0)
        {
            try
            {
                if(__0 && __instance && AimTargets.ContainsKey(__instance.Pointer) && AimRequestTried.Add(__instance.Pointer))
                    TryAimFallback(__instance);
            }
            catch(Exception e) { Once("ads-request"+e.Message,"REVIEW ADS request: "+e.Message); }
        }
        private static void AimRequestPostfix(ProceduralWeaponAnimation __instance,bool __0)
        {
            try
            {
                if(!__0 || !__instance || !AimTargets.TryGetValue(__instance.Pointer,out string key))return;
                bool actual=__instance.IsAiming;
                int count=__instance.ScopeAimTransforms==null?0:__instance.ScopeAimTransforms.Count;
                Once("ads-request-result"+key+actual,"CHECKED ADS input "+key+" | requested=true, native IsAiming="+actual+" sight count="+count+" aim index="+__instance.AimIndex);
            }
            catch(Exception e) { Once("ads-request-result"+e.Message,"REVIEW ADS request result: "+e.Message); }
        }

        private static void IconPostfix(GameObject model, Camera camera, float cameraAspect)
        {
            try { IconGeometry(model,camera,cameraAspect,"icon-pivot"); }
            catch(Exception e) { Once("icon-error"+e.Message,"REVIEW icon hook safely skipped: "+e.Message); }
        }
        private static void BoundsIconPostfix(GameObject __0,Camera __1)
        {
            try { if(__1)IconGeometry(__0,__1,__1.aspect,"icon-bounds"); }
            catch(Exception e) { Once("bounds-icon-error"+e.Message,"REVIEW icon bounds hook: "+e.Message); }
        }
        private static void CenterIconPostfix(GameObject __0,Camera __1,float __2)
        {
            try { IconGeometry(__0,__1,__2,"icon-center"); }
            catch(Exception e) { Once("center-icon-error"+e.Message,"REVIEW icon center hook: "+e.Message); }
        }
        // The previous PositionGameObject postfix ran before the actual view had
        // settled. Keep a short-lived watch on the exact preview instance, not on
        // the player's held gun. The next rendered frame's active mesh geometry
        // is used to decide orientation and fit, then the watch stops.
        private sealed class LivePreview
        {
            public WeaponPreview View;
            public GameObject Root;
            public string Key;
            public int Start,End,Stable,Last,NativeAttempt;
            public bool Corrected;
        }
        private static readonly Dictionary<int,LivePreview> LivePreviews=new Dictionary<int,LivePreview>();
        private static bool LiveDriverReady;
        private static readonly Dictionary<int,LivePreview> QualityPreviews=new Dictionary<int,LivePreview>();
        private void InstallLivePreviewDriver()
        {
            try
            {
                AddComponent<PreviewFrameDriver>();
                LiveDriverReady=true;
                Log.LogInfo("V19 final-frame preview driver installed");
            }
            catch(Exception e){Log.LogWarning("REVIEW V19 final-frame driver unavailable: "+e.Message+"; existing preview hooks preserved");}
        }
        private static bool ResolvePreview(WeaponPreview view,GameObject initial,out GameObject actual,out string key)
        {
            actual=null;key="";
            foreach(GameObject candidate in new[]{initial,ObjectFromProperty(view,"_positionedObject"),ObjectFromProperty(view,"_originalObject")})
            {
                if(!candidate||!candidate.activeInHierarchy||!Target(candidate,out _,out _,out string candidateKey))continue;
                actual=candidate;key=candidateKey;return true;
            }
            return false;
        }
        private static void QueuePreview(WeaponPreview view,GameObject root)
        {
            if(!view||!root)return;
            int id=view.GetInstanceID();
            if(LivePreviews.Count>=32)LivePreviews.Clear();
            int f=Time.frameCount;
            bool resolved=Target(root,out _,out _,out string key);
            GameObject actual=root;
            if(resolved&&key.Equals("weapon_m135_arges_container\targes_full",StringComparison.OrdinalIgnoreCase))return;
            LivePreviews[id]=new LivePreview{View=view,Root=resolved?actual:root,Key=resolved?key:"",Start=f,End=f+32,Last=-1};
            if(resolved)
            {
                if(QualityPreviews.Count>=32)QualityPreviews.Clear();
                QualityPreviews[id]=LivePreviews[id];
                Once("late-queue:"+key,"CHECKED V43 queued final-frame preview "+key);
            }
            else QualityPreviews.Remove(id);
        }
        private static GameObject ObjectFromProperty(WeaponPreview view,string n)
        {
            try
            {
                object o=AccessTools.Property(typeof(WeaponPreview),n)?.GetValue(view);
                if(o is GameObject g&&g)return g;
                if(o is Transform t&&t)return t.gameObject;
                if(o is Component c&&c)return c.gameObject;
            }
            catch{}
            return null;
        }
        private static bool SameTarget(GameObject g,string key,out Transform full,out Vector3? axis)
        {
            full=null;axis=null;
            return g&&g.activeInHierarchy&&Target(g,out full,out axis,out string k)&&
                string.Equals(key,k,StringComparison.OrdinalIgnoreCase);
        }
        private sealed class ProjectedMesh
        {
            public readonly List<Vector2> Points=new List<Vector2>();
            public readonly List<Vector2[]> Boxes=new List<Vector2[]>();
            public readonly List<Renderer> Sources=new List<Renderer>();
            public Bounds World;
            public bool HasWorld;
            public int Renderers;
            public Vector2 Mean,Major,Min,Max;
            public float Anisotropy;
        }
        private static Vector2 ScreenPoint(Camera c,Vector3 p)
        {
            Vector3 v=c.WorldToViewportPoint(p);
            return !Finite(v)||v.z<=c.nearClipPlane*.5f?new Vector2(float.NaN,float.NaN):new Vector2(v.x*c.aspect,v.y);
        }
        private static void MeshCorners(ProjectedMesh m,Camera cam,Renderer r,Bounds local,bool localIcon=false)
        {
            if(!r||!Usable(local)||m.Points.Count>=8000)return;
            if(!localIcon&&(!r.enabled||!r.gameObject.activeInHierarchy||(cam.cullingMask&(1<<r.gameObject.layer))==0))return;
            Vector3[] points=new Vector3[8];Vector2[] screen=new Vector2[8];
            for(int i=0;i<8;i++)
            {
                points[i]=r.transform.TransformPoint(local.center+Vector3.Scale(local.extents,
                    new Vector3((i&1)==0?-1:1,(i&2)==0?-1:1,(i&4)==0?-1:1)));
                screen[i]=ScreenPoint(cam,points[i]);
                if(!Finite(points[i])||!float.IsFinite(screen[i].x)||!float.IsFinite(screen[i].y)||
                   Mathf.Abs(screen[i].x)>100||Mathf.Abs(screen[i].y)>100)return;
            }
            for(int i=0;i<8;i++)
            {
                if(!m.HasWorld){m.World=new Bounds(points[i],Vector3.zero);m.HasWorld=true;}
                else m.World.Encapsulate(points[i]);
                m.Points.Add(screen[i]);
            }
            m.Boxes.Add(screen);m.Sources.Add(r);m.Renderers++;
        }
        private static HashSet<int> InactivePreviewLods(GameObject root,bool localIcon=false)
        {
            var excluded=new HashSet<int>();var highest=new HashSet<int>();
            foreach(LODGroup group in root.GetComponentsInChildren<LODGroup>(localIcon))
            {
                if(!group||(!localIcon&&!DetailLeases.ContainsKey(group.GetInstanceID())))continue;
                try
                {
                    var lods=group.GetLODs();
                    if(lods==null||lods.Length<2)continue;
                    for(int i=0;i<lods.Length;i++)
                    {
                        var rr=lods[i].renderers;
                        if(rr==null)continue;
                        foreach(Renderer r in rr)
                            if(r){if(i==0)highest.Add(r.GetInstanceID());else excluded.Add(r.GetInstanceID());}
                    }
                }
                catch(Exception e){Once("lod-measure:"+group.GetInstanceID(),"REVIEW V43 LOD geometry filter: "+e.Message);return new HashSet<int>();}
            }
            excluded.ExceptWith(highest);return excluded;
        }
        private static ProjectedMesh ActualMesh(GameObject root,Camera cam)
        {
            if(!root||!cam||!root.activeInHierarchy||cam.aspect<.05f||cam.aspect>15f)return null;
            ProjectedMesh m=new ProjectedMesh();
            var excluded=InactivePreviewLods(root);
            // Include the actually enabled body and attached parts, not a
            // guessed "weapon" branch or disabled LOD meshes.
            foreach(MeshRenderer r in root.GetComponentsInChildren<MeshRenderer>(false))
            {
                if(!r||!r.enabled||excluded.Contains(r.GetInstanceID()))continue;
                var f=r.GetComponent<MeshFilter>();
                if(f&&f.sharedMesh)MeshCorners(m,cam,r,f.sharedMesh.bounds);
            }
            foreach(SkinnedMeshRenderer r in root.GetComponentsInChildren<SkinnedMeshRenderer>(false))
                if(r&&r.enabled&&r.sharedMesh&&!excluded.Contains(r.GetInstanceID()))MeshCorners(m,cam,r,r.localBounds);
            return FinishMesh(m);
        }
        // Icon SetupScene poses a pooled model before the actual renderers/layers
        // are enabled. Read local mesh corners for the exact full-model child;
        // do not enable anything, change layers, or touch live weapon renderers.
        private static ProjectedMesh MeasureIconMesh(GameObject root,Camera cam,Transform full)
        {
            var visible=ActualMesh(root,cam);
            if(visible!=null)return visible;
            if(!root||!cam||!full||cam.aspect<.05f||cam.aspect>15f||
                (full!=root.transform&&!full.IsChildOf(root.transform)))return null;
            var branch=UniqueChild(full.gameObject,"weapon");
            foreach(Transform physical in new[]{branch,full})
            {
                if(!physical)continue;
                var m=new ProjectedMesh();
                var excluded=InactivePreviewLods(physical.gameObject,true);
                foreach(MeshRenderer r in physical.GetComponentsInChildren<MeshRenderer>(true))
                {
                    if(!r||excluded.Contains(r.GetInstanceID()))continue;
                    var f=r.GetComponent<MeshFilter>();
                    if(f&&f.sharedMesh)MeshCorners(m,cam,r,f.sharedMesh.bounds,true);
                }
                foreach(SkinnedMeshRenderer r in physical.GetComponentsInChildren<SkinnedMeshRenderer>(true))
                    if(r&&r.sharedMesh&&!excluded.Contains(r.GetInstanceID()))
                    {
                        Bounds b=r.localBounds;if(!Usable(b))b=r.sharedMesh.bounds;
                        MeshCorners(m,cam,r,b,true);
                    }
                var result=FinishMesh(m);
                if(result!=null)return result;
            }
            return null;
        }
        private static ProjectedMesh FinishMesh(ProjectedMesh m)
        {
            if(m.Points.Count<8||!m.HasWorld||!Usable(m.World))return null;
            double sx=0,sy=0,xx=0,yy=0,xy=0;
            m.Min=new Vector2(float.PositiveInfinity,float.PositiveInfinity);
            m.Max=new Vector2(float.NegativeInfinity,float.NegativeInfinity);
            foreach(Vector2 p in m.Points)
            {
                sx+=p.x;sy+=p.y;xx+=p.x*(double)p.x;yy+=p.y*(double)p.y;xy+=p.x*(double)p.y;
                m.Min=Vector2.Min(m.Min,p);m.Max=Vector2.Max(m.Max,p);
            }
            int n=m.Points.Count;double cx=sx/n,cy=sy/n;
            xx=xx/n-cx*cx;yy=yy/n-cy*cy;xy=xy/n-cx*cy;
            double denom=xx+yy;
            if(denom<1e-9)return null;
            m.Anisotropy=(float)(Math.Sqrt((xx-yy)*(xx-yy)+4*xy*xy)/denom);
            double angle=.5*Math.Atan2(2*xy,xx-yy);
            m.Mean=new Vector2((float)cx,(float)cy);m.Major=new Vector2((float)Math.Cos(angle),(float)Math.Sin(angle));
            return m;
        }
        private static float VisibleScore(ProjectedMesh m,Camera cam)
        {
            if(m==null)return -1000f;
            float l=m.Min.x/cam.aspect,r=m.Max.x/cam.aspect,b=m.Min.y,t=m.Max.y;
            float area=Mathf.Max(.0001f,(r-l)*(t-b));
            float overlap=Mathf.Max(0f,Mathf.Min(1f,r)-Mathf.Max(0f,l))*Mathf.Max(0f,Mathf.Min(1f,t)-Mathf.Max(0f,b));
            return overlap/area-0.15f*Vector2.Distance(new Vector2((l+r)*.5f,(b+t)*.5f),new Vector2(.5f,.5f));
        }
        private static GameObject VisibleRoot(LivePreview w,Camera cam)
        {
            GameObject best=null;float score=-1001f;
            foreach(GameObject candidate in new[]{ObjectFromProperty(w.View,"_positionedObject"),w.Root,ObjectFromProperty(w.View,"_originalObject")})
            {
                if(!SameTarget(candidate,w.Key,out _,out _))continue;
                var mesh=ActualMesh(candidate,cam);
                if(mesh==null)continue;
                float value=VisibleScore(mesh,cam);
                if(value>score+.015f){score=value;best=candidate;}
            }
            return best;
        }
        private static bool MeshAxisWrong(ProjectedMesh m)
        {return m!=null&&m.Anisotropy>.52f&&Mathf.Abs(m.Major.x)<.86f;}
        private static bool RigAgreesWithMesh(ProjectedMesh m,Camera c,Transform full,Vector3? measured,string key)
        {
            if(m==null||!RealAxis(full,measured,out Vector3 axis,key))return false;
            Vector2 p=Project(c,m.World.center,axis);
            return p.sqrMagnitude>.5f&&Mathf.Abs(Vector2.Dot(p,m.Major))>.86f;
        }
        private static bool SignedMeshAxis(ProjectedMesh m,Camera c,Transform full,Vector3? measured,string key,out Vector2 axis,out string evidence)
        {
            axis=m.Major;evidence="unverified";
            if(TryPhysicalFrame(full,key,out Vector3 physicalFront,out _))
            {
                Vector2 projected=Project(c,m.World.center,physicalFront);
                if(projected.sqrMagnitude>.5f){axis=projected;evidence="verified physical mesh frame";return true;}
            }
            if(m.Anisotropy<.52f)return false;
            float min=float.PositiveInfinity,max=float.NegativeInfinity;
            foreach(Vector2 p in m.Points)
            {
                float d=Vector2.Dot(p-m.Mean,axis);
                min=Mathf.Min(min,d);max=Mathf.Max(max,d);
            }
            float len=max-min;
            if(len<.04f)return false;
            // Prefer a muzzle marker that genuinely falls near a visible end
            // of the rendered geometry; stale markers in unrelated space fail.
            int pos=0,neg=0;
            foreach(string name in new[]{"fireport","mod_muzzle","muzzle","muzzleflash_000","muzzle_flash"})
            {
                Vector3? v=Marker(full,name);
                if(!v.HasValue)continue;
                Vector2 p=ScreenPoint(c,v.Value);
                if(!float.IsFinite(p.x)||!float.IsFinite(p.y))continue;
                Vector2 markerNormal=new Vector2(-axis.y,axis.x);
                float across=Vector2.Dot(p-m.Mean,markerNormal),loAcross=float.PositiveInfinity,hiAcross=float.NegativeInfinity;
                foreach(Vector2 q in m.Points){float projectedAcross=Vector2.Dot(q-m.Mean,markerNormal);loAcross=Mathf.Min(loAcross,projectedAcross);hiAcross=Mathf.Max(hiAcross,projectedAcross);}
                if(across<loAcross-.12f*len||across>hiAcross+.12f*len)continue;
                float d=(Vector2.Dot(p-m.Mean,axis)-min)/len;
                if(d>=-.25f&&d<=.25f)neg++;
                if(d>=.75f&&d<=1.25f)pos++;
            }
            if(pos>0&&neg==0){evidence="projected visible muzzle marker";return true;}
            if(neg>0&&pos==0){axis=-axis;evidence="projected visible muzzle marker";return true;}
            if(RealAxis(full,measured,out Vector3 markerAxis,key))
            {
                Vector2 p=Project(c,m.World.center,markerAxis);
                float d=Vector2.Dot(p,axis);
                if(Mathf.Abs(d)>.86f){if(d<0)axis=-axis;evidence="mesh and projected rig direction agree";return true;}
            }
            // Fallback for other long weapons: narrow visible end of shape.
            float ln=float.PositiveInfinity,lx=float.NegativeInfinity,hn=float.PositiveInfinity,hx=float.NegativeInfinity;
            Vector2 normal=new Vector2(-axis.y,axis.x);
            int lc=0,hc=0;
            foreach(Vector2 p in m.Points)
            {
                float x=(Vector2.Dot(p-m.Mean,axis)-min)/len,y=Vector2.Dot(p-m.Mean,normal);
                if(x>=0&&x<=.28f){ln=Mathf.Min(ln,y);lx=Mathf.Max(lx,y);lc++;}
                if(x>=.72f&&x<=1f){hn=Mathf.Min(hn,y);hx=Mathf.Max(hx,y);hc++;}
            }
            float low=lx-ln,high=hx-hn;
            if(lc>=4&&hc>=4&&low>.002f&&high>.002f)
            {
                int taper=low<high*.55f?-1:high<low*.55f?1:0;
                double v2=0,v3=0;
                foreach(Vector2 p in m.Points){double v=Vector2.Dot(p-m.Mean,normal);v2+=v*v;v3+=v*v*v;}
                double skew=v2>1e-12?(v3/m.Points.Count)/Math.Pow(v2/m.Points.Count,1.5):0;
                int underside=Math.Abs(skew)>.50?(skew>0?1:-1):0;
                if(taper!=0&&taper==underside)
                {if(taper<0)axis=-axis;evidence="concordant mesh end and underside";return true;}
                if(taper!=0)
                {if(taper<0)axis=-axis;evidence="narrow projected mesh end";return true;}
            }
            return false;
        }
        private static bool MeshFrameGood(ProjectedMesh m,Camera cam,bool iconCapture=false)
        {
            if(m==null)return false;
            float left=m.Min.x/cam.aspect,right=m.Max.x/cam.aspect;
            float bottom=m.Min.y,top=m.Max.y;
            return left>=-.03f&&right<=1.03f&&bottom>=-.03f&&top<=1.03f&&
                Mathf.Abs((left+right)*.5f-.5f)<.19f&&Mathf.Abs((bottom+top)*.5f-.5f)<.19f&&
                Mathf.Max(right-left,top-bottom)>(iconCapture&&m.Anisotropy>.52f?.60f:.22f);
        }
        private static bool FixLiveMesh(GameObject root,Transform full,Vector3? measured,string key,Camera cam,ProjectedMesh m,bool iconCapture=false)
        {
            bool hasSigned=SignedMeshAxis(m,cam,full,measured,key,out Vector2 direction,out string evidence);
            if(evidence!="projected visible muzzle marker"&&evidence!="mesh and projected rig direction agree"&&evidence!="verified physical mesh frame")hasSigned=false;
            bool physical=TryPhysicalFrame(full,key,out _,out _);
            bool physicalCorrect=physical&&PhysicalFrameCorrect(full,key,cam,m.World.center);
            bool axisWrong=!physicalCorrect&&MeshAxisWrong(m);
            bool facingWrong=!physicalCorrect&&hasSigned&&Mathf.Abs(m.Major.x)>.86f&&direction.x>.86f;
            // A verified physical frame is already handled by the signed
            // two-axis path. Never let a PCA-only roll invert it afterwards.
            if(physical){axisWrong=false;facingWrong=false;}
            bool frameWrong=!MeshFrameGood(m,cam,iconCapture);
            if(!axisWrong&&!facingWrong&&!frameWrong&&(!physical||physicalCorrect))return false;
            bool childFrame=!iconCapture&&LiveDriverReady&&StockForward.HasValue&&StockUp.HasValue&&ChildOwnsVisibleMeshes(root,full,cam);
            Transform tr=childFrame?full:root.transform;
            Quaternion q0=tr.rotation,localQ0=tr.localRotation;
            Vector3 p0=tr.position,localP0=tr.localPosition,cp0=cam.transform.position;
            float size0=cam.orthographicSize;
            bool rotated=false,fitted=false;
            try
            {
                if(physical&&!physicalCorrect&&TryPhysicalFrame(full,key,out Vector3 physicalFront,out Vector3 physicalTop))
                {
                    Vector3 pivot=m.World.center,localPivot=tr.InverseTransformPoint(pivot);
                    ScreenBasis(cam,pivot,out Vector3 right,out Vector3 up);
                    Vector3 desired=(-right+cam.transform.forward*.12f).normalized;
                    Quaternion delta=Quaternion.LookRotation(desired,up)*Quaternion.Inverse(Quaternion.LookRotation(physicalFront,physicalTop));
                    tr.rotation=delta*q0;tr.position+=pivot-tr.TransformPoint(localPivot);
                    ProjectedMesh after=(iconCapture?MeasureIconMesh(root,cam,full):ActualMesh(root,cam));
                    if(after!=null&&PhysicalFrameCorrect(full,key,cam,after.World.center))
                    {rotated=true;m=after;evidence="verified physical mesh front and top";}
                    else {tr.rotation=q0;tr.position=p0;Once("physical-roll-review:"+key,"REVIEW V43 physical preview rotation could not be verified; original pose preserved "+key);}
                }
                else if(axisWrong||facingWrong)
                {
                    Vector3 pivot=m.World.center;
                    Vector3 localPivot=tr.InverseTransformPoint(pivot);
                    ScreenBasis(cam,pivot,out Vector3 right,out Vector3 up);
                    Vector3 forward=Vector3.Cross(right,up).normalized;
                    if(!Finite(forward)||forward.sqrMagnitude<.8f)throw new InvalidOperationException("invalid live camera roll basis");
                    if(!hasSigned)
                    {
                        direction=m.Major.x>0?-m.Major:m.Major;
                        evidence="unsigned geometry; shortest horizontal roll";
                    }
                    float angle=Mathf.DeltaAngle(Mathf.Atan2(direction.y,direction.x)*Mathf.Rad2Deg,180f);
                    ProjectedMesh after=null;
                    // Some custom view matrices have a different handedness.
                    // Verify the actual projected visible geometry, and restore
                    // before testing the opposite roll if needed.
                    foreach(float sign in new[]{1f,-1f})
                    {
                        tr.rotation=q0;tr.position=p0;
                        tr.rotation=Quaternion.AngleAxis(angle*sign,forward)*q0;
                        tr.position+=pivot-tr.TransformPoint(localPivot);
                        after=(iconCapture?MeasureIconMesh(root,cam,full):ActualMesh(root,cam));
                        if(after!=null&&Mathf.Abs(after.Major.x)>.93f)
                        {
                            // When a signed real marker is still usable, require left-facing.
                            bool signed=SignedMeshAxis(after,cam,full,measured,key,out Vector2 aft,out string deduced);
                            if(hasSigned&&signed&&aft.x>.87f&&(deduced=="projected visible muzzle marker"||deduced=="mesh and projected rig direction agree"))continue;
                            rotated=true;break;
                        }
                    }
                    if(!rotated){tr.rotation=q0;tr.position=p0;}
                    else m=after;
                }
                if(!MeshFrameGood(m,cam,iconCapture))
                {
                    if(Fit(cam,m.World,cam.aspect))
                    {
                        ProjectedMesh after=(iconCapture?MeasureIconMesh(root,cam,full):ActualMesh(root,cam));
                        if(after!=null&&MeshFrameGood(after,cam,iconCapture)&&(!rotated||(physical?PhysicalFrameCorrect(full,key,cam,after.World.center):Mathf.Abs(after.Major.x)>.90f)))
                        {fitted=true;m=after;}
                    }
                    if(!fitted)
                    {
                        cam.transform.position=cp0;cam.orthographicSize=size0;
                        // A custom view matrix can ignore Camera.transform. Try
                        // centering only the disposable preview root using inverse
                        // projection; keep it only after measuring the outcome.
                        Vector3 center=cam.WorldToViewportPoint(m.World.center);
                        Vector3 beforeFit=tr.position;
                        if(Finite(center)&&center.z>cam.nearClipPlane)
                        {
                            Vector3 shift=cam.ViewportToWorldPoint(new Vector3(.5f,.5f,center.z))-
                                cam.ViewportToWorldPoint(new Vector3((m.Min.x+m.Max.x)*.5f/cam.aspect,(m.Min.y+m.Max.y)*.5f,center.z));
                            if(Finite(shift)&&shift.magnitude<10f)
                            {
                                tr.position+=shift;
                                ProjectedMesh after=(iconCapture?MeasureIconMesh(root,cam,full):ActualMesh(root,cam));
                                if(after!=null&&MeshFrameGood(after,cam,iconCapture)&&(!rotated||(physical?PhysicalFrameCorrect(full,key,cam,after.World.center):Mathf.Abs(after.Major.x)>.90f)))
                                {fitted=true;m=after;}
                                else tr.position=beforeFit;
                            }
                        }
                    }
                }
                if(rotated||fitted)
                {
                    if(childFrame&&(Quaternion.Angle(localQ0,tr.localRotation)>.1f||(localP0-tr.localPosition).sqrMagnitude>1e-8f))
                        RememberFrame(tr,localQ0,localP0);
                    Self.Log.LogInfo("REPAIRED V43 final-frame mesh "+key+" | roll="+rotated+" fit="+fitted+" target="+(childFrame?"isolated model child":"preview root")+
                        " evidence="+evidence+" actual axis="+m.Major+" screen bounds="+m.Min+".."+m.Max);
                    return true;
                }
                return false;
            }
            catch
            {tr.rotation=q0;tr.position=p0;cam.transform.position=cp0;cam.orthographicSize=size0;throw;}
        }
        // Called only by the injected Unity MonoBehaviour's LateUpdate.
        internal static void TickLivePreviews()
        {
            // Quality persists only while this exact native preview view is active.
            foreach(int id in new List<int>(QualityPreviews.Keys))
            {
                var q=QualityPreviews[id];
                if(!q.View||!q.View.gameObject.activeInHierarchy||!q.View.WeaponPreviewCamera||!q.View.WeaponPreviewCamera.gameObject.activeInHierarchy){QualityPreviews.Remove(id);continue;}
                GameObject actual=q.Root;
                if(!SameTarget(actual,q.Key,out _,out _))actual=ObjectFromProperty(q.View,"_positionedObject");
                if(!SameTarget(actual,q.Key,out _,out _))actual=ObjectFromProperty(q.View,"_originalObject");
                if(!SameTarget(actual,q.Key,out Transform model,out _)){QualityPreviews.Remove(id);continue;}
                RefreshNativeFrame(model);ForcePreviewDetail(actual,q.Key);
            }
            TickDetailLeases();TickFrameLeases();
            if(LivePreviews.Count==0)return;
            int f=Time.frameCount;
            foreach(int id in new List<int>(LivePreviews.Keys))
            {
                if(!LivePreviews.TryGetValue(id,out LivePreview w))continue;
                try
                {
                    if(!w.View||!w.View.gameObject.activeInHierarchy||f>w.End)
                    {
                        if(f>w.End&&!string.IsNullOrEmpty(w.Key))Once("late-timeout:"+w.Key,"REVIEW V43 preview "+w.Key+": final visual geometry did not settle within watch");
                        LivePreviews.Remove(id);continue;
                    }
                    if(f<w.Start+2||f==w.Last)continue;
                    w.Last=f;
                    Camera cam=w.View.WeaponPreviewCamera;
                    if(!cam||!cam.gameObject.activeInHierarchy)continue;
                    if(string.IsNullOrEmpty(w.Key))
                    {
                        if(!ResolvePreview(w.View,w.Root,out GameObject resolvedRoot,out string resolvedKey))continue;
                        if(resolvedKey.Equals("weapon_m135_arges_container\targes_full",StringComparison.OrdinalIgnoreCase)){LivePreviews.Remove(id);continue;}
                        w.Root=resolvedRoot;w.Key=resolvedKey;w.Start=f;w.End=f+24;
                        if(QualityPreviews.Count>=32)QualityPreviews.Clear();
                        QualityPreviews[id]=w;
                        Once("late-resolved:"+w.Key,"V43 delayed verified final-frame preview "+w.Key);
                    }
                    GameObject root=VisibleRoot(w,cam);
                    if(!SameTarget(root,w.Key,out Transform full,out Vector3? measured))continue;
                    w.Root=root;
                    ForcePreviewDetail(root,w.Key);
                    ProjectedMesh m=ActualMesh(root,cam);
                    if(m==null)continue;
                    if(w.Stable==0&&!w.Corrected)
                        Once("late-observe:"+w.Key,"CHECKED V43 final-frame mesh "+w.Key+" | renderers="+m.Renderers+
                            " actual axis="+m.Major+" anisotropy="+m.Anisotropy.ToString("F2")+" bounds="+m.Min+".."+m.Max);
                    bool changed=false;
                    if(w.NativeAttempt!=root.GetInstanceID())
                    {
                        w.NativeAttempt=root.GetInstanceID();
                        // Only trust the stock-frame/marker solution when markers
                        // and projected renderers agree. Restore if it worsens the
                        // actual silhouette; never call it again over a mesh fix.
                        if(RigAgreesWithMesh(m,cam,full,measured,w.Key)||TryPhysicalFrame(full,w.Key,out _,out _))
                        {
                            Quaternion q0=root.transform.rotation,l0=full.localRotation;
                            Vector3 p0=root.transform.position,cp0=cam.transform.position;
                            float size0=cam.orthographicSize;
                            CanonicalizeNativeFrame(root,full,measured,w.Key);
                            Repair(root,cam,cam.aspect,"preview-final-two-axis");
                            ProjectedMesh after=ActualMesh(root,cam);
                            bool physicalSuccess=after!=null&&PhysicalFrameCorrect(full,w.Key,cam,after.World.center);
                            if(after==null||(!physicalSuccess&&MeshAxisWrong(after)&&!MeshAxisWrong(m))||
                               VisibleScore(after,cam)<VisibleScore(m,cam)-.20f)
                            {
                                root.transform.rotation=q0;root.transform.position=p0;
                                full.localRotation=l0;FrameLeases.Remove(full.GetInstanceID());
                                cam.transform.position=cp0;cam.orthographicSize=size0;
                            }
                            else
                            {
                                changed=Quaternion.Angle(q0,root.transform.rotation)>.1f||
                                    Quaternion.Angle(l0,full.localRotation)>.1f||(p0-root.transform.position).sqrMagnitude>1e-6f||
                                    (cp0-cam.transform.position).sqrMagnitude>1e-6f||Mathf.Abs(size0-cam.orthographicSize)>.0001f;
                                m=after;
                            }
                        }
                        else Once("rig-disagreement:"+w.Key,"V43 mesh/rig mismatch "+w.Key+" | using rendered geometry, not stale rig directions");
                    }
                    // Crucial: the native marker repair does not prove the
                    // user's final visible model is horizontal/framed. Always
                    // run the visual fallback, including ambiguous signed axes.
                    changed=FixLiveMesh(root,full,measured,w.Key,cam,m)||changed;
                    m=ActualMesh(root,cam)??m;
                    w.Corrected|=changed;
                    if(changed){w.Stable=0;continue;}
                    // Wait a few actual frames before accepting the final pose.
                    // Never continuously lock the preview against user rotation.
                    if(++w.Stable>=3&&f>=w.Start+5)
                    {
                        bool wrongFacing=SignedMeshAxis(m,cam,full,measured,w.Key,out Vector2 finalAxis,out string finalEvidence)&&finalAxis.x>.86f&&
                            (finalEvidence=="projected visible muzzle marker"||finalEvidence=="mesh and projected rig direction agree");
                        bool physical=TryPhysicalFrame(full,w.Key,out _,out _);
                        bool wrongPhysical=physical&&!PhysicalFrameCorrect(full,w.Key,cam,m.World.center);
                        if((!physical&&MeshAxisWrong(m))||wrongFacing||wrongPhysical||!MeshFrameGood(m,cam))
                            Once("late-unresolved:"+w.Key,"REVIEW V43 final-frame mesh "+w.Key+": visible geometry not confirmed corrected");
                        else
                            Once("late-confirmed:"+w.Key,"CHECKED V43 final-frame mesh "+w.Key+": visible geometry stable across frames");
                        LivePreviews.Remove(id);
                    }
                }
                catch(Exception e)
                {Once("late-error:"+w.Key+":"+e.Message,"REVIEW V19 final-frame preview "+w.Key+": "+e.Message);LivePreviews.Remove(id);}
            }
        }
        private static void PreviewDragPrefix(WeaponPreview __instance,Vector2 __0)
        {
            if(__instance&&__0.sqrMagnitude>.0001f)LivePreviews.Remove(__instance.GetInstanceID());
        }
        private void InstallFinalGunsmithHook()
        {
            try
            {
                var m=AccessTools.DeclaredMethod(typeof(WeaponPreview),"ResetRotator",new Type[]{typeof(float)});
                if(m==null||m.ReturnType!=typeof(void))throw new InvalidOperationException("signature mismatch");
                harmony.Patch(m,postfix:Last("GunsmithResetPostfix"));
                Log.LogInfo("V19 gunsmith ResetRotator hook installed");
            }
            catch(Exception e){Log.LogWarning("REVIEW gunsmith reset hook: "+e.Message);}
            try
            {
                var r=AccessTools.DeclaredMethod(typeof(WeaponPreview),"Rotate",new Type[]{typeof(Vector2)});
                if(r!=null&&r.ReturnType==typeof(void))harmony.Patch(r,prefix:FirstTrace("PreviewDragPrefix"));
            }
            catch(Exception e){Log.LogWarning("REVIEW preview drag detection: "+e.Message);}
        }
        private static void GunsmithResetPostfix(WeaponPreview __instance)
        {
            try
            {
                GameObject go=ObjectFromProperty(__instance,"_positionedObject");
                if(!go)go=ObjectFromProperty(__instance,"_originalObject");
                if(!go)return;
                if(LiveDriverReady)QueuePreview(__instance,go);
                else {var c=__instance.WeaponPreviewCamera;if(c)Repair(go,c,c.aspect,"gunsmith-final");}
            }
            catch(Exception e){Once("gunsmith-reset:"+e.Message,"REVIEW final gunsmith: "+e.Message);}
        }
        private static void PreviewPostfix(WeaponPreview __instance,GameObject itemGameObject)
        {
            try
            {
                if(LiveDriverReady)QueuePreview(__instance,itemGameObject);
                else {var c=__instance.WeaponPreviewCamera;if(c)Repair(itemGameObject,c,c.aspect,"gunsmith");}
            }
            catch(Exception e){Once("preview-error:"+e.Message,"REVIEW gunsmith hook safely skipped: "+e.Message);}
        }
    }
    // BepInEx BasePlugin.AddComponent registers the IL2CPP MonoBehaviour.
    public sealed class PreviewFrameDriver : MonoBehaviour
    {
        public PreviewFrameDriver(IntPtr ptr) : base(ptr) {}
        public void LateUpdate() { Plugin.TickLivePreviews(); }
    }
}
