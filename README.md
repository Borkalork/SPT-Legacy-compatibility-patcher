# SPT Legacy Compatibility Patcher — V43 FINAL

**SPT 5.0.0 / 5.0.1 • Windows x64 • Free and open source**

43 versions later, we finally got here. I started this because I wanted to keep older mods playable instead of waiting indefinitely for updates, and it turned into a full local compatibility tool. We've worked through audio, pink materials, broken optics, animations, quests, weapon previews, ADS, and a ridiculous number of inventory and trader icons. V43 is the final planned build for this round of development.

You still need to download the mods from their original creators and install them yourself. My patcher works on your local files with your own SPT installation and WTT CommonLib. It does not distribute original mods, Tarkov assets, or game assemblies.

## Keep your favorite legacy mods working on SPT 5.0.1

**Fix supported pink textures, missing weapon sounds, broken optics, ADS, animations and inventory or gunsmith previews without downloading a repack of someone else's mod.**

- **Local repair:** bring your own original mods and SPT installation.
- **Backups and diagnostics:** detailed patch reports, automatic backups and restore support.
- **Open development:** 140 automated regression tests passed in V43; see the validation scope and known limitations.
- **Free:** MPL-2.0 source; no paid access to the patcher.

[View source](patcher/) · [Compatibility list](#mods-with-compatibility-work-so-far) · [Installation guide](#install-and-run) · [Known limitations](#known-limitations)

**Security notice:** The portable EXE had 4/69 initial VirusTotal detections and should not be run pending investigation. The source ZIP is available for independent review; the regression tests are not a security certification.

**Help other SPT players find the project:** [Star this repository](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/stargazers) if you find it helpful, [share on X](https://twitter.com/intent/tweet?text=SPT%205.0.1%20legacy%20mods%3A%20free%20open-source%20V43%20local%20compatibility%20patcher.%20Source%20and%20validation%20results%20available%3B%20portable%20EXE%20detections%20under%20investigation.&url=https%3A%2F%2Fgithub.com%2FBorkalork%2FSPT-Legacy-compatibility-patcher), [share on Bluesky](https://bsky.app/intent/compose?text=SPT%205.0.1%20legacy%20mods%3A%20free%20open-source%20V43%20local%20compatibility%20patcher.%20Source%20and%20validation%20results%20available%3B%20portable%20EXE%20detections%20under%20investigation.%20https%3A%2F%2Fgithub.com%2FBorkalork%2FSPT-Legacy-compatibility-patcher), or use the [community launch kit](LAUNCH-KIT.md) in channels that allow promotion.

## Download V43

- **[Download V43 source ZIP](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/raw/main/SPT-Legacy-Patcher-V43-Source.zip)** — inspect the source first; see installation instructions below.
- **Portable Windows EXE:** V43 also has a standalone launcher build with a private Python runtime. Check the [Releases page](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/releases) for the executable when available; the source ZIP is the current GitHub download.
- [SHA-256 checksums](SHA256SUMS.txt) · [Changelog](CHANGELOG.md) · [Source](patcher/) · [Validation results](patcher/TEST-RESULTS.txt)

I've retired the older public ZIP from the main branch so people don't accidentally install an outdated version. Earlier changes remain in the Git history.

## VirusTotal security scan — V43 portable EXE

**[View the live VirusTotal report](https://www.virustotal.com/gui/file/56b213448d602d4458651c9b4d30d66ce012c12937cc3d567423e2844a7101e9)**

The exact `SPT-Legacy-Patcher-V43.exe` (47.60 MiB) was submitted to VirusTotal on December 28, 2026. Its SHA-256 matches [the published checksum](SHA256SUMS.txt):

```text
56b213448d602d4458651c9b4d30d66ce012c12937cc3d567423e2844a7101e9
```

**Initial completed scan: 4/69 security vendors flagged the executable.** The four detections were Bkav Pro, CrowdStrike Falcon, Google, and Ikarus. Microsoft, Malwarebytes, Bitdefender, ESET, and Kaspersky reported no detection. ClamAV timed out, and four engines could not process the file type.

### Why might antivirus software flag this patcher?

**These are suspected false positives, not confirmed malware findings.** The patcher is designed to scan local SPT installations, inspect and modify mod DLLs and asset bundles, generate compatibility files, and compile a local compatibility plugin. The portable executable also bundles a private Python runtime and extracts its packaged components. These legitimate operations can resemble behaviors that antivirus heuristics associate with malware, especially in an unsigned or unfamiliar standalone executable.

This is the working explanation, not a verified determination of what triggered each engine. The four detections are being treated seriously. The 140 passing regression tests verify functionality, not malware safety.

I am publishing the complete report, exact checksum and source code so anyone can independently inspect the project. Until the detections are investigated, I recommend not running the portable EXE. Do not disable your antivirus or bypass a warning. The scan applies only to the exact EXE above, not the source ZIP, which is available for inspection. VirusTotal results may change as engines update.

## Found a bug? Want another legacy mod supported?

**[Report a compatibility bug](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/new?template=compatibility-bug.yml)** · **[Request support for a legacy mod](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/new?template=legacy-mod-request.yml)** · **[Browse existing issues](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues)**

If something isn't right, please let me know. Include:

- SPT build, patcher version, CommonLib version and affected mod version.
- The exact affected item and screen (trader, inventory, inspection, gunsmith, ADS, or raid), what happened, and how to reproduce it.
- A screenshot if it helps and relevant redacted excerpts from `REPORT.txt`, `BUILD.txt` or BepInEx `LogOutput.log`.
- Whether a stock item behaves the same way and whether the problem existed before patching.

Don't upload original game assets, someone else's mod archives, player profiles, credentials, or personal information. See [the contribution guide](CONTRIBUTING.md).

V43 is the final planned release, not the end of bug reporting. I'm still interested in helping older mods that haven't been updated and aren't likely to be updated anytime soon. I can't promise to support every mod, but I'll look at reproducible reports and requests.

## Everything we've accomplished

| Area | What the patcher now does |
| --- | --- |
| SPT 5.0.0 / 5.0.1 | Finds the installed server and verifies compatibility with the actual SPT 5.0.x assemblies and applicable CommonLib 4.x dependencies. |
| Server discovery | Resolves supported server layouts, Windows shortcuts, relocated server folders and local dependencies. |
| Original audio | Repairs supported firing sounds, firing loops, repeat shots and audio dependencies while keeping the original recordings. Repeat runs preserve already-converted clips. |
| Texture and shader fixes | Repairs eligible broken shader references, material assignments, texture dependencies, and pink or missing surfaces, including supported transparent magazine materials. Preserves original artwork and textures. |
| Animations | Repairs recognized legacy animation references, controllers and dependency graphs. Ambiguous or unavailable animation data is reported rather than guessed. |
| ADS and bipods | Corrects the shared idle-state query for verified legacy empty-base/Hands controllers. I confirmed the EVOLYS ADS and bipod fix in my V28 playtest. |
| Optics and magnifiers | Detects supported legacy component graphs by content, not just filenames. Migrates legacy scope, lens, glass, reticle, magnifier and camera schemas using verified stock references from the user's installation. Covers eligible ACOG, magnifier, discrete scope and collimator layouts. I confirmed the WTT SUSAT worked after V20. |
| White ADS screens | Repairs missing compatible optic components in supported magnifier and fixed/discrete scope graphs; unsupported thermal and variable-zoom layouts remain case-by-case. |
| Weapon categories | Migrates verified obsolete machine-gun categories to matching installed LMG/SAW category references. |
| Trader and inventory images | Rebuilds affected cached thumbnails, requests the highest available model LOD, improves filtering and framing, and uses signed geometry checks rather than blindly flipping images. In my testing the trader pictures were much sharper and the weapon orientations substantially improved. |
| Inspection and gunsmith | Uses verified stock weapon axes and exact legacy model identities to align upright orientation, rotate about the appropriate preview axis and frame the model. Repairs supported duplicate full-model identity cases. I confirmed the Ultimax 100 gunsmith position was fixed in V42. |
| RP46 and shared camera state | V43 validates the RP46's signed physical mesh frame and isolates shared icon camera state to address upside-down/offset/blank previews without a generic 180-degree flip. Preserves previously corrected weapon icons except targeted invalidation. |
| Effects | Migrates supported obsolete smoke, material and effect dependency references. |
| Quests | Migrates recognized legacy quest schemas, including supported missing fields in Epic's All In One, preserving quest objectives, rewards and values. |
| Server mods | Safely updates supported server metadata and verified API references, including Epic's boolean API changes. Unknown or ambiguous DLL layouts are rejected. |
| Conflict scanning | Checks recognized item IDs and bundle keys for duplicates and conflicts without automatically deleting items. |
| Safety and recovery | Single-button batch repair, staging, automatic backups, restore support, repeat-safe scanning and detailed reports. Original client plugins and unrelated game assets are left alone. |
| Packaging | One portable Windows EXE build consolidates the launcher and dependencies; source distribution remains available for transparency and development. The runtime compatibility plugin builds against your own SPT installation. |

### Results from development and testing

- **140 automated regression tests passed in V43**; all four C# source files passed syntax parsing. The portable EXE extraction and manifest were checked.
- My V42 client plugin compiled with **zero errors** on my actual SPT installation. I confirmed better trader images and corrected orientations in earlier tests, and the Ultimax 100 gunsmith fix in V42.
- Six supplied stock rifle bundles (AKM, AKMN, AKMS, AKMSN, VPO-209 and VPO-136) were structurally checked as reference frames.
- **26 supplied legacy optic bundles** passed static conversion and repeat-run checks: 16 ACOG variants, nine magnifier combinations and a two-mode SUSAT. The current reference ACOG remained unchanged.
- In my SPT 5.0.1 validation batches: **5/5 target server assemblies verified; 2,511 recognized item IDs checked, with zero duplicate IDs or conflicting bundle keys; 983 previously converted audio clips preserved.**
- A V39 batch identified **173** verified legacy Hands controllers, **177** legacy model pairs, **189** custom preview IDs, **2,901** material prefab names, **2,450** material item IDs and **2,001** shader identities. These counts are discovery/validation results, not the number of unique in-game fixes.
- The V37 local batch installed 63 Epic AIO optic script repairs and two True North optic script repairs. The V39 local batch compiled and installed the independent preview plugin.

These are concrete development milestones, not a claim that every item or mod combination is flawless. The packaged V43 test report documents the exact validation boundary; the build host did not run Tarkov or compile V43 against the live SPT installation.

## Mods with compatibility work so far

These are mods the patcher has recognized and worked with in my installed-mod batches. Some received repairs, while others were scanned and left unchanged when no additional supported changes were necessary. **This is not a blanket in-game compatibility certification.**

| Mod | Compatibility work |
| --- | --- |
| WTT True North (`c11-tn-4`) | Server, audio, material, animation, optic and preview checks/repairs; remaining animation references need review. |
| WTT Armory | Server, original audio, material/shader, optic, animated Hands and weapon preview compatibility; remaining category/animation references need review. |
| WTT Legends | Recognized audio, category, animation, material and preview checks; review flags remain. |
| Eco-Attachment-Emporium | Audio preservation, materials, texture and icon checks; unresolved animations need review. |
| Eco-WW2-Pack | Audio preservation, textures, icons, animation references and preview checks. |
| EpicRangeTime — Epic's All In One | Verified server API and recognized quest migrations; content-detected supported scope/magnifier/optic graph repairs. Original client plugin unchanged. |
| Defibrillator | Supported server DLL repair installed in V32; later runs found no additional supported changes. |
| ChoccyRPG7 | Recognized bundle, icon and texture checks. |
| Claymores | Recognized bundle checks. |
| DynamicDestruction | Recognized bundle checks. |
| Hawks-Arges | Recognized icon/texture and bundle checks. |
| Hawks-RoNShields | Recognized bundle checks. |
| Make-STM-great-again | Recognized bundle checks. |
| RetextureGearAndClothing | Recognized retexture bundle checks. |
| ScopeRetextureBlack | Recognized retexture bundle checks. |
| spt_22lr | Recognized texture, icon and bundle checks. |

WTT-ServerCommonLib is a dependency and is left unchanged. **Denmarino.MP5K is not supported yet:** the metadata/API compatibility could not be established and the patcher refused to install a server DLL. Unsupported mod layouts are skipped, not blindly force-patched. The conflict scan is limited to recognized definitions.

## Known limitations

- Not every legacy optic or special shader layout has been tested. The Holosun thermal reflex's magenta lens/display was reported earlier; its final live status has not been independently established.
- Some icons were already wrong in the original mods. I've done what I can without replacing their artwork. The patcher can request the best existing LOD, but it cannot invent model or texture detail that isn't there.
- Some animations, categories, material and bundle references still need review. A review flag is not a confirmed in-game defect.
- The first trader visit after V43 may be slower while potentially contaminated native thumbnails regenerate. V43 does not delete the existing cache files.
- The patcher is made for **SPT 5.0.0 / 5.0.1**. Other SPT versions and arbitrary mod combinations are not certified.

## Install and run

1. Obtain a legitimate SPT 5.0 installation, any required WTT CommonLib 4.x dependency, and the original mods from their creators. Install each mod as instructed by its author.
2. The portable V43 EXE is pending investigation of the antivirus detections noted above. The source ZIP is available for independent inspection; after reviewing it, extract it into a separate folder **outside live mods** and double-click `START-PATCHER.cmd`.
3. First-time setup may require internet and the Microsoft .NET 10 SDK. The portable version includes private Python/Tk and dependencies but may prompt to retrieve the pinned audio toolkit if a verified FMOD library isn't available.
4. Confirm the detected SPT installation, or browse to the folder containing `SPT_Runtime` (or `SPT_Runtime` itself).
5. Close Tarkov, the SPT server and TCF. Click **Repair & install all** and confirm.
6. Check the batch report and client build result. If a repair fails, review its report or restore from the backup rather than forcing it. Start SPT and test the affected items.

See [the detailed instructions](patcher/README.txt) and [validation results](patcher/TEST-RESULTS.txt).

## Source and development

The source is in [patcher/](patcher/). It matches the downloadable V43 ZIP. The launcher repairs locally acquired files; no original game or mod assets are included. Runtime plugin compilation uses your installed SPT client.

```sh
cd patcher
python -m pip install -r requirements.txt
python -m compileall -q .
python -m unittest discover -s tests -v
```

140 Python regression tests passed. For contributions and test expectations, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Why I'm hosting this on GitHub instead of the Forge

I was banned after building a tool to help people use older mods on newer versions of SPT. I was told I needed permission from individual mod creators and that I refused to listen. I disagree with that reasoning.

I'm not uploading anyone else's mods. You have to download them from their original creators, install them yourself, and run my patcher locally. I use WTT CommonLib as an open-source dependency. Its license does not give me ownership of anyone else's assets, and I've never claimed that it does.

### Moderator bias, favoritism, and gatekeeping

From my experience, the Forge's handling of this project shows favoritism toward established creators and a lack of willingness to understand what a new developer is actually building. Instead of judging the patcher on what it does, the discussion centered on permission and the objections of established creators.

I respect the work that goes into making mods. That doesn't mean I agree with gatekeeping independent compatibility tools or treating new developers as though their work is automatically less legitimate. If there's a specific licensing problem with my code, show me what it is. The source is available for anyone to inspect.

### Continued permission dispute in the Escape from Unheard Discord

The situation went beyond the Forge. In the Escape from Unheard Discord, another user, Archangel, challenged me over whether I needed permission to develop this patcher. Discord moderators told both of us to drop the argument. In my experience, instead of letting the matter end there, Eco then joined the Discord through Archangel and continued the same argument about permission. I felt singled out and personally attacked over a tool that I had spent 43 versions developing, testing and improving.

**Follow-up, December 29, 2026:** A screenshot of the Discord exchange shows a moderator repeatedly asking for the argument to stop. Archangel continued responding and described this README using a derogatory mental-health label. The exchange was heated on both sides: the screenshot also shows a quoted insulting reply and Archangel stating that they had been pinged in another channel. The moderator subsequently reported that a mute had been applied and asked everyone to stop escalating. I am documenting this because I want criticism of the patcher to focus on its actual code and licensing, rather than personal insults. I do not encourage anyone to contact or harass the people involved.

Here is what I think keeps getting overlooked:

- **This is a local compatibility patcher, not a redistribution of anyone's mod.** It does not ship Eco's mod files, assets or code. You must obtain the original mod from its creator and supply it yourself.
- The patcher operates on the files in your own installation to make supported older mods compatible with SPT 5.0.1. It is not a replacement for the original mod and does not work without the original files.
- Uploading or distributing a patched copy of somebody else's mod is a separate matter. Do not redistribute patched third-party mods without the rights required by their original licenses. This project does not authorize that.
- The patcher's own source is released under MPL-2.0, and WTT CommonLib is an open-source dependency. Neither license grants ownership of third-party mods or overrides their terms. My position is that distributing an independent local patching tool is different from distributing someone else's modified work.

**The patcher is a stopgap, not a competitor.** I actively encourage original mod creators to update their mods. When an official compatible update is available, I recommend using that version instead. Nothing about this project prevents a creator from updating their own work, and I would much rather see official updates than have users rely on compatibility repairs indefinitely.

What frustrates me is the effort spent challenging an independent developer for trying to keep older mods usable while players are waiting for official updates. In my opinion, that feels more like gatekeeping than constructive technical criticism. If an author does not want users to depend on a local compatibility tool, releasing an official compatible update is the most constructive solution. Until then, I do not think players should be criticized simply for trying to keep the mods they already use working.

To Eco and Archangel: If you genuinely believe this project violates a license or GitHub's policies, identify the exact provision and the relevant code or behavior, and use [GitHub's reporting process](https://support.github.com/contact/report-abuse) where appropriate. The source is public for anyone to examine. Repeating the same accusations in Discord is not evidence of a violation. In my opinion, Eco and Archangel are acting like egotistical morons over an independent local patcher. If what you are saying is true, report the GitHub repository and show the evidence. Until then, shut the fuck up about this project and let the people trying to fix compatibility problems get on with their work. If you would rather players use your official updates, release them when you can.

I welcome specific technical criticism and good-faith licensing concerns. I do not welcome personal attacks or attempts to reignite the argument in other communities.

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
