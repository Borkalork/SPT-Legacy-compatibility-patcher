"""Synthetic quest fixtures: no third-party quest content in tests."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import epic_compat as epic
import installer
import quest_migration as qm
import test_epic_compat

class EpicQuestTests(unittest.TestCase):
    run_stage=test_epic_compat.EpicTests.run_stage
    asset_unchanged=test_epic_compat.EpicTests.asset_unchanged

    def setUp(self):
        test_epic_compat.EpicTests.setUp(self)
        self.q=self.mod/"db"/"CustomQuests"/"Badger"/"Quests"/"Test.json"
        self.q.parent.mkdir(parents=True)
        self.doc={"test-id":{"_id":"test-id","traderId":"test-trader","conditions":{},"rewards":{},"note":"original note","name":"test-id name"}}
        self.original=json.dumps(self.doc).encode()
        self.q.write_bytes(self.original)
        self.locale=self.q.parent.parent/"Locales"/"en.json"
        self.locale.parent.mkdir();self.locale.write_bytes(b'{"test-id note":"original translation"}')
        self.addCleanup(lambda:self.assertEqual(self.locale.read_bytes(),b'{"test-id note":"original translation"}'))

    def test_detect_inventory(self):
        self.assertTrue(installer.eligible(self.mod))

    def test_scan_not_write(self):
        report,folder=self.run_stage(False)
        self.assertEqual(report["counts"]["quest_fields_to_add"],9)
        self.assertFalse((folder/"server-stage").exists())
        self.assertEqual(self.q.read_bytes(),self.original)

    def test_stage_install_restore_only_dll(self):
        report,folder=self.run_stage()
        self.assertEqual(len(report["file_repairs"]),2)
        self.assertEqual(self.q.read_bytes(),self.original)
        with patch("installer.ensure_game_closed"):
            epic.install_staged(self.mod,folder,report)
            journal=installer.register_file_backup(self.installation,self.mod,folder,report,"epic-server-data")
            updated=json.loads(self.q.read_text())["test-id"]
            self.assertEqual(updated["note"],"original note")
            self.assertEqual(updated["failMessageText"],"test-id failMessageText")
            self.assertEqual(updated["declinePlayerMessage"],"test-id declinePlayerMessage")
            self.assertEqual(updated["changeQuestMessageText"],"test-id changeQuestMessageText")
            self.assertEqual({key:updated[key] for key in self.doc["test-id"]},self.doc["test-id"])
            self.assertFalse(qm.migration({"test-id":updated},localized_required=True)[1])
            self.assertEqual(self.dll.read_bytes(),b"new server")
            installer.undo_file_repair(self.installation,journal,json.loads((journal/"BACKUP.json").read_text()),lambda _:None)
        self.assertEqual(self.q.read_bytes(),self.original)
        self.assertEqual(self.dll.read_bytes(),b"old server")

    def test_quest_only_when_dll_current(self):
        with patch("managed.discover_targets",return_value={}),patch("managed.convert_dll",return_value=(b"old server",["synthetic"])),patch("server_bundle.candidate_paths",return_value=[]):
            report,folder=epic.run(self.mod,None,None,self.out,apply=True,log=lambda _:None)
        self.assertEqual(report["counts"]["dlls_changed"],0)
        self.assertEqual(len(report["file_repairs"]),1)
        self.assertNotIn("file_repair",report)
        with patch("installer.ensure_game_closed"):
            epic.install_staged(self.mod,folder,report)
        self.assertEqual(self.dll.read_bytes(),b"old server")
        self.assertEqual(json.loads(self.q.read_text())["test-id"]["failMessageText"],"test-id failMessageText")
        with patch("managed.discover_targets",return_value={}),patch("managed.convert_dll",return_value=(b"old server",["synthetic"])),patch("server_bundle.candidate_paths",return_value=[]):
            r,_=epic.run(self.mod,None,None,self.out,apply=True,log=lambda _:None)
        self.assertNotIn("file_repairs",r)
        self.assertEqual(r["counts"]["quest_fields_to_add"],0)

    def test_quest_tamper_blocks_entire_install(self):
        report,folder=self.run_stage()
        (folder/"server-stage"/self.q.relative_to(self.mod)).write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            epic.install_staged(self.mod,folder,report)
        self.assertEqual(self.dll.read_bytes(),b"old server")
        self.assertEqual(self.q.read_bytes(),self.original)

    def test_invalid_quest_layout_blocks_staging(self):
        self.q.write_text('{"invalid":"layout"}')
        report,folder=self.run_stage()
        self.assertTrue(report["status"].startswith("FAILED"))
        self.assertFalse((folder/"server-stage").exists())
        self.assertEqual(self.dll.read_bytes(),b"old server")

if __name__=="__main__":unittest.main()
