# SPT Legacy Compatibility Patcher

An independent, open-source, local compatibility patcher for legacy WTT-style mods on SPT 5.0.0 and 5.0.1. It repairs supported assets and configuration files from mods you already have, using your own SPT installation and WTT CommonLib. It does not redistribute the original mods, game assets, or compiled game assemblies.

## Download

**Current build: V32 — V31 with SPT 5.0.1 compatibility.**

[Download V32 — SPT 5.0.0 / 5.0.1 patcher ZIP](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/raw/main/SPT-5.0-WTT-Local-Patcher-V32.zip)

V32 corrects the server assembly version check that prevented V31 from patching SPT 5.0.1. It detects the installed SPT 5.0.x assembly versions and checks referenced APIs before updating legacy server mods.

[Changelog](CHANGELOG.md) · [Report a compatibility bug](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/new/choose) · [Known issues](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues)

## What it does

- Repairs supported broken texture, shader, and material references that can cause pink or missing surfaces on legacy models.
- Repairs supported original weapon firing-audio references, preserving the original mod's sound assets where possible.
- Repairs supported animation controllers and related legacy asset references.
- Detects verified legacy empty-base/Hands-layer layouts and corrects the native idle-state query used by ADS and bipod deployment on the verified SPT 5.0 build.
- Processes supported legacy item categories, quests, dependencies, and server-mod compatibility metadata.
- Repairs supported inventory icons, trader previews, gunsmith presentation, and discrete optic schemas.
- Detects installed supported mod folders and runs its repair stages through one launcher.
- Creates backups and diagnostic reports; unsupported or ambiguous changes are flagged for review.

Not every mod, weapon, asset graph, game build, or mod combination is supported. A successful static conversion is not proof of full in-game compatibility.

## Audio, textures, and icon limitations

The patcher includes dedicated audio and texture repair stages, not just server-version compatibility changes. It attempts to restore original firing sounds and resolve broken material and shader references using assets already present in the user's installation.

Inventory icons, trader previews, and gunsmith presentation have also received substantial attention. Some icons may still look incorrect, misaligned, or otherwise imperfect. According to the maintainer, some of these defects were already present in the original legacy mods. Every reasonable effort has been made to improve them without replacing original artwork or claiming universal compatibility. Newly introduced defects should still be reported.

## Install and run

1. Obtain a legitimate SPT 5.0 installation, WTT CommonLib 4.0.x, and the legacy mods from their original creators.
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
| SPT 5.0.1 server assemblies | All 5 target assemblies verified and supported mods installed in a maintainer batch run (including True North, Armory, and Epic AIO); live gameplay remains unverified for this build |
| WTT SUSAT scope | Confirmed working in a maintainer play test after V20 |
| Trader and gunsmith preview orientation | Improved in maintainer testing; some models may still need review |
| Original firing audio / animations | Supported repair stages; not verified across every weapon |
| Missing or pink textures | Shader and material repair stages included; unresolved assets may remain |
| Inventory icons | Best-effort repairs; some inherited defects or conversion issues may remain |
| EVOLYS ADS and bipod deployment | **Fixed in V28 according to the maintainer’s live test**; other affected legacy controllers require individual testing |
| Other legacy mods | Case-by-case; no universal compatibility guarantee |

## Source and development

The launcher source is in [patcher/](patcher/). Run `patcher/START-PATCHER.cmd` on Windows to use the source copy. The source and ZIP are the V32 build, which retains V31's repairs and adds the detected SPT 5.0.1 server version fix. The installer compiles the independent client plugin against the local SPT installation.

Read [the detailed launcher instructions](patcher/README.txt), [validation results](patcher/TEST-RESULTS.txt), and [contribution guide](CONTRIBUTING.md).

Static smoke tests:
```sh
cd patcher
python -m pip install -r requirements.txt
python -m compileall -q .
python -m unittest discover -s tests -v
```

