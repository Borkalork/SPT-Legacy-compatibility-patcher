"""Duplicate identity fixture reflecting the two independent model roots.

No original asset contents or specific weapon data are bundled here.
"""
import json,struct,unittest
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest.mock import patch
import runtime_targets
from runtime_preview import gather,tsv
S=(Path(__file__).resolve().parents[1]/'runtime-client/PreviewCompat.cs').read_text()

def fixture(same_name='example'):
    # Exact referenced full-model root, nested direct rig anchor, then a
    # case-only duplicate visible leaf beneath the real weapon branch.
    gos={10:same_name,11:'Weapon_root',12:'weapon',13:'patron_in_weapon',14:same_name.upper(),15:'Other'}
    parents={100:0,101:100,102:101,103:102,104:102,105:0}
    bodies={i:struct.pack('<iq4f3f3fiiq',0,g,0,0,0,1,0,0,0,1,1,1,0,0,parents[i]) for i,g in zip(parents,gos)}
    asset=SimpleNamespace(objects=[SimpleNamespace(cls=4,pid=i) for i in bodies],body=lambda obj:bodies[obj.pid])
    return asset,gos

class DuplicateRigTests(unittest.TestCase):
    def test_case_only_nested_duplicate(self):
        a,g=fixture()
        with patch.object(runtime_targets,'go_name',side_effect=lambda _,pid:g.get(pid)):
            self.assertTrue(runtime_targets.duplicate_full_model_name(a,10,'example'))
            self.assertFalse(runtime_targets.duplicate_full_model_name(a,15,'Other'))
    def test_external_duplicate_is_not_a_descendant(self):
        a,g=fixture();g[14]='unrelated leaf';g[15]='EXAMPLE'
        with patch.object(runtime_targets,'go_name',side_effect=lambda _,pid:g.get(pid)):
            self.assertFalse(runtime_targets.duplicate_full_model_name(a,10,'example'))
    def test_new_scan_flag_transmitted_with_exact_pair(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp);mod=base/'testmod';mod.mkdir();report=base/'REPORT.json'
            report.write_text(json.dumps({'bundles':[{'key':'arbitrary.bundle','status':'unchanged','preview_targets':[dict(container='outer',model='example',axis=[0,0,1],duplicate_full_model_name=True)]}]}))
            models,ids,details=gather(base,[dict(name='testmod',status='UNCHANGED',report=str(report))])
            self.assertIn('D\touter\texample',tsv(models,ids,details))
    def test_full_lookup_resolves_only_one_structural_rig(self):
        code=S[S.index('private static bool FullRigIdentity'):S.index('private static bool HasEnabledGeometry')]
        self.assertIn('child.parent!=candidate',code)
        self.assertIn('UniqueChild(rig.gameObject,"patron_in_weapon")',code)
        self.assertIn('mf&&mf.sharedMesh',code)
        self.assertIn('matches.Count==1)return matches[0]',code)
        self.assertIn('matches.Count>1&&rigs==1',code)
        self.assertIn('return null;',code)
        self.assertNotIn('GameObject.Find(',code)
        self.assertNotIn('SetActive(',code)
    def test_exact_container_and_referenced_model_paths_use_structural_lookup(self):
        self.assertIn('FindLoadedFullModel(root,names[1])',S)
        self.assertIn('FindLoadedFullModel(root,Clean(wp._weaponObject.name))',S)
    def test_preserve_existing_cache_except_verified_pairs(self):
        self.assertIn('0x57410091',S)
        self.assertIn('ItemModels.TryGetValue(id,out string model)&&UniqueCustomModels.TryGetValue(model,out string key)&&RefreshPreviewPairs.Contains(key)',S)
        self.assertIn('if (f.Length==3 && f[0]=="D") RefreshPreviewPairs.Add',S)

if __name__=='__main__':unittest.main()
