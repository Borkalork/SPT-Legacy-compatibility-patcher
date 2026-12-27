"""Synthetic server-only workflow tests. No mod or game assets included."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import epic_compat as epic
import installer

class EpicTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.mods=self.root/"SPT_Runtime"/"user"/"mods"
        self.mod=self.mods/"EpicRangeTime-Epic's All In One"
        self.mod.mkdir(parents=True)
        self.dll=self.mod/"EpicsAIO.dll";self.dll.write_bytes(b"old server")
        self.asset=self.mod/"bundles"/"original.bundle"
        self.asset.parent.mkdir();self.asset.write_bytes(b"protected asset")
        self.out=self.root/"reports"
        self.installation=installer.Installation(self.root,self.root/"SPT_Runtime",self.mods,None,None)
        self.addCleanup(self.asset_unchanged)

    def asset_unchanged(self):
        self.assertEqual(self.asset.read_bytes(),b"protected asset")

    def test_detect_inventory(self):
        self.assertTrue(epic.is_epic(self.mod))
        self.assertTrue(installer.eligible(self.mod))
        self.assertEqual(installer.installed_inventory(self.installation)[0][0][0],self.mod)
        other=self.mods/"WTT-Armory";other.mkdir()
        self.assertFalse(epic.is_epic(other))

    def run_stage(self,apply=True):
        with patch("managed.discover_targets",return_value={}),patch("managed.convert_dll",return_value=(b"new server",["synthetic"])),patch("server_bundle.candidate_paths",return_value=[]):
            return epic.run(self.mod,None,None,self.out,apply=apply,log=lambda _:None)

    def test_scan_not_write(self):
        report,folder=self.run_stage(False)
        self.assertEqual(report["counts"]["dlls_changed"],1)
        self.assertFalse((folder/"server-stage").exists())
        self.assertEqual(self.dll.read_bytes(),b"old server")

    def test_stage_install_restore_only_dll(self):
        report,folder=self.run_stage()
        self.assertEqual(self.dll.read_bytes(),b"old server")
        self.assertEqual(sorted(p.name for p in (folder/"server-stage").iterdir()),["EpicsAIO.dll"])
        with patch("installer.ensure_game_closed"):
            epic.install_staged(self.mod,folder,report)
            self.assertEqual(self.dll.read_bytes(),b"new server")
            backup=installer.register_file_backup(self.installation,self.mod,folder,report,"epic-server")
            import json
            journal=json.loads((backup/"BACKUP.json").read_text())
            installer.undo_file_repair(self.installation,backup,journal,lambda _:None)
        self.assertEqual(self.dll.read_bytes(),b"old server")

    def test_bad_api_fails_closed(self):
        with patch("managed.discover_targets",return_value={}),patch("managed.convert_dll",side_effect=ValueError("missing API")),patch("server_bundle.candidate_paths",return_value=[]):
            report,folder=epic.run(self.mod,None,None,self.out,apply=True,log=lambda _:None)
        self.assertTrue(report["status"].startswith("FAILED"))
        self.assertFalse((folder/"server-stage").exists())
        self.assertEqual(self.dll.read_bytes(),b"old server")

    def test_staged_tamper_rejected(self):
        report,folder=self.run_stage()
        (folder/"server-stage"/self.dll.name).write_bytes(b"tampered")
        with self.assertRaises(ValueError):epic.install_staged(self.mod,folder,report)
        self.assertEqual(self.dll.read_bytes(),b"old server")
if __name__=="__main__":unittest.main()
