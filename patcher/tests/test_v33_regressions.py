import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace as NS
import numpy as np
import dnfile
import managed
import audio_port
from review_flags import review_counts

CORE='SPTarkov.Server.Core'
NSPACE='SPTarkov.Server.Core.Models.Spt.Mod'
def pe(types):
    return NS(net=NS(mdtables=NS(TypeDef=NS(rows=types))))
def typedef(name,ns='',base=None,abstract=False):
    t=Mock(spec=dnfile.mdtable.TypeDefRow)
    t.TypeName=name;t.TypeNamespace=ns;t.Extends=NS(row=base);t.Flags=NS(tdAbstract=abstract)
    return t
def typeref(name,ns=NSPACE,assembly=CORE):
    ar=Mock(spec=dnfile.mdtable.AssemblyRefRow);ar.Name=assembly
    t=Mock(spec=dnfile.mdtable.TypeRefRow);t.TypeName=name;t.TypeNamespace=ns;t.ResolutionScope=NS(row=ar)
    return t

class MetadataTypeTests(unittest.TestCase):
    def setUp(self):
        self.verified={CORE:pe([typedef('AbstractModMetadata',NSPACE)])}
    def test_named_subclass_verified(self):
        mod=typedef('MP5KMetadata','Denmarino',typeref('AbstractModMetadata'))
        self.assertIs(managed.metadata_type(pe([mod]),self.verified),mod)
    def test_local_abstract_intermediate(self):
        base=typedef('MyBase','Demo',typeref('AbstractModMetadata'),abstract=True)
        mod=typedef('CustomMetadata','Demo',base)
        self.assertIs(managed.metadata_type(pe([base,mod]),self.verified),mod)
    def test_namespace_or_assembly_spoof_rejected(self):
        for ref in [typeref('AbstractModMetadata','Other'),typeref('AbstractModMetadata',assembly='Random')]:
            with self.assertRaisesRegex(ValueError,'no unique supported'):
                managed.metadata_type(pe([typedef('MP5KMetadata','Demo',ref)]),self.verified)
    def test_requires_actual_local_spt_type(self):
        with self.assertRaisesRegex(ValueError,'candidate types: Demo.CustomMetadata'):
            managed.metadata_type(pe([typedef('CustomMetadata','Demo',typeref('AbstractModMetadata'))]),{})
    def test_multiple_candidates_rejected(self):
        mods=[typedef(n,'Demo',typeref('AbstractModMetadata')) for n in ('A','B')]
        with self.assertRaisesRegex(ValueError,'multiple concrete'):
            managed.metadata_type(pe(mods),self.verified)
    def test_old_literal_name_still_supported(self):
        t=typedef('ModMetadata','WTT')
        self.assertIs(managed.metadata_type(pe([t]),{}),t)
    def test_abstract_record_not_selected(self):
        t=typedef('CustomMetadata','Demo',typeref('AbstractModMetadata'),abstract=True)
        with self.assertRaisesRegex(ValueError,'no unique'):
            managed.metadata_type(pe([t]),self.verified)
    def test_selected_type_strings_not_unrelated_literal(self):
        t=typedef('CustomMetadata','Demo',typeref('AbstractModMetadata'))
        t.MethodList=[]
        unrelated=typedef('ModMetadata','Unrelated')
        unrelated.MethodList=[NS(row=NS(Name='get_SptVersion',Rva=1))]
        with patch('managed.read_method_body_from_bytes') as reader:
            self.assertEqual(managed.metadata_strings(pe([unrelated,t]),t),{})
            reader.assert_not_called()

