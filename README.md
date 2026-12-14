# AbstractAssistant

AbstractAssistant is a gateway-native desktop assistant for the AbstractFramework ecosystem: a
macOS menu-bar app with a compact palette, voice questions from one press of the orb, and a small CLI.

The desktop client stays thin. AbstractGateway owns workflow discovery, durable runs, provider
connections, tool execution and policy, workspace policy, and multimodal defaults. The assistant
keeps only local state: your chats, window placement, downloads, and the overrides you choose for
this app.

```text
Tray / Palette / CLI -> AbstractGateway -> AbstractRuntime -> AbstractCore -> Providers
```

## What you get

- A menu-bar palette whose title tells you what the app is doing, with a session switcher fed by
  the gateway (your sessions from every device, optionally every client's) and a live gateway
  connection orb.
- A local [AbstractAvatar](https://github.com/lpalbou/AbstractAvatar) portrait as the voice control
  beside the composer (it ships with every install), with design and motion controls in
  [Appearance](docs/settings.md#appearance--window). It follows listening, speech, tools, waits and
  errors; until you enable it, the control shows a simple sound icon.
- Automations: schedule a conversation to run on the gateway at a fixed UTC interval or when an
  email arrives (with the result emailed to you if you want), read its runs
  as a chat, switch it off or on (**Active**), run it now, edit or archive it, answer the runs that wait for you, discuss a
  result, and get a tray notification only when a result is notable, a run fails or a run waits for
  you. See [docs/automations.md](docs/automations.md).
- What waits for you, everywhere: the app follows your event stream on the gateway, so the attention
  badge beside the session control and the menu-bar badge show the approvals, questions and new
  automation results across every conversation, within seconds. A click on the badge opens exactly
  what it counts. On
  one Mac you get one notification per item: the gateway's tray icon notifies first and the
  Assistant stays silent for what it already showed.
- Live run activity in the transcript: the current step, elapsed time, recent tool calls with
  their arguments and durations, and pause / resume / stop controls.
- Live replies: with **Stream replies** on (the default), the
  answer appears while the model writes it, with its reasoning folded away under **Thinking**;
  the finished answer replaces the live text.
- Tool approvals in a modeless sheet that shows the gateway's risk tier for each call and never
  blocks the palette; "always allow on this Mac" and per-chat trust for low-risk tools.
- Voice from the orb beside the composer: click it (or press ⌘⇧V) to ask one question by voice —
  it listens until you pause, sends, reads the reply aloud, then stops — with Listening, Thinking or
  Speaking shown above it; right-click it to dictate into the message box. Spoken replies stream
  from the gateway.
- A Settings window with seven sections: Connection, Models & reasoning (workflow, reasoning
  effort, reply streaming), Voice, Workspace (my default workspaces, this chat), Tools & permissions,
  Appearance & window, About. Every value says whether it is the gateway default or this app's
  override. About is also on the menu-bar icon (**About AbstractAssistant…**).
- Local, persistent overrides for every route the assistant drives (chat, voice, image, video,
  music, sound) that ride each request without touching the gateway's shared defaults.
- Per-answer statistics (tokens, tools, files, duration, model) with clickable detail views.
- One reconstruction of every run: on AbstractGateway 0.17.0 or later the desktop app, `assistant run`
  and the web Assistant (`web/`) render a run from the gateway's replay view (`GET /runs/{id}/view`
  and its stream): status, replies, tool rows and the approval or question wherever it waits come
  from the gateway, so an approval answered on another client closes here too. On an older gateway
  the app folds the run's ledger itself and says so.
- Your entities in the conversation: type `@` in the message box, pick an entity, and it answers
  under its own name and orb; several entities answer one after the other, and a message that
  names only entities goes to them alone (AbstractGateway 0.21.0 or later; see
  [Talk to your entities with `@`](docs/getting-started.md#talk-to-your-entities-with-)).
- Multi-attachment composer with an image gallery, drag and drop, and artifact previews.
- In your pocket and on your wrist: **AbstractAssistant for iPhone and Apple Watch** is one app
  (0.17.0, pre-release through TestFlight): the iPhone app carries the watch app, each signs in
  on its own and works without the other, and notifications reach you while the app is closed (Apple push, once your gateway
  has a push forwarder). The iPhone has the same conversations, tools and automations, with tab badges for
  what needs you ([phone/iphone/README.md](phone/iphone/README.md)); the watch talks to the same
  gateway by voice around the orb, answers approvals and questions, continues your sessions and runs
  your automations, and your avatar on the watch face shows what needs you
  ([watch/apple/README.md](watch/apple/README.md)).

## For AI agents

Register and use the [AbstractAssistant agent skill](https://github.com/lpalbou/AbstractAssistant/tree/main/skills/abstractassistant)
to operate the terminal CLI and its gateway connection. Copy `skills/abstractassistant/` from the
repository version you use into your agent's skills directory.

## What's new

0.21.0 shows two small round buttons while you scroll the conversation or an automation's runs, to go
to the beginning or to the latest message. See the [0.21.0 release notes](CHANGELOG.md#0210---2026-12-14).

0.20.0 lets you change everything about an automation from the desktop Assistant, including the provider,
model and reasoning it runs on, and restart one that hit a problem (with AbstractGateway 0.25.0 such an
automation comes back by itself). See the [0.20.0 release notes](CHANGELOG.md#0200---2026-11-29).

0.19.1 shows a picture the assistant generated on its answer again when you reopen or reload a
conversation (also generated video and audio). See the
[0.19.1 release notes](CHANGELOG.md#0191---2026-11-18).

0.19.0 lets you talk to your entities from the desktop Assistant, as in the web Assistant and the
other AbstractFramework apps: type `@`, pick a name, and it becomes a chip in your sentence. Each
entity you mention answers in the conversation, one after the other, under its own name and orb; a
message that names only entities goes to them alone, and a reloaded conversation still shows who
wrote each answer. It needs AbstractGateway 0.21.0 or later. See
[Talk to your entities with `@`](docs/getting-started.md#talk-to-your-entities-with-) and the
[0.19.0 release notes](CHANGELOG.md#0190---2026-11-14).

0.18.3 makes reasoning and MTP follow the chat model: MTP depths are offered only for a model the
gateway says supports MTP, changing the model puts both back on Gateway default, and a saved value
the model cannot use is never sent. A failed run now shows the gateway's own error, word for word.
See the [0.18.3 release notes](CHANGELOG.md#0183---2026-11-07).

0.18.2 makes a press of the orb one question by voice: it listens until you pause, sends what you
said, reads the reply aloud, then stops listening until your next press. The orb sits on its own
slightly transparent panel so it stays readable over any window, and a failed run now says why in
plain words, with what to do. See the
[0.18.2 release notes](CHANGELOG.md#0182---2026-11-07).

0.18.0 ships the activity avatar with every install, folds paused automations under "Paused · N" and archived ones under "Archived · N" in
the switcher, and the activity avatar looks toward the pointer only when its design has eyes. The
desktop palettes are now the kit's current ones (ui-kit 0.9.14). See
the [0.18.0 release notes](CHANGELOG.md#0180---2026-11-04).

0.17.0 adds the optional desktop activity avatar (the `avatar` extra), automations that open as
the chat with a sectioned editor, tool approvals in words, Off / Ask / Auto tool settings, and the
web Assistant's Avatar conversation view. See the [0.17.0 release notes](CHANGELOG.md#0170---2026-11-02).

## Install

```bash
pip install "abstractassistant[voice]"
```

The activity avatar ships with every install (since 0.18.0); turn it on in **Settings → Appearance**.
The `avatar` extra is kept so older install lines still work; it adds nothing.

The `voice` extra adds local microphone capture (dictation and voice conversations). The base
install covers text chat, spoken replies and gateway-backed media; STT and TTS run on the gateway
either way.

Requirements: Python 3.10+, an AbstractGateway you can reach (0.16.0 or later for the voice
library and the chat-wide tool policy; an older gateway keeps the labeled local grant and refuses
the voice library's requests; 0.19.0 or later for read marks shared across your devices, without
which conversation cards show no unread marks; 0.21.0 or later for `@` mentions of your
entities). AbstractCore is installed as a
dependency (its minimum version is set in `pyproject.toml`). macOS is the primary tray target;
Linux and Windows may work but are not packaged to the same standard.

## Quick start

Start a local gateway for development:

```bash
export ABSTRACTGATEWAY_AUTH_TOKEN="your-shared-token"
abstractgateway serve --host 127.0.0.1 --port 8080 --flows-dir "$PWD/abstractgateway/flows/bundles"
```

Launch the tray assistant:

```bash
assistant
```

Run a single terminal turn:

```bash
assistant run --prompt "Search the web for the latest OpenAI news and summarize it with sources."
```

Connection overrides:

```bash
assistant --gateway-url http://127.0.0.1:8080 --gateway-token "$ABSTRACTGATEWAY_AUTH_TOKEN"
```

`--gateway-url` on its own is enough when you have already signed in to that gateway: the app
reuses the sign-in saved in `~/.abstractassistant/gateway_connection.json`.

If the gateway runs the AbstractGateway console, the simplest way to start the assistant is
**Open** on its card there: the console launches the app already signed in as you, and the app
remembers that sign-in for later launches. The console can sign in only an Assistant it launches,
so quit a running Assistant before you click **Open**.

Each turn runs the gateway's default workflow for the assistant (`abstractassistant.agent.v1`).
When the gateway sets none, the app runs its built-in orchestrator, the
`abstractassistant-orchestrator` workflow it publishes to your tenant catalog. You can pick
another assistant workflow in Settings → Workflow; the list holds only the assistant
workflows the gateway says you can run (what your admin made available, plus your own:
`GET /api/gateway/bundles?executable_for=abstractassistant.agent.v1`).

## Defaults and durability

The gateway is the source of truth for the published workflow, provider and model defaults, tool
inventory and approval defaults, workspace policy, run history, waits and artifacts.

The desktop client stores under `~/.abstractassistant/`:

- `preferences.json` — this app's overrides and preferences (model routes, reasoning effort,
  reply streaming, workspace grant, voice options, tool modes, hotkey, window size)
- `gateway_connection.json` — gateway URL and sign-in state
- `session_cache.json`, `sessions/` — a rebuildable cache of the gateway's sessions (local labels,
  cached transcripts, each session's workspace); the sessions themselves live on
  the gateway
- `automations_notified.json` — which automation notifications were already shown; automations
  themselves live on the gateway
- downloads and cached audio

## Documentation

Start with [docs/README.md](docs/README.md).

- [docs/INSTALLATION.md](docs/INSTALLATION.md)
- [docs/getting-started.md](docs/getting-started.md)
- [docs/settings.md](docs/settings.md)
- [docs/voice.md](docs/voice.md)
- [docs/automations.md](docs/automations.md)
- [docs/architecture.md](docs/architecture.md)
- [docs/api.md](docs/api.md)
- [docs/faq.md](docs/faq.md)
- [docs/troubleshooting.md](docs/troubleshooting.md)
- [docs/adr/README.md](docs/adr/README.md)
- [phone/iphone/README.md](phone/iphone/README.md) — the native iPhone app and its [release history](phone/iphone/CHANGELOG.md)
- [watch/apple/README.md](watch/apple/README.md) — the Apple Watch app

## Development

```bash
pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen python -m pytest tests/basic -q
```

## Project links

- Contributing: [CONTRIBUTING.md](CONTRIBUTING.md)
- Security: [SECURITY.md](SECURITY.md)
- Code of conduct: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- Changelog: [CHANGELOG.md](CHANGELOG.md)
- Acknowledgments: [ACKNOWLEDGMENTS.md](ACKNOWLEDGMENTS.md)
- License: [LICENSE](LICENSE)
