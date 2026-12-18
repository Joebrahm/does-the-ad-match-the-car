import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from common import scrub, keyword_extract, truth, verdict, gate, leftover

C = lambda v, e="": {"value": v, "evidence": e}


class T(unittest.TestCase):
    def test_scrub(self):
        out = scrub("Call (509) 555-1234 or a@b.com, 506 Salem Ave SW, www.x.com. 125,600 miles")
        for leaked in ("555-1234", "a@b.com", "Salem", "x.com"):
            self.assertNotIn(leaked, out)
        self.assertIn("125,600 miles", out)

    def test_keywords(self):
        k = keyword_extract("Great alternative to a V8. AWD. 14,975 miles on the motor. Diesel")
        self.assertEqual([k[f]["value"] for f in ("cylinders", "drivetrain", "fuel", "mileage")],
                         [8, "4WD/AWD", "diesel", 14975])

    def test_keyword_labelled_mileage(self):
        self.assertEqual(keyword_extract("52k tires. Mileage: 52,861")["mileage"]["value"], 52861)

    def test_truth_4x2_is_two_wheel(self):
        t = truth({"odometer": "1234"}, {"DriveType": "4x2", "EngineCylinders": "6",
                                         "FuelTypePrimary": "Gasoline"})
        self.assertEqual((t["drivetrain"], t["cylinders"], t["fuel"], t["mileage"]), ("2WD", 6, "gas", None))

    def test_truth_ambiguous_drive(self):
        self.assertIsNone(truth({}, {"DriveType": "4WD/4x2"})["drivetrain"])

    def test_verdict(self):
        self.assertEqual(verdict("mileage", C(100500), 100000), "supported")
        self.assertEqual(verdict("cylinders", C(8), 6), "contradicted")
        self.assertEqual(verdict("cylinders", C(8), None), "manual")

    def test_hybrid_burns_gas(self):
        self.assertEqual(verdict("fuel", C("gas"), "hybrid"), "supported")
        self.assertEqual(verdict("fuel", C("diesel"), "hybrid"), "contradicted")

    def test_leftover(self):
        self.assertTrue(leftover("cylinders", 4, "2.0L 6 CYL. Cylinders: 4"))
        self.assertTrue(leftover("cylinders", 8, "V6 engine, 8  Cyl"))
        self.assertFalse(leftover("cylinders", 4, "2.4L 6-Cylinder 16V, 4WD"))
        self.assertTrue(leftover("drivetrain", "2WD", "now 4x4 ... Drivetrain: FWD"))
        self.assertTrue(leftover("mileage", 93008, "Mileage: 41,853. Odometer: 93008 miles"))
        self.assertFalse(leftover("mileage", 93008, "Mileage: 41,853. Stock 120444"))

    def test_gate(self):
        text = "This V8 runs great"
        self.assertEqual(gate("cylinders", C(8, "This V8"), C(8), 6, text), "contradicted")
        self.assertEqual(gate("cylinders", C(8, "a V8 engine"), C(8), 6, text), "manual")
        self.assertEqual(gate("cylinders", C(8, "This V8"), C(None), 6, text), "manual")


if __name__ == "__main__":
    unittest.main()
