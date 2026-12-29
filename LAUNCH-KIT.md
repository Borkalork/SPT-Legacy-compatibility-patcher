# V43 launch kit

Public announcement materials for the independent SPT Legacy Compatibility Patcher. Please share only in communities that permit project promotion, and disclose that you are the developer when posting on your own behalf. Do not post in communities where you are banned or use other accounts to circumvent moderation.

## Main announcement

**SPT 5.0.1: Keep your older mods playable — free V43 local compatibility patcher**

I built a free, open-source tool to help keep older SPT mods playable while we wait for official updates. V43 checks and repairs supported legacy weapon audio, pink/missing textures, shader references, scopes, ADS, animations, inventory icons, gunsmith previews and certain server/quest compatibility issues.

It runs locally on your own SPT 5.0.0 or 5.0.1 installation. You must download the original mods from their creators; the patcher ships no original game or mod files. It makes backups and detailed reports, and skips unsupported changes rather than forcing them.

43 development versions and 140 passing automated regression tests later, the source and validation results are public. Not every mod or setup is fully tested. The portable EXE received four antivirus detections in its initial scan; the report is public and the EXE should not be run until the detections are investigated. The source is available for review.

Project, source, installation details and bug reports: https://github.com/Borkalork/SPT-Legacy-compatibility-patcher

Please use official mod updates when available. This is a compatibility stopgap, not a replacement for original mods.

## Short social post

SPT 5.0.1 breaking older mods? My free open-source V43 patcher repairs supported legacy audio, shaders, textures, optics, icons and more using your own mod files. Source available. Portable EXE detections under investigation. https://github.com/Borkalork/SPT-Legacy-compatibility-patcher

## Discord showcase

Made a free local compatibility patcher for SPT 5.0.0/5.0.1. V43 supports repairs for eligible legacy audio, materials, optic graphs, animations, thumbnails and previews, with backups and detailed reports. Original mods must be obtained from their creators. Source and test results are public; the portable EXE's antivirus detections are still being investigated. Feedback and reproducible bugs welcome: https://github.com/Borkalork/SPT-Legacy-compatibility-patcher

## YouTube/Shorts demo outline (30–45 seconds)

- Show a genuine before/after from your own installation (for example, pink material, a broken preview or an optic).
- Show the actual patcher detecting the local installation and creating backups/reports.
- Show the same item in your installation after applying a supported repair.
- Explain that the original files must be supplied by the user and official updates are preferred.
- End on the repository address and note that the source is open and the portable EXE is pending security review.

Use actual recordings, not fabricated before/after results. Do not show personal data in logs.

## Technical facts for reviewers

- Supported target: SPT 5.0.0 / 5.0.1 on Windows x64.
- Independent project; project source is MPL-2.0.
- 140 automated regression tests passed; this is not a security certification or blanket in-game compatibility claim.
- Original mods and game files are not included.
- Original mod author updates take priority.
- [Validation details](patcher/TEST-RESULTS.txt), [known limitations](README.md#known-limitations), [security report](README.md#virustotal-security-scan--v43-portable-exe) and [bug tracker](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues).
