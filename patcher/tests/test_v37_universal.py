"""Content-based selection and preview-frame safety, source-only fixtures."""
import json,struct,math
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from stock_preview_frame import to_container
import magnifier_migrate as m
from optic_migrate import ACOG
from runtime_preview import gather
from universal_optics import inspect

class UniversalTests(unittest.TestCase):
    def test_renamed_nested_optic(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);key='arbitrary/nested/no_scope_name.bundle';p=root/'bundles'/key;p.parent.mkdir(parents=True);p.write_bytes(b'original')
            unrelated=root/'bundles'/'unrelated.bundle';unrelated.write_bytes(b'untouched')
            (root/'bundles.json').write_text(json.dumps({'manifest':[{'key':key,'dependencyKeys':[]},{'key':'unrelated.bundle','dependencyKeys':[]}]}))
            shader=root/'shaders';shader.write_bytes(b'placeholder')
            with patch('universal_optics.inspect',side_effect=lambda b,*a:({'scopes'},[]) if b==b'original' else (set(),[])),patch('fixed_scope_migrate.catalog',return_value={'dependency':ACOG}),patch('fixed_scope_migrate.migrate_bundle',return_value=(b'updated',1)),patch.object(m,'Shaders',return_value=object()):
                changes,n=m.plan_epic(root,shader,[])
            self.assertEqual(n,1);self.assertEqual({str(c.relative) for c in changes},{'bundles/'+key,'bundles.json'})
            self.assertEqual(unrelated.read_bytes(),b'untouched')
    def test_epic_preview_targets_included(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);mod=root/'mod';mod.mkdir();rep=root/'REPORT.json'
            rep.write_text(json.dumps({'compatibility_profile':'epics-aio','bundles':[{'key':'arbitrary/weapon.bundle','status':'unchanged','preview_targets':[{'container':'verified_outer','model':'verified_inner','axis':[1,0,0],'up':[0,1,0]}]}]}))
            models,ids,_=gather(root,[{'name':'mod','status':'COMPLETED','report':str(rep)}])
            self.assertEqual(len(models),1);self.assertEqual(models[0]['model'],'verified_inner')
    def fixture(self,scale=(1,1,1)):
        def body(go,q,s,parent):
            return struct.pack('<iq4f3f3fiiq',0,go,*q,0,0,0,*s,0,0,parent)
        q=(0,0,math.sqrt(.5),math.sqrt(.5))
        bodies={1:body(10,(0,0,0,1),(1,1,1),0),2:body(20,q,scale,1)}
        return SimpleNamespace(objects=[SimpleNamespace(cls=4,pid=i) for i in bodies],body=lambda o:bodies[o.pid])
    def test_native_container_frame(self):
        f=to_container(self.fixture(),20,10,(1,0,0),(0,1,0))
        self.assertIsNotNone(f)
        for actual,expected in zip(f,((0,1,0),(-1,0,0))):
            for a,b in zip(actual,expected):self.assertAlmostEqual(a,b,places=5)
    def test_mirrored_or_nonuniform_native_frame_rejected(self):
        for s in ((-1,1,1),(1,2,1)):
            self.assertIsNone(to_container(self.fixture(s),20,10,(1,0,0),(0,1,0)))
    def test_preview_source_guards(self):
        s=(Path(__file__).resolve().parents[1]/'runtime-client/PreviewCompat.cs').read_text()
        for marker in ('ForceLOD(0)','ForceLOD(-1)','TickFrameLeases','CanonicalizeNativeFrame','preview-final-two-axis','SampleIcon','StockForward'):
            self.assertIn(marker,s)
        self.assertIn('if(!r||!r.enabled||!r.gameObject.activeInHierarchy)continue;',s)
        self.assertIn('LivePreviews.Remove(__instance.GetInstanceID())',s)
