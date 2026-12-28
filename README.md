# SPT Legacy Compatibility Patcher

I built this free, open-source patcher to bring older WTT-style mods back to life on SPT 5.0.0 and 5.0.1. It repairs supported assets and configuration files from mods you already have, using your own SPT installation and WTT CommonLib. It does not redistribute the original mods, game assets, or compiled game assemblies.

## Current development — V37: blanket optic compatibility and weapon previews

I'm working toward blanket compatibility for legacy optics, not just a handful of ACOGs and magnifiers. The old approach was too specific. V37 now checks the actual components and asset layouts in the installed mod bundles instead of relying on the names of individual optics.

Here's what I'm working on right now:

- **Optics:** automatic detection and repair of supported legacy fixed-power scopes, discrete multi-mode optics, magnifier combinations and standalone collimators. I'm using stock SPT optics as local references for the newer camera, glass and reticle components.
- **White ADS views:** V35 introduced the magnifier graph repairs, and V36 expanded that work to legacy ACOGs after I found missing optic components in the client log. V37 applies the same verified repair approach to other matching optic layouts.
- **Upside-down and sideways guns:** I'm correcting both the barrel direction and the upright orientation in trader, inspection, gunsmith and inventory previews.
- **Rotation axes:** I'm working on getting custom weapons to rotate like the vanilla ones by measuring the original AKM and HK416 preview rig axes and matching verified custom preview hierarchies to those axes.
- **Low-detail weapon previews and icons:** I'm requesting the highest available model LOD in the preview, rebuilding stale custom icons and improving image filtering. I'm not changing the game's global graphics settings or the models used in raids.
- **More legacy mods:** I'm still expanding support beyond WTT, especially for mods that haven't received an update and aren't likely to receive one soon.

V37 has passed **105 automated regression tests** and static conversion checks on **26 supplied legacy optic bundles** (16 ACOGs, nine magnifier combinations and a two-mode SUSAT). All 26 were repaired under renamed and nested bundle paths, with zero additional changes on a repeat pass. The new preview plugin still needs to compile and be tested in my actual SPT installation. Full compatibility, especially thermal, night-vision and unsupported variable-zoom layouts, is still a work in progress. I won't pretend that a successful static test means every optic works in game.

## Download

**Latest public build: V34 — SPT 5.0.0 / 5.0.1.**

[Download V34 — SPT 5.0.0 / 5.0.1 patcher ZIP](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/raw/main/SPT-5.0-WTT-Local-Patcher-V34.zip)

V35, V36 and V37 are development/test builds. I'm holding them back from public downloads while I work through the remaining optic and preview issues. V34 remains available and includes V32's SPT 5.0.1 compatibility, V33's repeat-safe audio conversion and V34's verified optic shader repairs.

I've removed the superseded older ZIPs from the main branch to avoid people downloading the wrong build. The changelog and Git history are still available.

### Known issue: Holosun thermal reflex (Holosun Test)

In my in-game test, the Holosun thermal reflex still displays a bright magenta rectangular lens/display surface in its inspection preview. Its original material or shader reference needs further investigation; a truly missing texture has not yet been established. The thermal reflex is not fully fixed in V34. I'm continuing to work on this and other specialized optics.

[Changelog](CHANGELOG.md) · [Report a compatibility bug](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/new/choose) · [Known issues](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues)

## Everything I've fixed so far

This is the running list of repairs I've added across the patcher's development. Some have been confirmed in my own game, while others have passed asset, API, or installation checks and still need more playtesting.

| Repair | What's been fixed or added |
| --- | --- |
| SPT 5.0.0 and 5.0.1 | Server assembly discovery, legacy version requirements, CommonLib 4.x support, and validated server API/reference migration. |
| Server discovery | Finds the real server executable and assemblies even when the installation uses a Windows shortcut or relocated server directory. |
| Original weapon audio | Repairs supported legacy firing loops, repeated shots, audio banks and dependency references. Keeps the original recordings rather than substituting another weapon's sounds. |
| Pink and missing textures | Repairs supported stale shader references, material assignments, texture dependencies and eligible runtime materials while retaining original texture data. |
| Weapon animations | Repairs recognized legacy animation references, controller compatibility and shared animation dependencies. Missing or ambiguous animations still need investigation. |
| ADS and bipod deployment | Fixed the EVOLYS aiming and bipod issue in my V28 playtest by correcting the idle-state check for verified legacy Hands controllers. |
| Weapon categories | Migrates supported legacy machine-gun categories to the correct installed SPT LMG/SAW categories when the stock reference can be verified. |
| Optics | V34 expanded optic shader repairs; V35–V37 development adds verified missing optic component migration, magnifier, ACOG and matching discrete-optic repairs. The WTT SUSAT worked in my V20 playtest; the expanded scope repairs need live testing. |
| Inventory and trader icons | Addresses rotated, inverted, poorly framed and stale cached icons. V37 development adds two-axis preview correction, a targeted higher-detail LOD request and improved icon resampling. Some inherited icon problems remain. |
| Gunsmith and weapon previews | Repairs recognized legacy prefab and preview metadata, camera orientation and model framing. V37 is testing viewer-only alignment against measured stock weapon rig axes and higher-detail previews. |
| Weapon effects | Repairs verified obsolete effect references, including supported smoke/material references and related dependencies. |
| Custom quests | Migrates recognized legacy quest JSON, including missing fields in Epic's All In One, while preserving objectives, rewards and existing values. |
| Legacy server mods | Supports verified server DLL metadata and API changes, including Epic's server boolean API migration. |
| Mod conflict detection | Scans recognized item definitions and bundle keys for duplicates or conflicts without deleting items or modifying unrelated mods. |
| Installation and recovery | One-button batch repair, staged installation, original-file backups, restore support, reusable scan caches, and detailed reports. |

