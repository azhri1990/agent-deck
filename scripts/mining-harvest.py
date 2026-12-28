#!/usr/bin/env python3
"""
Mining script for agent-deck: Harvest metadata from local GitHub backups.
Generates one JSON file per repository and an aggregate summary.
The JSON schema is: {"generated":"YYYYMMDD","query":"<repo>","count":1,"items":[{repo, stars, desc, url, updated}]}
Also produces a summary file with all repositories.
"""
import json
import os
import subprocess
import datetime

BASE_DIR = "/data/data/com.termux/files/home/github-backup"
DATA_DIR = "/data/data/com.termux/files/home/agent-deck/data"
DATE = datetime.datetime.now().strftime("%Y%m%d")

# Helper to convert repository directory name to key-friendly slug

def slug_from_name(name: str) -> str:
    return name.replace("-", "_").replace("_", "_").upper()

# Retrieve repository metadata using git and gh CLI

def get_repo_info(repo_path: str):
    try:
        url = subprocess.check_output(["git", "-C", repo_path, "remote", "get-url", "origin"], text=True).strip()
    except Exception:
        return None
    if not url:
        return None
    # Parse owner/repo
    if url.startswith("git@github.com:"):
        owner_repo = url.split(":", 1)[1]
        if owner_repo.endswith(".git"):
            owner_repo = owner_repo[:-4]
    elif url.startswith("https://github.com/"):
        owner_repo = url.replace("https://github.com/", "")
        if owner_repo.endswith(".git"):
            owner_repo = owner_repo[:-4]
    else:
        return None
    # Query gh API
    try:
        info = subprocess.check_output(["gh", "repo", "view", owner_repo, "--json", "nameWithOwner,stargazerCount,description,url,updatedAt"], text=True)
        data = json.loads(info)
        return {
            "nameWithOwner": data.get("nameWithOwner", ""),
            "stargazerCount": data.get("stargazerCount", 0),
            "description": data.get("description", ""),
            "url": data.get("url", ""),
            "updatedAt": data.get("updatedAt", ""),
        }
    except Exception:
        return None


def main():
    items = []
    for entry in sorted(os.listdir(BASE_DIR)):
        repo_dir = os.path.join(BASE_DIR, entry)
        if not os.path.isdir(repo_dir):
            continue
        # Skip the example repo we don't want to mine
        if entry.lower() == "singapore-streets-pwa":
            continue
        info = get_repo_info(repo_dir)
        if not info:
            # If we can't fetch metadata, skip this repo
            continue
        slug = entry.replace("-", "_").replace(" ", "_").lower()
        item = {
            "repo": info["nameWithOwner"],
            "stars": info["stargazerCount"],
            "desc": info["description"],
            "url": info["url"],
            "updated": info["updatedAt"],
        }
        # Write per-repo file
        per_repo_path = os.path.join(DATA_DIR, f"mined-{slug}-{DATE}.json")
        with open(per_repo_path, "w", encoding="utf-8") as f:
            json.dump({"generated": DATE, "query": entry, "count": 1, "items": [item]}, f, indent=2)
        print(f"Wrote {per_repo_path}")
        items.append(item)
    # Summary file
    summary_path = os.path.join(DATA_DIR, f"mined-github-backup-{DATE}.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump({"generated": DATE, "query": "github-backup", "count": len(items), "items": items}, f, indent=2)
    print(f"Wrote summary {summary_path} with {len(items)} repos")

if __name__ == "__main__":
    main()
