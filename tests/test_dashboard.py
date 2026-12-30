"""Dashboard-Layout: Regeln für den JS-Code der Karten (ohne HA, ohne Browser)."""

import importlib.util
import json
import re
import unittest
from pathlib import Path

_FILE = Path(__file__).parents[1] / "custom_components/haier_modbus/dashboard_layout.py"
_spec = importlib.util.spec_from_file_location("haier_dashboard_layout", _FILE)
layout = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(layout)


class Tap(unittest.TestCase):
    def test_tipp_handler_ohne_event_variable(self):
        # Chrome/Edge nennen den Parameter in SVG-Elementen ``evt``; ``event`` ist dort im
        # Shadow DOM undefined, der Tipp auf die Temperaturen öffnete keinen Verlauf.
        config = json.dumps(layout.build_layout(lambda d, k: f"{d}.{k}", "de", True, "/x"))
        handlers = re.findall(r' on[a-z]+=\\\\?"(.*?)\\\\?"', config)
        self.assertGreater(len(handlers), 6)
        for handler in handlers:
            self.assertNotRegex(handler, r"(?<![\w$.])event\b")


class Besuch(unittest.TestCase):
    def test_bedienung_in_jedem_pv_modus(self):
        for with_pv, executor in ((False, False), (True, False), (True, True)):
            for lang in ("de", "en"):
                config = json.dumps(layout.build_layout(
                    lambda d, k: f"{d}.{k}", lang, with_pv, "/x", executor=executor))
                # Heizstab bei Überschuss: nur mit der eigenen PV-Regelung.
                self.assertEqual("switch.visit_heater" in config, with_pv and not executor)
                for entity in ("switch.visit_enabled", "number.visit_temp",
                               "number.visit_days", "datetime.visit_start", "datetime.visit_end",
                               "sensor.visit_status"):
                    self.assertIn(f'"entity": "{entity}"', config)


if __name__ == "__main__":
    unittest.main()
