import json
import tempfile
import unittest
from pathlib import Path
from material_targets import gather, lines
from runtime_preview import tsv

class MaterialTargetsTest(unittest.TestCase):
    def test_epic_and_wtt_metadata_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            mods=Path(tmp)
            for name,key,itemid in (("Epic","mods/handguard.bundle","a"*24),("WTT","WeaponX95/weapon_x95.bundle","b"*24),("Failed","bad.bundle","c"*24)):
                mod=mods/name
                d=mod/"db/CustomItems";d.mkdir(parents=True)
                (mod/"bundles.json").write_text(json.dumps({"manifest":[{"key":key},{"key":"../unsafe.bundle"},{"key":"shaders"}]}))
                (d/"items.json").write_text(json.dumps({itemid:{"overrideProperties":{"Prefab":{"path":key}}},"d"*24:{"overrideProperties":{"Prefab":{"path":"vanilla.bundle"}}}}))
            rows=[{"name":"Epic","status":"INSTALLED — EPIC SERVER"},{"name":"WTT","status":"UNCHANGED"},{"name":"Failed","status":"FAILED"}]
            names,ids,keys,details=gather(mods,rows,[{"container":"KnownContainer","model":"KnownModel"}])
            self.assertEqual(set(names),{"handguard","weapon_x95","knowncontainer","knownmodel"})
            self.assertEqual(set(ids),{"a"*24,"b"*24})
            self.assertEqual(set(keys),{"mods/handguard.bundle","weaponx95/weapon_x95.bundle"})
            self.assertEqual(len(details),2)
            manifest=tsv([],[])+ "\n".join(lines(names,ids,keys))
            self.assertIn("K\tmods/handguard.bundle",manifest)
            self.assertIn("S\t"+"a"*24,manifest)
            self.assertNotIn("unsafe",manifest)
    def test_invalid_manifest_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            m=Path(tmp)/"Broken";m.mkdir()
            (m/"bundles.json").write_text("{")
            self.assertEqual(gather(Path(tmp),[{"name":"Broken","status":"INSTALLED"}],[]),([],[],[],[]))
if __name__=="__main__": unittest.main()
