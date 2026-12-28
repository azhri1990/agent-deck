#!/usr/bin/env python3
"""Reconcile agent-deck MINING-* DOCS_ALLOWED refs vs data/mined*.json files.

Usage:
  python3 scripts/mine-reconcile.py            # from agent-deck root
  python3 scripts/mine-reconcile.py --root /path/to/agent-deck

Exit code 0 when missing==0 and unreferenced==0.
Prints counts and lists any problems.
"""
from __future__ import annotations
import argparse, os, re, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    args = ap.parse_args()
    root = os.path.abspath(args.root)
    server = os.path.join(root, 'server.py')
    data = os.path.join(root, 'data')
    text = open(server, encoding='utf-8', errors='replace').read()
    refs = re.findall(r'"(MINING-[^"]+)":\s*"(data/[^"]+\.json)"', text)
    missing = [(k, v) for k, v in refs if not os.path.exists(os.path.join(root, v))]
    ref_paths = {v for k, v in refs}
    mined = ['data/' + fn for fn in os.listdir(data) if fn.startswith('mined') and fn.endswith('.json')]
    unreferenced = [f for f in sorted(mined) if f not in ref_paths]
    print(f'mining_refs={len(refs)} missing={len(missing)} unreferenced={len(unreferenced)}')
    for k, v in missing:
        print(f'MISSING\t{k}\t{v}')
    for f in unreferenced:
        print(f'UNREFERENCED\t{f}')
    return 0 if (not missing and not unreferenced) else 1

if __name__ == '__main__':
    sys.exit(main())
