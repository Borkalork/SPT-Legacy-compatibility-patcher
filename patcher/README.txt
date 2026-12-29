SPT 5.0 COMPATIBILITY PATCHER — V44 BETA 2
=================================
Windows 64-bit. Local WTT-style mod compatibility assistant.
Not an official SPT or TCF product.

ONE LAUNCHER — ONE REPAIR BUTTON
--------------------------------
1. Double-click SPT-Legacy-Patcher-V44-Beta2.exe. The source ZIP is optional.
2. The portable launcher reuses the private environment as available.
   For the source ZIP, extract outside installed mods and run START-PATCHER.cmd.
   First-time dependencies may require internet and the Microsoft .NET 10 SDK.
3. The launcher detects your SPT installation. If it does not, Browse
   to the folder containing SPT_Runtime (or SPT_Runtime itself).
4. Close Tarkov, SPT server and TCF. Click Repair & install all and
   confirm once.
5. The launcher checks every detected supported installed mod, repairs
   and installs supported changes, then builds the material / preview client plugin.
6. Launch SPT normally. Test semi-auto, full-auto, burst (where supported),
   ADS, inspections, trader and gunsmith weapon previews.
   Inspect the previously pink items and search BepInEx/LogOutput.log
   for MATERIAL REPAIRED, MATERIAL CHECKED, and MATERIAL REVIEW.

Every repair stage runs together. No mod selection or separate quest,
audio, animation or icon launcher is required. The mod list is
informational. Add folder is optional for an extracted extra asset mod.


V44 BETA 2 — LEGACY MOD COMPATIBILITY EXPANSION
This project puts players first. Users should have a practical way to
maintain a local installation while waiting for an official update.
V44 operates on original mods supplied by the user; it does not provide
or redistribute those mods. Official compatible updates are encouraged.

Verified static server API and metadata conversion against the official
SPT 5.0.1 and WTT CommonLib 4.0.0 assemblies for Barrett MRAD, Eco WW2,
Franchi SPAS-12, Russian SF, WTT Legends, WTT CAG, and WTT Armory.
CAG 1.2.0 uses the installed SPT 5.0.1 native item database and
CommonLib 4.0, with its obsolete Content Backport metadata entry removed
only when native references and the exact dependency initializer are verified.
No Content Backport download or installation is required for this route.
Existing Backport installations are not removed or modified by this check;
JSONC definitions participate in the duplicate-item scan. Client DLLs
are never rewritten. Full in-game compatibility remains unverified.
Use scan first, review reports, keep backups, and report reproducible
bugs via the project's GitHub Issues page.

V43 — SIGNED RP46 VISUAL FRAME / ICON CAPTURE ISOLATION
------------------------------------------------------
V42 compiled successfully on the user's actual SPT client (0 errors).
The Ultimax 100 gunsmith position was confirmed fixed. The RP46 was
identified correctly in the V42 log, but its icon used an unsigned roll
and its live geometry/rig direction did not agree. Its supplied bundle
has a unique same-name elongated visible mesh with verified local +Z
forward and +Y upright; V43 validates that exact physical leaf at runtime
and uses both signed axes for disposable preview clones. No generic
180-degree flip, no changes to Ultimax or weapon gameplay.

V42 also modified the shared native render camera while fitting its two
newly recognized icons. V43 saves/restores camera and root capture state
at the next native setup, including setup for unrelated items. Only
unchanged patcher-applied values are restored. This addresses a potential
cause of subsequent off-center or blank trader/attachment icons; the
screenshots do not prove the cause. All non-legacy weapon item hashes
receive one stable new cache namespace to regenerate potentially
contaminated images; existing files are not deleted, and all confirmed
legacy weapon hashes (including Ultimax) are retained except RP46.
The first trader visit may be slower while native icons regenerate.

The existing static asset cache and all previous shader, material, ADS,
audio and compatibility repair stages are unchanged. Test RP46 in the
inventory, trader and gunsmith, then verify Ultimax and stock/attachment
icons. New client compilation and actual game validation still required.

V42 — DUPLICATE FULL-MODEL IDENTITY REPAIR
------------------------------------------
The V41 client compiled and the user confirmed high-quality trader
previews and corrected orientations for other weapons. The supplied
RP-46 and Ultimax assets revealed that each has two transforms with
the same case-insensitive name: one complete rig and one nested mesh.
The old lookup discarded both as ambiguous. V42 preserves the exact
container/model verification and resolves a duplicated name only when
exactly one match has a direct Weapon_root, a unique chamber marker
below it, and real mesh components. Multiple full rigs remain ambiguous.
The lookup also recognizes a verified inactive preview clone.

The same structural rule applies to arbitrary legacy models. Only the
two verified affected pairs and newly scanned collision identities
receive a new custom icon cache salt. V41's other cached icons and
all asset repair stages are retained. No original assets distributed;
the user-provided attachments were examined but not changed.

V42 requires new client compilation and live testing. Static inspection
does not establish correct final gunsmith position or icon orientation.

V41 — SIGNED NATIVE ICON REFERENCES / V40 REGRESSION
---------------------------------------------------
The user's V40 client build succeeded (zero errors). The runtime log
showed 147 unavailable native icon geometry measurements and no successful
ones. It also showed two unnecessary DP28 180-degree flips: the pan
magazine was mistaken for a downward appendage. V41 removes that rule.

Only the verified, uniquely identified custom preview model may produce
an icon reference. The final native icon scene first tries enabled
renderer geometry, then reads local mesh bounds of the exact pooled
model branch, including inactive renderers without enabling them or
changing layers. The signed front/top rig must agree with the projected
mesh before a reference is recorded. Icon alpha occupancy is compared
with both orientations of the same-model projection; an ambiguous,
poor match or missing reference cannot authorize a 180-degree flip.
An unsigned vertical icon can still receive the shortest roll, which
does NOT verify which end is up. A later reference allows grid artwork
to be reevaluated. New custom icon cache hash; stock icons untouched.

No weapon-name exception list, no modification to original game assets,
no original game files distributed. Actual local client compilation
and final in-game verification are required. The previous runtime
material and ADS repairs remain unchanged.

V40 — REMAINING WEAPON PREVIEW AND CLEAR MAGAZINE REPAIRS
--------------------------------------------------------
V39's user runtime log showed unsigned silhouette corrections could leave
some weapons inverted; the Ultimax displayed in the grid but never reached
the final gunsmith geometry repair. V40 adds a signed receiver/body-ridge
cue for inversion detection, preserving ambiguous silhouettes rather than
forcing unverified 180-degree flips. Verified custom model identity can
survive renamed preview wrappers; the preview retries until its model and
camera are available. Native icon camera callbacks now capture eligible
geometry and prefer LOD0 before final icon fallback. The fallback cannot
recover texture detail absent from the original source.

A damaged, positively identified clear magazine shell (including the
reported CZ Scorpion magazine) can use a cloned Standard transparent
material. Original texture and usable opacity are retained where available;
otherwise the replacement opacity is approximate. Optics, particles,
reticles and unrelated translucent materials are excluded. Original
shared materials and game assets are not overwritten by this fallback.

The existing asset-cache revision, backups, conflict checks, runtime ADS
and shader migrations remain in place. V40 does not contain original
Tarkov or other creators' assets. A successful static check is not live
validation; test in inventory, trader, gunsmith and ADS.

V39 — SINGLE WINDOWS EXECUTABLE AND CLIENT BUILD FIX
-----------------------------------------------------
Double-click SPT-Legacy-Patcher-V39.exe. It extracts a private Windows
64-bit CPython 3.12 runtime, Tcl/Tk and Python dependencies into your
LocalAppData SPT-WTT-Patcher portable folder and starts the existing UI.
No separate Python installation, command script, or manual extraction is
required. Existing mods, reports, backups and preferences stay in place.
The executable is unsigned; test privately before public distribution.
The .NET 10 SDK still compiles the runtime plugin against your local SPT.
For UnityPy's upstream FMOD dependency, a matching previously installed
DLL is reused or the launcher asks to retrieve the pinned toolkit wheel
from PyPI. The proprietary DLL is not redistributed in the executable.
The new Client build log button opens the previous completed batch's
RUNTIME-PREVIEW/BUILD.txt directly, when the log exists.
Fix V38 compilation error CS0136: rename the conflicting inner loop
variable. All V38 preview geometry logic and prior repairs are preserved.
V39 is a compile/packaging revision, not a new visual compatibility claim.
The source archive also includes START-PATCHER.cmd as a fallback.

