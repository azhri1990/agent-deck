# Mined: AI agents (2026-12-23)

Requested: "mine all ai agent".
Method: GitHub topic sweep (ai-agent, ai-agents, agent, autonomous-agents,
llm-agent, multi-agent, agent-framework; 30 each) + F-Droid (agent) + npm
(ai-agent, agent-framework), merged into the durable registry
(+49 repos, +28 packages, 0 errors; `ai_agents.py`).

## Category map (top signals)

### Agent frameworks / SDKs
langgenius/dify (164k), microsoft/autogen (62k), deepset-ai/haystack (27k),
agentscope (38k), letta (26k: memory-centric agents),
NirDiamant/agents-towards-production (22k), conductor (33k),
@microsoft/agent-framework (npm).

### Autonomous agents
Significant-Gravitas/AutoGPT (189k), paperclip (124k), ruvnet/ruflo (85k,
swarm orchestration), BaaRai/ARTEX (50k), pentagi (37k, autonomous pentest),
Jobs_Applier_AI_Agent (33k), OpenHands (96k: coding agent with sandboxed
runtime).

### Coding / harness agents
deepseek-harness (299k), learn-claude-code (82k), hermes-agent (275k),
nanobot (51k), DeepCode (17k), DeepSeek-Reasonix (36k), Ponytail (218k).

### Multi-agent orchestration
MetaGPT (72k), deer-flow (87k), ruflo (85k), nanobot,
agents-towards-production.

### Domain agents
TradingAgents (127k), career-ops (90k), daily_stock_analysis (79k),
worldmonitor (96k), JavaGuide-based agent tutorials (160k).

### Already on this device (signals we live by)
hermes-agent (installed, Hermes CLI), Agent-Reach (installed skill,
Panniantong/Agent-Reach 123k), ECC (vaulted cherrypicks, 327k),
Ponytail (installed skill, 218k), learn-claude-code (harness-engineering
vault).

### Android / npm
F-Droid "agent" returned only domain helpers (no new general agent apps).
npm: @microsoft/agent-framework, inkeep agent SDKs, kapaai, diagrid,
animalabs, happyvertical.

## The dominant architectures

1. **Agent loop**: plan -> tool call -> observe -> repeat (ReAct), with a
   harness around it (context management, compaction, permissions).
2. **Tool protocol**: MCP has become the standard boundary; most new
   frameworks ship MCP servers/clients.
3. **Sandboxed runtime**: agents execute in containers/sandboxes
   (OpenHands, pentagi) separate from the host.
4. **Multi-agent topologies**: supervisor/worker, swarm, graph
   (MetaGPT roles, deer-flow, ruflo swarms).
5. **Memory-centric agents**: letta-style memory blocks persisted across
   sessions.
6. **Domain agents**: vertical agents (trading, pentest, jobs, career)
   wrapping the same loop with domain tools.

## Agent Deck mapping

Have: MCP server (agent-deck namespace), execsa delegation, agent roster,
companion memory (prefs/events), selfheal, skills.

Candidates (not started):
1. **Agent session graph in the deck**: visualize running/queued agent
   sessions (subagent + execsa) as nodes - ruflo/MetaGPT-style topology
   view over our existing session data.
2. **Memory blocks for companion** (letta-style): structured, editable
   memory sections instead of flat prefs - companion memory as MCP tools.
3. **Per-agent sandbox**: OpenHands-style isolated workdir per delegated
   agent (we already have proot + worktrees).
4. **Autonomous goal loop**: AutoGPT-style objective queue in Agent Deck
   (create goal -> self-assign -> verify) - fits the existing self-heal
   ledger.
5. **Agent registry view**: show which frameworks are installed on this
   device (Hermes, OpenCode, Aider, Codex, Goose, Cline, Crush, Pi) with
   versions - the sweep registry already has the metadata.
