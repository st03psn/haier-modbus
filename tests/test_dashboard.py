"""Dashboard-Layout: Regeln für den JS-Code der Karten (ohne HA, ohne Browser)."""

import importlib.util
import json
import re
import shutil
import subprocess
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


@unittest.skipUnless(shutil.which("node"), "node fehlt")
class Tagesziel(unittest.TestCase):
    """Statuszeile „Regelung“: der JS-Code der Karte läuft in Node mit gestubbten ``states``."""

    def _info(self, lang="de", state="goal_heat", **attributes):
        config = layout.build_layout(lambda d, k: f"{d}.{k}", lang, True, "/x")
        code = next(card["custom_fields"]["info"] for section in config["views"][0]["sections"]
                    for card in section["cards"] if "info" in card.get("custom_fields", {}))
        body = code.strip().removeprefix("[[[").removesuffix("]]]")
        attributes = {"surplus_w": 0, "setpoint_c": 65, "goal_temp_c": 50, **attributes}
        states = {"sensor.pv_status": {"state": state, "attributes": attributes}}
        script = (f"const states = {json.dumps(states)};"
                  "const hass = {language: 'de', formatEntityState: (o) => 'STATUS'};"
                  f"console.log((() => {{ {body} }})());")
        return subprocess.run(["node", "-e", script], capture_output=True, text=True,
                              encoding="utf-8", check=True).stdout

    def test_starthilfe_wird_erklaert(self):
        # 02.01.2027: Soll 65, geheizt wird aber nur bis 50 °C.
        for reason in ("deadline", "reserve"):
            self.assertIn("STATUS bis 50 °C (Starthilfe 65\u00a0°C)<", self._info(goal_reason=reason))
        self.assertIn("STATUS to 50 °C (start setpoint 65\u00a0°C)<",
                      self._info("en", goal_reason="reserve"))

    def test_ohne_starthilfe_kein_hinweis(self):
        # Direkter Start mit der Normal-Zieltemperatur.
        self.assertIn("STATUS bis 50 °C<", self._info(goal_reason="reserve", setpoint_c=50))
        # Mit PV-Überschuss ist Erhöht ein echtes Ziel, keine Starthilfe.
        self.assertIn("STATUS bis 50 °C · Überschuss 900 W<",
                      self._info(goal_reason="pv", surplus_w=900))
        # Noch kein Lauf.
        self.assertIn("STATUS · 50 °C<", self._info(state="goal_open", goal_reason=None,
                                                   setpoint_c=50))


if __name__ == "__main__":
    unittest.main()
