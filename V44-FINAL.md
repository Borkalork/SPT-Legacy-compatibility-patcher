# V44 Final — Native SPT 5.0.1 + CommonLib 4.0

The project maintainer confirmed V44 Beta 7 was functional in their installation. V44 Final promotes the **same tested source and portable build** rather than introducing untested code changes. The launcher retains the Beta 7 label and START-BETA7.cmd.

## What changed since V43

- Native SPT 5.0.1 and CommonLib 4.0 compatibility improvements, including supported older WTT CAG and SPAS-12 metadata.
- A verified native-only CAG dependency route; Content Backport is not required for that route.
- Safer Windows file replacement, metadata file-handle handling, backups and rollback.
- Static relinking of CAG material references when a unique declared dependency is identifiable.
- Runtime fallback for missing or broken verified CAG gear material slots. Neutral matte and smoked-glass surfaces are approximations, not restored original textures.
- Targeted icon cache refresh; prior supported audio, shader, optics, animation, ADS, preview and quest repairs retained.

## Installation

Download the named source ZIP, inspect the source, extract outside the live mods folder, and run START-PATCHER.cmd. First-time setup may require Python dependencies and .NET 10 SDK. Close Tarkov, SPT server and TCF before repair. Install your own original mods and CommonLib 4.0. Use Repair & install all, check the report and keep backups.

The separately packaged portable ZIP uses START-BETA7.cmd; its release-asset upload has not yet been confirmed. Do not confuse the older V43 executable with this release. Earlier V43 VirusTotal detections remain unresolved; a fresh independent V44 scan has not been performed. Do not bypass security warnings.

This is the independent patcher's final V44 build, not an official SPT, WTT, or upstream mod release. Compatibility is not guaranteed for every mod or version. No original mod archives, game assets or patched vendor outputs are distributed. Obtain the originals from their creators and respect their terms. Upstream compatible releases are encouraged. Please report reproducible issues via GitHub Issues; do not harass or target creators or communities.
