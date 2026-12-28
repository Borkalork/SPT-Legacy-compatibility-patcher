"""Source-only guard and transactional tests. No copyrighted asset fixtures."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import magnifier_migrate as m
import epic_compat as epic
import installer

class MagnifierTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.base=Path(self.t.name)
        self.mods=self.base/'SPT_Runtime'/'user'/'mods'
        self.root=self.mods/'EpicRangeTime-Epic\'s All In One';self.root.mkdir(parents=True)
        self.asset=Path('bundles/mods/magnifiers/example.bundle')
        self.bundle=self.root/self.asset;self.bundle.parent.mkdir(parents=True);self.bundle.write_bytes(b'original optic')
        self.other=self.root/'bundles/unrelated.bundle';self.other.write_bytes(b'protected')
        self.dll=self.root/'EpicsAIO.dll';self.dll.write_bytes(b'original DLL')
        self.manifest=self.root/'bundles.json';self.manifest.write_text(json.dumps({'manifest':[{'key':'mods/magnifiers/example.bundle','dependencyKeys':['original']},{'key':'unrelated.bundle','dependencyKeys':[]}]}))
        self.original_manifest=self.manifest.read_bytes()
        self.shader=self.base/'shaders';self.shader.write_bytes(b'fake shader')
    def stock(self):
        from contextlib import ExitStack
        from unittest.mock import patch
        stack=ExitStack()
        stack.enter_context(patch.multiple(m,stock_catalog=lambda _: {'dependency':m.HHS},Shaders=lambda *args:object(),migrate_bundle=lambda b,*args:(b'converted',1)))
        stack.enter_context(patch('universal_optics.inspect',side_effect=lambda b,*args:({'magnifiers'},[]) if b==b'original optic' else (set(),[])))
        stack.enter_context(patch('fixed_scope_migrate.catalog',side_effect=ValueError('missing fixed stock')))
        return stack
    def test_path_allowlist(self):
        for name in ('bundles.json','bundles/mods/magnifiers/x.bundle','bundles/mods/scopes/x.bundle','bundles/mods/scopes/sub/x.bundle','bundles/mods/magnifiers/sub/x.bundle'):
            self.assertTrue(m.epic_asset_path(Path(name)))
        for name in ('../bundles.json','bundles/mods/magnifiers/../x.bundle','bundles/mods/magnifiers/x.dll','EpicsAIO.dll','bundles/../x.bundle'):
            self.assertFalse(m.epic_asset_path(Path(name)),name)
    def test_plan_changes_only_bundle_and_manifest(self):
        with self.stock(): pending,n=m.plan_epic(self.root,self.shader,[])
        self.assertEqual(n,1);self.assertEqual({x.relative for x in pending},{self.asset,Path('bundles.json')})
        self.assertEqual(self.bundle.read_bytes(),b'original optic')
        self.assertEqual(self.manifest.read_bytes(),self.original_manifest)
        manifest=json.loads(next(x.after for x in pending if x.relative==Path('bundles.json')))
        self.assertEqual(manifest['manifest'][0]['dependencyKeys'],['original',m.HHS,'shaders'])
        self.assertEqual(manifest['manifest'][1]['dependencyKeys'],[])
    def test_no_candidate_no_change(self):
        with self.stock(),patch.object(m,'migrate_bundle',return_value=(b'original optic',0)):
            self.assertEqual(m.plan_epic(self.root,self.shader,[]),([],0))
    def test_override_is_rejected(self):
        doc=json.loads(self.original_manifest);doc['manifest'].append({'key':m.HHS,'dependencyKeys':[]});self.manifest.write_text(json.dumps(doc))
        with self.stock():
            notes=[];self.assertEqual(m.plan_epic(self.root,self.shader,notes),([],0));self.assertTrue(any("stage unavailable" in x for x in notes))
    def test_migration_failure_is_not_applied(self):
        with self.stock(),patch.object(m,'migrate_bundle',side_effect=ValueError('broken layout')):
            notes=[];self.assertEqual(m.plan_epic(self.root,self.shader,notes),([],0));self.assertTrue(any('original retained' in x for x in notes))
    def test_staged_install_and_restore(self):
        with self.stock(),patch('managed.discover_targets',return_value={}),patch('managed.convert_dll',return_value=(b'original DLL',[])),patch('server_bundle.candidate_paths',return_value=[]):
            r,folder=epic.run(self.root,self.shader,None,self.base/'reports',apply=True,optics=True,log=lambda _:None)
        self.assertEqual(r['counts']['optic_repairs'],1)
        self.assertEqual(self.bundle.read_bytes(),b'original optic')
        with patch('installer.ensure_game_closed'):
            epic.install_staged(self.root,folder,r)
            self.assertEqual(self.bundle.read_bytes(),b'converted')
            self.assertIn(m.HHS,json.loads(self.manifest.read_bytes())['manifest'][0]['dependencyKeys'])
            install=installer.Installation(self.base,self.base/'SPT_Runtime',self.mods,None,None)
            backup=installer.register_file_backup(install,self.root,folder,r,'epic-server-data')
            journal=json.loads((backup/'BACKUP.json').read_text())
            installer.undo_file_repair(install,backup,journal,lambda _:None)
        self.assertEqual(self.bundle.read_bytes(),b'original optic')
        self.assertEqual(self.manifest.read_bytes(),self.original_manifest)
        self.assertEqual(self.other.read_bytes(),b'protected')
    def test_invalid_game_dependency_rejects_plan(self):
        (self.base/'Windows.json').write_text(json.dumps({'shaders':{}}))
        with self.stock():
            notes=[];self.assertEqual(m.plan_epic(self.root,self.shader,notes),([],0));self.assertTrue(any("stage unavailable" in x for x in notes))

if __name__=='__main__':unittest.main()