V38 — BLANKET WEAPON PREVIEW ORIENTATION / STOCK AXES
-----------------------------------------------------
V37 could report correct rig-marker directions while the actual rendered
weapon was still vertical, offset or upside down. V38 checks the actual
camera-projected geometry of the verified custom model, including fitted
stock-like orientation and final render bounds. It does not use a list of
the guns reported in screenshots.

- Detects the stock Unity 6 full/simple models stored as separate roots
  through the exact WeaponPrefab references. Six stock reference rifles
  supplied for testing agree: model forward approximately +Z, top +Y.
  The launcher reads the user's local stock reference, not a bundled asset.
- Selects the verified active preview object based on camera visibility,
  cross-checks rig and renderer axes, and always performs the geometric
  fallback even if the marker stage said the pose was correct.
- Normalizes clearly vertical elongated preview geometry even when muzzle
  direction is ambiguous; distinguishes proven sign from unsigned roll.
  Prefers an isolated model child where possible, leaving native rotator
  parent axes intact. Original child transform is restored after use.
- Checks final native icon scene before capture, refreshes custom icon
  hashes, and uses a generic silhouette fallback for trader and inventory
  icons. A 180-degree sprite rotation requires concordant visual cues.
  No live grid item position, stock asset, or actual weapon rig is changed.
- Forces available preview LOD0 locally and excludes other forced LOD
  representations from geometry measurements. A native simple model with
  no high-detail mesh cannot be made more detailed by upscaling an icon.
- Preserves the V37 optic/audio/shader/quest repairs and all backups.

Test this build in-game before publishing. Check weapon builds, trader
and inventory icons, inspect/rotate, and in-raid ADS. Search LogOutput.log
for V38 stock weapon reference frame, V38 mesh/rig mismatch, REPAIRED V38
final-frame mesh and REVIEW V38. The previous native rotation may still
need further runtime tuning when a preview exposes only a detached root,
unrecognized geometry, or an ambiguous silhouette. No full compatibility
claim is made until tested in-game.

V37 — CONTENT-BASED OPTICS, STOCK PREVIEW AXES AND DETAIL
---------------------------------------------------------
The launcher now examines every declared Epic AIO bundle, independent of
its directory or filename. It distinguishes legacy fixed/discrete scope
graphs, hybrid magnifier/collimator graphs, standalone collimators and
already-current optic graphs. Verified single- and multi-mode discrete
schematics share one migration. Magnifier graphs take priority over
ordinary scope repair to avoid confusing red-dot glass with magnifier
glass. Standalone collimator migration checks the original mesh/material
binding before removing obsolete script fields. Recognized independent
shader remaps remain available even without a full component migration.
The existing general WTT-style pipeline uses the same rules. Unknown
variable zoom, special thermal/NV and ambiguous graphs are still REVIEW,
not replaced with guessed stock cameras or reticles.

Preview improvements:
- Collect verified custom weapon model targets from Epic's manifest and
  current Unity 6 bundles as well as legacy WTT-style bundles.
- Measure the forward/top axes of installed stock AKM and HK416 weapon
  containers, when their exact rig schema and consensus can be verified.
  Match a verified disposable preview model child to the stock container
  axes when all visible renderers belong to that child. Keep native
  drag controls; restore the temporary child rotation when released.
- Check both forward and upright directions on the final visible trader/
  inspection/gunsmith frame, including horizontal but upside-down guns.
  Use screen-space correction when a stock local frame cannot be proven.
- Force highest available LOD on verified preview LOD groups only, and
  restore automatic LOD afterwards. Retain native simple-model selection
  if activating another model cannot be safely verified.
- Rebuild custom icon cache keys and use alpha-aware filtered resampling
  for rotated fallback sprites instead of nearest-neighbor reconstruction.

No original model LOD, gameplay rig, item-slot orientation or global
graphics setting is changed. For genuinely low-poly source models or
native simple meshes without LOD groups, V37 cannot generate missing
geometry. Native local-axis alignment depends on the stock frame and
verified preview hierarchy. The runtime plugin must compile and be tested
on the user's installed SPT 5.0.x client. See BepInEx/LogOutput.log for
V37 PREVIEW LOD0, V37 NATIVE PREVIEW FRAME and REVIEW V37 entries.

V36 — FIXED-POWER OPTICS / ACOG WHITE ADS
----------------------------------------
The latest supplied client log reports missing OpticSettings in
OpticSight.Awake on legacy fixed-power scopes, including ACOG variants.
V35's magnifier repair did not process Epic AIO's mods/scopes directory.

V36 now checks declared Epic AIO scope bundles for the verified single-mode
legacy component graph. It uses the installed current-game TA01 ACOG
schema and native OpticLens shader (verified discrete ELCAN fallback),
converts legacy camera/effect components to OpticSettings, reconnects the
original optic to that component, and remaps verified legacy reticle and
back-lens shaders. Original FOV, clip planes, reticle, effects, meshes,
material properties and texture data are retained. The local stock CAB
dependency and SPT manifest dependency are both recorded.

All 16 unique supplied TA01, TA44 and TA31 variants passed structural
validation and produced no further changes when reprocessed. V35's
nine verified magnifier repairs remain supported. Unsupported optic
graphs, thermal/special optics and missing stock references are left
unchanged rather than guessed. The original TA01 variants share a mesh
renderer with two material slots; these are flagged for in-game glass
fade and body visibility review, not forcibly split or reordered.
Some custom material references remain unverified. White ADS recovery
has not been confirmed in a running game.

Run Repair & install all, then test TA01 black/tan, TA44, TA31 and the
previously repaired magnifiers in ADS. Report any remaining white view,
body fade, reticle or optic mode issue with the live client log.
No third-party mod or game files are distributed with V36.

V35 — SHARED MAGNIFIER CAMERA / GLASS MIGRATION
------------------------------------------------
The supplied live client log identifies the actual Epic AIO combinations
as legacy magnifiers. It repeatedly reports missing ScopeData,
ScopeCameraData and ScopeEffectsData and OpticSight.Awake reporting
"OpticSettings component is null" even when material recovery reports
success. This is not just a texture problem.

All nine supplied EXPS3, UH-1, ROMEO8T, Leupold LCO and T-1 combos
have the same single magnified mode / single collimator mode graph.
The four separate physical FrontLens/RearLens meshes in the two modes
also share the same opaque material as the magnifier body.

V35 reads your installed Unity 6 HHS-1 stock optic to validate the
current OpticSettings, OpticSight, CollimatorSight and ScopePrefabCache
schemas. It transfers original camera FOV/clip planes/effects,
reticle and aim-transform references, and mode links. The verified
two obsolete camera/effect components are removed from the live
object and preload tables. Existing original reticle textures, model
meshes, transform data and material saved properties are preserved.

Only the four verified physical lens renderer slots are rebound to
the glass material in your locally installed stock G33/HHS-1 bundle.
The actual original opaque body material is retained on the body.
Adds the precise stock HHS-1 and shader manifest dependencies when
needed; no original stock or mod bundle bytes are distributed.
Glass appearance may differ; this candidate needs a live test.
The untouched original shader fallback and base remap code remains
active, including the original audio and preview repair stages.

The same one-button Repair & install all action now includes a narrow
Epic AIO magnifier stage. It reads the existing bundles.json and only
recognized bundles/mods/magnifiers entries, stages actual supported
bundle changes with the matching manifest dependency, and retains
verified original backups for Restore backup. The server-only check
does not rewrite assets. Other Epic assets and its original client
plugin are not rewritten by this profile. Other WTT-shaped mods can
use the same graph repair if their local layout matches.

