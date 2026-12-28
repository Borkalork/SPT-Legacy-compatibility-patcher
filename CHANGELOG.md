# Changelog

Changes are listed by released patcher build. Confirmed play-test results are separated from static validation.

## V34 — expanded optic shader compatibility (current build)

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
- 59 automated tests passed. A maintainer's SPT 5.0.1 batch verified all five dependency assemblies, installed the supported mods, and compiled the runtime compatibility plugin. Full live gameplay on V32 has not yet been confirmed.

## V29–V31

- Improved material evidence, shader and texture-reference recovery, dependency integrity, and mixed-assembly previews.
- Added local server discovery through Windows shortcuts and actual nearby server DLLs, plus improved single-file manifest handling.
- Preserved earlier audio, animation, ADS, optic, item category, quest, preview and backup capabilities.

## V28

- Identifies legacy controllers with an empty Base Layer and a populated Hands layer.
- Corrects the shared native idle-state query for ADS and bipod deployment only on the verified SPT 5.0 build and matching legacy controllers. Preserves original state names, clips, restrictions, and layer order.
- Retains the earlier material/shader, optic, orientation, audio, quest and metadata repairs.
- Maintainer report: the launcher compiled and installed successfully, discovering 173 verified legacy Hands controllers. The maintainer confirmed the reported EVOLYS issue was fixed in game.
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
- **Known issue:** both EVOLYS variants still fail ADS in maintainer testing after V21. See [issue #1](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/1).

## V20

- Added local structural migration for supported legacy discrete optic schemas and corresponding lens shader references.
- WTT SUSAT was confirmed working in the maintainer's subsequent play test.

## V19

- Improved trader, inventory, and gunsmith preview fitting and orientation using observed model/sprite geometry.
- Maintainer testing showed improvement, although not every model or rotation was confirmed.

## Earlier builds

- Introduced one-launcher repair, asset dependency checks, shader migration, original sound repairs, animation diagnostics and repairs, item preview support, quest migration, compatibility metadata, and backups.
- See the detailed [launcher history](patcher/README.txt) and [test results](patcher/TEST-RESULTS.txt) for version-specific details and limitations.