## Mods with compatibility work so far

These are the mods recognized and processed by my compatibility patcher, not a claim that every asset or feature in every pack has been tested in game.

### Installed or specific compatibility work verified

| Mod | Current compatibility status |
| --- | --- |
| WTT True North (`c11-tn-4`) | Server compatibility work and V34 optic shader repairs installed. Further animation and bundle review required. |
| WTT Armory | Server, audio, material, preview and optic compatibility work; V34 optic shader repairs installed. Remaining category and animation references need review. |
| Defibrillator | Server DLL repair installed in V32; V34 found no additional supported changes. Bundle review remains. |
| EpicRangeTime — Epic's All In One | Supported server API and quest compatibility migrations. V34 reports server and recognized quest files current. V35 locally installed nine verified magnifier repairs; V36–V37 expand development coverage to eligible scope and collimator graphs. The original client plugin is unchanged. |

### Other recognized legacy mods

The following packs were scanned by V34. No additional supported changes were needed or made in that run, and review flags remain. This is partial compatibility coverage, not a full in-game certification.

- ChoccyRPG7
- Claymores
- DynamicDestruction
- Eco-Attachment-Emporium
- Eco-WW2-Pack
- Hawks-Arges
- Hawks-RoNShields
- Make-STM-great-again
- RetextureGearAndClothing
- ScopeRetextureBlack
- spt_22lr
- WTT-Legends

WTT ServerCommonLib is a required dependency for the applicable mods, not a mod the patcher rewrites. Denmarino.MP5K is **not supported yet**: its server metadata compatibility could not be established, so the patcher refused to install changes. Other unsupported layouts are safely skipped rather than being force-patched.

### Public V34 batch (SPT 5.0.1)

- Verified all 5 target server assemblies.
- Checked 2,511 item IDs: no duplicate IDs or conflicting bundle keys found in recognized definitions.
- Preserved 983 previously converted audio clips across the reported packs.
- Installed optic shader/reference updates in True North and WTT Armory.
- Compiled and installed the independent runtime compatibility plugin, with 173 verified legacy Hands controllers, 174 verified model pairs, 189 custom preview item IDs, and 2,001 verified shader identities detected.
- The batch itself performed static validation. My subsequent in-game check revealed the Holosun thermal reflex's remaining magenta surface. Review flags identify areas to investigate, not confirmed in-game defects.

### Latest development testing (V35–V37)

- V35 installed nine verified Epic AIO magnifier script repairs in my SPT 5.0.1 batch. The client log later confirmed that missing optic settings affected other legacy scopes too.
- V36's 16 supplied ACOG variants passed structural and repeat-run checks. The two TA01 variants use a shared glass/body renderer, so their live behavior still needs testing.
- V37 passed 105 regression tests and converted 26 supplied legacy optic bundles after moving them to arbitrary manifest paths. These are static checks, not a claim that every optic has been fixed in game.
- Some modded weapon models still appear upside down, rotate incorrectly or appear low-poly in the UI. That's what I'm tackling in V37. If the original source mesh is genuinely low-poly, a compatibility patch cannot create detail that isn't there.

## Expanding compatibility to more legacy mods

I'm not stopping at WTT or the mods listed above. I'm continuing to add support for older mods that haven't been updated for SPT 5.0, especially those without an expected update in the near future. There are a lot of good mods that people still want to use, and I want to give those mods a chance to work again without asking the original creators to redistribute anything or giving up their original assets.

My next priorities are blanket optic compatibility, consistent weapon rotation and detail across trader, gunsmith and inventory previews, remaining animation and material issues, and support for more legacy server and asset layouts. If there's an older mod you want to use, open a GitHub issue with its name, original version, your SPT version, and any relevant logs or patch reports. I'll use those reports to help expand compatibility.

The goal is to make as many older mods playable as possible, not to simply change version numbers and hope they work.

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

## Audio, textures, and icons

I spent a lot of time fixing broken firing sounds, pink textures, missing materials, shaders, animations, and inventory previews. This isn't just a version-number change. The patcher actually attempts to repair the assets in your installed mods.