94 automated tests passed. All nine supplied real legacy bundles
passed structural migration, original material/texture/mesh/transform
integrity checks, and repeat-run idempotence. Manifest and backup tests
used a synthetic manifest because the actual Epic bundles.json was
not supplied. Neither Windows/Unity gameplay nor the newly installed
stock dependency resolution has been tested in a live game.
The remaining Holosun thermal reflex and HS/CS pink material defects
are separate issues; their original bundles were not supplied here.

Test by switching through both optic modes and ADS in raid; confirm
stock optics are unaffected. The batch per-mod report should contain
MAGNIFIER GRAPH VERIFIED for each eligible optic. If the magnifier
still fails, send the new report and BepInEx LogOutput.log. If the
Epic manifest layout is unrecognized, no magnifier changes are made.

V34 — EOTECH / G33 OPTIC SHADER FIX
---------------------------------
The supplied game log showed Hidden/InternalErrorShader on optical
glass, magnifier and reticle slots. The existing runtime plugin
restored most opaque bodies and mounts but intentionally rejected
unverified special materials.

Stock Unity 6 EXPS3, XPS3 and HHS-1 bundles supplied by the user
confirm separate material roles:
  Custom/OpticGlass       = holographic glass / compatible old glass
  CW FX/Collimator        = holographic reticle
  CW FX/OpticSight        = magnified reticle
  CW FX/OpticLens         = current magnifier glass
  CW FX/BackLens          = rear-lens material
The current G33 lens has _EnvTex, _MainColor, _FresnelColor,
_FresnelPower and _SwitchToSight. Earlier runtime code incorrectly
required obsolete _FresPow and _SpecPower properties on that shader.

V34 compares original typed saved material properties with these
verified roles. Unknown stale base-game shader pointers are repaired
only when ALL materials sharing the pointer match the same unique
profile and the destination shader identity is in the actual local
SPT shader catalog. Exact pre-existing pointer remaps still take
precedence. The separate discrete optic migration remains untouched.
The runtime stage also uses typed evidence for broken materials.
Legacy lens materials with the complete older glass layout can use
the verified Custom/OpticGlass equivalent rather than an unrelated
opaque shader or a modern lens with missing native fields. Native
G33 lens validation now uses the actual Unity 6 properties. Original
reticle textures are required for reticle repair. Valid shaders are
left alone. No source textures, models, reticles or stock bundle bytes
are included in the patcher.

V34 refreshes the targeted icon cache once by changing the runtime
material icon hash salt. The static asset cache is also invalidated
once. New logs include OPTIC SCHEMA VERIFIED and detailed reasons for
any unsupported optical material. No blanket alpha or transparency
overrides, mesh hiding, or modifications to working optics.

87 automated tests passed. 26 stock reference material instances
matched the correct four role profiles. A synthetic stale shader
pointer in a supplied legacy SUSAT bundle was fixed and retested with
zero second-pass edits; six materials and nine texture objects were
preserved. Actual affected mod bundles and live Windows gameplay
were not available to test (including Reticle Surrogate and MARS).
If a pink optic remains, send its original mod bundle, bundles.json,
and fresh BepInEx LogOutput.log.

V33 — REPEAT-SAFE AUDIO AND METADATA DISCOVERY
---------------------------------------------
The V32 batch report on SPT 5.0.1 verified 5/5 target assemblies
and reported 2,511 unique recognized item IDs, no conflicts, 11
Armory sound clips converted, and a blocked Denmarino.MP5K DLL.

- Audio: earlier versions could re-cut their own generated PCM.
  V33 preserves exact patcher-generated recordings and separately
  reports how many were preserved. New source clips can still be
  converted with the existing individual waveform checks. Suspicious
  previous conversions are flagged; compare with the original backup
  instead of repeatedly adding or cutting a tail.
- Server metadata: in addition to the original ModMetadata layout,
  V33 recognizes a uniquely named concrete metadata subclass if
  its fully qualified base type is found in an actual verified SPT
  target assembly. The original signature checks, version checks,
  GUID rules, and fail-closed installation guard remain active.
  The MP5K DLL itself was not available for testing. If it still
  fails, send its REPORT.txt and your original DLL for diagnosis.
- Reports: separate rejected integrity edits, bundles flagged only
  for a preserved custom icon camera, and all other review bundles.
  Count late dependency warnings as well. Review flags and unresolved
  references are not confirmed in-game defects. Existing icon artwork
  and the runtime material, shader, ADS, trader and gunsmith repairs
  are preserved. No speculative animation or texture IDs are mapped.
- The first V33 scan invalidates V32's asset scan cache; later scans
  can reuse results for unchanged inputs.

73 automated tests passed, including all 59 previous tests. No
Windows SPT installation or live game test was available for V33.
Use a fresh extraction and the existing Repair & install all button.

V32 — SPT 5.0.1 TRUE NORTH / ARMORY / EPIC AIO STARTUP FIX
----------------------------------------------------------
The supplied V31 report found the actual SPT.Server shortcut and all
four server DLL files but rejected each because they were AssemblyVersion
5.0.1.0 instead of the old hardcoded 5.0.0.0. Only CommonLib was accepted.
This caused the server DLL conversion to stop before writing files,
leaving the old 4.x and CommonLib 3.x requirements in the installed mods.

V32 accepts actual installed SPT 5.0.x assemblies and CommonLib 4.0.x.
It validates each referenced type/member against the actual installed
assembly and writes that assembly's exact version into the mod.
Already-patched 5.0.0 DLLs can also be retargeted to 5.0.1.
True North's 4.0.29 SptVersion becomes ~5.0.1 and its CommonLib requirement
becomes ~4.0.0 on the reported installation. The original True North
GUID and remaining dependencies (including .22 LR) are preserved.
Armory and Epic's AIO use the same detected server version; Epic's
special boolean-signature repair also accepts a verified 5.0.1 Core.
No blanket API bypass or disabling of mods. If an actual target API
is incompatible, the patcher still reports the exact missing signature.
The preflight displays the detected SPT release and all verified DLLs.

All V1–V29 active fixes remain integrated, as do V30's material
integrity checks and V31's shortcut detection. Use the same Repair &
install all button. No reinstall or separate launcher is required.
59 automated tests passed. The original local True North, Armory and
Epic DLLs passed conversion/reparse/idempotence tests with the real
CommonLib 4.0.0 and simulated matching SPT 5.0.1 API catalogs.
The actual Windows server DLL bytes and live launch were not available
here; the launcher validates those files locally before installing.

V31 — SPT SERVER SHORTCUT AND ASSEMBLY DISCOVERY FIX
-------------------------------------------------
The supplied V30 batch summary verifies only WTT-ServerCommonLib.
True North, WTT Armory and Epic AIO cannot be converted when their
actual SPT 5.0 server assemblies are not found. SPT's startup then
rejects their unmodified requirements for 4.x / CommonLib 3.x.
The supplied Explorer screenshot shows SPT.Server is a .lnk
shortcut in the game root, rather than an actual EXE file.

V31 automatically reads SPT.Server.lnk through Windows Shell
metadata (never executes the shortcut or its arguments) and scans
the real server target, nearby managed assemblies and working folder.
It searches both the detected SPT_Runtime directory and the game root,
plus known server subfolders. A saved runtime-directory setting no
longer hides the game-root shortcut. An explicit server path outside
the current installation stays isolated. The single-file executable
reader finds valid .NET bundle markers past the old 8 MiB limit.
These changes preserve all V30 texture/animation/optic/quest/etc.
repair stages and retain the V30 static asset cache.

Run START-PATCHER.cmd, then Repair & install all. The first result
is SPT server assembly discovery. The corresponding SERVER-DEPENDENCIES.txt
in the current BATCH folder lists resolved shortcuts, inspected server
files and exact verified assembly identities. If needed, Advanced
settings also allows the SPT.Server shortcut, actual server EXE,
assembly DLL or its directory as the manual path.

