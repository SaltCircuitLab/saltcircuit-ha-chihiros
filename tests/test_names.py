import json
import os
import unittest

BASE = os.path.join(os.path.dirname(__file__), "..", "custom_components", "chihiros")


class TranslationTest(unittest.TestCase):
    def test_name_entity_translated(self):
        for name in ("translations/de.json", "translations/en.json", "strings.json"):
            with open(os.path.join(BASE, name), encoding="utf-8") as handle:
                data = json.load(handle)
            self.assertIn("{channel}", data["entity"]["text"]["channel_name"]["name"], name)

    def test_german_mode_names_follow_app(self):
        with open(os.path.join(BASE, "translations/de.json"), encoding="utf-8") as handle:
            states = json.load(handle)["entity"]["sensor"]["mode"]["state"]
        self.assertEqual(states["single"], "Einzeldosierung")
        self.assertEqual(states["auto"], "24 Stunden")


if __name__ == "__main__":
    unittest.main()
