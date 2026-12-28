"""Regression fixtures for the common preview pipeline; no game assets required."""
import json,struct,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from stock_preview_frame import to_container,catalog
from runtime_preview import gather,tsv

class BlanketPreviewTests(unittest.TestCase):
    def detached(self,mq=(0,0,0,1),sq=(0,0,0,1),scale=(1,1,1)):
        def body(go,q,s):
            return struct.pack('<iq4f3f3fiiq',0,go,*q,0,0,0,*s,0,0,0)
        bodies={1:body(10,(0,0,0,1),(1,1,1)),2:body(20,mq,scale),3:body(30,sq,(1,1,1))}
        return SimpleNamespace(objects=[SimpleNamespace(cls=4,pid=i) for i in bodies],body=lambda o:bodies[o.pid])
    def test_detached_stock_full_and_simple_reference(self):
        self.assertEqual(to_container(self.detached(),20,10,(0,0,1),(0,1,0),30),((0.,0.,1.),(0.,1.,0.)))
    def test_detached_frame_requires_explicit_simple(self):
        self.assertIsNone(to_container(self.detached(),20,10,(0,0,1),(0,1,0)))
    def test_detached_frame_rejects_disagreement(self):
        for a in (self.detached(sq=(0,0,1,0)),self.detached(scale=(-1,1,1)),self.detached(scale=(1,2,1))):
            self.assertIsNone(to_container(a,20,10,(0,0,1),(0,1,0),30))
    def test_simple_identity_transmitted_for_arbitrary_weapon(self):
        with TemporaryDirectory() as t:
            root=Path(t);(root/'other_mod').mkdir();report=root/'REPORT.json'
            report.write_text(json.dumps({'bundles':[{'key':'arbitrary.bundle','status':'unchanged','preview_targets':[{'container':'mod_outer','model':'mod_full','simple_model':'mod_simple','axis':[0,0,1]}]}]}))
            models,ids,details=gather(root,[{'name':'other_mod','status':'UNCHANGED','report':str(report)}])
            self.assertIn('S\tmod_outer\tmod_full\tmod_simple',tsv(models,ids,details))
    def test_conflicting_simple_not_transmitted(self):
        with TemporaryDirectory() as t:
            root=Path(t);rows=[]
            for i in range(2):
                m=root/str(i);m.mkdir()
                report=m/'REPORT.json';report.write_text(json.dumps({'bundles':[{'key':'arbitrary.bundle','status':'unchanged','preview_targets':[{'container':'mod_outer','model':'mod_full','simple_model':'simple'+str(i),'axis':[0,0,1]}]}]}))
                rows.append({'name':str(i),'status':'UNCHANGED','report':str(report)})
            models,ids,details=gather(root,rows)
            self.assertNotIn('S\t',tsv(models,ids,details))
    def test_visual_fallback_independent_of_marker_success(self):
        s=(Path(__file__).resolve().parents[1]/'runtime-client/PreviewCompat.cs').read_text()
        tick=s[s.index('internal static void TickLivePreviews()'):s.index('private static void PreviewDragPrefix')]
        self.assertIn('VisibleRoot(w,cam)',tick)
        self.assertIn('RigAgreesWithMesh(m,cam,full,measured,w.Key)',tick)
        self.assertIn('changed=FixLiveMesh(root,full,measured,w.Key,cam,m)||changed;',tick)
        self.assertIn('m=ActualMesh(root,cam)??m;',tick)
        self.assertIn('NativeAttempt',tick)
        self.assertIn('wrongFacing',tick)
        self.assertNotIn('else changed=FixLiveMesh',tick)
    def test_icon_and_3d_pipeline_are_name_independent(self):
        s=(Path(__file__).resolve().parents[1]/'runtime-client/PreviewCompat.cs').read_text()
        self.assertNotIn('KnownDownPreview',s)
        self.assertNotIn('KnownDown(',s)
        icon=s[s.index('private static void IconGeometry'):s.index('// CaptureSpriteOfModel')]
        self.assertIn('FixLiveMesh(root,full,measured,key,cam,before,true)',icon)
        self.assertIn('IconGeometry(__0,cam,cam.aspect,"icon-final-scene")',icon)
        bitmap=s[s.index('private static Sprite CorrectBitmap'):s.index('private void InstallGridIconHooks')]
        self.assertIn('bool upside=!vertical&&signed&&sign==1',bitmap)
        self.assertIn('unsigned axis; shortest roll',bitmap)
        self.assertNotIn('vertical silhouette but muzzle end ambiguous; preserved',bitmap)
        self.assertIn('ChildOwnsVisibleMeshes',s)
        self.assertIn('RememberFrame(tr,localQ0,localP0)',s)