The actual True North original DLL reproduced the same CommonLib-only
failure locally. The API safety check remains intact, not bypassed;
the correct local SPT 5.0 assembly still must verify the requested
types/members before conversion. Windows shortcut resolution and
the user's actual server launch have not been tested on this host.
52 automated tests passed (including 8 added discovery tests).

V30 — CONSOLIDATED V1–V29 / MATERIAL AND DEPENDENCY INTEGRITY
-------------------------------------------------------------
V31 retains every active repair module from V1–V30.
The earlier failed workarounds (forced ADS flags and heuristic PNG
rotation) remain superseded by the later verified native approaches.

* A final guard checks rebuilt CABs against their original versions:
  original material properties, serialized texture objects, streamed
  texture bytes, CAB identity/order, and allowed destination shaders.
  If the guard rejects a bundle, the original bundle is retained and
  the attempted edits and newly requested dependencies are discarded.
* A texture-reference audit checks actual typed saved-map PPtrs, not
  guessed material names. Exact unique intra-pack CAB/PID ownership can
  restore a missing manifest dependency; ambiguous/cyclic owners and
  unknown external stock assets are never guessed.
* Epic AIO remains a server/quest-only WRITE profile. Its assets are
  now read locally for additional material evidence and diagnostics,
  never rewritten by that profile.
* Runtime recovery recognizes previously verified roots on subsequent
  preview passes, refreshes only affected icon hashes, logs defective
  material slots, and refuses opaque substitution for verified special
  shaders. Working shaders and original shared materials are retained.
* A server folder/EXE override no longer changes the install's detected
  runtime directory. An explicit EXE also checks adjacent expected
  assembly DLLs. An unresolved API still blocks that mod and its exact
  incompatibility is printed in the batch report, not bypassed.
* Duplicate bundle keys across installed mods are reported with content
  SHA-256 (different/missing vs byte-identical), never deleted.
* New V30 cache; first run performs a fresh scan. Original backup and
  one-click workflow remain unchanged.

V30 is a locally tested candidate. Real legacy bundles and the full
Python suite were tested here; Unity gameplay and local Windows C#
compilation were not. Missing source textures or unsupported shaders
cannot be fabricated. The previous plugin is retained if compilation
fails. See TEST-RESULTS.txt and VERSION-AUDIT.txt.

V29 — MATERIAL RECOVERY / MIXED ASSEMBLIES
-------------------------------------------------
V28's working legacy Hands layer, ADS, bipod, audio, quest, server,
preview and installation logic are retained. V29 adds:
- Original material names and verified local stock shader identities
  collected during the existing bundle scan, including exact legacy lens,
  optic reticle and back-lens layouts when recognized.
- Recovery of broken materials using their proven shader identity first.
  No opaque replacement for unknown special/transparent materials.
- Item-tree coverage for custom attachments on otherwise vanilla weapons;
  recovered original material identities are recognized in later previews.
- Final scene/factory passes and versioned affected-assembly icon hashes.
- Backup and installation in the same one-click ALL workflow.
The first V29 run rebuilds the static asset cache once to collect evidence.
Supported legacy assets only; missing textures, unknown shader variants and
unavailable native shaders remain REVIEW. No game assets are distributed.
V29 is a test build: verify icons AND the actual 3D model in game. The
client DLL is compiled locally; this package has not been live-tested.
Do not remove CommonLib or run separate repair tools merely to upgrade from V28. Close the game/server first.

V28 — LEGACY HANDS LAYER COMPATIBILITY (ADS AND BIPOD)
====================================================
The supplied SPT 5.0 GameAssembly.dll confirms both Idling.SetAiming
and FirearmController.ToggleBipod depend on FirearmsAnimator.IsIdling.
That routine checks current animation-state names at layer 0.
Both supplied EVOLYS original controllers have an empty Base Layer
at 0 and a valid Hands.IDLE state at layer 1.

The scanner now identifies that exact layout in uniquely associated
mod weapon controllers, and includes it in the client target list.
The independent client plugin checks the installed GameAssembly SHA-256
and exact native method identities, verifies the live mod prefab/controller,
and redirects only IsIdling's original CurrentStateNameIs layer-0 query
to layer 1. The game still evaluates the original state names, return values,
movement, malfunction, overlap, bipod attachment and operation restrictions.
No weapon stats, animation clips, layer order, base-game files or third-party
plugin code are changed. Nonmatching builds or layouts are preserved.

BepInEx LogOutput.log shows HANDS-GATE VERIFIED, REDIRECT, STATE, IDLE
and BIPOD results. The previous category, shader, orientation, audio,
optic, quest and other fixes remain in Repair & install all.
This is a source-level and real-asset validated candidate, not a live
Windows/Unity gameplay test. Actual bipod animation/event behavior
may require further verification after the native idle gate passes.

V27 — CLIENT BUILD HOTFIX
-------------------------
The user's actual V26 compiler reported CS0012 for the unrelated
IBitStream MongoID constructor overload and CS0117 for the unavailable
Paths.ConfigPath API. V27 resolves MongoID(string) by exact reflection
and optionally references the locally installed BitPacking.dll if
present. The runtime reference path is derived from the verified
Assembly-CSharp.dll interop parent (BepInEx/config), not from the
unavailable BepInEx property. No game assets or native aiming state
are modified by these changes.

All V26 category discovery and V25 material recovery remain in the same
one-click launcher. The runtime plugin is still built on the user's
machine and the previous working plugin is kept if compilation fails.
Actual Windows build and live ADS verification remain pending.

V26 — EVOLYS CATEGORY DISCOVERY AND ADS VERIFICATION
----------------------------------------------------
The user's V25 texture recovery works; both EVOLYS variants still
reject ADS. The earlier actual comparison logs show EVOLYS loaded
as MachineGunTemplate and the working vanilla M60 loaded as
LmgTemplate. Both guns have valid aim transforms and the native
aiming input reaches Idling.SetAiming. The native belt-gun check
also inspects the weapon's class. This is a category/creation
compatibility problem to investigate, not a reason to force ADS.

V26 extends the V21 category repair to discover relocated stock
database files, validate the exact reference M60 prefab if the
stock category label differs, and report unresolved category
candidates prominently. It changes only the old parentId for
exact clone definitions with a verified category and mod manifest.

If no verified local stock database is readable, V26's independent
client plugin reads the ONE stock M60 template from the game's
loaded registry, recording its actual LmgTemplate parent, stock
prefab, and local interop fingerprint into BepInEx/config.
It never changes any gameplay state or exports the stock database.
If the registry hook cannot read the template, equip the vanilla
M60 once and tap ADS; its existing comparison hook captures it.
Close SPT and run the SAME Repair & install all button again.
The launcher validates that reference against the current client
assembly before using it. Conflicting references prevent changes.

Watch SUMMARY.txt for "2 weapon categories" (or the unresolved
category count) and the client log for CATEGORY VERIFIED and the
new templateParent/weaponRuntimeType values. If both EVOLYS are
already categorized as LmgTemplate yet still cannot aim, submit
the updated log: this repair does not bypass native restrictions
or promise to fix every alternative failure.

All V25 runtime material/shader code and existing preview, audio,
animation, quest and server stages are retained. The source and
actual EVOLYS JSON migration were tested offline; no Windows
Unity run or live V26 ADS result verified here.

V25 — MULTI-PACK MATERIAL / SHADER RECOVERY
---------------------------------------------
The latest actual client log confirms Epic and WTT assets are loading.
The actual prior WTT-Armory report shows legacy Epic shader names
without unique Unity 6 replacements. Bright magenta models generally
indicate a shader failure, not a missing texture file.

The same one-click repair now adds a runtime material recovery stage to
the existing independent client plugin. Data-only manifest keys and
item definitions identify mod assets, including Epic. Native item
factory/pool and icon/preview hooks use exact SPT 5.0 method signatures
verified against the supplied client metadata. Working shaders remain
untouched. When an unsupported/error shader is detected on a mod item,
the plugin tries a supported stock opaque shader on a runtime copy
only if the original albedo can be recovered, retaining compatible
original normal and metallic maps. Transparent, optical, emissive,
cutout and ambiguous masked materials are deliberately left for review.
Visual appearance may differ from the original custom shader.
The new per-mod icon hash refreshes relevant previously cached icons.
No original bundles or third-party client DLLs are modified by this
runtime stage. Existing server, quest, animation, audio, preview and
ADS repairs remain in the same launcher.

