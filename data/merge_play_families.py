#!/usr/bin/env python3
"""Merge Play Store package ids into vendor families (one entry per family).

Reads the play_batch*.json sweeps plus the packages installed on this phone
(`pm list packages -3`) and writes play_families.json, then refreshes the
play_families source in all_registry.json. Raw batches are left untouched, so
the merge is a derived view and can be re-run safely.
"""
import glob
import json
import os
import subprocess
from datetime import datetime

DATA = os.path.dirname(os.path.abspath(__file__))

# Package namespace prefix -> (family slug, display label). Longest prefix wins,
# so a specific namespace can carry its own family later without reordering.
KNOWN = {
    "com.protectstar": ("protectstar", "Protectstar"),
    "com.tplink": ("tplink", "TP-Link"),
    "org.torproject": ("torproject", "Tor Project"),
    "com.hihonor": ("honor", "Honor"),
    "com.microsoft.office": ("ms-office", "Microsoft Office"),
    "ai.opencode": ("opencode", "Opencode"),
    "ai.sol.opencode": ("opencode", "Opencode"),
    "app.getopencode": ("opencode", "Opencode"),
    "com.opencode": ("opencode", "Opencode"),
    "com.gws.opencode": ("opencode", "Opencode"),
    "dev.opencode": ("opencode", "Opencode"),
}
PREFIXES = sorted(KNOWN, key=len, reverse=True)


def family_of(pkg: str):
    for pre in PREFIXES:
        if pkg == pre or pkg.startswith(pre + "."):
            return KNOWN[pre]
    parts = [p for p in pkg.split(".") if p]
    slug = ".".join(parts[:2]) if len(parts) >= 2 else pkg
    return slug, slug


def installed_packages():
    try:
        out = subprocess.run(
            ["pm", "list", "packages", "-3"],
            capture_output=True, text=True, timeout=120,
        ).stdout
    except Exception:
        return []
    return [l.strip().removeprefix("package:") for l in out.splitlines() if l.strip()]


def collect_packages():
    ids = set(installed_packages())
    for f in glob.glob(os.path.join(DATA, "play_batch*.json")):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        if isinstance(d, dict):
            ids.update(d.keys())
    # Package ids only: dotted, no spaces, no titles.
    return {p for p in ids if "." in p and " " not in p and "/" not in p}


def write_atomic(path: str, doc) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w") as fh:
        json.dump(doc, fh, indent=1)
    os.replace(tmp, path)


def main():
    pkgs = collect_packages()
    fams = {}
    for p in sorted(pkgs):
        slug, label = family_of(p)
        fams.setdefault(slug, {"label": label, "packages": []})["packages"].append(p)

    doc = {
        "generated": datetime.now().astimezone().isoformat(timespec="seconds"),
        "source": "pm list packages -3 + play_batch*.json",
        "total_packages": len(pkgs),
        "families": dict(sorted(fams.items())),
    }
    out = os.path.join(DATA, "play_families.json")
    write_atomic(out, doc)

    reg_path = os.path.join(DATA, "all_registry.json")
    reg = json.load(open(reg_path))
    sources = reg.setdefault("sources", {})
    old = sources.get("play_families", {})
    sources["play_families"] = {
        "file": len(os.path.basename(out)),
        "entries": len(fams),
        "data": len(pkgs),
    }
    # Preserve the registry's total semantics: adjust by this source's delta.
    reg["total_entries"] = reg.get("total_entries", 0) + len(fams) - old.get("entries", 0)
    reg["generated"] = doc["generated"]
    write_atomic(reg_path, reg)
    print(f"families={len(fams)} packages={len(pkgs)} total_entries={reg['total_entries']}")


if __name__ == "__main__":
    main()