All 59 automated tests passed during V32 packaging. A subsequent SPT 5.0.1 maintainer batch report confirmed successful installation of the supported mods and compilation of the runtime plugin. These checks do not establish full in-game compatibility. V28's EVOLYS repair was separately confirmed in the maintainer's installation.

## Community moderation and project independence

This project is independently maintained and distributed through GitHub following a moderation dispute with the SPT Forge community.

The maintainer was banned following a disagreement over whether permission from individual mod authors was required to develop and distribute a local compatibility patcher. A moderator subsequently stated that the ban was for not obtaining permission and refusing to listen. The maintainer disputes that justification and believes the decision reflects moderation bias toward established mod authors rather than a fair assessment of the patcher's actual design.

The distinction is important:

- This repository distributes an independent compatibility tool, not copies of original third-party mods.
- Users must obtain and install their original mods separately from their respective creators.
- Repairs are performed locally on the user's installation.
- WTT CommonLib is an open-source dependency; its license and attribution requirements remain applicable.
- The patcher does not prevent original authors from maintaining, updating, or distributing their own work.

### Creator favoritism and gatekeeping

The maintainer considers this moderation decision an example of gatekeeping that discourages new mod developers. Established creators deserve credit and respect for their work, but their community standing should not substitute for a transparent technical or licensing review of an independent project.

In the maintainer's view, treating a local compatibility utility as though it were unauthorized redistribution misunderstands the purpose and distribution model of this project. Requiring newcomers to obtain approval from established creators without clearly identifying the applicable rule or licensing issue creates an unnecessary barrier to participation. The maintainer calls for consistent moderation standards, transparent explanations, and equal treatment of established and new developers.

The maintainer believes compatibility projects should be evaluated on their actual code, distribution practices, applicable licenses, and technical merits, rather than the status or influence of their developers within a community. Open-source dependency licensing does not automatically grant rights to unrelated third-party assets, and this project does not claim otherwise.

GitHub will remain the independent distribution and development platform for this project. Technical criticism, reproducible bug reports, licensing concerns, and constructive contributions are welcome. Personal attacks and harassment of Forge moderators or mod authors are not encouraged.

## Independence from the game and community platforms

Escape from Tarkov is developed by Battlestate Games, a studio with Russian origins. This patcher is independent of Battlestate Games, SPT, and the Forge.

The maintainer also has concerns about published reports connecting Battlestate Games leadership to Team 715, a Russian group whose members have reportedly supported or participated in Russia's invasion of Ukraine. Reports describe mutual promotion, in-game references, personal associations, and alleged involvement of Battlestate leadership in fundraising for Russian military equipment.

Sources:

- [Babel (2022): Battlestate Games and its relationship with Team 715](https://babel.ua/en/amp/texts/80120-escape-from-tarkov-and-war-thunder-developers-keep-silent-about-the-war-and-stay-friends-with-the-occupiers-world-of-tanks-creators-are-still-on-the-russian-market-trying-to-please-everyone-and-save-p)
- [PC Gamer (November 15, 2025): Scrutiny of alleged ties to supporters of the invasion](https://www.pcgamer.com/games/fps/escape-from-tarkov-fans-are-scrutinizing-alleged-sympathies-for-the-russian-invasion-of-ukraine-within-battlestate-games-if-i-could-refund-it-i-would/)
- [UNITED24 Media (December 4, 2025): Reported ties and military fundraising allegations](https://united24media.com/latest-news/escape-from-tarkov-gaming-studio-faces-backlash-over-ties-to-russian-paramilitary-supporters-14006)

These reports warrant scrutiny and transparency. They do not independently establish direct transfers of game revenue to Team 715 or demonstrate that SPT or the Forge finances the group. The maintainer encourages users to make informed decisions about the platforms they support.

## License and attribution

This project's source is covered by the repository's [MPL-2.0 license](LICENSE). WTT CommonLib and other dependencies retain their own licenses. This is an independent project, not an official SPT, TCF, or WTT release. Respect upstream mod authors' distribution terms. Obtain original files from their creators; this repository distributes only the patcher.
