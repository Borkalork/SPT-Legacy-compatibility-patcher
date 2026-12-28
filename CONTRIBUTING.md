# Contributing

## Report a compatibility bug

[Open a compatibility bug](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/new?template=compatibility-bug.yml) or [browse existing issues](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues) first. For a new legacy mod, use the [legacy mod support request](https://github.com/Borkalork/SPT-Legacy-compatibility-patcher/issues/new?template=legacy-mod-request.yml). Include your exact SPT build, patcher version, CommonLib version, affected mod and version, affected item, repeatable steps, expected and actual behavior, and whether the same behavior occurs with a stock game item.

Include relevant, **redacted** `REPORT.txt`, `BUILD.txt` and `LogOutput.log` excerpts only. Remove account data, credentials, local personal information, and unrelated log content. Do not attach complete player profiles, game binaries, extracted game assets, or other creators' mod packages. Obtain all original mods through authorized sources.

## Development

- The launcher is pure source in `patcher/` and is packaged for local Windows execution.
- Keep all repair stages integrated with the single launcher, and preserve supported backups and rollback.
- Use installed stock references for migrations rather than guessed mappings or blanket native overrides.
- Change only the affected fields or assets; skip ambiguous cases and report them.
- Use synthetic fixtures for reproducible tests. Do not commit proprietary bundles, game assemblies, user data, or raw diagnostic logs.
- From the repository root, run `cd patcher`, `python -m pip install -r requirements.txt`, `python -m compileall -q .` and `python -m unittest discover -s tests -v` before proposing changes.
- Verify supported repairs in an actual SPT installation before labeling them as confirmed. A static pass alone is insufficient.

## Regression checklist for new releases

- Fresh setup and repair on a supported installation; previously repaired mods remain idempotent where possible.
- Backup/restore and meaningful output for skipped or unsupported assets.
- Correct single-shot/burst/full-auto audio where the original mod provides them.
- First-person behavior, reloads, ADS, and supported optics.
- Trader/inventory icons and gunsmith orientation.
- Original item behavior, quest data, server startup, and unmodified stock items.

Document what was tested, what was not, and known issues. Use reviewable branches or pull requests for changes; do not replace the last working release ZIP with unverified code.
