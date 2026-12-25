# Hush Climate Control 0.1.0 — development build

## Scope
This is a local-install development build, not a public release. The existing
`hush_climate` domain, configuration entries, storage and heating behavior are
retained. Cooling is disabled by default for existing installations.

## Enable cooling
Configure each independent room with one existing climate entity that supports
Cool and a single temperature setpoint. Select the "Temperature" command (not
Preset or On/off), then opt in to native cooling on the Levels page. The feature
does not support shared boiler/circuit control, TRV boost, multiple thermostats,
or range-based Heat/Cool mode. No thermostat modes are commanded by the cooling
controller; the user selects Heat or Cool on the thermostat.

All six cooling targets are distinct from heating targets, and stored internally
in Celsius. Default values in Fahrenheit are Home 70, Sleep 70, Eco 72, Away 74,
Comfort 70, Activity 70. Change them on the Levels page or with the room level
controls while the device is in Cool. Existing heating values are not overwritten.

In Cool, the schedule and presence rules select cooling targets. A manual
temperature change is respected. HCC does not force Heat, Cool, or Off modes.
House Off, pause, open windows and ambiguous device modes suspend HCC cooling
commands, leaving the thermostat's existing setpoint and its own safety controls
in place. Cooling does not request heat or learn heating rates. Cooling runtime
is based on the device reporting HVAC action cooling. Cooling-specific statistics
are limited to room diagnostic attributes; the inherited heating statistics remain.

New cooling configuration labels fall back to English in other locales.

## Local install (only when approved)
1. Create a Home Assistant backup and retain the existing working alpha ZIP.
2. Extract `hush-climate-local-0.1.0.zip` into a temporary folder. It contains
   `custom_components/hush_climate/`. Replace only that integration's code;
   do not remove or edit Home Assistant's configuration entries or .storage.
3. Run `ha core check`, restart Home Assistant only after a successful check,
   and reload the HCC frontend if requested.
4. Confirm both rooms still use their existing heating schedules with cooling
   disabled. Separately enable cooling on a supported thermostat, select Cool
   and verify the actual setpoint and thermostat mode. Test an override and
   schedule transition, then switch back to Heat and verify the old target.
5. If anything is unexpected, restore the previous integration files and the
   backup as appropriate. No live thermostat hardware has been tested by CI.

## Development validation
The development-only GitHub Actions workflow migrates the inherited source
namespace, applies the v0.1.0 patch if necessary, runs the complete unit
suite, validates Python/JSON and the installation archive, and materializes
the validated runtime and test sources on the development branch.
No release tag or publishing step is used.
