"""Numerical reference-registration fixtures and runtime-only safety guards."""
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
S=(ROOT/'runtime-client/PreviewCompat.cs').read_text()
W,H=24,12
def rectangle(x0,x1,y0,y1):
    return {(x,y) for x in range(x0,x1) for y in range(y0,y1)}
def profile(points):
    return [float((x,y) in points) for y in range(H) for x in range(W)]
def score(a,b):
    return 2*sum(min(x,y) for x,y in zip(a,b))/max(.001,sum(a)+sum(b))
def select(cells,refs):
    normal=max((score(cells,r) for r in refs),default=0)
    inverted=max((score(cells[::-1],r) for r in refs),default=0)
    if max(normal,inverted)<.60 or abs(normal-inverted)<.13:return 0
    return -1 if normal>inverted else 1

class V41IconReferenceTests(unittest.TestCase):
    def test_top_mounted_magazine_keeps_native_orientation(self):
        dp=profile(rectangle(1,23,4,7)|rectangle(8,16,7,11)|rectangle(18,21,1,4))
        self.assertEqual(select(dp,[dp]),-1)
        self.assertEqual(select(dp[::-1],[dp]),1)
    def test_bottom_mounted_magazine_both_directions(self):
        smg=profile(rectangle(1,23,6,9)|rectangle(11,15,1,6)|rectangle(17,20,3,6))
        self.assertEqual(select(smg,[smg]),-1)
        self.assertEqual(select(smg[::-1],[smg]),1)
    def test_symmetric_or_conflicting_profile_preserved(self):
        symmetric=profile(rectangle(1,23,5,7))
        self.assertEqual(select(symmetric,[symmetric]),0)
        one=profile(rectangle(1,23,6,9)|rectangle(14,18,1,6))
        self.assertEqual(select(one,[one,one[::-1]]),0)
        self.assertEqual(select(one,[]),0)
    def test_unrelated_profile_rejected(self):
        one=profile(rectangle(1,23,9,11))
        other=profile(rectangle(1,23,4,6))
        self.assertEqual(select(one,[other]),0)
    def test_only_local_icon_path_can_inspect_pooled_disabled_mesh(self):
        a=S.index('private static ProjectedMesh MeasureIconMesh')
        b=S.index('private static ProjectedMesh FinishMesh',a)
        code=S[a:b]
        self.assertIn('ActualMesh(root,cam)',code)
        self.assertIn('!full.IsChildOf(root.transform)',code)
        self.assertIn('GetComponentsInChildren<MeshRenderer>(true)',code)
        self.assertIn('MeshCorners(m,cam,r,f.sharedMesh.bounds,true)',code)
        self.assertNotIn('SetActive(',code)
        self.assertNotIn('.enabled=',code)
    def test_bitmap_180_requires_signed_exact_model_reference(self):
        a=S.index('private static Sprite CorrectBitmap')
        b=S.index('private void InstallGridIconHooks',a)
        code=S[a:b]
        self.assertIn('bool upside=!vertical&&signed&&sign==1',code)
        self.assertNotIn('BodySide',code)
        self.assertNotIn('taper',code)
        self.assertIn('ReferenceCount(id)',code)
        ref=S[S.index('private static bool MatchIconReference'):a]
        self.assertIn('UniqueCustomModels.TryGetValue(model,out string key)',ref)
        self.assertIn('Mathf.Abs(normal-inverted)<.13f',ref)
    def test_reference_is_signed_by_native_frame_and_recorded_only_at_final_scene(self):
        self.assertIn('if(mode=="icon-final-scene")RecordIconReference',S)
        self.assertIn('f.x>-.86f||u.y<.8f',S)
        self.assertIn('Mathf.Abs(Vector2.Dot(f,mesh.Major))<.88f',S)
        self.assertIn('g.References==ReferenceCount(id)',S)

if __name__=='__main__':unittest.main()
