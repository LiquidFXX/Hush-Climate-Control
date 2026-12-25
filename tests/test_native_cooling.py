"""Regression tests for opt-in native cooling policy."""
import importlib
import unittest

from tests.pure import const, engine

cool = importlib.import_module(engine.__package__ + ".cooling")


class NativeCoolingTests(unittest.TestCase):
    def decision(self, **changes):
        args = dict(mode="auto", paused=False, window_open=False,
                    override_active=False, vacation=False, presence="home",
                    arriving=False, room_users=None, unoccupied=False,
                    sensor_failed=False, preset="home", levels=cool.cooling_levels())
        args.update(changes)
        return cool.decision_for_cooling(**args)

    def test_legacy_never_changes_operation(self):
        for mode in ("heat", "cool", "heat_cool", "off", "unavailable"):
            self.assertEqual(cool.operation(False, False, mode, [], None), "legacy")

    def test_explicit_modes_only(self):
        supported = ["heat", "cool", "off", "heat_cool"]
        self.assertEqual(cool.operation(True, True, "heat", supported, 20), "heat")
        self.assertEqual(cool.operation(True, True, "cool", supported, 24), "cool")
        for mode in ("heat_cool", "auto", "off", "unavailable", None):
            self.assertEqual(cool.operation(True, True, mode, supported, 24), "hold")
        self.assertEqual(cool.operation(True, False, "cool", supported, 24), "hold")
        self.assertEqual(cool.operation(True, True, "cool", ["heat"], 24), "hold")
        self.assertEqual(cool.operation(True, True, "cool", supported, None), "hold")
        self.assertEqual(cool.operation(True, True, "cool", supported, float("nan")), "hold")

    def test_targets_are_independent_and_validated(self):
        heat = dict(const.DEFAULT_LEVEL_TEMPS)
        levels = cool.cooling_levels({"home": 24, "sleep": 25, "eco": float("nan"),
                                      "away": 100, "unknown": 20})
        self.assertEqual(levels["home"], 24)
        self.assertEqual(levels["sleep"], 25)
        self.assertEqual(levels["eco"], cool.DEFAULT_COOLING_LEVELS["eco"])
        self.assertNotIn("unknown", levels)
        levels["home"] = 26
        self.assertEqual(heat, const.DEFAULT_LEVEL_TEMPS)
        self.assertNotEqual(cool.cooling_levels()["home"], 26)

    def test_schedule_and_summer(self):
        for preset in const.PRESETS:
            self.assertEqual(self.decision(preset=preset).target.temperature,
                             cool.cooling_levels()[preset])
        self.assertEqual(self.decision(mode="summer").target.kind, engine.KIND_TEMPERATURE)

    def test_presence_raises_not_lowers_cooling_setpoint(self):
        for kwargs in (dict(presence="nearby"), dict(unoccupied=True),
                       dict(sensor_failed=True), dict(room_users="nearby")):
            self.assertEqual(self.decision(**kwargs).target.preset, "eco")
        self.assertEqual(self.decision(presence="nearby", preset="away").target.preset, "away")
        for kwargs in (dict(mode="away"), dict(vacation=True), dict(presence="far"),
                       dict(room_users="far")):
            self.assertEqual(self.decision(**kwargs).target.preset, "away")

    def test_hold_never_emits_heat_or_off_target(self):
        for kwargs in (dict(paused=True), dict(window_open=True), dict(mode="off"),
                       dict(override_active=True), dict(preset=None), dict(preset="frost")):
            self.assertEqual(self.decision(**kwargs).target.kind, engine.KIND_NONE)

    def test_native_units_step_and_device_bounds(self):
        self.assertEqual(cool.device_target(22, fahrenheit=True, minimum=50,
                                            maximum=90, step=1), 72)
        self.assertEqual(cool.device_target(25.3, fahrenheit=False, minimum=18,
                                            maximum=24, step=.5), 24)
        self.assertIsNone(cool.device_target(22, fahrenheit=False, minimum=35,
                                            maximum=40, step=1))
        self.assertIsNone(cool.device_target(float("nan"), fahrenheit=False,
                                            minimum=None, maximum=None, step=None))
