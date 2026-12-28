import unittest
from material_evidence import merge

class MaterialEvidenceTests(unittest.TestCase):
    def test_conflicting_names_never_choose_shader(self):
        self.assertEqual(merge([[["Glass","CW FX/OpticLens"],["glass","CW FX/BackLens"]]]),[("glass","")])
    def test_unverified_name_blocks_exact_choice(self):
        self.assertEqual(merge([[["Glass","CW FX/OpticLens"]],[["GLASS",""]]]),[("glass","")])
    def test_identical_identity_available(self):
        self.assertEqual(merge([[["Reticle","CW FX/OpticSight"]],[["reticle","CW FX/OpticSight"]]]),[("reticle","CW FX/OpticSight")])
    def test_unsafe_tab_records_discarded(self):
        self.assertEqual(merge([[["broken\tentry","ok"],["ok","bad\nname"]]]),[])

if __name__=="__main__": unittest.main()
