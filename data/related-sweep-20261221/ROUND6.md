# Round 6 - more app stores, datasets, security papers (2026-12-22)

New sources: IzzyOnDroid app index, Product Hunt Atom feed, Hugging Face
Datasets, five more arXiv queries.

Registry after merge: **1011 repos, 905 HN stories, 961 social, 626 npm
packages, 283 HF models, 88 Spaces, 166 papers, 83 datasets, 364 apps**.

## IzzyOnDroid (open-source Android repo)
- The repo index has 1,406 apps; 426 matched the domain keyword filter
  (300 stored). Examples: 2FA, ADB over WiFi, ADB Clipboard, AIS-catcher,
  Alpi Maps, Alternate (caller ID), AltLocationServices (BeaconDB).
- Index URL: `https://apt.izzysoft.de/fdroid/repo/index-v1.json`
  (fields live under `localized`, not at the app top level).

## Product Hunt (Atom feed)
- `https://www.producthunt.com/feed` is Atom, not RSS; 50 entries matched the
  AI/dev filter (40 stored): AgentWeb ("action layer for agents across the
  signed-in web"), Cape (agent+human canvas), CodeRabbit Secure, Aureum,
  Boski, Awake, Circul and others.
- Matching is keyword-broad (short terms like "ai" match inside words), so the
  list is exploratory, not curated.

## Hugging Face Datasets (83)
- `agentica-org/DeepScaleR-Preview-Dataset` (213 likes)
- `agents-last-exam/agents-last-exam` (139)
- `neulab/agent-data-collection` (121)
- `nebius/SWE-agent-trajectories` (108)
- `AI-companionship/INTIMA` (39), `tomvaillant/osint-tool-database` (27)

## New arXiv papers (70 more, 166 total)
Prompt injection:
- AgentWatcher: A Rule-based Prompt Injection Monitor (2026-04-01)
- Automatic and Universal Prompt Injection Attacks against LLMs (2024-03-07)

Agent security:
- A Comparative Evaluation of AI Agent Security Guardrails (2026-04-27)
- Agent Security Bench (ASB): Formalizing and Benchmarking Attacks and Defenses (2024-10-03)

Android agents:
- A3: Android Agent Arena for Mobile GUI Agents (2025-01-02)
- AgentDroid: Multi-Agent Framework for Detecting Fraudulent Android Applications (2025-03-15)

PWA / service workers:
- Categorizing Service Worker Attacks and Mitigations (2021-11-13)

## Channel status
- Accrescent: `/apps` returns 404; only the root page is served.
- Codeberg: HTTP 429 again (retry later).

Raw responses in `raw/`, merged data in `registry.json`.
