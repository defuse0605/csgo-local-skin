"""VDF import/export round-trips. No game or Steam calls."""
from dataclasses import replace
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "04-local-inventory"))

from contract import LocalError
from service import Item, Session
import vdf_bridge as bridge

SAMPLE = ROOT / "04-local-inventory" / "samples" / "final.vdf"


class VdfRoundTripTests(unittest.TestCase):
    def setUp(self):
        self.session = Session()
        self.raw = SAMPLE.read_bytes()
        self.source = bridge.read(self.raw, self.session)

    def test_sample_fixture_slots(self):
        self.assertEqual(self.source.items["9001"].equipped, ("T",))
        self.assertEqual(self.source.items["9002"].equipped, ("CT",))
        self.assertEqual(self.source.items["9003"].equipped, ())
        self.assertEqual(self.source.items["9004"].equipped, ("T", "CT"))
        self.assertEqual(self.source.slots["melee"], "0")
        self.assertEqual(self.source.slots["rifle1"], "15")

    def test_catalog_slots_are_mapped(self):
        slots = {model["slot"] for model in self.session.models()}
        missing = sorted(slots - set(bridge.SAMPLE_SLOTS))
        self.assertEqual(missing, [])

    def test_unchanged_export_returns_original_bytes(self):
        self.assertEqual(bridge.write(self.source, self.source.items, self.session), self.raw)

    def test_import_then_export_roundtrip(self):
        exported = bridge.write(self.source, dict(self.source.items), self.session)
        again = bridge.read(exported, self.session)
        self.assertEqual(again.items, self.source.items)

    def test_equip_awp_t_and_ct_then_reimport(self):
        items = dict(self.source.items)
        items["9003"] = replace(items["9003"], equipped=("T", "CT"))
        exported = bridge.write(self.source, items, self.session)
        self.assertIn(b'"18"', exported)
        again = bridge.read(exported, self.session)
        self.assertEqual(again.items["9003"].equipped, ("T", "CT"))
        self.assertEqual(again.items["9001"].equipped, ("T",))
        self.assertEqual(again.items["9002"].equipped, ("CT",))

    def test_equip_deagle_t_only(self):
        finish = self.session.finishes(1)[0]
        items = dict(self.source.items)
        items["9010"] = Item("9010", 1, finish["paint_id"], "", finish["minimum"], 0, None, ("T",))
        exported = bridge.write(self.source, items, self.session)
        again = bridge.read(exported, self.session)
        self.assertEqual(again.items["9010"].equipped, ("T",))
        self.assertEqual(again.slots["secondary4"], "6")

    def test_unequip_all_then_reimport(self):
        items = {uid: replace(item, equipped=()) for uid, item in self.source.items.items()}
        exported = bridge.write(self.source, items, self.session)
        again = bridge.read(exported, self.session)
        self.assertTrue(all(item.equipped == () for item in again.items.values()))

    def test_unknown_slot_is_not_guessed(self):
        items = dict(self.source.items)
        items["9003"] = replace(items["9003"], equipped=("T",))
        stripped = bridge.Source(
            self.source.raw,
            self.source.tree,
            self.source.items,
            {key: value for key, value in self.source.slots.items() if key != "rifle4"},
            self.source.defaults,
        )
        with self.assertRaises(LocalError) as caught:
            bridge.write(stripped, items, self.session)
        message = str(caught.exception)
        self.assertIn("装备栏位缺少样本", message)
        self.assertIn("rifle4", message)
        self.assertIn("未写入猜测值", message)

    def test_inconsistent_imported_slot_is_rejected(self):
        broken = self.raw.replace(b'"2"\t\t"15"', b'"2"\t\t"18"', 1)
        with self.assertRaises(LocalError):
            bridge.read(broken, self.session)


if __name__ == "__main__":
    unittest.main()
