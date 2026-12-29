"""Read-only V44 development coverage audit for the nine Forge profile listings.

Names are candidate identities, not proof of a particular mod version or GUID.
This code never edits, downloads, loads, or executes any original mod or DLL.
"""
from __future__ import annotations
import argparse
import json
import re
from pathlib import Path

CATALOG = [
    {
        "name": "Barrett-MRAD",
        "version": "1.0.1",
        "spt": "4.1.6",
        "guid": "com.eco.mrad",
        "creator": "Eco",
        "url": "https://sp-mod.com/mod/3599/barrett-mrad",
        "aliases": [
            "BarrettMRAD",
            "Eco-MRAD",
            "MRAD"
        ],
        "previously_processed": False
    },
    {
        "name": "WTT-Legends",
        "version": "1.3.0",
        "spt": "4.1.7",
        "guid": "com.wtt.legends",
        "creator": "Eco",
        "url": "https://sp-mod.com/mod/3422/wtt-legends",
        "aliases": [
            "WTTLegends"
        ],
        "previously_processed": True
    },
    {
        "name": "Russian Special Forces Pack",
        "version": "2.0.2",
        "spt": "4.1.6",
        "guid": "com.wtt.russiansfpack",
        "creator": "Eco",
        "url": "https://sp-mod.com/mod/3035/russian-special-forces-pack",
        "aliases": [
            "RussianSFPack",
            "Eco-Russian-SF-Pack",
            "Russian-SF-Pack",
            "Eco-RussianSFPack"
        ],
        "previously_processed": False
    },
    {
        "name": "Eco's WW2 Pack",
        "version": "2.0.0",
        "spt": "4.1.2",
        "guid": "com.wtt.ecoww2pack",
        "creator": "Eco",
        "url": "https://sp-mod.com/mod/2884/ecos-ww2-pack",
        "aliases": [
            "Eco-WW2-Pack",
            "EcoWW2Pack"
        ],
        "previously_processed": True
    },
    {
        "name": "Franchi SPAS-12",
        "version": "1.0.2",
        "spt": "4.1.2",
        "guid": "com.wtt.franchispas12",
        "creator": "Eco",
        "url": "https://sp-mod.com/mod/2883/franchi-spas-12",
        "aliases": [
            "FranchiSPAS12",
            "Eco-SPAS-12",
            "Eco-Franchi-SPAS-12"
        ],
        "previously_processed": False
    },
    {
        "name": "Eco's Attachment Emporium",
        "version": "3.1.0",
        "spt": "4.1.6",
        "guid": "com.wtt.ecoattachmentemporium",
        "creator": "Eco",
        "url": "https://sp-mod.com/mod/2882/ecos-attachment-emporium",
        "aliases": [
            "Eco-Attachment-Emporium",
            "EcoAttachmentEmporium"
        ],
        "previously_processed": True
    },
    {
        "name": "WTT Clothing and Gear (CAG)",
        "version": "1.2.0",
        "spt": "4.1.7",
        "guid": "com.wtt.cag",
        "creator": "probablyEukyre",
        "url": "https://sp-mod.com/mod/2875/wtt-clothing-and-gear-cag",
        "aliases": [
            "WTT-CAG",
            "WTTClothingAndGear"
        ],
        "previously_processed": False
    },
    {
        "name": "WTT Content Backport",
        "version": "2.0.7",
        "spt": "4.1.7",
        "guid": "com.wtt.contentbackport",
        "creator": "GrooveypenguinX",
        "url": "https://sp-mod.com/mod/2512/wtt-content-backport",
        "aliases": [
            "WTT-Backport",
            "WTTContentBackport"
        ],
        "previously_processed": False
    },
    {
        "name": "WTT Armory",
        "version": "3.0.0",
        "spt": "4.1.7",
        "guid": "com.wtt.armory",
        "creator": "Tron",
        "url": "https://sp-mod.com/mod/2246/wtt-armory",
        "aliases": [
            "WTTArmory"
        ],
        "previously_processed": True
    }
]

def _key(name):
    # Strip an explicit trailing semantic version, not arbitrary digits in names.
    name = re.sub(r"[-_ ]v?\d+\.\d+\.\d+(?:[-_]\d+)?$", "", name, flags=re.I)
    return re.sub(r"[^a-z0-9]+", "", name.casefold())

def audit(rows):
    """Correlate reported batch folders to catalog aliases without authorizing repairs."""
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Expected batch SUMMARY.json row list")
    output = []
    for mod in CATALOG:
        keys = {_key(x) for x in [mod["name"], mod["guid"], *mod["aliases"]]}
        matches = []
        for row in rows:
            name = row.get("name")
            if isinstance(name, str) and _key(name) in keys:
                status = row.get("status", "UNKNOWN")
                matches.append({"folder":name, "batch_status":str(status),
                                "report":row.get("report")})
        state = ("NOT REPORTED" if not matches else
                 "AMBIGUOUS — MULTIPLE ROWS" if len(matches)>1 else
                 "REPORTED — VERSION AND IN-GAME STATUS UNVERIFIED")
        output.append(dict(mod, audit_status=state, batch_rows=matches))
    return output

def render(rows):
    results = audit(rows)
    lines = ["V44 development catalog — SPT 5.0.1", 
             "Read-only batch correlation, NOT a compatibility certification.",
             "Forge listing snapshot: 2026-12-29. Mod identity/version requires local evidence.",
             ""]
    for row in results:
        lines.append(f'{row["name"]} {row["version"]} (upstream SPT {row["spt"]}) — {row["audit_status"]}')
        for match in row["batch_rows"]:
            lines.append(f'  {match["folder"]}: {match["batch_status"]}')
        lines.append(f'  GUID: {row["guid"]} | {row["url"]}')
    return "\n".join(lines) + "\n"

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path, help="Existing V43/V44 batch SUMMARY.json")
    args=parser.parse_args()
    print(render(json.loads(args.summary.read_text(encoding="utf-8-sig"))), end="")

if __name__=="__main__":
    main()
