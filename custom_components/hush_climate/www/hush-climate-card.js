/*
 * Hush Climate Control card: the dashboard resource (the same URL as before).
 *
 * The card itself is in hcc/, served from a folder with the version in its
 * path, so after an update every browser and the companion app load the new
 * files. Only static imports: an open tab has everything it needs once loaded,
 * also after Home Assistant stops serving the folder of the old version.
 * What the card exports is passed on for its tests (tests/card/page.html).
 */
export * from "/hush_climate/0.1.0/hcc/card.js";
