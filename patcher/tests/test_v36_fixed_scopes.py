"""Source-only tests for the Epic scope stage and fail-closed dependency routing."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import fixed_scope_migrate as f
import magnifier_migrate as m
from optic_migrate import ACOG, ELCAN

class FixedScopeTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.base=Path(t.name);self.root=self.base/'mod';self.root.mkdir()
        self.shader=self.base/'shaders';self.shader.write_bytes(b'shader')
        self.keys=['mods/scopes/test.bundle','mods/magnifiers/test.bundle','mods/guns/test.bundle']
        for key in self.keys:
            p=self.root/'bundles'/key;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(key.encode())
        self.manifest=self.root/'bundles.json'
        self.manifest.write_text(json.dumps({'manifest':[{'key':key,'dependencyKeys':['original']} for key in self.keys]}))
    def mocks(self, fixed=True, mag=True):
        from contextlib import ExitStack
        stack=ExitStack();self.addCleanup(stack.close)
        stack.enter_context(patch.object(m,'Shaders',return_value=object()))
        stack.enter_context(patch('universal_optics.inspect',side_effect=lambda b,*args:({'scopes'},[]) if b==self.keys[0].encode() else ({'magnifiers'},[]) if b==self.keys[1].encode() else (set(),[])))
        stack.enter_context(patch.object(m,'stock_catalog',return_value={'dependency':m.HHS},side_effect=None if mag else ValueError('missing')))
        stack.enter_context(patch.object(f,'catalog',return_value={'dependency':ACOG},side_effect=None if fixed else ValueError('missing')))
        stack.enter_context(patch.object(f,'migrate_bundle',side_effect=lambda b,*args:(b'fixed',1) if b==self.keys[0].encode() else (b,0)))
        stack.enter_context(patch.object(m,'migrate_bundle',return_value=(b'mag',1)))
        return stack
    def test_both_branches(self):
        self.mocks(); pending,n=m.plan_epic(self.root,self.shader,[])
        self.assertEqual(n,2)
        self.assertEqual({str(x.relative) for x in pending},{'bundles/'+self.keys[0],'bundles/'+self.keys[1],'bundles.json'})
        manifest=json.loads(next(x.after for x in pending if x.relative==Path('bundles.json')))
        self.assertEqual([e['dependencyKeys'] for e in manifest['manifest']],[['original',ACOG,'shaders'],['original',m.HHS,'shaders'],['original']])
        for key in self.keys:self.assertEqual((self.root/'bundles'/key).read_bytes(),key.encode())
    def test_missing_hhs_does_not_block_fixed(self):
        self.mocks(mag=False);notes=[];pending,n=m.plan_epic(self.root,self.shader,notes)
        self.assertEqual(n,1);self.assertIn('bundles/'+self.keys[0],{str(x.relative) for x in pending})
        self.assertTrue(any('magnifiers stage unavailable' in x for x in notes))
    def test_missing_acog_does_not_block_mag(self):
        self.mocks(fixed=False);pending,n=m.plan_epic(self.root,self.shader,[])
        self.assertEqual(n,1);self.assertIn('bundles/'+self.keys[1],{str(x.relative) for x in pending})
    def test_acog_preferred_and_elcan_fallback(self):
        with patch.object(f,'gather_stock',side_effect=[None,{'dependency':ELCAN}]) as gather:
            self.assertEqual(f.catalog(self.base)['dependency'],ELCAN)
            self.assertEqual([call.args[1] for call in gather.call_args_list],[ACOG,ELCAN])
        with patch.object(f,'gather_stock',return_value={'dependency':ACOG}) as gather:
            self.assertEqual(f.catalog(self.base)['dependency'],ACOG);gather.assert_called_once_with(self.base,ACOG)
    def test_no_stock_is_rejected(self):
        with patch.object(f,'gather_stock',return_value=None),self.assertRaises(ValueError):f.catalog(self.base)
    def test_scope_path_only(self):
        self.assertTrue(m.epic_asset_path('bundles/mods/scopes/foo.bundle'))
        self.assertTrue(m.epic_asset_path('bundles/mods/guns/foo.bundle'))
        self.assertTrue(m.epic_asset_path('bundles/mods/scopes/sub/foo.bundle'))
        for p in ('bundles/mods/scopes/foo.dll','bundles/mods/scopes/../foo.bundle'):
            self.assertFalse(m.epic_asset_path(p))
