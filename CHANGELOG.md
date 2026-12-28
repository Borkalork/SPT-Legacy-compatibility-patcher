# Changelog

V43 is the final planned build for this development round. Confirmed play-test results are separated from static validation.

## V43 — FINAL: signed RP46 visual frame and isolated icon capture

- Validates the exact RP46 physical mesh leaf and its signed forward/upright axes for disposable previews; no generic 180-degree flip or change to gameplay.
- Saves and restores shared native camera/root capture state, including when unrelated items are rendered; only patcher-applied values that remain unchanged are restored.
- Uses a stable cache namespace to regenerate potentially contaminated non-legacy icons while preserving existing cache files and previously confirmed legacy hashes except RP46.
- Retains all earlier repairs, including the confirmed Ultimax gunsmith correction, signed native icon checks and preview LOD work.
- 140 Python regression tests passed, four C# files syntax parsed, portable executable extraction/manifest verified. Actual V43 Windows SPT compilation and comprehensive live validation are separate from those checks.
- Retires the V34 ZIP from main and publishes the V43 source, bug-report and legacy-mod request forms.

## V42 — duplicate full-model identity repair

- Identifies a unique full rig in duplicated-name hierarchy cases by its direct weapon-root, chamber marker and mesh evidence; rejects real ambiguity.
- Supports exact loaded and inactive preview clones. Invalidates only newly verified affected identities, retaining other cached results.
- User confirmed the Ultimax 100 gunsmith position fixed. The actual client build succeeded with zero errors; RP46 remained inverted and other icon framing issues were reported, addressed by V43.

## V41 — verified signed native icon references

- Replaces unreliable silhouette half-turns with exact model identity and signed geometry evidence; prevents inappropriate flips of items with top-mounted magazines.
- Restricts reference measurements to the exact native pooled model branch and supports safe reevaluation when a verified reference becomes available.
- User confirmed improved trader picture quality and corrected orientations for many weapons.

## V40 — remaining weapon preview and clear magazine repairs

- Adds signed orientation cues, retrying deferred preview framing and native capture geometry; prefers highest available LOD.
- Adds narrowly scoped transparent-material recovery for verified damaged clear magazine shells, preserving available source data.

## V39 — portable Windows launcher and client compile fix

- Resolves V38's C# local-variable shadowing build error and exposes client compile logs.
- Adds the portable Windows EXE and source ZIP. Private Python/Tk and Windows packages are included; first-time setup still needs applicable local dependencies.
- User's SPT 5.0.1 batch compiled and installed the independent runtime plugin.

## V38 — measured stock weapon preview frames

- Reads six supplied stock rifle reference containers and validates full/simple model roots and native signed axes.
- Adds blanket verified preview correction rather than per-weapon name lists; requests high-detail preview models while preserving actual asset geometry.
- 112 automated regressions passed. The user's V38 runtime compile exposed a blocking C# variable-shadowing issue corrected by V39.

## V37 — blanket optic scanning and weapon preview overhaul (historical development build)

- Removes directory and filename assumptions for declared Epic AIO optic bundles and uses verified component graphs to select repairs, including eligible discrete scopes, magnifier hybrids and standalone collimators.
- Adds a final two-axis orientation check for custom weapon previews and works toward matching vanilla weapon rotation axes using verified installed stock AKM and HK416 rigs.
- Requests highest available LOD in eligible preview models, refreshes custom icon cache keys and improves bitmap filtering.
- 105 regression tests passed. All 26 supplied legacy optic bundles were statically repaired after renaming/nesting them, including nine magnifier combinations, 16 ACOG variants and a two-mode SUSAT. Repeat runs made zero changes.
- Client plugin compilation and in-game ADS, rotation, preview detail and icon validation remain pending. Missing source geometry and unsupported special optic component layouts cannot be guessed or reconstructed.
- Superseded public ZIP downloads were removed from the main branch; Git history is preserved. At the time, V34 remained the public download while I tested these changes.

## V36 — ACOG white ADS repair (development test build)

- Migrates verified legacy scope components to current optic settings, using the current locally installed ACOG or verified discrete stock reference.
- All 16 supplied ACOG variants and all nine earlier magnifier combinations passed static repair and repeat-run tests; 100 regression tests passed.
- TA01's shared body/lens renderer needs live testing, and some custom material references still need review.

## V35 — magnifier compatibility (development test build)

- Adds verified two-mode magnifier camera, script and glass migration against the installed HHS-1 reference.
- Nine supplied Epic AIO magnifier combinations passed static checks and were installed in my SPT 5.0.1 batch; runtime confirmation remains separate.

