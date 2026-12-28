import unittest, tempfile, struct, os
from pathlib import Path
from types import SimpleNamespace
from bundle_guard import compare_assets,recover_dependencies
from server_bundle import candidate_paths
from managed import TARGETS

class FakeAsset:
    def __init__(self,shader=10,texture=b"original",properties=b"saved maps",externals=("stock",)):
        self.externals=list(externals)
        self.material=SimpleNamespace(pid=1,cls=21)
        self.tex=SimpleNamespace(pid=2,cls=28)
        self.objects=[self.material,self.tex]
        self.ref=(1,shader)
        self.bodies={1:b"name"+struct.pack("<iq",*self.ref)+properties,2:texture}
    def mat_ptrs(self):yield self.material,"original mat",4,self.ref
    def body(self,o):return self.bodies[o.pid]

def row(key,owners=(),refs=(),status="unchanged"):
    return dict(key=key,status=status,texture_owners=owners,texture_external_refs=refs,notes=[])

class V30Integrity(unittest.TestCase):
    def test_verified_shader_change(self):
        self.assertEqual(compare_assets(FakeAsset(),FakeAsset(shader=11),{("stock",11)}),(1,1))
    def test_unknown_shader_rejected(self):
        with self.assertRaisesRegex(ValueError,"unverified destination"):
            compare_assets(FakeAsset(),FakeAsset(shader=11),set())
    def test_original_texture_and_material_preserved(self):
        for changed in (FakeAsset(texture=b"bad"),FakeAsset(properties=b"bad"),FakeAsset(externals=("other","stock"))):
            with self.assertRaises(ValueError):compare_assets(FakeAsset(),changed,set())
    def test_unique_missing_dependency_added_once(self):
        entries=[dict(key=k,dependencyKeys=[]) for k in ("consumer","owner")]
        rows=[row("consumer",refs=[["CAB-tex",2,"mat","_MainTex"]]),row("owner",owners=[["CAB-tex",2]])]
        self.assertEqual(recover_dependencies(entries,rows),[("consumer","owner")])
        self.assertEqual(recover_dependencies(entries,rows),[])
        self.assertEqual(entries[0]["dependencyKeys"],["owner"])
    def test_ambiguous_or_cyclic_dependency_not_added(self):
        for second in ([],["consumer"]):
            entries=[dict(key="consumer",dependencyKeys=[]),dict(key="owner",dependencyKeys=second)]
            rows=[row("consumer",refs=[["CAB-tex",2,"mat","_MainTex"]]),row("owner",owners=[["CAB-tex",2]])]
            if not second:
                entries.append(dict(key="ambiguous",dependencyKeys=[]));rows.append(row("ambiguous",owners=[["CAB-tex",2]]))
            self.assertEqual(recover_dependencies(entries,rows),[])
            self.assertTrue(rows[0]["notes"])
    def test_unverified_bundle_not_dependency_owner(self):
        entries=[dict(key=k,dependencyKeys=[]) for k in ("consumer","owner")]
        rows=[row("consumer",refs=[["CAB-tex",2,"mat","_MainTex"]]),row("owner",owners=[["CAB-tex",2]],status="skipped safely")]
        self.assertEqual(recover_dependencies(entries,rows),[])
    def test_explicit_server_exe_also_scans_adjacent_dlls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            exe=root/"SPT.Server.exe";exe.touch()
            core=root/"SPTarkov.Server.Core.dll";core.touch()
            (root/"unrelated.dll").touch()
            self.assertEqual(candidate_paths(root,None,None,exe,TARGETS),[exe,core])
    def test_runtime_material_and_hands_source_retained(self):
        root=Path(__file__).resolve().parents[1]
        s=(root/"runtime-client/MaterialCompat.cs").read_text()
        self.assertIn("VerifiedRoots",s)
        self.assertIn("if(!Broken(mat,out shaderName))continue;",s)
        self.assertIn("MATERIAL DEFECT",s)
        self.assertIn("original albedo",s)
        self.assertIn("LegacyHandsGate.Install",(root/"runtime-client/PreviewCompat.cs").read_text())

if __name__=="__main__":unittest.main()
