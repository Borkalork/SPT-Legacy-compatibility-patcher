# Changelog

Changes are listed by released patcher build. Confirmed play-test results are separated from static validation.

## V21 — current experimental build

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
