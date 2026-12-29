# V44 beta — Eco and WTT compatibility expansion

Target: SPT 5.0.1 + the user's locally installed WTT CommonLib 4.0.x. This branch contains the V44 beta test build source, not a certified stable release. V43 on main is unchanged.

## Exact original archive audit

Seven author-hosted release archives were downloaded privately for development. All size checks and 7-Zip header CRC checks passed. Only metadata/manifest inspection was performed; no vendor DLL was executed.

| Release | Original server GUID | Release / assembly version | Declared bundles | Client companion |
| --- | --- | --- | ---: | --- |
| Barrett MRAD | com.eco.mrad | 1.0.1 / 1.0.1 | 11 | none in archive |
| Eco WW2 Pack | com.wtt.ecoww2pack | 2.0.0 / 2.0.0 | 44 | none in archive |
| Franchi SPAS-12 | com.wtt.franchispas12 | 1.0.2 / 1.0.1 | 9 | none in archive |
| Russian SF Pack | com.eco.russiansfpack | 2.0.2 / 2.0.2 | 137 | none in archive |
| WTT Legends | com.wtt.legends | 1.3.0 / 1.3.0 | 90 | WTT-LegendsClient |
| WTT CAG | com.wtt.cag | 1.2.0 / 1.2.0 | 351 | WTT-CAG |
| WTT Armory | com.wtt.armory | 3.0.0 / 2.0.5 | 827 | WTT-ArmoryClient |

All seven manifests have their declared files. Armory has one undeclared bundle file; V44 reports and preserves it instead of assuming its dependency graph. The Franchi and Armory embedded assembly versions differ from the release labels; actual installed metadata is the source of truth. Attachment Emporium and Content Backport are existing support targets; the user requested no duplicate download or fresh audit of them.

## First compatibility implementation

- CAG declares Content Backport ^2.0.5 in its actual metadata. Before conversion, require exactly one installed original or deterministic V43-local Backport GUID, a verified version inside that range, and metadata declaring compatibility with the selected SPT release. If needed, update only that dependency GUID, preserve its version range, and reparse the output metadata. Missing, ambiguous, stale or unverified dependencies block CAG staging. Preserve the original Backport provider GUID during later conversions so batch order cannot invalidate this dependency. A previously locally renamed provider is not automatically renamed back.
- Conflict scanning now recognizes JSONC custom item definitions without rewriting files: 14 actual CAG JSONC custom-item files parsed, 260 recognized item definitions.
- Armory, CAG and Legends server reports explicitly require separate original client-plugin review. V44 does not rewrite or install their vendor client assemblies. Their original client plugins reference legacy spt-reflection and need actual 5.0.1 client testing.
- Archive inspection corrected the Russian SF GUID. Catalog folder matches are still only diagnostic.

## Validation and remaining work

156 Python unit tests and Go unpacker tests passed. The seven original server DLLs passed actual reference checks against the official SPT 5.0.1 and CommonLib 4.0.0 target assemblies and same-size metadata conversion/reparse. All 1,472 archive bundle headers were inspected. Barrett MRAD and Franchi SPAS-12 completed read-only and isolated apply scans with original SHA-256 snapshots unchanged; only their staged server DLLs changed. Game asset references were unavailable, so shader/audio/animation conversions were disabled in these smoke tests. No live game or Windows test was performed.

Next: run scans and stage all bundles using their current game shader and database references. Check unresolved APIs, bundle dependencies, wearable rendering, inventory/trader/gunsmith preview, ADS, animations, audio, applicable quests, and raid stability. Test restore and rerun. Do not mark any of these exact releases fully compatible until tested in game.

Only original patcher source, tests and diagnostic documentation are committed. No mod archives, original mod code, game assets, or modified mod outputs are included. Users supply originals; official upgrades take precedence.