## V34 — expanded optic shader compatibility (historical public build)

- Adds schema-based recovery for verified legacy optical glass, holographic reticles, magnified reticles and lens materials, using locally installed stock EOTech EXPS3, XPS3 and HHS-1/G33 references.
- Corrects validation of current G33 lens shader properties and preserves valid shaders, original textures, reticle assets, models and unrelated materials.
- Refreshes targeted icon hashes and the static asset cache once so affected optics can be checked again.
- Includes V33's repeat-safe audio preservation, improved server metadata discovery and more precise review reporting, along with all active earlier repairs.
- All 87 automated tests passed; 26 stock optic material instances matched verified material profiles.
- My SPT 5.0.1 batch verified 5/5 target assemblies, installed shader repairs in WTT True North and WTT Armory, preserved 983 previously converted audio clips, and compiled and installed the runtime compatibility plugin.
- **Known issue:** the Holosun thermal reflex (`Holosun Test`) still displays a magenta rectangular lens/display surface in the in-game inspection preview. The exact material or shader cause has not yet been established. Full optic compatibility remains a work in progress.

## V33 — repeat-safe audio and metadata discovery (included in V34)

- Preserves previously converted audio clips to avoid repeated changes to the original firing sound.
- Recognizes uniquely verified SPT metadata subclasses while retaining strict API and version validation.
- Separates integrity-blocked, icon-view-only and other review flags in batch reports. A review flag is not a confirmed gameplay defect.
- 73 automated tests passed. Denmarino.MP5K remains unsupported pending a verified metadata/API repair.

## V32 — SPT 5.0.1 compatibility

- Includes V31's server discovery fixes and all active earlier repairs.
- Accepts verified SPT 5.0.x server assemblies, including 5.0.1.0, and CommonLib 4.0.x rather than requiring the exact 5.0.0.0 build.
- Retargets managed references and supported version metadata to the actual installed assemblies; retains API validation and original dependencies.
- Applies the same installed-version checks to True North, WTT Armory and Epic AIO's recognized server-code migration.
- 59 automated tests passed. My SPT 5.0.1 batch verified all five dependency assemblies, installed the supported mods, and compiled the runtime compatibility plugin. Full live gameplay on V32 has not yet been confirmed.

## V29–V31

- Improved material evidence, shader and texture-reference recovery, dependency integrity, and mixed-assembly previews.
- Added local server discovery through Windows shortcuts and actual nearby server DLLs, plus improved single-file manifest handling.
- Preserved earlier audio, animation, ADS, optic, item category, quest, preview and backup capabilities.

## V28

- Identifies legacy controllers with an empty Base Layer and a populated Hands layer.
- Corrects the shared native idle-state query for ADS and bipod deployment only on the verified SPT 5.0 build and matching legacy controllers. Preserves original state names, clips, restrictions, and layer order.
- Retains the earlier material/shader, optic, orientation, audio, quest and metadata repairs.
- My launcher compiled and installed successfully, discovering 173 verified legacy Hands controllers. I confirmed the reported EVOLYS issue was fixed in game.
- Detection is not proof that all 173 controllers or every mod combination have been tested.

## V22–V27

- Added Epic's All In One compatibility, recognized quest migration, material recovery, and installed-stock category discovery.
- Corrected the V26 client build errors in V27.

## V21

- Added a local stock-template category migration for eligible legacy machine-gun definitions, using the installed database rather than hardcoded replacement category IDs.
- Kept the V20 discrete optic migration and the earlier preview/orientation repairs.
- Reuses the V20 asset scan cache when fingerprints match.
- Preserves other item-definition properties during supported category migration, with staged installation and backups.
- Static validation: category migration tested using the EVOLYS definition and a synthetic stock reference; not a live game test.
- **Historical issue (fixed in V28):** both EVOLYS variants still failed ADS after V21. See [issue #1](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/1).

## V20

- Added local structural migration for supported legacy discrete optic schemas and corresponding lens shader references.
- WTT SUSAT was confirmed working in my subsequent play test.

## V19

- Improved trader, inventory, and gunsmith preview fitting and orientation using observed model/sprite geometry.
- My testing showed improvement, although not every model or rotation was confirmed.

## Earlier builds

- Introduced one-launcher repair, asset dependency checks, shader migration, original sound repairs, animation diagnostics and repairs, item preview support, quest migration, compatibility metadata, and backups.
- See the detailed [launcher history](patcher/README.txt) and [test results](patcher/TEST-RESULTS.txt) for version-specific details and limitations.
