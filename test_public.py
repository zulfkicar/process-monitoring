"""Offline tests for the example and aggregate evidence. No package dependencies."""
import io
import unittest

import example
import verify_results as verify


class DemoTest(unittest.TestCase):
    def setUp(self):
        self.data = example.EXAMPLE.read_text(encoding="utf-8")

    def parse(self, data):
        return example.read_events(io.StringIO(data))

    def test_two_histories_from_figure(self):
        x = example.demonstration(self.parse(self.data))
        self.assertTrue(x["same_event_and_timing_features"])
        self.assertEqual(x["cancel_A"]["review_utc"], "2016-05-05T00:00:00+00:00")
        self.assertEqual(x["cancel_A"]["hours_since_last_uncancelled_send"], 61)
        self.assertEqual(x["cancel_B"]["hours_since_last_uncancelled_send"], 63)
        self.assertEqual(x["cancel_A"]["earliest_offer_cancelled_fraction"], 1)
        self.assertEqual(x["cancel_B"]["earliest_offer_cancelled_fraction"], 0)

    def test_offsets_permutation_and_post_review_events(self):
        target = example.features(self.parse(self.data))
        rows = self.data.replace("09:00:00Z", "14:00:00+05:00").splitlines()
        prior = "\n".join([rows[0], *reversed(rows[1:])]) + "\n"
        later = "2016-05-05T00:00:00.001Z,A_Incomplete,\n2016-05-06T08:00:00Z,O_Cancelled,B\n"
        self.assertEqual(example.features(self.parse(prior + later)), target)
        with self.assertRaisesRegex(ValueError, "status"):
            example.features(self.parse(prior + later.replace(".001", "")))

    def test_missing_age_is_not_zero(self):
        data = self.data + "2016-05-02T13:00:00Z,O_Cancelled,B\n"
        self.assertIsNone(example.describe(self.parse(data))["hours_since_last_uncancelled_send"])

    def test_bad_inputs(self):
        for csv_text in ("", self.data.replace("07:00:00Z", "07:00:00"),
                         self.data.replace("O_Cancelled,A", "O_Cancelled,"),
                         self.data.replace("O_Cancelled,A", "O_Cancelled,C"),
                         self.data.replace("time,activity", "time,label"),
                         self.data.replace("O_Sent", "O_Unknown")):
            with self.subTest(csv_text=csv_text), self.assertRaises(ValueError):
                example.describe(self.parse(csv_text))


class EvidenceTest(unittest.TestCase):
    def test_frozen_report(self):
        verify.check_snapshot()
        scores = verify.load("results.json")
        support = verify.load("support.json")
        verify.check_cohort(scores, verify.load("audit.json"), support)
        verify.check_models(scores, verify.load("protocol.json"), verify.load("development.json"))
        verify.check_reviews(scores)
        verify.check_rendering(scores, support)
        self.assertFalse(scores["trial_gate"])

    def test_wrong_group_brier_and_tuning_choice(self):
        for field in ("brier", "choices"):
            scores, dev = verify.load("results.json"), verify.load("development.json")
            if field == "brier":
                scores["metrics"]["single"]["ablation"]["brier"] += .001
            else:
                dev["choices"]["linked"][0] = 999
            with self.subTest(field=field), self.assertRaises(ValueError):
                verify.check_models(scores, verify.load("protocol.json"), dev)

    def test_displaced_files_and_decision(self):
        scores = verify.load("results.json")
        scores["trial_gate"] = True
        with self.assertRaisesRegex(ValueError, "Conclusion"):
            verify.check_reviews(scores)
        scores["trial_gate"] = False
        scores["full"]["weekly"]["2016-10-03"][2] += 1
        with self.assertRaisesRegex(ValueError, "Weekly review total"):
            verify.check_reviews(scores)

    def test_missing_multi_offer_cases(self):
        scores = verify.load("results.json")
        scores["metrics"]["multi"]["n"] -= 1
        with self.assertRaisesRegex(ValueError, "group size"):
            verify.check_cohort(scores, verify.load("audit.json"), verify.load("support.json"))


if __name__ == "__main__":
    unittest.main()
