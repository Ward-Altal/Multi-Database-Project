"""Fast tests, no DB or browser needed. python -m unittest -v"""

from datetime import date, timedelta
import unittest
from app import Rehearsal, action, analytics, auth, site_page


class MasarTest(unittest.TestCase):
    def setUp(self):
        self.db = Rehearsal()
        self.today = str(date.today())
        self.end = str(date.today() + timedelta(days=2))

    def tour(self):
        return action(self.db, "v1", "book", dict(kind="tour", item="mt1", start=self.today))["id"]

    def state(self, k, value):
        return action(self.db, "v1", "status", dict(id=k, status=value))

    def test_catalog(self):
        self.assertEqual(len(self.db.find("sites")), 15)
        for s in self.db.find("sites"):
            self.assertTrue(self.db.find("houses", city=s["city"]))
            self.assertTrue(self.db.find("tours", site=s["id"]))
        for t in self.db.find("tours"):
            self.assertIn(t["site"], self.db.get("guides", t["guide"])["covers"])
        for e in self.db.events():
            self.assertTrue(self.db.get("visitors", e["visitor"]))
            self.assertTrue(self.db.get("sites", e["site"]))

    def test_merged_page(self):
        a, b = [site_page(self.db, "s02", "v1") for _ in range(2)]
        self.assertEqual(a["site"]["ar"], "قصر هشام")
        self.assertEqual((a["cache"]["site"], b["cache"]["tours"]), ("MISS", "HIT"))
        self.assertEqual((b["metrics"]["visits"], b["metrics"]["rating"]), (110, 4.5))
        self.assertEqual(b["network"]["nearby"][0], dict(id="s03", km=1.4))
        self.assertEqual(self.db.hot(), [("s02", 2)])

    def test_only_one_completion(self):
        k = self.tour()
        self.assertRaises(ValueError, self.state, k, "completed")
        self.state(k, "confirmed")
        self.state(k, "completed")
        self.assertRaises(ValueError, self.state, k, "completed")
        self.assertRaises(ValueError, self.state, k, "cancelled")
        self.assertEqual(len(self.db.events("s02")), 111)
        self.assertNotIn("s02", [r["id"] for r in self.db.related("s03", "v1")["recommended"]])

    def test_review_permissions_and_scores(self):
        k = self.tour()
        r = dict(id=k, kind="site", rating=5, text="A well-led tour.")
        self.assertRaises(ValueError, action, self.db, "v1", "review", r)
        self.state(k, "confirmed")
        self.state(k, "completed")
        self.assertRaises(ValueError, action, self.db, "v2", "review", r)
        for bad in [dict(rating=6), dict(kind="house"), dict(text="   "), dict(rating=True)]:
            self.assertRaises(ValueError, action, self.db, "v1", "review", {**r, **bad})
        action(self.db, "v1", "review", r)
        self.assertRaises(ValueError, action, self.db, "v1", "review", r)
        action(self.db, "v1", "review", dict(r, kind="guide"))
        self.assertEqual(self.db.averages("site", ["s02"])["s02"], 4.67)

    def test_stays_and_cancellations(self):
        x = dict(kind="house", item="mh1", start=self.today, end=self.today)
        self.assertRaises(ValueError, action, self.db, "v1", "book", x)
        k = action(self.db, "v1", "book", dict(x, end=self.end))["id"]
        self.state(k, "confirmed")
        self.state(k, "completed")
        action(self.db, "v1", "review", dict(id=k, kind="house", text="Lovely garden.", rating=4))
        k = self.tour()
        self.state(k, "cancelled")
        self.assertRaises(ValueError, self.state, k, "confirmed")
        self.assertEqual(len(self.db.events()), 1145)

    def test_session(self):
        x = dict(
            email="new@example.org",
            password="Example-test-only",
            name="Visitor",
            languages=["Arabic"],
            interests=["Hiking"],
        )
        uid = auth(self.db, "signup", x)
        self.assertEqual(auth(self.db, "login", x), uid)
        self.assertRaises(ValueError, auth, self.db, "signup", x)
        token = self.db.login(uid)
        self.assertEqual(self.db.session(token), uid)
        self.db.logout(token)
        self.assertIsNone(self.db.session(token))
        self.assertRaises(PermissionError, action, self.db, None, "book", {})

    def test_rollups(self):
        a = analytics(self.db)
        self.assertEqual((a["visits"], a["known"], a["lead"]), (1145, 1128, 12.0))
        self.assertEqual(sum(v for _, v in a["seasons"]), a["visits"])
        self.assertEqual(a["top"][0], ("s01", 186))
        self.assertEqual(a["days"][0], (date(2025, 10, 31), 13))


if __name__ == "__main__":
    unittest.main()
