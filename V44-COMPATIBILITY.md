# V44 compatibility expansion — development only

Target: SPT 5.0.1 with the user's installed WTT CommonLib 4.x. Forge inventory verified on December 29, 2026: six author listings, three collaborative listings on [the Forge profile](https://sp-mod.com/index.php/user/82679/eco#mods).

| Mod | Forge version | Upstream SPT | GUID | Existing V43 evidence |
| --- | --- | --- | --- | --- |
| [Barrett-MRAD](https://sp-mod.com/mod/3599/barrett-mrad) | 1.0.1 | 4.1.6 | `com.eco.mrad` | No documented prior batch; needs original files |
| [WTT-Legends](https://sp-mod.com/mod/3422/wtt-legends) | 1.3.0 | 4.1.7 | `com.wtt.legends` | Earlier batch recognized; current release unverified |
| [Russian Special Forces Pack](https://sp-mod.com/mod/3035/russian-special-forces-pack) | 2.0.2 | 4.1.6 | `com.wtt.russiansfpack` | No documented prior batch; needs original files |
| [Eco's WW2 Pack](https://sp-mod.com/mod/2884/ecos-ww2-pack) | 2.0.0 | 4.1.2 | `com.wtt.ecoww2pack` | Earlier batch recognized; current release unverified |
| [Franchi SPAS-12](https://sp-mod.com/mod/2883/franchi-spas-12) | 1.0.2 | 4.1.2 | `com.wtt.franchispas12` | No documented prior batch; needs original files |
| [Eco's Attachment Emporium](https://sp-mod.com/mod/2882/ecos-attachment-emporium) | 3.1.0 | 4.1.6 | `com.wtt.ecoattachmentemporium` | Earlier batch recognized; current release unverified |
| [WTT Clothing and Gear (CAG)](https://sp-mod.com/mod/2875/wtt-clothing-and-gear-cag) | 1.2.0 | 4.1.7 | `com.wtt.cag` | No documented prior batch; needs original files |
| [WTT Content Backport](https://sp-mod.com/mod/2512/wtt-content-backport) | 2.0.7 | 4.1.7 | `com.wtt.contentbackport` | No documented prior batch; needs original files |
| [WTT Armory](https://sp-mod.com/mod/2246/wtt-armory) | 3.0.0 | 4.1.7 | `com.wtt.armory` | Earlier batch recognized; current release unverified |

## First implementation

The new diagnostic matches known catalog aliases against the actual batch report. Full batches write `V44-CATALOG-COVERAGE.txt`. This is not a new compatibility fix; it is an explicit inventory and evidence tracker that does not change the existing per-mod repair guards. A folder alias cannot confirm the GUID or version. Missing, skipped, failed and ambiguous matches remain visible.

You can also audit an existing V43 batch without modifying anything:

```sh
python patcher/compatibility_catalog.py "PATH/TO/SUMMARY.json"
```

Six synthetic regression tests passed for catalog completeness, aliases, unknown/missing records, duplicate matches and malformed input.

## Acceptance checklist for each original mod

- [ ] User supplies the unmodified original release from the author and its applicable dependency list.
- [ ] Verify the actual local mod GUID, version, manifest and server DLL against the installed SPT 5.0.1 assemblies and CommonLib 4.x.
- [ ] Run static diagnostics without applying changes. Review unresolved references, conflicts and skipped assets; never force a repair based on a folder alias.
- [ ] Stage supported repairs with backups and compare before/after manifests and asset identities; preserve original assets.
- [ ] Test load, trader/inventory/gunsmith previews, equip, ADS and animations, audio, relevant quests, and raid stability as applicable. For clothing and gear, test wearables and the original client plugin separately.
- [ ] Verify repeat runs and restore behavior, and test supported dependency combinations. Content Backport and CAG need particularly careful dependency and duplicate-ID checks; do not assume legacy content is necessary on SPT 5.0.1.
- [ ] Mark confirmed results by exact release; do not publish blanket support.

No third-party mod files, game assets or code are included. Users must obtain the original files under their applicable terms. Use official compatible updates when available.

V43 on main remains unchanged. This branch is not a release and its bundled V43 ZIP has not been rebuilt.
