import itertools
import json
import unittest
from copy import deepcopy
from pathlib import Path

from blocker_router import review_packet, unique_keys


def row(**options):
    return {"description": "示例索引缺项", "priority": "P2", "human_required": False,
            "ai_read_only": True, "next_step": "只读核对目录", **options}


def route(**options):
    return review_packet([row(**options)])["candidates"][0]


class PreviewTests(unittest.TestCase):
    def test_sample_packet(self):
        path = Path(__file__).parent / "fixtures" / "demo.json"
        packet = review_packet(json.loads(path.read_text(encoding="utf-8")))
        self.assertEqual(packet["summary"]["routes"],
                         {"human": 1, "ai": 1, "waiting": 1, "external_dependency": 1})
        self.assertEqual(packet["summary"]["candidate_count"], 4)
        self.assertEqual(packet["summary"]["duplicate_count"], 1)
        self.assertEqual(packet["duplicates"], [{"row": 5, "kept_row": 1}])

    def test_all_combinations_have_exactly_one_suggestion(self):
        payloads = {"human": "human_question", "ai": "next_smallest_action",
                    "waiting": "waiting_for", "external_dependency": "waiting_for"}
        flags = [True, False]
        for p, human, waiting, read in itertools.product(("P0", "P1", "P2", "P3"), flags, flags, flags):
            step = "等待样本生成" if waiting else "核对版本"
            packet = review_packet([row(priority=p, human_required=human,
                                        ai_read_only=read, next_step=step)])
            item = packet["candidates"][0]
            expected = ("human" if human or p == "P0" else "waiting" if waiting
                        else "ai" if read else "external_dependency")
            self.assertEqual(item["route"], expected)
            self.assertEqual(item.keys() & set(payloads.values()), {payloads[expected]})
            self.assertEqual(item["status"], "candidate")
            self.assertFalse(packet["dispatch_authorized"])
            self.assertEqual(packet["mode"], "dry-run")

    def test_p0_overrides_other_flags(self):
        item = route(priority="P0", next_step="采用新版。")
        self.assertEqual(item["human_question"], "是否确认采用新版？")

    def test_explicit_confirmation_overrides_read_only(self):
        self.assertEqual(route(priority="P3", human_required=True)["route"], "human")

    def test_only_waiting_prefixes_matched(self):
        for word in ("等待", "待回填", "待提供", "待返回"):
            self.assertEqual(route(next_step="  " + word + "结果")["route"], "waiting")
        self.assertEqual(route(next_step="统计等待次数")["route"], "ai")

    def test_non_read_only_has_no_action(self):
        item = route(ai_read_only=False)
        self.assertNotIn("next_smallest_action", item)
        self.assertEqual(item["route"], "external_dependency")

    def test_priority_conflict_is_never_collapsed(self):
        for a, b in (("P0", "P2"), ("P2", "P0")):
            packet = review_packet([row(priority=a), row(priority=b)])
            self.assertEqual(packet["summary"]["routes"]["human"], 1)
            self.assertEqual(len(packet["candidates"]), 2)

    def test_changed_steps_or_flags_are_preserved(self):
        rows = [row(), row(next_step="查看版本"), row(ai_read_only=False), row(human_required=True)]
        self.assertEqual(len(review_packet(rows)["candidates"]), 4)

    def test_space_equivalent_duplicates_reference_first_row(self):
        rows = [row(), row(description=" 示例索引缺项 "), row(), row(description="另一个问题")]
        self.assertEqual(review_packet(rows)["duplicates"],
                         [{"row": 2, "kept_row": 1}, {"row": 3, "kept_row": 1}])

    def test_no_input_mutation(self):
        rows = [row(description="  示例  名称  ")]
        original = deepcopy(rows)
        self.assertEqual(review_packet(rows), review_packet(rows))
        self.assertEqual(rows, original)

    def test_permissive_flags_and_unknown_priorities_rejected(self):
        for key in ("human_required", "ai_read_only"):
            for v in (None, "yes", 1, 0, []):
                with self.assertRaises(ValueError):
                    route(**{key: v})
        for v in ("p0", "P9", [], None):
            with self.assertRaises(ValueError):
                route(priority=v)

    def test_unknown_fields_and_empty_rows_rejected(self):
        for extra in ("command", "recipient", "dispatch_authorized", "route", "status"):
            with self.assertRaises(ValueError):
                route(**{extra: True})
        for rows in ([], {}, [None], [{}], [row(next_step=" ")], [row(description="x" * 241)]):
            with self.assertRaises(ValueError):
                review_packet(rows)

    def test_duplicate_keys_rejected(self):
        with self.assertRaises(ValueError):
            json.loads('{"priority":"P0","priority":"P2"}', object_pairs_hook=unique_keys)


if __name__ == "__main__":
    unittest.main()
