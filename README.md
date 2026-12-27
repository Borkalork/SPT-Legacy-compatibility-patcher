# SPT Legacy Compatibility Patcher

An independent, open-source, local compatibility patcher for legacy WTT-style mods on SPT 5.0. It repairs supported assets and configuration files from mods you already have, using your own SPT installation and WTT CommonLib. It does not redistribute the original mods, game assets, or compiled game assemblies.

## Download

**Current build: V28 (EVOLYS ADS/bipod compatibility confirmed in maintainer testing).**

[Download the V28 patcher ZIP](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/raw/main/SPT-5.0-WTT-Local-Patcher-V28.zip)

[Changelog](CHANGELOG.md) · [Report a compatibility bug](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/new/choose) · [Known issues](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues)

## What it does

- Repairs supported shader and material references, animation controllers, and original firing-audio asset references.
- Detects verified legacy empty-base/Hands-layer layouts and corrects the native idle-state query used by ADS and bipod deployment on the verified SPT 5.0 build.
- Processes supported legacy item categories, quests, dependencies, and server-mod compatibility metadata.
- Repairs supported inventory icons, trader previews, gunsmith presentation, and discrete optic schemas.
- Detects installed supported mod folders and runs its repair stages through one launcher.
- Creates backups and diagnostic reports; unsupported or ambiguous changes are flagged for review.

Not every mod, weapon, asset graph, game build, or mod combination is supported. A successful static conversion is not proof of full in-game compatibility.

## Install and run

1. Obtain a legitimate SPT 5.0 installation, compatible WTT CommonLib, and the legacy mods from their original creators.
2. Install those mods in your SPT instance according to their original instructions.
3. Download and extract the patcher ZIP into a separate folder, **outside the live mods directory**.
4. Close Tarkov, the SPT server, and TCF.
5. Double-click `START-PATCHER.cmd`. If prompted, review the Python 3.12 or .NET 10 SDK setup before proceeding.
6. Check the detected SPT installation, or browse to the folder containing `SPT_Runtime`.
7. Select **Repair & install all** once. Review the results and backups before restarting the game.
8. Test the affected mods in game. If something fails, retain the patch report and relevant log lines.

Use a clean backup or the launcher's available restore mechanisms if a repair makes an issue worse. Do not install patcher folders as server mods.

## Current compatibility status

| Area | Status |
| --- | --- |
| WTT SUSAT scope | Confirmed working in a maintainer play test after V20 |
| Trader and gunsmith preview orientation | Improved in maintainer testing; some models may still need review |
| Original firing audio / animations | Supported repair stages; not verified across every weapon |
| EVOLYS ADS and bipod deployment | **Fixed in V28 according to the maintainer’s live test**; other affected legacy controllers require individual testing |
| Other legacy mods | Case-by-case; no universal compatibility guarantee |

## Source and development

The launcher source is in [patcher/](patcher/). Run `patcher/START-PATCHER.cmd` on Windows to use the source copy. The source and ZIP are the V28 build that the maintainer compiled, installed, and tested. The installer compiles the independent client plugin against the local SPT installation.

Read [the detailed launcher instructions](patcher/README.txt), [validation results](patcher/TEST-RESULTS.txt), and [contribution guide](CONTRIBUTING.md).

Static smoke tests:
```sh
python -m compileall -q patcher
python -m unittest discover -s tests -v
```

These tests do not launch Unity or establish live compatibility with SPT. V28's Windows build and the EVOLYS repair were separately confirmed in the maintainer's installation. Other mod combinations and game builds are not guaranteed.

## License and attribution

This project's source is covered by the repository's [MPL-2.0 license](LICENSE). WTT CommonLib and other dependencies retain their own licenses. This is an independent project, not an official SPT, TCF, or WTT release. Respect upstream mod authors' distribution terms. Obtain original files from their creators; this repository distributes only the patcher.
