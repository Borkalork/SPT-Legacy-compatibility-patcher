"""Tests for narrow Epic API migration without distributing the original DLL."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import epic_bool_port as port

class BoolPortTests(unittest.TestCase):
    def test_unknown_source_is_unchanged(self):
        raw=b"not the exact original"
        self.assertEqual(port.repair(raw,{}),(raw,[]))

    def test_requires_actual_core(self):
        with self.assertRaisesRegex(ValueError,"actual SPT 5.0 Core"):
            port._check_target({})

    def test_rejects_non_bool_target(self):
        with patch.object(port,"rows",return_value=[object()]),patch.object(port,"version",return_value=(5,0,0,0)),patch.object(port,"surface",return_value=(set(),{})):
            with self.assertRaisesRegex(ValueError,"expected SPT 5 bool members"):
                port._check_target({port.CORE:object()})

    def test_accepts_all_three_exact_signatures(self):
        members={}
        for _,owner,name,_,after,_ in port.CHANGES:
            members.setdefault(owner,set()).add((name,after))
        with patch.object(port,"rows",return_value=[object()]),patch.object(port,"version",return_value=(5,0,0,0)),patch.object(port,"surface",return_value=(set(),members)):
            port._check_target({port.CORE:object()})

    def test_short_branches(self):
        for a,b in ((0x1a9,0x1ee),(0x1e2,0x1ee),(0x1ec,0x204),(0x1f0,0x204)):
            code=port._branch(a,b)
            self.assertEqual(a+2+int.from_bytes(code[1:],"little",signed=True),b)
if __name__=="__main__":unittest.main()