Actual shader fallback names and factory method signatures verified
from the supplied SPT files; static tests only. The client DLL builds
on the user's machine against the local API; live recovery is not
verified here. If an item remains pink, the MATERIAL log lines identify
why or whether the hook recognized a failed shader.

V24 — EPIC AIO QUEST SCHEMA MIGRATION
-------------------------------------
V23 successfully installed Epic's server DLL on the user's PC.
The next actual server error was deserialization of BadgerQuests.json,
which omitted required failMessageText, note, declinePlayerMessage,
and changeQuestMessageText fields.

V24 adds only missing quest-schema fields in recognized Epic
db/CustomQuests/<trader>/Quests JSON definitions. It uses quest-ID
localization keys, the pattern verified in all 866 quests of the user's
SPT 5.0 reference, plus the six previously verified EFT schema defaults.
The actual supplied BadgerQuests.json contains five quest definitions;
four need a total of 24 added fields. Existing values, objectives,
rewards, translations, item IDs and original mod identity are preserved.
If a localization entry is missing, the key may appear as text.

A single staged transaction handles the server DLL (only when needed)
and the quest files. All originals are backed up and registered for
Restore. A previously repaired DLL is not rewritten unnecessarily.
An invalid layout or failed dependency check prevents installation.
The Epic quest-only advanced mode also supports this schema.

Actual Badger JSON migration, install/restore in a temporary directory,
and all 20 automated tests passed. Live server and game asset validation
remain pending. Epic bundles, client plugins, and save profiles are not
altered by this profile.

V23 — EPIC AIO SERVER BOOLEAN API MIGRATION
------------------------------------------
The real V22 installation report identified only three incompatible
SPT Core member references: Slot.Required, TemplateItemProperties.
CanSellOnRagfair, and TemplateItemProperties.ExaminedByDefault.
The uploaded Epic 5.0.5 DLL uses Nullable<bool> for all three.

V23 recognizes the exact original DLL fingerprint and checks the
actual installed Core assembly for the corresponding bool members.
It preserves the false values of the two setters, and preserves the
optional-slot test: null paths are false and a present non-required
slot is true. This is a narrow IL and metadata compatibility change,
not a version-only dependency override. It verifies all changed
references, call sites, branch targets, and unchanged method sizes.
The normal strict target API validation is then run again on the
migrated DLL before it can be staged and installed.

If the current installed Core does not expose all three expected
bool signatures, or the original DLL differs and still fails API
checks, the patcher refuses to install it and writes a report.
This is tested against the actual old DLL with simulated target API
signatures; live SPT 5.0 target checks are performed on your PC.

No changes to Epic assets, client DLLs or saved profiles. Other
WTT-style repairs and the existing backup/restore flow are retained.

V22 — EXPERIMENTAL EPIC'S ALL IN ONE SERVER SUPPORT
--------------------------------------------------
Automatically recognizes EpicsAIO.dll (or the extracted Epic AIO
folder), preserves its original GUID, and checks all used SPT and
CommonLib assembly references against the actual installed target
assemblies. It does not force old dependencies to load. The supplied
5.0.5 DLL declares SPT ~4.1.0, CommonLib ~3.0.4. The intended
validated metadata updates are ~5.0.0 and ~4.0.0 respectively.

The actual supplied Epic DLL's CommonLib references were checked
against the actual 4.0.0 CommonLib: all eight types and 14 members
matched. Actual SPT 5.0 server assemblies are needed for remaining
API checks. If any target/ref is missing or unverified, no replacement
is made. Server compatibility is not an in-game success guarantee.

One-button repair of an installed Epic mod stages and verifies only
its server DLL, saves an original DLL backup, and registers that backup
for Restore. No multi-GB copy required. External folders and the CLI
stage a DLL in the report directory rather than installing it.
Epic's licensed assets and separate client shader component remain
untouched. This profile does NOT repair Epic's shaders, sounds,
animations, icons or ADS, and does not guarantee TCF recognition.
The other WTT-style repair stages are retained as before.

V21 — VERIFIED STOCK CATEGORY MIGRATION FOR LEGACY MACHINE GUNS
---------------------------------------------------------------
The user's V20 log identifies the native Idling.SetAiming rejection:
both the stock comparison and legacy EVOLYS have the same aim mode,
reload mode, belt classification and standing state. The stock M60
uses LmgTemplate and ADS succeeds; the EVOLYS uses MachineGunTemplate
and ADS is rejected. The mod explicitly overrides the stock clone's
parent with the older machine-gun category.

The SPT 5.0 item categories split into LMG and SAW. V21 reads the
local stock templates/items.json, verifies the stock M60 and the
category node, and detects old machine-gun-category definitions whose
exact stock clone is now LMG or SAW. It changes only parentId to the
clone's actual new parent. Both EVOLYS variants qualify. The same
pass applies to other matching mods automatically; it skips unknown
or conflicting definitions and records the reason. The handbook
category, item IDs, stats, original sound, modes, reload settings,
ADS flags, animation and attachments are unchanged. No game gates
are overridden and the stock database is read-only.

This is a targeted correction based on the live log, not a claim of
verified in-game ADS success. The real stock category ID is obtained
locally rather than embedded; the supplied EVOLYS JSON was tested
with a synthetic reference DB. Test both EVOLYS variants after
installation. Look for ITEM CATEGORY MIGRATION in the report and
LmgTemplate/aiming=True in the client log. If the launcher cannot
find the stock database, it reports REVIEW and leaves items unchanged.

The user confirmed the V20 SUSAT now works. All V20 optic repairs and
V19 orientation behavior are retained verbatim. V21 reuses the V20
asset scan cache when fingerprints match (the new pass is JSON only).

V20 — LEGACY DISCRETE OPTIC MIGRATION
--------------------------------------
The supplied original SUSAT bundle has two mode-specific ScopeData,
ScopeCameraData and ScopeEffectsData graphs (Unity 2019), while the
supplied current Elcan uses two OpticSettings components (Unity 6)
and an expanded OpticSight schema. SUSAT has an obsolete external
rear-lens shader ID, not present in the current base shader library.
V20 uses the actual local stock Elcan to build validated component
schemas and locate the correct current OpticLens shader. It migrates
the supported discrete graph as one unit, retaining the source
camera FOV, clip planes, enabled effects, lens/reticle transforms,
mode connections and material values. New Unity 6-only fields use
the verified local discrete-optic defaults. The obsolete camera
and effects component instances are removed from the GameObject,
object table and preload ranges, preserving script-type indices.
The new lens shader is referenced from the user's local stock
bundle via an explicit dependency. No stock game or mod assets
are included in the launcher ZIP or redistributed.

V20 auto-detects compatible legacy discrete scopes using the exact
verified old decorative lens shader/material signature. Specialized
thermal or night optics, unknown component graphs and ambiguous
materials are preserved for review. Only SUSAT's actual supplied
bundle has been structurally validated with the new migration;
this is not a universal scope compatibility guarantee.

Orientation and icon hash behavior from V19 were kept. At V20, ADS still
needed evidence: the user confirms vanilla M60 can aim while standing,
but both EVOLYS variants fail even without optics. V20's read-only
diagnostics compare stock M60 with EVOLYS and resolve the remaining
native gate symbols and actual weapon/template fields. No speculative
belt-weapon classification or aiming restriction override is made.
See TEST-RESULTS.txt for the actual static tests. No live Unity play
test or Windows SDK compilation was available.

