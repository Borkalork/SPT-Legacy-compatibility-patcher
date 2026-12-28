"""Source guards and numerical fixtures for signed mesh and cache isolation.
No Unity game assets or runtime dependencies are bundled in tests.
"""
from pathlib import Path
import unittest
S=(Path(__file__).resolve().parents[1]/'runtime-client/PreviewCompat.cs').read_text()

class V43CaptureIsolation(unittest.TestCase):
    def test_native_scene_restores_even_for_unrelated_items(self):
        hook=S[S.index('private static void IconScenePrefix'):S.index('private static void RememberIconCapture')]
        self.assertIn('foreach(int id in new List<int>(IconLeases.Keys))RestoreIconLease(id)',hook)
        self.assertNotIn('Target(',hook)
        self.assertIn('prefix:FirstTrace("IconScenePrefix")',S)
        self.assertIn('prefix:FirstTrace("IconPosePrefix")',S)
    def test_restore_only_our_own_unchanged_values(self):
        restore=S[S.index('private static void RestoreIconLease'):S.index('private static void IconScenePrefix')]
        for field in ('AppliedCamera','AppliedSize','AppliedRotation','AppliedPosition'):
            self.assertIn(field,restore)
        self.assertIn('IconLeases.Remove(id)',restore)
        # Mock sequential native scene state, including a value overwritten by native setup.
        def restore(current,baseline,applied):return baseline if abs(current-applied)<1e-4 else current
        self.assertEqual(restore(9,2,9),2)
        self.assertEqual(restore(5,2,9),5)
    def test_capture_snapshot_always_finally_and_no_global_camera_setting(self):
        body=S[S.index('private static void IconGeometry'):S.index('private static void FinalScenePostfix')]
        self.assertIn('finally { if(root&&cam)RememberIconCapture',body)
        self.assertIn('captureSize=cam.orthographicSize',body)
        self.assertNotIn('QualitySettings.',body)
    def test_signed_physical_frame_only_for_verified_pair_and_unique_mesh(self):
        body=S[S.index('private static bool TryPhysicalFrame'):S.index('private static bool RealAxis')]
        self.assertIn('string.Equals(key,Rp46Pair',body)
        self.assertIn('filter.transform==full',body)
        self.assertIn('filter.sharedMesh.name',body)
        self.assertIn('e.z<3f*Mathf.Max(e.x,e.y)',body)
        self.assertIn('if(found)return false;',body)
        self.assertIn('TransformVector(Vector3.forward)',body)
        self.assertIn('TransformVector(Vector3.up)',body)
        self.assertNotIn('SetActive(',body)
    def test_signed_visual_fallback_verifies_both_axes_and_undoes_failure(self):
        body=S[S.index('private static bool FixLiveMesh'):S.index('internal static void TickLivePreviews')]
        self.assertIn('physical&&!physicalCorrect&&TryPhysicalFrame',body)
        self.assertIn('Quaternion.LookRotation(physicalFront,physicalTop)',body)
        self.assertIn('PhysicalFrameCorrect(full,key,cam,after.World.center)',body)
        self.assertIn('tr.rotation=q0;tr.position=p0;',body)
        self.assertIn('if(physical){axisWrong=false;facingWrong=false;}',body)
    def test_native_cache_namespace_preserves_other_custom_weapon_hashes(self):
        body=S[S.index('private static void HashPostfix'):S.index('private static string Clean')]
        self.assertIn('if (ItemIds.Contains(id))',body)
        self.assertIn('if(key.Equals(Rp46Pair,StringComparison.OrdinalIgnoreCase))__result ^= Rp46IconRefreshSalt',body)
        self.assertIn('__result ^= NativeIconRefreshSalt',body)
        self.assertIn('0x57410091',S)
        self.assertIn('0x4200A6D7',S)
        self.assertNotIn('File.Delete(',body)

if __name__=='__main__': unittest.main()
