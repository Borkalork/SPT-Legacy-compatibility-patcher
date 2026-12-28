"""Regression: the 5.0.1 server DLLs listed in the user's V31 report."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import managed
import epic_bool_port

def row(name,v):
    return SimpleNamespace(Name=name,MajorVersion=v[0],MinorVersion=v[1],BuildNumber=v[2],RevisionNumber=v[3])
def assembly(name,v,refs=()):
    return SimpleNamespace(net=SimpleNamespace(mdtables=SimpleNamespace(Assembly=SimpleNamespace(rows=[row(name,v)]),AssemblyRef=SimpleNamespace(rows=list(refs)))))
CORE="SPTarkov.Server.Core"
COMMON="WTT-ServerCommonLib"

class PatchVersions(unittest.TestCase):
    def test_discovery_accepts_reported_server_versions(self):
        pe=[assembly(n,(5,0,1,0) if n.startswith("SPTarkov.") else (4,0,0,0)) for n in managed.TARGETS]
        with patch("managed.dnfile.dnPE",side_effect=pe):
            targets=managed.discover_targets([n+".dll" for n in managed.TARGETS])
        self.assertEqual(set(targets),set(managed.TARGETS))
        self.assertEqual(managed.target_version(CORE,targets),(5,0,1,0))
    def test_reject_unsupported_release(self):
        for v in [(4,1,6,0),(5,1,0,0),(6,0,0,0)]:
            with patch("managed.dnfile.dnPE",return_value=assembly(CORE,v)):
                self.assertEqual(managed.discover_targets(["core.dll"]),{})
    def test_actual_target_overrides_commonlib_compile_reference(self):
        common=assembly(COMMON,(4,0,0,0),[row(CORE,(5,0,0,0))])
        targets={CORE:assembly(CORE,(5,0,1,0)),COMMON:common}
        self.assertEqual(managed.target_version(CORE,targets,common),(5,0,1,0))
        self.assertEqual(managed.target_version(CORE,{},common),(5,0,0,0))
    def test_real_target_missing_api_still_blocks(self):
        dst=assembly(CORE,(5,0,1,0))
        with patch("managed.used_refs",return_value=({"Missing"},{ })),patch("managed.surface",return_value=(set(),{})):
            with self.assertRaisesRegex(ValueError,"actual target assembly; 1 missing"):
                managed.api_check(object(),row(CORE,(4,1,3,0)),{CORE:dst},None)
    def test_real_target_matching_api_passes(self):
        dst=assembly(CORE,(5,0,1,0))
        with patch("managed.used_refs",return_value=({"Present"},{"Present":{("A",(32,0,1,()))}})),patch("managed.surface",return_value=({"Present"},{"Present":{("A",(32,0,1,()))}})):
            self.assertIn("actual target assembly",managed.api_check(object(),row(CORE,(4,1,3,0)),{CORE:dst},None))
    def test_version_metadata(self):
        self.assertEqual(managed.semver("~4.1.6",(5,0,1,0)),"~5.0.1")
        self.assertEqual(managed.semver("~3.0.6",(4,0,0,0)),"~4.0.0")
        self.assertEqual(managed.semver("^3.0.0",(4,0,0,0)),"^4.0.0")
        self.assertEqual(managed.semver("5.0.0",(5,0,1,0)),"5.0.1")
        self.assertEqual(managed.semver("~4.1.6",(5,0,12,0)),"~5.0.0")
        self.assertIsNone(managed.semver("4.1.6",(5,0,12,0)))
    def test_epic_bool_port_uses_actual_501_surface(self):
        members={}
        for _,owner,name,_,after,_ in epic_bool_port.CHANGES:
            members.setdefault(owner,set()).add((name,after))
        with patch("epic_bool_port.surface",return_value=(set(members),members)):
            epic_bool_port._check_target({CORE:assembly(CORE,(5,0,1,0))})
        with patch("epic_bool_port.surface",return_value=(set(),{})):
            with self.assertRaisesRegex(ValueError,"not verified"):
                epic_bool_port._check_target({CORE:assembly(CORE,(5,0,1,0))})

if __name__=="__main__":unittest.main()
