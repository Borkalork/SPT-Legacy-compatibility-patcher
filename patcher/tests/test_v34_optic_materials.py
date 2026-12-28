"""Optic profiles derived from uploaded SPT 5.0.1 stock materials.

Fixtures describe only property names and IDs, never game asset bytes.
"""
import unittest
from unittest.mock import patch
from types import SimpleNamespace as NS
from pathlib import Path
import optic_materials as op
import material_evidence as me
import shaders

def catalog():
    return NS(ids={pid:role for role,pid in op.BASE_IDS.items()},
              by_name={role:[pid] for role,pid in op.BASE_IDS.items()},
              path='stock-shaders',custom={})
def props(role):
    return tuple(set(x) for x in op.PROFILES[role])
def fake_asset():
    return NS(externals=['stock-shaders','other'],byid={},
              body=lambda o:b'',shaders=lambda:[])
class OpticalProfiles(unittest.TestCase):
    def test_stock_hhs_and_exps3_roles_do_not_overlap(self):
        for role in (op.GLASS,op.COLLIMATOR,op.SIGHT):
            self.assertEqual(op.matches(props(role)),[role])
            self.assertEqual(op.choose(props(role),catalog()),role)
    def test_native_g33_shader_is_not_old_glass_schema(self):
        self.assertEqual(op.matches(props(op.LENS)),[op.LENS])
        self.assertEqual(op.choose(props(op.LENS),catalog()),'')
        self.assertEqual(op.choose(props(op.LENS),catalog(),native_identity=True),op.LENS)
        self.assertEqual(op.choose(props(op.GLASS),catalog(),native_identity=True),op.GLASS)
    def test_missing_mark_ref_does_not_guess_a_reticle(self):
        for role in (op.COLLIMATOR,op.SIGHT):
            p=props(role);p[3].clear()
            self.assertEqual(op.choose(p,catalog()),'')
    def test_mixed_signatures_are_ambiguous(self):
        mixed=tuple(x|y for x,y in zip(props(op.COLLIMATOR),props(op.SIGHT)))
        self.assertEqual(len(op.matches(mixed)),2)
        self.assertEqual(op.choose(mixed,catalog()),'')
    def test_correct_installed_shader_pid_required(self):
        e=catalog()
        e.ids[op.BASE_IDS[op.GLASS]]='Different'
        self.assertEqual(op.choose(props(op.GLASS),e),'')
    def test_duplicate_target_identity_blocks_profile(self):
        e=catalog()
        e.by_name[op.GLASS].append(123)
        self.assertEqual(op.choose(props(op.GLASS),e),'')
    def test_negative_local_texture_pid_is_normalized(self):
        a=fake_asset();a.byid[-7]=NS(cls=28)
        saved={
            'm_Floats':[],
            'm_Colors':[],
            'm_TexEnvs':[{'#155':'_MarkTex','#778':{'m_Texture':{'m_FileID':0,'m_PathID':2**64-7}}}]
        }
        with patch('ads_port.parse',return_value=({'m_SavedProperties':saved},None)):
            self.assertEqual(op.parsed_properties(a,object())[-1],{'_MarkTex'})
    def test_wrong_local_object_is_not_a_mark_texture(self):
        a=fake_asset();a.byid[7]=NS(cls=21)
        saved={'m_Floats':[],'m_Colors':[],'m_TexEnvs':[{'#155':'_MarkTex','#778':{'m_Texture':{'m_FileID':0,'m_PathID':7}}}]}
        with patch('ads_port.parse',return_value=({'m_SavedProperties':saved},None)):
            self.assertEqual(op.parsed_properties(a,object())[-1],set())
    def test_duplicate_saved_property_fails_closed(self):
        a=fake_asset();saved={'m_Floats':[{'#155':'_HDR','#778':1}]*2,'m_Colors':[],'m_TexEnvs':[]}
        with patch('ads_port.parse',return_value=({'m_SavedProperties':saved},None)):
            self.assertEqual(op.schema_for(a,object(),catalog()),'')
    def test_only_unanimous_stale_base_refs_repaired(self):
        a=fake_asset();e=catalog();o1=object();o2=object()
        stale=(1,222)
        with patch('optic_materials.schema_for',side_effect=[op.GLASS,op.GLASS]):
            self.assertEqual(op.plan_base_repairs(a,e,[(o1,'a',0,stale),(o2,'b',0,stale)]),{stale:(op.BASE_IDS[op.GLASS],op.GLASS)})
        with patch('optic_materials.schema_for',side_effect=[op.GLASS,op.COLLIMATOR]):
            self.assertEqual(op.plan_base_repairs(a,e,[(o1,'a',0,stale),(o2,'b',0,stale)]),{})
        with patch('optic_materials.schema_for',side_effect=[op.GLASS,'']):
            self.assertEqual(op.plan_base_repairs(a,e,[(o1,'a',0,stale),(o2,'b',0,stale)]),{})
    def test_working_custom_and_discrete_lens_refs_not_overwritten(self):
        a=fake_asset()
        refs=[(1,op.BASE_IDS[op.GLASS]),(2,111),(1,op.LEGACY_LENS_ID),(1,op.NATIVE_LENS_ID),(0,222)]
        with patch('optic_materials.schema_for') as guess:
            self.assertEqual(op.plan_base_repairs(a,catalog(),[(object(),'x',0,r) for r in refs]),{})
        guess.assert_not_called()
    def test_original_exact_shader_preferred(self):
        a=fake_asset()
        with patch('optic_materials.schema_for') as guess:
            self.assertEqual(me.stock_candidate(a,object(),(1,op.BASE_IDS[op.COLLIMATOR]),catalog()),op.COLLIMATOR)
        guess.assert_not_called()
    def test_old_lens_evidence_maps_to_compatible_glass_not_native_shader(self):
        with patch('optic_materials.schema_for',return_value=op.GLASS):
            self.assertEqual(me.stock_candidate(fake_asset(),object(),(1,op.LEGACY_LENS_ID),catalog()),op.GLASS)
    def test_runtime_checks_native_g33_property_names_guard(self):
        code=(Path(__file__).resolve().parents[1]/'runtime-client'/'MaterialCompat.cs').read_text()
        self.assertIn('HasAll(material,"_EnvTex","_MainColor","_FresnelColor","_FresnelPower","_SwitchToSight")',code)
        self.assertIn('case "CW FX/Collimator":',code)
        self.assertIn('case "Custom/OpticGlass":',code)
        self.assertIn('if(!Broken(mat,out shaderName))continue;',code)
        self.assertNotIn('!copy.HasProperty("_FresPow") || !copy.HasProperty("_SpecPower")',code)
if __name__=='__main__':unittest.main()