V19 — FINAL LIVE PREVIEW AND PORTRAIT ARTWORK
----------------------------------------------------------
LogOutput(4).log confirms V18 actually repaired 18 distinct displayed
grid items and 31 sprites, but skipped portrait footprints. It also
reported corrected gunsmith axes for models still visibly vertical.
V19 measures the actual enabled, camera-visible mesh geometry in late
Unity frames after PositionGameObject, rather than declaring success
from an earlier rig-axis callback. A bounded watch stops after a stable
pose or manual rotation. It verifies projected mesh orientation and
framing before keeping a change, and limits it to exact legacy preview
instances. Specialized Arges previews remain excluded. If the new
driver cannot load, the earlier preview hooks remain available.

Portrait footprints now receive an independent visual-only fit:
horizontal sprites in a portrait source canvas can be refitted, and
the child image is rotated to follow the real inventory footprint.
Native grid placement, slot dimensions, fire modes and model assets
are not changed. If a view is pooled, its original presentation is
restored. Small placeholder images are excluded from grid correction.

V19 keeps the original one-button launcher and every prior repair
stage. It upgrades the independent runtime plugin to 1.6.0; its target
list and icon cache salt are refreshed. All changes are backed up.

ADS: no aim attempt appears in LogOutput(4).log. The prior evidence
locates the rejection within native Idling.SetAiming. V19 expands the
read-only diagnostic to name the relevant native gate fields and log
their actual values on an aim request. It does NOT force aiming,
bypass restrictions, or claim EVOLYS ADS is fixed. Test both variants
in raid and retain the latest LogOutput.log, especially the gate
layout and controller diagnostics. No Windows Unity execution was
available during development of this release.

V18 — DISPLAYED SPRITE CORRECTION AND ACTUAL ADS REJECTION
----------------------------------------------------------
The supplied V17 log confirms the client loaded 129 exact model pairs and
132 custom IDs. The native CaptureSpriteOfModel implementation is inlined:
the hook installed but did not run. SetupScene claimed a horizontal frame
even for several visibly vertical items. V18 no longer relies on that
inlined capture hook. It independently checks the final sprite actually
displayed by ItemView, including retry during the view's native Update,
and associates compact list views with exact GetItemIcon results.
A transparent, elongated vertical/diagonal standalone sprite in a wide
slot is rotated, centered and fitted as a NEW UI-only sprite when its
signed muzzle direction is sufficiently supported. The user-confirmed
muzzle-down models have explicit exact-model evidence. Other silhouettes
use a strong thin-end comparison; horizontal and ambiguous images are
preserved. An output alpha-axis check must pass before replacement.
No item slot rotation, placement, physical rig or original texture is
changed. Pooled grid views restore their prior appearance on native
refresh or disposal. Processing is cached and bounded.

The native preview repair now measures actual camera viewport projection
instead of relying exclusively on Transform.right/up; it accounts for
projection roll and scale and hooks final gunsmith ResetRotator. Actual
projected bounds must pass validation before a camera fit is accepted.
This is not a verified live rendering result: local Unity execution is
required. Atlases, ambiguous silhouettes, or unsupported UI paths may
still require additional evidence.

Both supplied EVOLYS definitions already have WithAnimatorAiming=false
and share the exact clone 65fb023261d5829b2d090755. The V17 log proves
the 7.62 variant fails while idle/ready/not malfunctioning, inside
Idling.SetAiming, while KACPDW succeeds through the same path. V18 stops
applying additional speculative procedural-aim overrides to other mods.
It preserves already installed values and maintains prior native aim-
bone discovery, animation reference repairs and original audio work.
The native ADS gate is NOT proven fixed. Expanded read-only traces log
the actual Idling original-run status, operation patch owners, bipod,
stationary, fold, one-off settings and inherited item-template flags.
A bounded diagnostic window from the already loaded 5.0 native aim
operation plus named relative addresses is written to the local
BepInEx log before the new detour, if safe to read. The log remains
private; share it only when asking for further debugging, not publicly.
No game-native memory writes, no bypass of legitimate ADS checks, no
forced aim state and no new weapon stats.

All original repair stages still run from the same Repair & install all
button. V18 builds the independent client plugin against the actual
local interop assemblies, backs up V13–V17 if present, and uses the
updated V18 scan cache. See TEST-RESULTS.txt for what was and was not
tested. V18 is a targeted repair attempt for the observed icon problems,
not a claim of absolute in-game compatibility.

V17 — HISTORICAL: NATIVE PROCEDURAL ADS MODE + FINAL ICON PRESENTATION
---------------------------------------------------------
The uploaded V16 live log proves ClickAim and ToggleAim reach SetAim(true)
and IsHandsReadyToAim returns true while the firearm is idle, with no
malfunction, inventory, blindfire or overlap flag. SetAim nevertheless
returns without changing IsAiming. The malfunction seen later was not
the initial cause. V16's renamed controller parameters did not fix ADS.

The supplied 5.0 client metadata explicitly defines the bool
WeaponTemplate.WithAnimatorAiming and Weapon.WithAnimatorAiming.
V17 checks for the exact dormant ADS group in a single legacy controller,
and requires an exact verified weapon prefab and a unique aim_camera
marker. For a matching WTT custom clone definition, it sets the
WithAnimatorAiming override to false if true or inherited, selecting
the native procedural aiming path. Existing false values, unrelated
items, invalid/ambiguous definitions and active animated ADS are left
unchanged. Original legacy controller parameters remain intact. If
V16 aliases were already applied, V17 verifies and restores those
four original parameter names and hashes, without changing any other
state or object bytes. Existing backups cover the template and bundle.
No durability, fire modes, malfunctions, input restriction or aim
state is forced. This is a better-targeted compatibility hypothesis,
not a live-verified fix; the actual EVOLYS JSON was requested but
not available for the static tests.

The V16 runtime log also shows the old preview-pose hooks reporting
horizontal/upright for several gun icons that the user reports wrong.
V17 checks the final native IconCreatorBase.SetupScene boundary before
sprite capture. The CaptureSpriteOfModel postfix audits the final
sprite alpha silhouette. For horizontal grid slots only, a verified
horizontal standalone sprite that's actually displayed with a nearly
90/180-degree wrong rotation can be realigned at ItemView presentation.
The adjustment is visual-only; pooled views restore their previous
pose before native updates. Vertical slots, square/ambiguous images,
unreadable or atlas sprites without a verified silhouette, and
unknown item IDs are not forcibly changed. The specialised Arges
client preview is preserved. V15's two-axis model preview repair remains
for trader and gunsmith. Final vertical bitmap failures, model
identification mismatches and unavailable pixel data are logged rather
than guessed; not every possible icon failure is proven fixed.

V17 replaces the V13–V16 managed client plugin, saves automatic backups,
and uses V17-SCAN-CACHE. New runtime traces include the actual native
WithAnimatorAiming flag, active scope index/count, AimingDevices count,
SetAim prefix owners/ran status and underlying operations. If aiming
remains blocked, the latest LogOutput.log and the ADS TEMPLATE entries
in the launcher report give more precise evidence. One button runs all
stages. No third-party client DLL or base-game file is modified.
The added C# has not been compiled or tested inside the game here.

V16 — HISTORICAL: LEGACY ANIMATED ADS CONTROLLERS + NATIVE REQUEST TRACE
---------------------------------------------------------
The live EVOLYS log confirms both guns already have a valid native
sight bone at index 0. V14's sight-list discovery recovered one entry
on the 5.56 variant, but the user still could not ADS.

Both actual EVOLYS container bundles declare AimingIn, AimingOut,
IsAimingFloat and PrevIsAimingFloatState without a single serialized
reference in any state, transition or blend tree. No AimReady event or
separate aim animation state was found in these controller assets.
An animation feature advertised without a working animation path may
cause the newer firearm controller to wait for a transition that never
finishes. V16 automatically checks the same exact pattern in every
supported legacy controller. It isolates the four dormant declarations
under new same-length names only if all four are verified unreferenced.
Original state machines, transitions, clips, defaults, sounds, aiming
bones, and every other object are kept. Aim_angle is left alone.
Controllers with actual aim states, parameter references, unresolved
state behaviours, or conflicting names are not changed. The new stage
is independent of the existing clip remapping pass. A successful static
edit appears as REPAIRED ADS CONTROLLER and an ADS-controller count in
the report. A second repair run is a no-op on already repaired bundles.

