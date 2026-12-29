# V44 beta — players first

We built this project for the players who want to keep their own local SPT installations working. Legacy compatibility should be practical, transparent, and accessible while official updates are pending. This patcher is a stopgap, not a replacement for the original creators' work. Users must obtain and supply the original mods; no original mod files or modified vendor outputs are bundled or distributed. When a compatible official update arrives, use it.

## What's new in V44

- Exact SPT 5.0.1 and CommonLib 4.0.0 server assembly checks passed for Barrett MRAD, Franchi SPAS-12, Eco WW2 Pack, Russian SF Pack, WTT Legends, WTT CAG and WTT Armory.
- CAG's Content Backport dependency is checked against the actual locally installed provider; compatible deterministic V43 GUID aliases can be resolved without changing the required version range. Missing or ambiguous dependencies block staging.
- JSONC custom item definitions now participate in duplicate-ID checks.
- Undeclared bundles are reported, not guessed or silently rewritten.
- Armory, CAG and Legends retain their original client companions. Those clients need separate testing.

## Verification

- 156 Python unit tests and Go unpacker tests passed.
- 1,472 archive bundle headers checked, including client and undeclared entries.
- 7/7 server DLL metadata conversions validated against official target assemblies.
- Barrett MRAD and Franchi SPAS-12 passed read-only scans and isolated apply tests; their original files were unchanged and only the staged server DLL changed.
- All 4,460 portable payload files matched their recorded SHA-256 hashes.

**Beta:** Windows launch and actual raid, ADS, texture, audio, clothing, and client-plugin behavior are not certified. Use scan first, keep backups, and report reproducible problems. V43 stays the stable historical build. No claims of creator endorsement.

Report issues at https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues.