Some icons will still look off. Some were already messed up in the original mods, and I did what I could to make them look as good as possible without replacing the original artwork. If you find a new issue, please report it. I can't test every single item myself.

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
| SPT 5.0.1 server assemblies | All 5 target assemblies verified and supported mods installed in my batch test (including True North, Armory, and Epic AIO); live gameplay remains unverified for this build |
| WTT SUSAT scope | Confirmed working in my play test after V20 |
| Trader and gunsmith preview orientation | V37 development: two-axis upright repair, native stock rotation axes where verified, and highest available preview LOD; in-game verification pending |
| Original firing audio / animations | Supported repair stages; not verified across every weapon |
| Missing or pink textures | Shader and material repair stages included; unresolved assets may remain |
| Inventory icons | Best-effort repairs; some inherited defects or conversion issues may remain |
| EVOLYS ADS and bipod deployment | **Fixed in V28 in my live test**; other affected legacy controllers require individual testing |
| Other legacy mods | Case-by-case; no universal compatibility guarantee |

## Source and development

The launcher source is in [patcher/](patcher/). Run `patcher/START-PATCHER.cmd` on Windows to use the source copy. The public source and ZIP are still V34, which retains V32's SPT 5.0.1 compatibility, V33's repeat-safe audio and report improvements, and V34's optic shader repairs. The installer compiles the independent client plugin against the local SPT installation.

Read [the detailed launcher instructions](patcher/README.txt), [validation results](patcher/TEST-RESULTS.txt), and [contribution guide](CONTRIBUTING.md).

Static smoke tests:
```sh
cd patcher
python -m pip install -r requirements.txt
python -m compileall -q .
python -m unittest discover -s tests -v
```

All 87 automated tests passed during V34 packaging. My subsequent SPT 5.0.1 batch test confirmed all five target assemblies, installed supported repairs for True North and WTT Armory, and compiled and installed the runtime plugin. These checks do not establish full in-game compatibility. V28's EVOLYS repair was separately confirmed in my own installation.

## Why I'm hosting this on GitHub instead of the Forge

I was banned after building a tool to help people use older mods on newer versions of SPT. I was told I needed permission from individual mod creators and that I refused to listen. I disagree with that reasoning.

I'm not uploading anyone else's mods. You have to download them from their original creators, install them yourself, and run my patcher locally. I use WTT CommonLib as an open-source dependency. Its license does not give me ownership of anyone else's assets, and I've never claimed that it does.

### Moderator bias, favoritism, and gatekeeping

From my experience, the Forge's handling of this project shows favoritism toward established creators and a lack of willingness to understand what a new developer is actually building. Instead of judging the patcher on what it does, the discussion centered on permission and the objections of established creators.

I respect the work that goes into making mods. That doesn't mean I agree with gatekeeping independent compatibility tools or treating new developers as though their work is automatically less legitimate. If there's a specific licensing problem with my code, show me what it is. The source is available for anyone to inspect.

I built this because I wanted to keep older mods playable. I'm not stopping anyone from updating their own work, taking credit for their mods, or distributing copies of them. I believe new developers deserve the same fair treatment as established ones.

This project will stay on GitHub. If you want to contribute, report bugs, or improve compatibility, you're welcome here. Criticize the decisions and the code, not people personally.

## Battlestate Games and Team 715

I also think players deserve to know about the relationship between Battlestate Games and Team 715. This isn't something I made up because of a disagreement with the Forge.

Babel reported in 2022 that Battlestate Games partnered with Team 715, that Nikita Buyanov and the group's leader promoted each other's work, and that the group's leader announced plans to fight against Ukrainian forces. PC Gamer has covered photographs of Buyanov with the group and references to it inside Tarkov. UNITED24 Media reported in December 2025 that Battlestate leadership helped raise funds for Russian military equipment.

Here are the sources so you can read them yourself:

- [Babel: Battlestate Games and Team 715 (2022)](https://babel.ua/en/texts/80120-escape-from-tarkov-and-war-thunder-developers-keep-silent-about-the-war-and-stay-friends-with-the-occupiers-world-of-tanks-creators-are-still-on-the-russian-market-trying-to-please-everyone-and-save-p)
- [PC Gamer: Battlestate Games and its ties to Russian war supporters (November 2025)](https://www.pcgamer.com/games/fps/escape-from-tarkov-fans-are-scrutinizing-alleged-sympathies-for-the-russian-invasion-of-ukraine-within-battlestate-games-if-i-could-refund-it-i-would/)
- [UNITED24 Media: Team 715 ties and military fundraising (December 2025)](https://united24media.com/latest-news/escape-from-tarkov-gaming-studio-faces-backlash-over-ties-to-russian-paramilitary-supporters-14006)

I find those connections unacceptable. I haven't found financial records proving that SPT or the Forge itself sends money to Team 715, or tracing specific game purchases to the group. My criticism of Forge moderation is separate from those financial questions.

My patcher is independent of Battlestate Games, SPT, and the Forge.

## License and attribution

This project's source is covered by the repository's [MPL-2.0 license](LICENSE). WTT CommonLib and other dependencies retain their own licenses. This is an independent project, not an official SPT, TCF, or WTT release. Respect upstream mod authors' distribution terms. Obtain original files from their creators; this repository distributes only the patcher.