This is a targeted compatibility hypothesis, not yet an in-game verified
fix. The client now also logs actual native firearm-controller calls,
including ClickAim, ToggleAim, PressingAim, SetAim, IsHandsReadyToAim,
SetAimingInAnimator, OnAimReady and native IsAiming requests. No native
readiness checks, game restrictions or operation flags are bypassed.
The trace is scoped to verified legacy targets. Native signatures were
checked against the supplied 5.0 interop metadata, but compile/runtime
testing must occur on the installed Windows client.

V16 retains V15's two-axis trader/gunsmith preview work and every previous
repair stage. It replaces the managed V13/V14/V15 client plugin and uses
a new V16 scan cache. Run the same Repair & install all button.
After starting SPT, test both EVOLYS variants. If they still do not aim,
close the game and run this PowerShell command:

Select-String -Path "D:\New folder (2)\BepInEx\LogOutput.log" -Pattern 'V16 ADS controller diagnostics|ADS controller.*evolys|ADS input.*evolys|REVIEW ADS trace'

This collects only the relevant native trace, rather than repeating the
sight-list initialization lines. Use the launcher's existing Undo if a
new regression is introduced.

V15 — TWO-AXIS UPRIGHT PREVIEWS + MISSING ICON RENDER PATHS
------------------------------------------------------------
The user confirmed V14 worked for many guns, but some remained vertical
and other fixed horizontal icons appeared inverted. V15 does not use
the full model's generic up axis as proof that it is upright. It measures
both the forward/barrel axis and the physical top using the existing
sight, grip and chamber markers. Where the muzzle marker is missing,
consistent rear rig markers or the front/rear sight pair recover the
visual direction. A canonical weapon-child local axis is only trusted
when the actual measured barrel and aim marker agree with it.
The game camera's projected up/right signs are observed; the correction
aligns the real top toward image top and front toward image left, and
checks the measured axes of the transformed model before accepting it.
The camera retains a modest side-view depth. Geometry framing starts
with the physical weapon branch, with the full-model bounds fallback.
Unverified frames are reported, not blindly rolled.

The user's exact SPT 5.0 interop contains ItemIconCreator's alternative
PoseModelByBounds and CenterByBounds methods, in addition to the
PoseModelByPivot path already used by V14. V15 installs independent
optional postfixes on both additional methods. It detects legacy
WeaponPrefab pairs without PreviewPivot, retains conflicting pairs
for live marker checks rather than discarding them, and can recognize
an exact unique detached legacy full-model clone with verified markers.
It changes the targeted icon hash salt again to prevent V14 cache reuse.
It logs the actual selected icon path and the before/after barrel and
upright values. The V14 ADS fallback and other repair code are retained.

The V15 plugin replaces the managed V13/V14 plugin in the same folder,
saving a verified original backup. The new static scan data requires a
V15 scan cache. The test suite recovered both visual axes in all 20
uploaded container samples (including the duplicate original/installed
M1918A2). Screenshots of the other guns are not their raw bundle data;
exact live results still require testing on the user's installation.
The AK5C/AK5D pink magazine is a separate unresolved shader reference:
previous report identifies AK5C_Mag_Body, old shader 6460779701002745770.
The magazine bundle was not supplied; no shader remap was guessed.
New C# is not compiled or exercised in-game in this environment.


V14 — FIX THE LIVE ICON BOUNDS FAILURE + ADS FALLBACK
----------------------------------------------------
Your V13 runtime log confirmed 122 legacy model pairs and 124 item IDs.
Every affected trader icon was skipped with "no verified mesh bounds".
Many gunsmith previews did reach the existing bounds-based correction.
V14 no longer requires active renderers during trader icon generation:
it reads actual shared mesh local bounds and transforms the corners
through the full weapon model's live transforms, even while inactive.
When geometry is not available, it still corrects a verified wrong
barrel direction around the existing model pivot, but does not guess
camera distance or dimensions. It changes the custom-item cache hash
salt so old V13 previews are not reused. Valid native views stay intact.

The supplied EVOLYS 5.56 and 7.62 container bundles both contain a valid
aim_camera and finite default/far aim planes. Their TransformLinks match
the stock full-model link order; it would be unsafe to replace the rig.
The supplied SPT 5.0 interop contains ProceduralWeaponAnimation's
InitWeaponData, InitAimPlanes, FindAimTransforms, FindAimTransformsWithoutSights,
ClearPreviousWeapon and ScopeAimTransforms. The runtime plugin now checks
legacy weapon sight discovery and invokes the native no-sight discovery
method only when there are zero valid sight bones and a unique aim_camera.
A failed attempt restores the original sight list; working sight lists
are never replaced. The ADS hooks are independent of the preview hooks.
The new behavior is automatic for every recognized legacy full model,
including those with simple-model references. Unknown rigs are not guessed.
This is a targeted ADS fallback, NOT proof that every ADS failure has
the same root cause. The latest live ADS failure stack was not provided.
No gameplay animation/controller, weapon stats, original sound or
stock game bundle is replaced by this runtime fallback.

V14 replaces the managed V13 client plugin in the same folder, saving
the prior version. Build uses the same installed .NET 10 SDK.
Logs now report bounds source, orientation-only repairs, and
CHECKED/REPAIRED/REVIEW ADS results. Test both EVOLYS variants in game.
If ADS remains broken with valid native sight entries, provide the new
LogOutput.log around the ADS attempt; that fault needs a different repair.


V13 — ACTUAL CLIENT PREVIEW RENDERER
-----------------------------------
The user's new diagnostic archive confirmed the installed M1918A2
has the exact current PreviewPivot and WeaponPrefab hashes. Its
icon rotation is already identical to the stock AKM. It is missing
the separate simple model used by modern stock weapons. The supplied
Hawks-Arges hooks validate their own IDs/markers before changing the
camera orientation, so we do not disable or edit them.

The uploaded SPT 5.0 interop assembly exposes these exact methods:
  ItemIconCreator.PoseModelByPivot(model, camera, cameraAspect, settings)
  WeaponPreview.PositionGameObject(itemGameObject, initialRotation)
  IconsHash.GetItemHash(item)
  ItemIconCache.Path
The new independent client plugin hooks those preview methods only.
It checks an exact legacy container/full-model pair detected from your
installed mod bundles. Its geometry correction uses a measured actual
barrel direction or consistent live marker positions, then checks the
rendered mesh bounds and the dedicated preview camera. It leaves a
healthy view unchanged; ambiguous targets are reported, not guessed.
It also salts hashes for verified custom weapon template IDs so the
client generates fresh images. It logs the native icon-cache location.
The prior broad sptappdata PNG heuristic is no longer run: those files
can be backend-downloaded images rather than generated item previews.

The launcher compiles this new plugin against the BepInEx and generated
interop DLLs already on your PC, using the .NET 10 SDK (not just the
runtime). START-PATCHER.cmd offers a one-time winget SDK installation.
The SDK is optional only in the sense that other repairs can still run;
without it no client preview correction is built. The SDK installation
is a separate consent prompt, not a separate repair launcher.
No downloaded game assets, no third-party DLL changes.
Plugin destination: BepInEx/plugins/SPT-WTT-PreviewCompat.
The source is included and no precompiled client DLL is shipped.
Runtime testing has NOT been performed. See the batch's RUNTIME-PREVIEW
folder for TARGETS.json and BUILD.txt. If compilation fails, the client
is not modified. If it installs, open trader and weapon editor previews
and check LogOutput.log for CHECKED / REPAIRED / REVIEW lines.
If the new plugin causes a problem, close Tarkov, SPT and TCF and
remove only BepInEx/plugins/SPT-WTT-PreviewCompat (or restore the
previous version from its reported backup). Other mods are unaffected.

V12 — EFFECT REFERENCES, PREVIEW METADATA, OPTICS
-------------------------------------------------
The supplied game log reports null jet materials, muzzle-smoke rendering
exceptions, missing scope scripts and missing OpticSettings. V12 adds
the following checks to the same automatic Repair & install all action:

