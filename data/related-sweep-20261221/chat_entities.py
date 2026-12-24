#!/usr/bin/env python3
"""Chat-entity consolidation sweep (2026-12-23).

Every named product/entity mentioned in this chat is checked against
registry.json; only the missing ones are fetched (GitHub repo search, top
hit by stars) and merged. Resumable: raw responses cached as raw/cn__*.json.
"""
import json
import os
import time
import urllib.parse
import urllib.request

HERE = __file__.rsplit("/", 1)[0]
RAW = HERE + "/raw"
UA = {"User-Agent": "agent-deck-sweep/1.0"}

ENTITIES = [
    # gateways
    "OmniRoute", "APInex", "FreeAPIAI", "Requesty", "OpenRouter", "LiteLLM", "Portkey",
    "Helicone", "Kilo Gateway", "Vercel AI Gateway", "Cloudflare AI Gateway",
    # editors / terminals
    "V3Code", "T3 Code", "Void Editor", "VS Code", "Cursor", "Zed", "Lapce", "Neovim",
    "Helix", "Micro editor", "Alacritty", "WezTerm", "Warp", "Tabby", "Windows Terminal",
    "Termux", "Acode", "Xed editor", "code-server", "xterm.js", "node-pty", "dinotty",
    "ovis", "termbeam", "mobitty", "webtun", "nterminal", "bubbletea", "Textual",
    "Rich", "yazi", "jquery.terminal", "vue-web-terminal",
    # assistants / companions
    "airi", "Open-LLM-VTuber", "Duix-Mobile", "CopilotKit", "pipecat", "Mycroft",
    "Dicio", "leon", "lobehub", "kalliope", "Home Assistant", "Flowise", "gpt4free",
    "AstrBot", "openhuman", "zeroclaw", "nanoclaw", "agenticSeek",
    # agents / frameworks
    "hermes-agent", "Agent-Reach", "ECC", "Ponytail", "learn-claude-code", "dify",
    "autogen", "letta", "AutoGPT", "OpenHands", "MetaGPT", "ruflo", "deer-flow",
    "haystack", "agentscope", "nanobot", "TradingAgents", "career-ops", "paperclip",
    "pentagi", "ARTEX", "worldmonitor", "deepseek-harness", "DeepCode",
    "DeepSeek-Reasonix",
    # infra this chat runs on
    "context-mode", "CodeRabbit", "OpenCode", "OmniRoute", "Agent Deck",
]


def get(url, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def cached(name, fetch):
    path = f"{RAW}/cn__{name}.json"
    try:
        with open(path) as f:
            return json.load(f), False
    except FileNotFoundError:
        data = fetch()
        with open(path, "w") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        return data, True


def norm(s):
    return (s or "").lower().replace(" ", "").replace("-", "").replace("_", "").replace(".", "")


def in_registry(reg, entity):
    n = norm(entity)
    if not n:
        return True
    for section in ("repos", "packages", "apps", "models", "spaces"):
        for e in reg.get(section, []):
            k = norm(e.get("key")) or norm(e.get("name"))
            if n == k or n in k:
                return True
    return False


def main():
    os.makedirs(RAW, exist_ok=True)
    reg = json.load(open(HERE + "/registry.json"))
    seen, entities = set(), []
    for x in ENTITIES:
        if x.lower() not in seen:
            seen.add(x.lower())
            entities.append(x)

    missing = [x for x in entities if not in_registry(reg, x)]
    print(f"entities: {len(entities)} | already in registry: {len(entities) - len(missing)} | missing: {len(missing)}")
    print("missing:", ", ".join(missing))

    errors, found = [], 0
    for ent in missing:
        slug = urllib.parse.quote(ent, safe="")
        def fetch(ent=ent):
            u = f"https://api.github.com/search/repositories?q={urllib.parse.quote(ent)}&sort=stars&per_page=1"
            return json.loads(get(u)).get("items", [])
        try:
            items, fresh = cached(f"github__{slug}", fetch)
            if fresh:
                time.sleep(5)  # 10 req/min unauthenticated
            if not items:
                print(f"{ent}: no GitHub hit")
                continue
            r = items[0]
            k = ("git", r["full_name"])
            existing = {(e.get("group"), e.get("key")): e for e in reg["repos"]}
            if k in existing:
                ex = existing[k]
                if "chat-entities" not in ex["channels"]:
                    ex["channels"].append("chat-entities")
                if ent not in ex["keywords"]:
                    ex["keywords"].append(ent)
            else:
                reg["repos"].append({"group": "git", "key": r["full_name"], "channels": ["chat-entities"],
                                     "keywords": [ent], "name": r["full_name"], "url": r["html_url"],
                                     "stars": r.get("stargazers_count", 0), "lang": r.get("language"),
                                     "desc": (r.get("description") or "")[:200]})
            found += 1
            print(f"{ent}: {r['full_name']} ({r.get('stargazers_count')})")
        except Exception as e:
            errors.append({"entity": ent, "error": str(e)})
            print(f"{ent}: ERROR {e}")

    reg["generated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    reg["counts"]["repos"] = len(reg["repos"])
    json.dump(reg, open(HERE + "/registry.json", "w"), ensure_ascii=False)
    json.dump(errors, open(HERE + "/errors-chat-entities.json", "w"), indent=1)
    print(f"resolved {found}/{len(missing)} missing entities | repos now {len(reg['repos'])} | errors: {len(errors)}")


if __name__ == "__main__":
    main()