class AudioRepeatTests(unittest.TestCase):
    def fixture(self,raw_list):
        clips={}
        samples=np.zeros((3200,1),dtype=np.int16)
        for pid,raw in enumerate(raw_list,1):
            clips[pid]={'name':f'loop{pid}','bits':16,'ch':1,'sr':32000,'fmt':0,'src':'audio.resource','off':sum(map(len,raw_list[:pid-1])),'size':len(raw)}
        banks={10:{'name':'testbank','custom':0,'env':[[[(0,pid) for pid in clips]]]},}
        a=NS(tree=True,objects=[])
        return a,clips,banks,samples,{'audio.resource':b''.join(raw_list)}
    def test_previously_converted_pcm_is_never_recut(self):
        for scan in (False,True):
            a,clips,banks,pcm,res=self.fixture([b'x',b'y',b'z'])
            edits={};notes=[];preserved=set()
            with patch('audio_port.parse',return_value=(clips,banks,[])),patch('audio_port.fsb_decode',return_value=pcm),patch('audio_port.own_pcm',return_value=True),patch('audio_port.choose_period',return_value=(.1,.08,'consistent short-burst attacks')),patch('audio_port.encode') as encode:
                count,resources=audio_port.patch(a,res,edits,notes,scan=scan,bank_pairs=[(10,0)],preserved_pcm=preserved)
            self.assertEqual((count,resources,edits),(0,{},{}))
            self.assertEqual(preserved,{1,2,3})
            encode.assert_not_called()
            self.assertTrue(any('compare original backup' in n for n in notes))
    def test_mixed_bank_passes_only_unconverted_clips_to_detector(self):
        a,clips,banks,pcm,res=self.fixture([b'x',b'y'])
        with patch('audio_port.parse',return_value=(clips,banks,[])),patch('audio_port.fsb_decode',return_value=pcm),patch('audio_port.own_pcm',side_effect=[True,False]),patch('audio_port.choose_period',side_effect=ValueError('not enough evidence')) as detector:
            count,_=audio_port.patch(a,res,{},[],bank_pairs=[(10,0)])
        self.assertEqual(count,0)
        self.assertEqual([x[0]['name'] for x in detector.call_args.args[0]],['loop2'])
    def test_convert_then_rerun_produces_no_further_writes(self):
        import struct
        sr=32000
        # Synthetic repeated impulses; no third-party recordings.
        pcm=np.zeros((sr//2,1),dtype=np.int16)
        for i in range(0,len(pcm),sr//10):
            pcm[i:i+5]=12000
        raw=bytearray(audio_port.encode(pcm,sr))
        raw[36]^=1 # represent an original FSB with a different encoder identity
        a,clips,banks,_,res=self.fixture([bytes(raw)])
        clips[1].update(o=NS(pid=1),pos=0,rp=32)
        banks[10].update(o=NS(pid=10),lp=0)
        a.body=lambda o:bytes(64)
        edits={};notes=[]
        with patch('audio_port.parse',return_value=(clips,banks,[])),patch('audio_port.choose_period',return_value=(.1,.08,'periodic waveform')),patch('audio_port.periodicity',return_value=[(.1,.8,.7)]):
            count,resources=audio_port.patch(a,res,edits,notes,bank_pairs=[(10,0)])
        self.assertEqual(count,1)
        self.assertIn(1,edits)
        off,size,fmt=struct.unpack_from('<QQi',edits[1],32)
        clips[1].update(off=off,size=size,fmt=fmt)
        rerun={};preserved=set()
        with patch('audio_port.parse',return_value=(clips,banks,[])),patch('audio_port.choose_period',side_effect=ValueError('no second attack')):
            count,changes=audio_port.patch(a,resources,rerun,[],bank_pairs=[(10,0)],preserved_pcm=preserved)
        self.assertEqual((count,changes,rerun,preserved),(0,{}, {},{1}))
    def test_encoder_fingerprint_distinguishes_actual_pcm(self):
        pcm=np.arange(1000,dtype=np.int16).reshape(-1,1)
        raw=audio_port.encode(pcm,32000)
        c={'fmt':0,'sr':32000}
        self.assertTrue(audio_port.own_pcm(c,raw,pcm))
        self.assertFalse(audio_port.own_pcm(c,raw+b'x',pcm))
        self.assertFalse(audio_port.own_pcm({'fmt':1,'sr':32000},raw,pcm))

class ReportingTests(unittest.TestCase):
    def test_review_breakdown_is_exclusive_and_keeps_existing_warnings(self):
        icon='REVIEW custom icon camera differs from stock; intentional view possible, preserved (12)'
        issues=[{'notes':[icon]},{'notes':[icon,'REVIEW TEXTURE missing']},{'notes':['REVIEW MATERIAL INTEGRITY REJECTED']},{'notes':['INTEGRITY VERIFIED']}]
        self.assertEqual(review_counts(issues),{'review_entries':3,'review_blocked_bundles':1,'review_preserved_icon_bundles':1,'review_other_bundles':1})
    def test_new_dependency_review_notes_are_counted(self):
        entries=[{'notes':[]}]
        self.assertEqual(review_counts(entries)['review_entries'],0)
        entries[0]['notes'].append('REVIEW TEXTURE ambiguous local ownership')
        self.assertEqual(review_counts(entries)['review_entries'],1)

if __name__=='__main__':unittest.main()
