import copy, hashlib, json, tempfile, unittest
from pathlib import Path
import category_migration as cm

PARENT="a"*24
OTHER="b"*24
PREFAB="assets/content/weapons/weapon_usord_m60e4_v1_762x51_container.bundle"
def catalog_data(label="LMG",parent=PARENT):
    return {parent:{"_id":parent,"_type":"Node","_name":label},
            cm.M60:{"_id":cm.M60,"_type":"Item","_parent":parent,"_props":{"Prefab":{"path":PREFAB}}}}
def write_live(root,parent=PARENT,digest=None):
    b=root/"BepInEx"
    p=b/"config"/cm.REFERENCE_NAME
    a=b/"interop"/"Assembly-CSharp.dll"
    p.parent.mkdir(parents=True,exist_ok=True);a.parent.mkdir(parents=True,exist_ok=True)
    a.write_bytes(b"synthetic interop")
    d=digest or hashlib.sha256(a.read_bytes()).hexdigest()
    p.write_text("\t".join(["WTT-CATEGORY-V1",d,cm.M60,parent,"EFT.InventoryLogic.LmgTemplate",PREFAB,"Node"])+"\n")
    return p,a
class V26CategoryTests(unittest.TestCase):
    def test_versioned_server_paths_and_excludes_mods(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td)/"SPT_Runtime";good=r/"SPT_Data"/"version-v5"/"db"/"templates"/"items.json"
            bad=r/"user"/"mods"/"fake"/"db"/"templates"/"items.json"
            for p in (good,bad):p.parent.mkdir(parents=True);p.write_text(json.dumps(catalog_data()))
            self.assertEqual(cm.candidate_paths(r),[good])
    def test_unknown_node_label_with_verified_actual_stock_prefab(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"items.json"
            d=catalog_data("Non-English verified node")
            f.write_text(json.dumps({"items":list(d.values())}))
            self.assertEqual(cm.stock_catalog(f)[cm.M60],(PARENT,"LMG"))
            d[cm.M60]["_props"]["Prefab"]["path"]="other.bundle"
            f.write_text(json.dumps(d))
            with self.assertRaises(ValueError):cm.stock_catalog(f)
    def test_local_reference_bound_to_installed_assembly(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);r=root/"SPT_Runtime";r.mkdir()
            ref=write_live(root)
            self.assertEqual(cm.live_reference_path(r),ref)
            self.assertEqual(cm.catalog([],ref)[0],{cm.M60:(PARENT,"LMG")})
            ref[1].write_bytes(b"changed game build")
            self.assertEqual(cm.catalog([],ref)[0],{})
    def test_conflicting_live_and_disk_catalog_refuses_change(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);ref=write_live(r,OTHER)
            f=r/"items.json";f.write_text(json.dumps(catalog_data()))
            self.assertEqual(cm.catalog([f],ref)[0],{})
    def test_only_exact_parent_modified_with_live_fallback(self):
        with tempfile.TemporaryDirectory() as td:
            r=Path(td);ref=write_live(r)
            mod=r/"mod";d=mod/"db"/"CustomItems";d.mkdir(parents=True)
            items={}
            keys=[]
            for idx,k in enumerate(sorted(cm.EVOLYS)):
                bundle=f"WeaponEvolys/weapon_fn_evolys_{idx}_container.bundle"
                keys.append(bundle)
                items[k]={"itemTplToClone":cm.M60,"parentId":cm.LEGACY_MG,
                    "overrideProperties":{"Prefab":{"path":bundle},"WithAnimatorAiming":False,"Unchanged":True}}
            f=d/"WeaponEvolys.json";f.write_text(json.dumps(items))
            changes,notes,num,_=cm.plan(mod,cm.catalog([],ref)[0],keys)
            self.assertEqual(num,2)
            cm.apply(mod,changes)
            expected=copy.deepcopy(items)
            for v in expected.values():v["parentId"]=PARENT
            self.assertEqual(json.loads(f.read_text()),expected)
            self.assertEqual(cm.plan(mod,cm.catalog([],ref)[0],keys)[2],0)
if __name__=="__main__":unittest.main()
