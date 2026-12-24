# Mined: AI assistants (2026-12-23)

Requested: "mine all ai assistant".
Method: GitHub topic sweep (ai-assistant, personal-assistant, voice-assistant,
virtual-assistant, jarvis, chatbot, ai-companion; 30 each) + F-Droid
(assistant, chatbot) + npm (ai-assistant, voice-assistant), merged into the
durable registry (+97 repos, +23 apps, +30 packages, 0 errors;
`ai_assistants.py`).

## Category map (top signals)

### AI assistant frameworks / platforms
openhuman (43k), **CopilotKit (39k: in-app AI copilot framework)**,
zeroclaw (34k), nanoclaw (31k), **lobehub (87k: agent/AI UI platform)**,
leon (18k: personal assistant with skills), rakazo (12k),
**pipecat (18k: voice agent framework)**, agentscope (38k),
agenticSeek (28k: local Manus alternative).

### Voice assistants
freefall (40k), Mycroft core (6.6k: the classic OSS voice assistant),
kalliope (1.8k), **Dicio (F-Droid: fully offline voice assistant for
Android)**, pipecat.

### Virtual assistants / companions
**airi (52k: AI virtual character companion)**, **Open-LLM-VTuber (15k:
voice + Live2D companion)**, **Duix-Mobile (8.4k: Android digital-human
avatar)**, feynman (10k), Magick (Oneirocom).

### JARVIS-style
OpenUltron (3k), kalliope, J.A.R.V.I.S (1.5k), JARVIS-on-Messenger,
javis-os (1.1k).

### Chatbots / agent platforms
system_prompts_leaks (75k), gpt4free (67k), Flowise (56k),
nanobot (51k), AstrBot (49k).

### Android (F-Droid)
Dicio (offline voice assistant), Home Assistant companion (minimal),
TaskerHA, poet assistant, drill press, screenshot assistant, kTrip -
mostly domain-specific assistants, the notable general ones are Dicio and
Home Assistant.

### npm
voice-assistant packages (dsh-voice-assistant family, create-voice-assistant,
fractn/react-native-ai-sdk...), mostly thin wrappers.

## The dominant architectures

1. **Voice pipeline**: wake word -> VAD -> STT -> LLM -> TTS (Mycroft,
   Dicio offline, pipecat, Open-LLM-VTuber).
2. **Companion persona**: character/avatar + long-term memory + emotion
   (airi, Open-LLM-VTuber, Duix-Mobile).
3. **In-app copilot**: UI-aware assistant embedded in the host app,
   shared chat state and tools (CopilotKit).
4. **Skill-based personal assistant**: pluggable skills + memory
   (leon, Mycroft, Home Assistant).
5. **Claw-style self-improving agents**: zeroclaw/nanoclaw/openclaw family.

## Agent Deck mapping

Have: `companion.py` JARVIS-style copilot (SQLite prefs/events, learns
preferences, APP_KNOWLEDGE answers, recommendations), skills view, docs
endpoint, Android WebView shell, self-heal.

Candidates (not started):
1. **Voice companion**: offline STT (whisper.cpp models are already in the
   registry; ollama has local models) + TTS; Dicio proves fully offline
   voice assistant on Android is feasible. Follow the pipecat pipeline
   shape (VAD -> STT -> LLM -> TTS).
2. **Avatar overlay**: Duix-Mobile (Android digital human) or a Live2D
   overlay like Open-LLM-VTuber, paired with the companion.
3. **CopilotKit-style in-app copilot**: companion chat embedded in every
   Agent Deck page with shared state - we already have the companion API,
   it just needs UI in the shell.
4. **Skill-based assistant growth**: leon-style skill manifests for
   companion capabilities (mirrors OpenCode skills).
5. **Wake word**: Porcupine/openWakeWord style hotword in the WebView
   shell is not feasible; a Termux-side wake word service would be.