* Repair obsolete effect PPtrs and matching preload references only
  when the old reference is proven stale and the installed stock Unity
  6 weapon supplies the same role and dependency CAB. Valid custom
  effects and intentionally null references are preserved.
* Resolve original custom shaders in any declared dependency bundle,
  including client_assets.bundle instead of relying on a shader filename.
* Complete V11 preview migration by checking the local MonoScript
  property hash against the current stock class and the entire
  migrated type tree. Do not rotate a valid preview or first-person rig.
* Inspect local scope/optic script metadata against current stock
  optic bundles. Align same-class metadata only when the entire
  serialized type tree matches a unique verified current stock
  definition; otherwise keep it unchanged and report the problem.

The supplied EVOLYS containers had two stale effect PPtrs each and
both retained outdated preview script property hashes after V11.
One also had a material using an old Standard shader in its declared
client_assets dependency. The new repairs were verified on the
supplied archives; see TEST-RESULTS.txt.

Runtime validation is still required. Hawk's Arges installs icon,
camera, aiming and weapon preview hooks in the supplied log. V12
neither disables, modifies, nor assumes a conflict with that mod.
No live ADS fix or trader orientation correction is guaranteed.
Missing OpticSettings components or renamed/incompatible optic
classes require a separate, proven component migration. V12 will
not attach a guessed component or swap the original aiming rig.

V11 — WEAPON BUILDS / PREVIEW SCHEMA MIGRATION
---------------------------------------------
The M78 legacy PreviewPivot camera values are identical to the supplied
stock Unity 6 AKM. The previous camera-only repairs cannot fix this
specific schema mismatch by rotating the same camera again.

V11 reads the stock Unity 6 weapon container in your installed game,
verifies the modern schema against the legacy type tree, and migrates:
  * WeaponPrefab.Renderers — empty vector, matching stock serialized data
  * PreviewPivot.Icon.overrideIcon — null sprite reference, matching stock

Both the serialized type tree and object bytes are updated together,
with metadata alignment and a verification pass over every object.
Every original value and object reference outside those inserted default
fields is preserved. The repair is idempotent. It does not replace the
weapon's model or rig, invent a simple-model reference, modify its
firing modes, or change stock game files.

This is a targeted schema compatibility repair, not conclusive proof
that the missing fields alone cause the live Gunsmith issue. Some legacy
weapon prefabs also omit the separate simple model that modern stock
weapons use; V11 does not invent or duplicate a model reference.
If the mod still goes off-screen, reproduce it and send a fresh
BepInEx/LogOutput.log and the relevant V11 REPORT.txt. A runtime
preview/camera fix may still be required.

V10 AUDIO — ORIGINAL RECORDINGS
-------------------------------
* Rechecks old patcher PCM instead of assuming every previous conversion
  fixed the problem. Detects short repeated attacks across variants.
* Attempts to resolve original looping sound/tail variants by matching
  verified names, bank entries and identical resource bytes.
* Aligns the original tail sample rate and stereo/mono channels when
  required for conversion. Does not alter the separate original tail.
* If a firing loop is demonstrably repeated but lacks a unique original
  tail, retains the first recorded shot with a short fade and flags the
  bank for review because the ambience may be shorter.
* Preserves each original attack, other effects, fire-mode definitions,
  bank routing and the original resource bytes. Does not import another
  gun's audio. Ambiguous or unsupported audio is reported, not guessed.
* Resolves supported shared dependency banks and re-audits the old
  KAC PDW conversions. See TEST-RESULTS.txt.

V10 ICONS — TRADERS, STASH AND GUNSMITH
-------------------------------------
These are distinct from the inspect/first-person model. Camera repair
reads a known PreviewPivot layout, checks malformed quaternions and
unambiguous camera-axis mismatches against installed Unity 6 stock
weapon camera data. The new geometry check uses actual prefab chamber
and muzzle marker positions when possible. It does NOT rotate the rig,
inspect pose, or change item width/height blindly.
 
Historical V10-V12 behavior (disabled in V13): the old cache pass searched explicitly named item-icon directories under
SPT_Runtime/user/sptappdata and hash/numeric PNG cache keys under its
live directory. It detects a long vertical transparent silhouette inside
a wide image, or the reverse, and rotates/recenters it at the original
image dimensions and key. The direction is inferred from silhouette
weight (not weapon metadata). This heuristic is not suitable for all
items. Square, opaque or ambiguous images are not rotated.
Other recognized generated PNG previews are backed up for regeneration.
Original files are retained; profiles, quests, known avatar folders,
shared live EFT and arbitrary appdata are excluded.

If no cache is present or it uses another format/location, the report
states that no generated PNG icons were found. The tool cannot fix a
UI-only rotation or a game that ignores the regenerated image by editing
a PNG. It also cannot infer a reliable direction for every square or
foreshortened view. Actual trader and gunsmith rendering needs game
testing. The original M1918 preview camera matches the stock AKM, so
blindly changing its camera would not be a reliable repair.

OTHER AUTOMATIC STAGES
-----------------------
* Recognized server DLL and TCF compatibility metadata migration.
* Supported shader/material reference repair (pink textures).
* Supported legacy animation references, dependency clips, cached rig
  rotation normalization and rig link checks. Some shared interaction
  names have new name-based mappings; ambiguous names are reported.
  No animation clips or missing bones are invented.
* Custom quest JSON migration, including supported standalone quest mods.
* Duplicate item ID check (reports only; no deletion).
* Staged installation, original backup, report and fast scan cache.
* Unsupported stages or ambiguous assets are reported for review. Failed
  repairs are not installed; the batch continues to the next mod.

PERFORMANCE AND BACKUPS
-----------------------
Default reports / work: <SPT_Runtime>\user\SPT-Patcher-Work
Default backups: <SPT_Runtime>\user\SPT-Patcher-Backups
V30 uses a new V30-SCAN-CACHE, validated against source/dependency hashes
and repair settings, so earlier cache results do not skip the new repairs.
The worker pool and shared catalogs from V9 remain. Mod staging can
require 1.25x the size of a mod, plus buffers, and backups take space.
Do not delete backup folders before verifying the mods in game.

Restore a mod or standalone quest backup using Restore backup in the
launcher. For icon cache restore: close all game/server/launcher programs;
open the ICON-CACHE-* backup in SPT-Patcher-Backups and read its
ICON-CACHE-RESTORE.json. For each existing 'backup' file in the planned
list, move any newer 'original' file aside, then move the backup file
to its recorded original path. This is also safe after an interrupted
cache operation (only restore files that actually exist in the backup).
No originals are deleted automatically.

ADVANCED SETTINGS
-----------------
Only needed if discovery fails. Game shaders:
 <game root>\EscapeFromTarkov_Data\StreamingAssets\Windows\shaders
CommonLib server DLL:
 <SPT_Runtime>\user\mods\WTT-ServerCommonLib\WTT-ServerCommonLib.dll
SPT server path: <SPT_Runtime> or full server EXE path
Work folder: a writable directory outside mod folders.
Old game assets: optional previous StreamingAssets/Windows folder;
 leave blank if unavailable.

Local TCF identity is on by default. It can change recognized old mod
GUIDs and may affect dependencies; disable it in Advanced settings if
you need to preserve GUIDs. Version metadata is still migrated. TCF
catalog recognition cannot be guaranteed by a metadata change.

LIMITATIONS
-----------
This is a local compatibility repair, not a universal asset rebuild.
The launcher cannot guarantee all gameplay behavior, rewrite arbitrary
client DLLs, fix missing assets or shaders, invent missing animations,
or edit TCF's database. CommonLib 4 and Unity 6 game assets are required
for full repair. The tool does not upload mod or game files. Static
tests are not a live Tarkov test. If issues remain, attach the latest
batch SUMMARY.txt and relevant per-mod REPORT.txt, and identify the
weapon if possible. Actual EVOLYS ADS and all trader/gunsmith layouts
still need runtime validation. A review warning is not a pass.
