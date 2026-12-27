"""Legacy idle routing must use proven layout, never fabricate an idle state."""
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path
from legacy_hands import legacy_hands_controller
from runtime_preview import tsv,gather
import tempfile,json

def example():
    tos=[{"#155":1,"#778":"Base Layer"},{"#155":2,"#778":"Hands"},
         {"#155":3,"#778":"IDLE"},{"#155":4,"#778":"Hands.IDLE"}]
    def machine(states):
        return {"m_StateConstantArray":states,"m_AnyStateTransitionConstantArray":[],
                "m_SelectorStateConstantArray":[]}
    return {"m_TOS":tos,"m_Controller":{"m_LayerArray":[
        {"m_Binding":1,"m_StateMachineIndex":0,"m_StateMachineSynchronizedLayerIndex":0},
        {"m_Binding":2,"m_StateMachineIndex":1,"m_StateMachineSynchronizedLayerIndex":0}],
        "m_StateMachineArray":[machine([]),machine([{"m_NameID":3,"m_FullPathID":4}])]}}

class LegacyHandsTests(unittest.TestCase):
    def inspect(self,data,count=1):
        a=SimpleNamespace(objects=[SimpleNamespace(cls=91) for i in range(count)],name=lambda o:"controller")
        with patch("legacy_hands.parse_controller",return_value=(data,{})):
            return legacy_hands_controller(a)
    def test_empty_base_and_real_hands(self):
        self.assertEqual(self.inspect(example()),"controller")
    def test_nonempty_base(self):
        d=example();d["m_Controller"]["m_StateMachineArray"][0]["m_StateConstantArray"].append({})
        self.assertIsNone(self.inspect(d))
    def test_no_idle(self):
        d=example();d["m_Controller"]["m_StateMachineArray"][1]["m_StateConstantArray"].clear()
        self.assertIsNone(self.inspect(d))
    def test_wrong_layer_and_duplicate(self):
        d=example();d["m_Controller"]["m_LayerArray"].reverse()
        self.assertIsNone(self.inspect(d))
        self.assertIsNone(self.inspect(example(),2))
    def test_tsv_target_line_only_when_proven(self):
        model={"container":"c","model":"m","axis":None,"up":None,"legacy_hands_controller":"ctrl"}
        self.assertIn("H\tc\tm\tctrl\n",tsv([model],[]))
        del model["legacy_hands_controller"]
        self.assertNotIn("H\t",tsv([model],[]))
    def test_conflicting_layout_not_registered(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);rows=[]
            for i,h in enumerate(("alpha","beta")):
                mod=root/str(i);mod.mkdir();report=mod/"REPORT.json"
                report.write_text(json.dumps({"bundles":[{"key":"example.bundle","preview_targets":[
                    {"container":"c","model":"m","legacy_hands_controller":h}]}]}))
                rows.append({"status":"INSTALLED","name":str(i),"report":str(report)})
            models,ids,details=gather(root,rows)
            self.assertEqual(len(models),1)
            self.assertNotIn("H\t",tsv(models,ids,details))
    def test_actual_user_bundle_if_available(self):
        from binary import Bundle,Asset
        parent=Path(__file__).resolve().parents[2]/"upload"
        for cal in ("556","762"):
            path=parent/f"weapon_fn_evolys_{cal}_container.bundle"
            if not path.exists():continue
            a=Asset(Bundle(path.read_bytes()).files()[0][1])
            self.assertEqual(legacy_hands_controller(a),f"weapon_evolys_{cal}_animatorcontroller")

if __name__=="__main__":unittest.main()
