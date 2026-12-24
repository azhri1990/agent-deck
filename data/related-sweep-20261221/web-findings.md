# Related-ecosystem sweep - web findings (2026-12-21)

Scope: anything related to this session's domain - self-healing AI agent
control planes, JARVIS-style companions/orbs, OmniRoute, OpenCode/MCP, Termux
agent tooling, and open-source Android app stores. Collected via web search.

## 1. Agent control planes & self-healing infrastructure

| Project | What it is |
| --- | --- |
| [deghosal-2026/hiveplane](https://github.com/deghosal-2026/hiveplane) | Kubernetes-like control plane for AI agent fleets: register agents, budgets, permissions, task routing, workflow state. |
| [preloop/preloop](https://github.com/preloop/preloop) | Open-source AI agent control plane / software factory; governs tool and model calls. |
| [boundflow/boundflow](https://github.com/boundflow/boundflow) | Control plane for agents that take real actions: policy lifecycle, approvals, durable execution, audit receipts. |
| [adrianhihi/helix](https://github.com/adrianhihi/helix) | Self-healing infrastructure for AI agent payments; claims 90.3% auto-recovery. |
| [distil-labs/distil-self-healing-agent](https://github.com/distil-labs/distil-self-healing-agent) | Autonomous bug-fixing agent; control plane routes crash logs to owning tools. |
| [JFrog zero-touch remediation](https://investors.jfrog.com/news/news-details/2026/JFrog-Introduces-Zero-Touch-Remediation-to-its-Self-Healing-Software-Supply-Chain-Broadening-its-Footprint-through-Secure-Open-Source-Partnerships/default.aspx) | Vendor self-healing supply chain (context, not OSS). |
| [amux glossary: AI agent control plane](https://amux.io/glossary/ai-agent-control-plane/) | Definition/reference article, self-healing framed as interruption handling. |
| [arXiv 2608.01955](https://arxiv.org/html/2608.01955v1) | Vendor-agnostic self-healing architecture for data/AI pipelines. |

## 2. Mobile agent dashboards (Play Store)

- [Agent Works](https://play.google.com/store/apps/details?id=exchange.oex.app) - "full AI agent control plane in your pocket".
- [Agent Watch](https://play.google.com/store/apps/details?id=com.kollguard.agentwatch) - monitor coding agents, RPA bots, LLM pipelines.
- [AgentBoard](https://play.google.com/store/apps/details?id=com.agentboard.app) - AI agent analytics dashboard.
- [Agentlens AI](https://play.google.com/store/apps/details?id=com.agentlens) - AI operations / mission control.
- [OpenClaw AI Agent Dashboard](https://play.google.com/store/apps/details?id=com.liubowang.openclaw) - run OpenClaw on-device.
- [Delta Agents](https://play.google.com/store/apps/details?id=app.operatorbase.agents) - mobile companion to an agent dashboard.

## 3. JARVIS / companion orb projects

- [TheStack-ai/jarvis-orb](https://github.com/TheStack-ai/jarvis-orb) - 3D orb visualizing agent reasoning; MCP server.
- [cyber1443/jarvis-ai-orb-web-animation](https://github.com/cyber1443/jarvis-ai-orb-web-animation) - Three.js JARVIS orb React component with mood states.
- [samukbg/jarvis-live](https://github.com/samukbg/jarvis-live) - self-hosted voice JARVIS with live avatar delegating to coding agents.
- [alimaandev/Friday](https://github.com/alimaandev/Friday) - JARVIS-class desktop AI with Zen orb and plugin marketplace.
- [mohammedayanrafiq/JARVIS-ULTIMATE](https://github.com/mohammedayanrafiq/JARVIS-ULTIMATE) - assistant/agent with floating orb.
- [ethanplusai/jarvis](https://github.com/ethanplusai/jarvis) - voice layer over Claude Code.
- [serjdmitri/jarvis](https://github.com/serjdmitri/jarvis) - local-first voice assistant with sci-fi HUD.
- [usejarvis.tech](https://usejarvis.tech/) - commercial voice-first desktop companion.
- [personal-jarvis on PyPI](https://pypi.org/project/personal-jarvis/2.3.0/) - voice-controlled agent ecosystem.

## 4. Same-name "agent-deck" projects (name collision)

- [asheshgoplani/agent-deck](https://github.com/asheshgoplani/agent-deck) - terminal session manager for AI coding agents (Claude, Gemini, OpenCode, Codex...).
- [iamneilroberts/agent-deck](https://github.com/iamneilroberts/agent-deck) - phone-friendly control for local coding agents.
- [breakstring/agent-deck](https://github.com/breakstring/agent-deck) - hardware-console bridge for AI agents (MiraBox).

## 5. OpenCode / MCP ecosystem

- [awesome-opencode/awesome-opencode](https://github.com/awesome-opencode/awesome-opencode) - curated plugins, themes, agents.
- [awesome-market/awesome-opencode-plugins](https://github.com/awesome-market/awesome-opencode-plugins) - searchable plugin/skill radar.
- [weisser-dev/awesome-opencode](https://github.com/weisser-dev/awesome-opencode) - 108 agents, 15 skills.
- [opencode.fyi/mcp](https://opencode.fyi/mcp) and [opencode.im MCP](https://opencode.im/categories/mcp-integrations) - MCP catalogs.

## 6. OmniRoute

- [cheaper-inference/OmniRoute](https://github.com/cheaper-inference/OmniRoute) - the AI gateway this device runs.
- [@omniroute/opencode-provider](https://npmjs.com/package/@omniroute/opencode-provider) - OpenCode provider bridge.
- [docs/frameworks/OPENCODE.md](https://github.com/cheaper-inference/OmniRoute/blob/main/docs/frameworks/OPENCODE.md) - official integration docs.
- [ChrisCompton/omniroute](https://github.com/ChrisCompton/omniroute) - unrelated same-name gateway.

## 7. Termux AI tooling

- [Anon4You/Termux-Ai](https://github.com/Anon4You/Termux-Ai) - 20+ providers, tool calling, image generation.
- [AashooAiAgentCLI](https://aashoosharma.github.io/AashooAiAgentCLI/) - coding agent for Android/Termux.
- [r/termux thread](https://www.reddit.com/r/termux/comments/1xkwztm/running_ai_coding_agents_in_termux_whats_working/) - running OpenCode, Pi, etc. on-device.

## 8. Open-source Android app stores

- F-Droid, [Aurora Store](https://fdroid.gitlab.io/fdroid-website/en/packages/com.aurora.store), Accrescent, Obtainium, Zapstore, Aptoide.
- [2113apps/verified-android-apps](https://github.com/2113apps/verified-android-apps) - signature-checked APKs scanned for trackers.
- Comparison: [Android App Sources Compared](https://ungovernable.tech/kb/compare-android-app-stores).
