"""Opt-in native cooling for independent, single-setpoint thermostats.

All profile targets are stored in Celsius. We deliberately never select HVAC
modes here: the user selects Heat or Cool on the thermostat. Auto/range/off
are held without commands rather than guessing a season or a setpoint.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

from .const import (
    MODE_AWAY, MODE_OFF, MODE_VACATION, PRESENCE_FAR, PRESENCE_NEARBY,
    PRESET_AWAY, PRESET_ECO, PRESETS, RULE_HOUSE_AWAY, RULE_NEARBY,
    RULE_OVERRIDE, RULE_PAUSE, RULE_ROOM_USERS, RULE_SCHEDULE, RULE_UNOCCUPIED,
    RULE_VACATION, RULE_WINDOW,
)
from .engine import Decision, KIND_NONE, KIND_TEMPERATURE, Target

CONF_COOLING_ENABLED = "native_cooling_enabled"
CONF_COOLING_LEVELS = "cooling_levels"
DEFAULT_COOLING_LEVELS = dict(zip(
    ("home", "sleep", "eco", "away", "comfort", "activity"),
    ((f - 32) / 1.8 for f in (70, 70, 72, 74, 70, 70)), strict=True,
))
COOL_MIN = 16.0
COOL_MAX = 32.0


def cooling_levels(values: Mapping | None = None) -> dict[str, float]:
    """Load independent levels, accepting only finite validated values."""
    result = dict(DEFAULT_COOLING_LEVELS)
    for preset, value in (values or {}).items():
        if preset in PRESETS and isinstance(value, (int, float)) and not isinstance(value, bool):
            if math.isfinite(value) and COOL_MIN <= value <= COOL_MAX:
                result[preset] = float(value)
    return result


def operation(enabled: bool, eligible: bool, mode: str | None,
              supported: list[str] | None, setpoint: float | None) -> str:
    """Preserve legacy behavior unless opted in; ambiguous modes fail closed."""
    if not enabled:
        return "legacy"
    if not eligible or not supported or "cool" not in supported:
        return "hold"
    if mode == "heat" and "heat" in supported:
        return "heat"
    if mode == "cool" and setpoint is not None and math.isfinite(setpoint):
        return "cool"
    return "hold"


def decision_for_cooling(
    *, mode: str, paused: bool, window_open: bool, override_active: bool,
    vacation: bool, presence: str, arriving: bool, room_users: str | None,
    unoccupied: bool, sensor_failed: bool, preset: str | None,
    levels: Mapping[str, float],
) -> Decision:
    """Use schedule/presence roles, but never heating-season or frost targets."""
    def hold(rule: str, reason: str) -> Decision:
        return Decision(rule, Target(KIND_NONE), reason, key="cooling_hold")

    if paused:
        return hold(RULE_PAUSE, "Cooling: paused; thermostat retains its setpoint")
    if mode == MODE_OFF:
        return hold(RULE_PAUSE, "Cooling control suspended in Off; thermostat retains its setpoint")
    if window_open:
        return hold(RULE_WINDOW, "Cooling control suspended: window open; thermostat retains its setpoint")
    if override_active:
        return hold(RULE_OVERRIDE, "Cooling: manual change is respected")
    if preset not in levels:
        return hold(RULE_SCHEDULE, "Cooling: no active cooling schedule")
    rule = RULE_SCHEDULE
    if mode == MODE_VACATION or vacation:
        preset, rule = PRESET_AWAY, RULE_VACATION
    elif mode == MODE_AWAY or (presence == PRESENCE_FAR and not arriving):
        preset, rule = PRESET_AWAY, RULE_HOUSE_AWAY
    elif room_users == PRESENCE_FAR:
        preset, rule = PRESET_AWAY, RULE_ROOM_USERS
    elif (presence == PRESENCE_NEARBY and not arriving) or room_users == PRESENCE_NEARBY:
        if levels[PRESET_ECO] > levels[preset]:
            preset = PRESET_ECO
        rule = RULE_NEARBY
    elif unoccupied or sensor_failed:
        if levels[PRESET_ECO] > levels[preset]:
            preset = PRESET_ECO
        rule = RULE_UNOCCUPIED
    return Decision(rule, Target(KIND_TEMPERATURE, preset=preset, temperature=levels[preset]),
                    f"Cooling: {preset}", key="cooling_profile", params={"preset": preset})


def device_target(celsius: float, *, fahrenheit: bool, minimum: float | None,
                  maximum: float | None, step: float | None) -> float | None:
    """Constrain the native single setpoint to both safe and device ranges."""
    if not math.isfinite(celsius):
        return None
    convert = (lambda x: x * 1.8 + 32) if fahrenheit else (lambda x: x)
    low, high = convert(COOL_MIN), convert(COOL_MAX)
    if minimum is not None and math.isfinite(minimum):
        low = max(low, minimum)
    if maximum is not None and math.isfinite(maximum):
        high = min(high, maximum)
    if low > high:
        return None
    target = max(low, min(high, convert(celsius)))
    if step is not None and math.isfinite(step) and step > 0:
        lo, hi = math.ceil(low / step - 1e-8), math.floor(high / step + 1e-8)
        if lo > hi:
            return None
        target = max(lo, min(hi, round(target / step))) * step
    return round(target, 3)
