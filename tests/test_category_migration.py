"""Static smoke tests using synthetic JSON, not game or mod assets."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "patcher"))
import category_migration as migration


class CategoryMigrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.items = self.root / "db" / "CustomItems" / "items.json"
        self.items.parent.mkdir(parents=True)
        self.item_id = "1" * 24
        self.new_parent = "a" * 24
        self.prefab = "Example/container.bundle"
        self.original = {
            self.item_id: {
                "itemTplToClone": migration.M60,
                "parentId": migration.LEGACY_MG,
                "overrideProperties": {
                    "Prefab": {"path": self.prefab},
                    "WithAnimatorAiming": False,
                    "Name": "Synthetic test item",
                },
            }
        }
        self.items.write_text(json.dumps(self.original), encoding="utf-8")
        self.catalog = {migration.M60: (self.new_parent, "LMG")}

    def test_changes_only_parent_and_is_idempotent(self):
        changes, _, count, _ = migration.plan(
            self.root, self.catalog, [self.prefab]
        )
        self.assertEqual(count, 1)
        migration.apply(self.root, changes)
        expected = copy.deepcopy(self.original)
        expected[self.item_id]["parentId"] = self.new_parent
        self.assertEqual(json.loads(self.items.read_text()), expected)
        self.assertEqual(
            migration.plan(self.root, self.catalog, [self.prefab])[2], 0
        )

    def test_missing_catalog_or_manifest_does_not_change_item(self):
        self.assertEqual(
            migration.plan(self.root, {}, [self.prefab])[2], 0
        )
        self.assertEqual(
            migration.plan(self.root, self.catalog, [])[2], 0
        )
        self.assertEqual(json.loads(self.items.read_text()), self.original)

    def test_duplicate_id_is_preserved(self):
        self.items.with_name("duplicate.json").write_text(
            json.dumps(self.original), encoding="utf-8"
        )
        self.assertEqual(
            migration.plan(self.root, self.catalog, [self.prefab])[2], 0
        )

    def test_reference_catalog_requires_current_node(self):
        parent = self.new_parent
        db = self.root / "stock.json"
        data = {
            parent: {"_id": parent, "_name": "LMG", "_type": "Node"},
            migration.M60: {
                "_id": migration.M60,
                "_type": "Item",
                "_parent": parent,
                "_props": {"Prefab": {"path": "stock/reference.bundle"}},
            },
        }
        db.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(migration.stock_catalog(db)[migration.M60], (parent, "LMG"))
        data[migration.M60]["_parent"] = migration.LEGACY_MG
        db.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            migration.stock_catalog(db)


if __name__ == "__main__":
    unittest.main()
