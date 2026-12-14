# Changelog

All notable changes to AbstractAssistant are documented in this file. Entries describe what
changed for users and contributors; design history lives in `docs/adr/` and `docs/backlog/`.

## [Unreleased]

## [0.21.0] - 2026-12-14

### Added

- **Go to the beginning or the latest while you scroll a chat.** Scrolling the conversation or an
  automation's runs (wheel, trackpad, scroll bar or scroll keys) shows two small round buttons at
  the bottom right, **Go to the beginning** above **Go to the latest**. They hide about 1.4 s after you
  stop, stay while the pointer is on them, and each is hidden when you are already at its end. The
  conversation following a reply never shows them. Messages keep a narrow margin at the right for
  them in both, so the buttons never cover a message or its actions. The iPhone app gets the same buttons
  (see its [release history](phone/iphone/CHANGELOG.md)).

## [0.20.0] - 2026-11-29

### Added

- **Choose the model an automation runs on.** Edit → How now has Provider, Model, and Reasoning &
  speed (reasoning level and MTP depth), the same lists and labels as Settings. The first choice,
  "Workflow / Gateway default", names the model it resolves to today. A saved model the gateway no
  longer lists reads "(not listed)" with a warning. Nothing changes until you press Save, and a
  provider without a model is refused with one sentence. The automation's ⋯ menu shows its model.
- **Run an automation at a given time.** Edit → When now changes an interval ("every 8 hours") into
  a daily, weekly or monthly time ("every day at 08:00") and back. The automation keeps its time zone
  and its limits; its next run is the next time on the new schedule.
- **Failed automations have their own group.** In the Automations list, automations that stopped sit
  under **Failed · N**, between the list and Paused, open by default. Fold it to hide them. Whether
  Failed, Paused and Archived are open is remembered the next time you open the app.
- **Turn a stopped automation back on.** A failed automation can be edited, archived, and turned back
  on with its **Active** switch or its **Restart** button. Its view says "This automation hit a problem
  and has not restarted by itself. You can restart it now." and, on its own line, what the gateway says
  happened ("It stopped on 7 Nov while starting run #38."), with **Restart** beside them; it says "Back
  on. Next run: …" once the gateway has it running again. One that cannot be restarted shows only the
  gateway's sentence, without the button. A paused automation shows the gateway's reason for the pause too. When its workflow is no
  longer installed, Edit marks it "(not installed)" and asks you to choose another one before saving.
- **See what a running automation is doing.** The run in progress shows one line under its
  "Running" badge: how long it has been running, what it is doing ("Search the web for AI news"),
  and how many steps it has done. It refreshes every 3 seconds while you look at it. It needs
  AbstractGateway with the live line; an older gateway shows "Running" as before.

### Changed

- **An automation opens at the start of its newest run**, not at the bottom of its last answer. A
  run waiting for you, or a result you have not seen, still comes first. A later refresh never moves
  the view, and "Load older runs" keeps what you are reading in place.
- **Edit no longer closes silently on an emptied task.** Clearing the task (or the title) and pressing
  Save now says "Task is required." (or "Title is required.") and keeps the sheet open.
- In the Automations list, the Failed, Paused and Archived rows show whether they are open or folded.

## [0.19.1] - 2026-11-18

A picture the assistant generated now shows on its answer when you reopen the conversation.

### Fixed

- **Generated pictures show again in a reopened conversation.** When you reopen or reload a
  conversation, an answer that came with a picture the assistant generated shows that picture, as
  it did live, instead of a plain file or nothing. The same holds for generated video and audio.

## [0.19.0] - 2026-11-14

Talk to your entities from the desktop Assistant: type `@`, pick a name, and each entity you mention
answers in the conversation, one after the other. It works the same way as in the web Assistant and
the other AbstractFramework apps. Mentions need AbstractGateway 0.21.0 or later. The web Assistant
keeps its own release history in [web/CHANGELOG.md](web/CHANGELOG.md).

### Added

- A package agent skill teaches terminal execution, gateway selection and sign-in recovery.

- **Mention an entity with `@`.** Type `@` at the start of your message or after a space, and a list
  opens: **Assistant** first, then the entities you may mention. Type a few letters to narrow it,
  move with ↑ and ↓, pick with Return or Tab, or close it with Esc. The name you pick becomes a chip
  inside your sentence, with the entity's orb and name; Backspace removes it like a word. A name you
  already picked is not offered again.
- **Each entity answers in turn.** When you send, the entities you mentioned are asked one after the
  other, in the order they appear in your message, so each one sees the answers given before it. An
  entity named twice is asked once. While an entity answers, a bubble with its name and moving dots
  stands in the conversation; its answer takes that place, headed by the entity's orb and name.
- **A message to your entities is for them only.** A message that names entities and not
  **Assistant** goes to those entities: the assistant does not answer it, and the conversation shows
  no thinking card and no "no written reply" line. Pick **Assistant** in the list as well to ask it
  too. A message without mentions goes to the assistant as always.
- **Your words show once, with their chips.** The message you sent keeps its chips. Rest the pointer
  on a chip, or reach it with Tab, to see the entity's card: its orb, its name and what it is doing.
- **When an entity cannot answer, you are told.** An entity already in another conversation is
  skipped with one sentence ("Castor is in another conversation."): its bubble goes at once and the
  next entity is still asked. An entity that cannot answer says why, and your words go back to the
  message box with only the entities that did not answer still as chips; sending them again asks
  only those, and an answer already given is returned instead of asked again. Adding a new attachment
  sends a new turn with that file rather than replaying the earlier text-only request. On a gateway without
  mentions, the line reads "This gateway does not offer mentions yet."
- **A reloaded conversation names who wrote each answer.** Each answer is headed by the entity that
  wrote it, your words show once, and the answers to one message keep the order they came in. This
  comes from the gateway, so another device shows the same.
- **Writing while your entities answer.** A message you send while only entities are answering
  waits until their answers are in, then goes as a message of its own ("Your message will send when
  the answers are in."). A message that mentions entities, sent while the assistant is writing a
  reply, waits for that reply in the same way. **Stop** ends this client's asking: no further entity
  is asked, and a late answer is not appended locally. A turn already in flight may remain in the
  gateway's durable history.

## [0.18.3] - 2026-11-07

Reasoning and MTP now follow the chat model, and a failed run shows the gateway's own error.

### Changed

- **MTP only for models that support it.** Settings → Models offers **Off** and the MTP depths only
  when the gateway's capability card for the selected chat model says MTP is supported. For any
  other model the MTP depth list stays on **Gateway default**, is disabled, and says why: the
  gateway's sentence, else "This model does not support MTP.", with the gateway's own reason under
  **Technical details**. The words are the ones the other AbstractFramework apps use.
- **Changing the model resets reasoning and MTP.** Choosing another chat provider or model, or going
  back to Gateway default, puts Reasoning and MTP depth back on **Gateway default** and saves it.
- **A failed run shows the actual error.** The line under the conversation reads "The run failed: "
  followed by the gateway's own error text, word for word. A long error takes two lines ending with
  "… Click to read the whole error"; the click opens all of it in a window you can scroll and copy
  from, titled by what you clicked. The Assistant no longer guesses a cause from an error's text:
  0.18.2's explanation for MTP errors is gone, a workflow catalog error is shown as the gateway
  wrote it, a voice the gateway refused shows the gateway's reason, and `assistant run` recognises
  a sign-in problem from the gateway's HTTP status only. Gateway words in tooltips and notices are
  shown as text, never rendered as a web page.

### Fixed

- **A saved MTP depth no longer breaks every run with a model that has no MTP.** Before each run the
  Assistant reads the capability card of the model that will answer and sends only the MTP value
  and reasoning level that model can use; when the card cannot be read, no MTP depth is sent. MTP
  **Off** is always sent as chosen, so a gateway default that turns MTP on never overrides it. A
  depth saved for one model (for example depth 2 with "require acceleration") was sent with an
  endpoint model that has no MTP, and the gateway refused every run. Your saved settings are not
  changed on disk: the value is simply not sent, and the next model change resets it.

- **Connection and error tooltips show text as written**: a gateway error such as an HTML error page is shown as text,
  never rendered.
- **A cloned gateway-default voice that the gateway refuses** no longer stops for a manual Play: with the error-name
  check gone, playback takes the normal fallback (one more attempt, then the default voice).

## [0.18.2] - 2026-11-07

A press of the orb now asks one question by voice and then stops listening, like the Apple Watch
app. The orb stays readable over any window, and a failed run says why in plain words.

### Changed

- **One question per press.** Click the orb (or press ⌘⇧V) and speak: about one second of silence
  ends your question, it is sent, the reply is read aloud, and the microphone stays closed until
  your next press. Before, the voice conversation listened again after every reply, so a quiet room
  could be turned into messages such as "Thank you." that were sent on their own. Click the orb
  while it listens to send what you said right away; if you have not spoken yet, or say nothing for
  about five seconds, nothing is sent and the orb says "I didn't hear anything". Esc while it
  listens cancels the question; once your words are sent, Esc ends the voice question but not the
  run, whose reply is then read aloud only if Read new replies aloud is on.
- **Simpler voice menu and settings.** The orb's right-click menu no longer has a **Microphone**
  item, and Settings → Voice no longer has the **Barge-in** choice: the microphone is closed while
  a reply is read, so there is nothing to pause or keep open. **Voice conversation (⌘⇧V)** is ticked
  while a question is in progress and unticks by itself when it is over. Your other voice settings
  are unchanged.
- **The orb is readable on any background.** It sits on its own slightly transparent panel with a
  fine edge, in a tone of your theme that stands out from both white and black, so the orb and its
  "Listening", "Thinking" or "Speaking" label stay clear over a white web page as well as over a
  dark desktop, in light and dark themes alike.

### Fixed

- **A failed run says why.** Instead of only "The run failed before it wrote a reply.", the
  conversation names the cause of the run's own failure and what to do when the Assistant
  recognises it. For example, when the chat model cannot use the MTP speed-up the request asked
  for: "This model can't use the MTP speed-up (speculative decoding) this request asked for. In
  Settings → Models, set MTP depth to Off, or choose a model that supports it." For any other
  cause, hover over the line to read what the gateway reported.

## [0.18.1] - 2026-11-07

The desktop voice control moves into the composer: the animated orb beside the message box starts
and ends a voice conversation and shows what the assistant is doing. Read aloud recovers on its own
after a failed check and reads folder paths and the signs ≥, ≤ and ≠ as words. On Apple Watch, Home is now the
conversation screen and Notes can be captured from it; Watch and iPhone can keep their sign-in when
you disconnect. The web Assistant has its own release, 0.1.1 ([web/CHANGELOG.md](web/CHANGELOG.md)).
The Watch and iPhone changes reach you with their next TestFlight build.
The desktop palette file now matches ui-kit 0.9.15; its colours did not change, so the app looks the same.
It needs AbstractVoice 0.20.1 or later (installed with it), whose adaptive microphone levels let a quiet microphone move the orb too.

### Added

- **Notes on Apple Watch.** Watch Home offers Notes beside Sessions and Automations: write or
  dictate a thought and save it to your AbstractNote notebook. A draft stays until it is saved or
  you discard it, and saving the same note again never creates a second copy.

### Changed

- **The orb is the desktop voice control.** The animated avatar sits beside the composer instead of
  above the conversation, which gives the conversation more room. Click it to start or end a voice
  conversation (or press ⌘⇧V); click it while a reply is being read to stop reading. Right-click it
  for its switches, each ticked while it is on: **Voice conversation (⌘⇧V)**, **Microphone** (during
  a conversation: ticked while it listens, untick it to pause listening; greyed out while the
  assistant works or speaks, when the microphone is closed anyway), **Dictate into the message
  box** and **Read new replies aloud**. The composer's separate microphone button and the voice
  status strip are gone. With the avatar turned off, the same control shows a simple sound icon.
- **The orb says what is happening.** "Listening", "Speaking" or "Thinking" appears above it; it
  shows nothing when idle. It moves with the reply's sound and with your microphone level, and it
  shows a focus outline only when you reach it with the keyboard. New installs start with the
  Watch Hover design.
- **The composer.** Send appears when there is a draft or an attachment, and Stop stays visible
  while a run is going. Longer drafts make the message box taller, and small windows put the header
  controls on a second row. A voice conversation keeps your unfinished draft: what you say while
  it is open is added to it and not sent on its own, and a notice says so. Esc ends voice before
  it hides the window.
- **What you say is transcribed sooner.** With the default Voice setting (pause the microphone
  while the assistant speaks), 1.02 seconds of silence (it was 1.5) ends what you said and starts
  the transcription, in a voice conversation and while dictating. With **Keep the mic open** it
  stays at 0.9 seconds, and dictation after such a conversation uses 0.9 seconds too.
- **A voice that the gateway rejects is not replaced.** When a cloned or selected voice fails the
  gateway's check, the reply is not read with the default voice instead; press Play to try the same
  voice again. Other failures (the audio output, an empty first chunk, the network) keep their own
  message and still fall back to preparing the whole reply with the same voice.
- **Fewer speech notices.** Speaking no longer shows a notice naming the output device and volume;
  you still get a warning when the output is muted or very quiet. Notices are shorter, with the
  details in the logs.
- **Apple Watch Home is the conversation screen.** Tap the orb to start talking right there. The
  area below switches between the current conversation and Sessions / Automations without losing
  the current turn; sessions and automations open on the same screen, and **Discuss something
  else** goes back to the list so the orb starts a fresh conversation.
- **Keep your sign-in when you disconnect (Watch and iPhone).** On iPhone, Disconnect now asks, as
  the watch already did, whether to keep the sign-in on the device to reconnect later or to sign
  out and forget it. On both, keeping it works even when the gateway cannot be reached.

### Fixed

- **Read aloud recovers by itself.** If the check for speech support failed (for example while the
  gateway was starting), pressing Play checks again in the background and then reads the reply,
  without a second click. Stop cancels it while the check is still running. The check asks the
  gateway only about voice, so slower media checks no longer delay speech; it needs no gateway
  upgrade (gateways before 0.20.2 answer with their full list, which works as before).
- **Folder paths and three signs are read as words.** A path is read with "slash" between its
  parts ("~" as "home", "." and ".." as "current directory" and "parent directory"), and ≥, ≤ and ≠
  as "greater than or equal to", "less than or equal to" and "not equal to". This stops a cloned
  voice from repeating itself on a reply that lists folders. The words are English whatever the
  reply's language; the ASCII forms (>=, <=, !=) are left as they are. The text on screen is
  unchanged.
- **Tooltips wait before they appear.** Every desktop tooltip (links, detail cards, moving between
  items) waits at least 200 ms, and Esc cancels one that is about to appear. Hovering the orb no
  longer changes its border or background.

## [0.18.0] - 2026-11-04

Avatars ship with every install. The switcher folds paused and archived automations into their own
sections, and the activity avatar follows the pointer only with a design that has eyes. The web Assistant gets its first npm release.
The "Paused · N" section needs AbstractGateway 0.20.0; an older gateway shows the list as before.
The desktop palettes are now the kit's current ones (ui-kit 0.9.14); their colours were already the same, so the app looks as before.

### Added

- **Assistant (web) on npm.** The web Assistant is published as `@abstractframework/assistant`
  (0.1.0), so AbstractGateway's **Apps → Assistant (web) → Install** works on any machine. It has
  its own release history: [web/CHANGELOG.md](web/CHANGELOG.md).

### Changed

- **Avatars ship with every install.** `abstractavatar` (0.1.1 or later) is a base dependency, so
  `pip install abstractassistant` brings the activity avatar on macOS, Linux and Windows; turn it on
  in **Settings → Appearance**. The `avatar` extra stays as an alias that adds nothing, so
  `abstractassistant[avatar]` still installs.
- **Paused automations fold under "Paused · N" in the switcher.** The Automations tab draws the
  gateway's order (active ones first, most recent activity first) and keeps the paused ones behind a
  "Paused · N" row that opens them on a click. A gateway that does not serve sections (0.19.0 and
  earlier) shows the list as before.
- **Archived automations in the switcher: one "Archived · N" section.** The archived listing is read
  from the gateway and drawn folded at the end of the Automations tab, like Paused; the "Show
  archived" button is gone (it could show nothing: the gateway leaves archived automations out of
  its default listing). The filter also finds paused and archived automations while their section
  is closed.
- **Only an avatar with eyes looks at the pointer.** The activity avatar follows the pointer when its
  design has eyes (AbstractAvatar's catalog says which: `hover`, `eye`, the watch designs with eyes);
  orbs and forms stay still and are not redrawn when the pointer moves.

## [0.17.0] - 2026-11-02

The desktop palette gains an optional activity avatar, automations that open as the chat with a
sectioned editor, tool approvals in words and Off / Ask / Auto tool settings; the web Assistant is
redesigned around the Watch-style voice orb and gains the Avatar conversation view; conversations
and read marks stay synchronized across desktop, web, iPhone and Watch. The iPhone and Apple Watch
apps have their own release histories: [iPhone](phone/iphone/CHANGELOG.md) and
[Apple Watch](watch/apple/CHANGELOG.md).

### Added

- **Avatar conversation view (web Assistant).** Choose **Avatar** in the conversation header for a
  second view over the same work: the avatar shows activity, short subtitles carry discoveries,
  choices and questions, and **Conversation history** opens the full exchanges. Permission requests
  use plain actions and decision icons with the assistant's public explanation ("Why I'm asking")
  when the gateway serves one; **Review details** opens the ordinary view. You can guide a running
  task by typing or speaking, pin a public update with **Reply to this**, and choose visual and audio
  **Conversation cues** separately (audio off by default). See [web/README.md](web/README.md#avatar-conversation-view).
- **Session tool grants by name (desktop).** The tool approval's Allow menu approves one named tool,
  or every tool currently enabled, for the rest of the conversation, through the gateway's session
  tool policy; saved defaults are unchanged.

- **Desktop activity avatar:** an optional, locally generated AbstractAvatar portrait beneath the
  palette header, with design and motion controls in Appearance. It follows listening, speech,
  tools, thinking, waits and errors; it releases its native renderer while hidden. Install the
  `avatar` extra to enable support. The menu-bar icon and its controls are unchanged.

- **Choosing a voice plays it** (backlog 1076). Settings → Models → Voice output: picking a voice plays a short
  sample through the desktop's own speech path with the voice just chosen; a play/stop button beside the list
  replays or stops it; a newer choice stops the older sample; "Synthesizing a sample…", "Playing a sample…" and
  "The sample did not play: <reason>." say what happens. Nothing plays when Settings opens, and a reply being read
  aloud is never cut by a sample (the kit's voice picker, AbstractUIC `AfVoiceSection`).

### Changed

- **AbstractVoice 0.19.5 or later** (was 0.19.3) for the base install and every voice extra
  (`voice`, `apple`, `gpu`, `all`): the desktop's stalled-speech recovery and its non-blocking Stop
  use the player's playback status, stream recovery and non-blocking stop, which 0.19.5 provides.
- The new `avatar` extra (`pip install "abstractassistant[avatar]"`) installs AbstractAvatar 0.1.0 or
  later for the desktop activity avatar.

- The web chat composer is the shared rounded multiline composer (AbstractUIC panel-chat 0.7.0),
  styled once by the shared component, in the chat and in the Docs drawer. It carries a microphone in
  the Conversation and Avatar views; it feeds the same recording as the orb, and either one stops it.

- Tray conversation and automation cards use regular two-line titles, compact facts, darker
  surfaces, clear unread/attention markers and small hover/focus archive actions. Conversation
  reads synchronize through the Gateway ledger; automation controls live in the detail view.

- **Web Assistant:** Watch-inspired animated orb, tap/hold voice, playback controls,
  searchable conversations, avatar/state previews and responsive layouts, composed
  from AbstractUIC. Streaming diagnostics and usage move into optional Details.
  Read aloud now follows the existing voice setting; opening history stays silent,
  and sending or changing conversations stops previous speech. Replay-view answers
  no longer show a false “without a written reply” notice.

- Apple Watch's **Needs you** page refreshes on open and shows checking, retry and
  confirmed-empty states. Overlapping waits reads cannot restore older requests.

- **Desktop conversations stay synchronized across devices.** The selected chat refreshes when
  another device starts or finishes a run, when the palette opens, and after reconnection.
  Updates arriving during a refresh are retained, and delayed results cannot replace another
  session's transcript.

- **The automation's tool-approval card reads in one glance** (operator ruling 2026-10-29; the kit's card does the
  same, AbstractUIC 0073). It opens with "The Assistant wants to use these tools:" in bold, the card's only bold.
  The count line is gone. Each call is one bullet on one line: the coloured tool word, then plain text, cut with an
  ellipsis to the card's width, with the whole call on its tooltip. Approve and Deny are unchanged.

- **The web app's account is the kit's ONE account widget** (operator ruling 2026-10-29: the docs button, Appearance,
  About and the account are the same kit components in every app). The browser app already composed its header from
  the kit (`AfAppShell`: Docs assistant, Appearance, About, `identity: "menu"`); on ui-kit 0.9.5 the signed-in account
  was an identity menu beside a Disconnect pill. ui-kit 0.9.6 (pinned here, was 0.9.5) renders one button with the
  person icon, the name and the connection light, its menu holding Signed in as, Gateway, Copy user id and Disconnect.
  Test: `web/src/top_bar_set.test.tsx`.
- **Tool approvals read as sentences, never JSON** (operator QA 2026-10-29, kit backlog 0068).
  - The automation approval card listed `fetch_url {"include_full_content": false, …}`.
  - It now reads "Fetch the page fda.gov/news-events/…/public-meeting-10282026 (summary only, without links)": the
    verb tinted, the key argument bold, the options muted. Repeated tools are counted ("2 web searches, 2 page
    fetches").
  - A tool without a template shows "Key: value" lines.
  - The words are the kit's: `core/tool_call_words.py`, checked against the kit's shared cases
    (`assets/tool_call_words.cases.json`).
- **The automation editor is a sheet with sections** (operator QA 2026-10-29, backlog 1080).
  - The inline Edit form overlapped the conversation, and its rows were cut and stacked. The workflow showed as
    `basic-agent@0.0.5:81795ea9`.
  - Edit now opens a sheet. **What** has the title and the task, now editable. **When** has the interval or the
    calendar rule. **How** has the workflow by its readable name, the memory of earlier runs and the workspaces.
    **Tools** shows the automation-level state at a glance and each tool's **Off** / **Ask** / **Auto** as icons.
    **Delivery** has the email result. Each section has its icon, and **Cancel** / **Save** stay visible.
  - Saving stores the tools as the definition's own approvals. A run that was waiting to approve tools now all on
    Auto continues without another click: the gateway resolves the waits a revision grants, for every client, and this
    app only refreshes. A run still waiting says which tools keep it waiting.
- **Settings → Tools speaks the kit's vocabulary** (operator, 2026-10-28; backlog 1077): every tool and every group
  reads **Off / Ask / Auto** in that order (AbstractUIC `TOOL_MODE_LABELS`); the group head carries the same control
  ("All <toolset> tools"), showing the tools' one state or **Mixed**, and replaces **All auto** / **All ask**. Group
  Auto reaches only the tools of risk 2 or lower whose destination the assistant does not choose, and says so in the
  kit's sentence, naming the tools that stay. A tool the gateway does not offer is Off and read-only with "Not
  offered by the gateway: <reason>" (the approval sheet's chip says the same, not "Disabled on gateway"); a row set
  differently from the gateway's default shows "Default: Ask"; a tool whose default the gateway did not say reads
  "The gateway did not say whether this tool asks first; Ask is assumed." **Use gateway defaults** clears this
  app's whole layer (a choice stored for a tool the gateway does not offer no longer survives it). The automation
  tool picker (Off / On) shows the same "Not offered" line and its group acts only on offered tools. The chat
  toolbar's tools button says "Tools & permissions: N tools on, M without asking". Rebuilding the list no longer
  paints the old panels under the new ones.

- **An automation opens as the chat** (operator, 2026-10-28; backlog 1070). Its runs read as the chat's exchanges: a
  compact system line in words ("Scheduled run 1 · Oct 9 at 11:06 PM", "Run now · run 4 · Today at 7:12 AM"), the
  task as your bubble (the runtime's "[Trigger schedule@1 · occurrence 1 · fired …]" line and, for an email, feed or
  webhook run, its framed input are never shown; the line counts it: "Email received · run 3 · 2 new emails") and the
  result as the chat's reply card with its time, copy and **speaker**. The chat's composer stays underneath: what
  you write continues the automation as a new session from its latest finished run (or the run you chose with
  **Discuss here** in its ⋯ menu), the composer says "Continuing as a session…" meanwhile, and the session opens
  with "Continued as a session from “<title>” (run N)." and **Back to the automation**. The automation links the
  newest session it was continued as ("Continued as a session on Oct 27"). The per-run "Discuss this run" button
  and its field are gone. The chat's draft is kept aside while an automation is open and comes back on leaving;
  choosing a chat or + New chat leaves the automation.
- **The automation header is chips and icons**: the title (one line, full title on hover), one status chip, one
  schedule chip ("Every 24 h"), one next-run chip ("Next in 3 h · 11:06 PM"), the Active switch and icon buttons
  for Run now / Stop / Edit / Archive (name and reason in the tooltip). The workflow ("basic-agent 0.0.5", no
  digest), the workspaces summary, the context mode and **Copy automation id** moved to a ⋯ menu. No raw id or
  reason code is shown (ADR 0043).
- **Message footer chips open a structured card** (the kit's stat detail): "Tokens · 7,586 total" with Usage
  (model calls, Input / Output / Total), Prompt cache ("not reported" when the ledger has none) and the footnote
  "From the run ledger; summed across this turn and its child runs."; Tools, Files, Time and Model cards likewise.
  It opens on hover or keyboard focus (every chip is reachable with Tab) and closes on Escape; the plain grey
  multi-line tooltips are gone.
- **Settings → Models: two quieter blocks** (operator ruling 2026-10-29).
  - **Replies** is one line, "Stream replies [toggle]": no title and no paragraph. What it does, and a gateway
    without live replies, is said in the switch's tooltip.
  - **Chat model** keeps one description, "The model that answers chat turns and drives tools; override it for this
    app only." The "Gateway default (derived from Text input): … / This app: using the gateway default." box text is
    gone: the dropdown already says it uses the gateway default, and the two lines stay on the route's tooltip.

### Fixed

- The tray's discussion card names its automation on one elided line ("About <title>", the full
  title on hover); a long automation title no longer runs past the card.
- The web conversation's **Conversation | Avatar** view choice is a 44 px target on touch screens.
- Opening a conversation whose last turn failed or was cancelled marks it read: its shown prompt
  is the whole turn when there is no answer.
- A read receipt for a turn that has since moved on no longer blocks the receipts that follow it.

- Native tool approval stays above the floating palette on macOS, including after the palette
  is raised.

- Tray conversation/automation picker aligns with its header control, stays within that
  control's monitor after delayed updates, and limits its height so long lists scroll.

- Web conversation read receipts wait for earlier history to finish restoring before acknowledging the opening snapshot.

- Conversation consumption persists through the Gateway for shared web, Watch and iPhone unread state. Web cards have clearer spacing and attachment previews use one fitted header.

- Paused streamed speech no longer expires or trusts a stale completion callback. Output
  stalls get one attempt to reopen and continue pending speech with the matching AbstractVoice
  player. Stop remains responsive while an output opens; late completions cannot reset a replayed
  message or a newer voice conversation.

- Cross-device approval updates clear the matching desktop prompt and tray state. Attention
  clicks reopen the pending gate in an already-selected conversation. The active watch follows
  subsequent requests after a single approval without granting permission to the next request.

- iPhone reconnects reconcile attention before posting local notifications, suppress consumed
  history and withdraw known-resolved alerts. Shared Apple attention replay uses explicit gateway
  attention records rather than generating extra alerts for quiet run completions.

- Apple voice previews use a longer sample. Watch voice-match failures show readable retry
  guidance rather than a truncated technical error.

- Apple Watch Settings shows the chosen voice's friendly name. Streamed speech prepares the next
  audio piece ahead of playback, and interrupted streams or playback failures report an error
  instead of silently completing a partial reading. See the [Watch changelog](watch/apple/CHANGELOG.md).

- Opening the macOS menu-bar palette releases the tray menu before restoring prompt focus, so keyboard input and spaces reach the editor.

- **Settings stack from the top on every tab** (operator QA 2026-10-28; backlog 1076). On Models → Voice output
  (TTS), Voice input and the media routes, the route form no longer opens a ~40 px gap under its title, help and
  state lines: the route list beside it is as tall as its ten routes and the form column now ends in a stretch
  instead of handing the surplus to its labels. `test_no_settings_section_claims_empty_height` checks every tab and
  every route.
- **What waits for you is a badge on the session control, and it opens exactly what it counts** (operator QA
  2026-10-29, backlog 1078).
  - The text banner ("A conversation is waiting for you · 1 new result from your automations · Open") is gone. In
    its place is the kit's attention badge: the inbox icon and a count, with the lines in its tooltip.
  - Before, Open switched the chat to an automation's backing session (`automation:<id>`). That showed an old
    briefing with nothing pending, and the approval it counted was never shown.
  - Now a run of an automation that waits opens that automation's view, where the run carries Approve / Deny. A new
    result opens its automation, and viewing it marks it seen. What the open view shows is not counted while it is
    open, so the count drops and a second click goes to the next thing instead of a blank page.

- **"Speak replies aloud" no longer reads a session's existing answer** when the session is opened, switched to or
  recovered at launch (a reattach to a run that is already over): only a reply of a run seen live in the palette is
  spoken (operator 2026-10-29; the rule of AbstractUIC's `readAloudStep`). A voice conversation follows the same rule.
- A user bubble's text height is computed for the width it really gets (the bubble minus its time and copy
  button) from the start; it was computed for the full width, and the card claimed more height than it was given
  until the next layout pass.
- The web Assistant builds with `@abstractframework/panel-chat` 0.6.4 (was 0.6.3; ui-kit stays 0.9.5, app-server 0.1.13). From the kit: a message's stamp carries the date when it is not from today ("Yesterday · 10:52 PM", "Oct 21 · 10:52 PM"; the full date on hover), the speaker stays on every assistant message while the voice is available (disabled with its reason while a reply is still being written), and the "files changed" chip opens the same structured detail as the tokens, tools and time chips (AbstractUIC backlog 0064, the message footer spec). The desktop mirrors the spec natively (alignment tracked separately).
- **The attention badge opens at what needs you** (operator 2026-10-29, backlog 1082). Clicking it opened the
  automation at the top of its conversation, with the approval card out of view. It now scrolls to the waiting card
  of that run (else the first unresolved wait, else the first new result) and outlines it for a moment. The
  approval card's tool lines use the standard text colour instead of the dimmed one, so they read well on the dark
  card.
- **Message stamps in the kit's words** (backlog 1076 §3, split from #20). The stamps follow AbstractUIC panel-chat's
  `formatMessageStamp`, which the web Assistant uses since panel-chat 0.6.4:
  - "Yesterday · 10:52 PM";
  - "Oct 1 · 10:52 PM", with no zero-padded day;
  - "Oct 21, 2025 · 10:52 PM" for another year;
  - a bare date as its day alone;
  - no stamp at all for a malformed timestamp, never the raw text.

## [0.16.5] - 2026-10-28

The web Assistant on AbstractUIC 0.8.3, and the desktop's AbstractVoice floor raised. No other Python change.

### Changed

- **AbstractVoice 0.19.3 or later** (was 0.11.4) for the base install and every voice extra (`voice`, `apple`,
  `gpu`, `all`): its audio player now reports the start of every playback. Before it, a stopped reply left the
  player's "started" flag set and later replies never reported a start (the cause behind the spinner of 0.16.4,
  which the app already works around).
- The web Assistant builds with `@abstractframework/ui-kit` 0.9.5 and `@abstractframework/panel-chat` 0.6.3
  (were 0.9.4 and 0.6.2; `@abstractframework/app-server` stays 0.1.13). From the kit: reading a reply aloud shows a
  spinner only while the first audio loads, then Pause / Play, and the speaker and copy buttons are always visible
  (they appeared on hover only); the voice settings name a chosen voice by its name, never its id ("a saved voice"
  when the catalog does not list it), list each speech model once with its role ("… -Base (clones)"), and a cloned
  voice says which cloning model it is spoken with.

## [0.16.4] - 2026-10-28

More desktop fixes from the operator's QA of 2026-10-28 (backlog 1068; follow-up 1069).

### Fixed

- **Reading a reply aloud: the spinner shows only while the audio loads**, then pause / play. After a reply was
  interrupted (another reply's speaker, a stop), later replies kept spinning while they were spoken: the audio
  player did not report their start (AbstractVoice's player keeps its "started" flag across a stop). The app now
  marks a reply as speaking as soon as its first audio reaches the player.
- **Speaker and copy are always shown** on a reply (they appeared on hover only).
- **Settings → Voice output lists each model once** (every Qwen3-TTS model was listed twice: the gateway names each
  model in two lists with two different ids).
- **The voice route's state line is a neutral note and names the voice** ("· voice hal9000-qwen2"), never its id
  ("· voice 41576236…") nor a warning colour.
- **"1 new result" → Open shows the result.** Open goes to the automation that has the new result (several: the
  Automations list with the first of them selected), marks that run "New result" and opens on it, instead of the
  list with nothing marked. A run's file list names files, never their ids.

## [0.16.3] - 2026-10-28

Desktop fixes from the operator's QA of the 2026-10-28 release (backlog 1067).

### Fixed

- **Read aloud uses the voice chosen in Settings.** A cloned voice (for example a Qwen3-TTS clone on a Base
  checkpoint) saved as the Voice output override was sent to the gateway as a voice *profile*; the engine refused
  it before any audio and the reply was read in the gateway's default voice (Supertonic). The chosen voice now
  travels as the request's `voice` (the gateway resolves a clone or an engine voice), an explicit profile as
  `profile`. When the gateway still refuses the chosen voice and the reply is read in its default voice, a banner
  says so.
- **An answer no longer shows the run's bookkeeping as attachments.** Automation answers showed two chips named by
  raw ids that could not be opened ("artifact not found"): they were the agent's offloaded system prompt and step
  list, which the replay view lists with the answer (AbstractRuntime backlog 0862). The palette shows only what the
  run produced, opens each attachment through the run that owns it, and names a chip by its file name or its kind
  and size ("Document · 4.2 KB"), never by its id.
- The "Already connected to … as …; kept that sign-in." banner is gone: the connection status at the top right
  already says it.

## [0.16.2] - 2026-10-28

The web Assistant on AbstractUIC 0.8.2. The Python package is unchanged from 0.16.1 apart from its version.

### Fixed

- **A conversation reopened in the web Assistant shows every turn again** (0.16.1 showed only the last one):
  `@abstractframework/panel-chat` 0.6.2 lists the conversation's turns as the runtime selects them (a small
  `history_bundle?include_session=true` read) and renders each earlier turn from its own replay view, oldest first
  (AbstractUIC backlog 0058).
- The web Assistant builds with `@abstractframework/panel-chat` 0.6.2, `@abstractframework/ui-kit` 0.9.4 and
  `@abstractframework/app-server` 0.1.13 (were 0.6.0, 0.9.2, 0.1.12). From the kit: the tool approval card makes
  "Allow once" its primary and keeps one visible scope line; a gateway that does not answer reads "Gateway … did not
  answer" instead of "Session rejected — sign in again"; the voice picker lists each Qwen3-TTS voice once; one duration
  format in the chat, and a tool time that includes an approval wait says so; the voice settings' model picker no
  longer cuts "Custom".
- Tests: the transport test reopens a two-turn conversation (both turns, oldest first, one small listing, no ledger
  pages); the layout check counts the turn listing apart from the ledger fold's bundle.

## [0.16.1] - 2026-10-28

Completes the replay-view migration of 0.16.0 on the web: the desktop app and the web Assistant now
render a run from the same gateway reconstruction. The Python package is unchanged from 0.16.0
apart from its version.

### Changed

- **The web Assistant renders a conversation from the gateway's replay view** (`web/`; `@abstractframework/panel-chat`
  0.6.0, AbstractUIC 0.8.0; root backlog 0993, AbstractRuntime 0854). On AbstractGateway 0.17.0 or later the chat reads
  `GET /api/gateway/runs/{id}/view` and follows `/view/stream` (reconnecting with `Last-Event-ID`): the status, the
  pending approval or question wherever in the run tree it waits (a sub-agent's included), the messages and the tool
  rows come from the gateway's one reconstruction instead of this page folding the history bundle and ledger pages,
  and there is no timed run poll. The ledger stream stays open only for live reply text. On an older gateway the page
  keeps folding the ledger itself, and the conversation header says so ("Rebuilt in this browser", with the reason on hover). `GatewayClient.replayFetch`
  is the view routes' authenticated fetch; `createAssistantTransport` adds `replayView`.
- The web Assistant builds with `@abstractframework/panel-chat` 0.6.0 and `@abstractframework/ui-kit` 0.9.2
  (was 0.9.0; the speech model list labels a cloning checkpoint "(clones)").

## [0.16.0] - 2026-10-28

Needs `abstractruntime>=0.15.0`. Best with AbstractGateway 0.17.0 (the replay view); an older
gateway still works, labeled.

### Changed

- **Runs are rendered from the replay view** (backlog 1063; framework root 0993, AbstractRuntime
  0854 and ADR 0010). On AbstractGateway 0.17.0 the desktop reads `GET /runs/{id}/view` and its
  stream (`replay_view_v1`) and keeps its copy with AbstractRuntime's `apply_delta`: the run's
  status, the approval or question wherever it waits in the run tree, replies, tool rows, the
  chat's tool-policy decisions and the answer's stats all come from that one reconstruction.
  `assistant run` (CLI) does the same.
  - An approval or question answered on another client (or by the chat's tool policy) now closes
    here: the sheet drops that batch, the ask dialog closes. Each question is asked once per
    occurrence (a node asking again on the same wait key is asked again), and an older approval
    still open in another delegated run stays on the sheet while a newer one is asked.
  - Attaching to a run asks only what is still open; a finished run shows its answer from the
    view even when its ledger has no terminal record.
  - Time to first render of a finished 3,000-record run: about 65 ms, was about 425 ms.
  - On a gateway without the view routes (before 0.17.0) the app folds the run's ledger with
    AbstractRuntime's reducer itself and the status line says so. A gateway whose discovery
    (`/openapi.json`) fails is reported as an error.
  - The reply being written still streams live: until the view stream carries it, the app reads
    the ledger stream's live reply frames beside the view; the committed message replaces it.

### Removed

- The app's own ledger reconstruction: `gateway/adapter.py` (`GatewayEventAdapter`),
  `gateway/run_controller.py` (`GatewayRunController` and its sub-run stack), the record parsers
  of `gateway/events.py` (only `tool_policy_decision_text` stays), and the worker's attach
  bookkeeping (answered-wait counting, pending-wait search in ledgers and run summaries, the
  synthetic wait record, the foreground sub-run tracking, per-record stats, the unused
  approval/answer `threading.Event`s). `gateway` no longer exports `GatewayEventAdapter` or the
  `extract_*` helpers.

### Known differences from 0.15.0 (for AbstractRuntime; recorded in backlog 1063)

- The run-activity card no longer shows each reasoning cycle's intermediate text (the view's
  `llm` activities carry no output text), and an `abstract.media.image.generated` event is no
  longer its own "Generated image" message (the reducer does not record emit-event artifacts).
  Media in the run's final output still shows; an output with no text gets the same notice as
  before ("Generated image ready.").
- The view has no run-level error: a failed run's reason is read from `GET /runs/{id}`.
- The answer's stats have no prompt-cache line (not in the view).

## [0.15.0] - 2026-10-28

Needs AbstractGateway 0.16.0 for the voice library (Create a voice, grouped voices) and the chat-wide tool policy; on an older gateway the chat-wide grant falls back to the labeled local grant this app answers, and the voice library's requests are refused by the gateway.

### Added

- **"Allow all enabled tools in this chat" is kept by the gateway** (session tool policy, contract v1; needs
  AbstractGateway/AbstractRuntime with `feat/session-tool-policy`). When the gateway advertises
  `capabilities.session_tool_policy.supported`, the approval sheet's chat-wide grant is written FIRST as the
  conversation's policy (`POST /api/gateway/sessions/{id}/tool-policy` with `approve.all` up to the risk rank you saw,
  your tools set to Ask by name kept asking), and only then is the shown request answered. Later covered calls run
  with no approval request at all, so the gate no longer flashes; the grant survives a restart (the shield reads it
  back) and "Restore defaults" resets it on the gateway (`DELETE`). Tools the gateway would not cover are named in a
  notice; a grant the gateway refuses, or one made while its capabilities cannot be read, is said, nothing is
  granted, and the shown call is approved once. A second "allow all" never narrows the chat's rank. The activity shows the runtime's
  `abstract.tool_policy_decision` records as "Allowed by this chat's policy: <tool>" (or "Denied …"), never as a
  question. On an older gateway the previous in-app grant stays, named as the local fallback in a
  notice and the log (`AssistantController.session_tool_policy_mode`). Gateway client: `get/put/post/delete_session_tool_policy`.
- **Create a voice** (desktop, AbstractGateway 0.16.0): Settings → the speech route's **Create…** next to Voice opens
  **Create a voice**, from a description (Qwen3-TTS voice design on the gateway, with a language) or from a recording
  file (its language **Detect from the recording** by default: the gateway identifies it; or chosen), with a name.
  When the route's provider is a cloning engine (qwen3-tts, omnivoice, f5_tts, chroma, audiodit), the recording is
  cloned with it; otherwise with the gateway's default cloning engine. With user accounts on, the voice is yours (your
  voice store on the gateway); on a gateway with one shared store, only an administrator may create voices and the
  gateway's sentence says so. The new voice is selected at once and the route saved with it: on its own engine, the
  route switching to that engine (and its first model) when the Provider list offers it; when it does not, a message
  names the engine the voice was created on. Cancel cancels: a result that arrives after it is dropped.
- **Voices grouped by whose they are**: the speech route's Voice list puts your voices first, then the engine's voices,
  then the shared voices (the built-in voices and the ones the administrator shares), each with its native language
  ("Camille · French (shared)"). A cloned voice is recognised on the record the gateway's catalog really sends (its
  `kind`, which stays `clone` where the catalog merge sets `voice_kind: "voice"`).
- Gateway client: `voice_languages`, `voice_clones(language=)`, `voice_design`, `voice_clone_create`,
  `voice_clone_update`, `voice_clone_delete`, and `language` on `voice_voices`.

- **AbstractAssistant for iPhone and Apple Watch is one product (0.16.0).** The iPhone app
  (`ai.abstractframework.assistant`) carries the watch app as its companion
  (`ai.abstractframework.assistant.watchkitapp`), built from one project (`phone/iphone/project.yml`);
  each signs in on its own, and neither needs the other to work; Apple push on both apps (registration with the
  gateway and notification service extensions, framework backlog 1049). See the iPhone and watch
  changelogs.
- **The macOS app can be signed and notarized** (ADR 0006, Proposed). `build-macos-app --sign` signs
  with a Developer ID Application identity: PyInstaller signs every binary inside-out with the hardened
  runtime and `packaging/macos/entitlements.plist`, and the build then checks the seal, every nested
  binary and Gatekeeper's verdict. `--notarize` sends it to Apple with `notarytool` and staples the
  ticket; `--dmg` builds a disk image; `--local-test` signs with an Apple Development identity for a
  launch test on your own Mac, never notarized; `--dry-run` prints every command. Without these flags
  the build is the unsigned one it always was. The operator's checklist is `docs/macos-signing.md`.
  The Mac app's bundle id is now `ai.abstractframework.assistant.mac`, in the iPhone and watch
  family; releases through 0.14.3 used `ai.abstractcore.abstractassistant`. After the next build,
  macOS asks once more for the microphone and for Accessibility (the hotkey); settings and chats in
  `~/.abstractassistant` are unchanged. The voice dependency floor is now `abstractvoice>=0.11.4`, the
  first release that installs `webrtcvad-wheels`, and a build environment without it is refused at
  once instead of failing minutes into PyInstaller.
- **The Assistant on the web: a scaffold, not a release** (`web/`, ADR 0007 Proposed, backlog
  1057). A browser app on the framework's app server (`@abstractframework/assistant`, not published;
  the gateway does not list it yet, so it runs by hand: `web/README.md`). Proven against a local
  gateway, read-only: signing in through the app server, the conversation list (identical to the
  desktop's), opening a conversation's history, and following finished turns to the same answer the
  gateway keeps. Written to the gateway's contracts but NOT yet exercised against a gateway: sending
  (with attachments and the desktop's tool lists), the live answer, stop, tool approvals and
  questions in the conversation, read aloud and dictation. The page keeps no token and no copy of
  your chats, and never installs a workflow. Tests run in CI, including a layout check at 420 to
  1280 px.
- The desktop app follows your event stream on the gateway (`/me/events`, then the live
  `/me/events/stream`, resuming with `Last-Event-ID` after a sleep or a network change). A line above
  the transcript says what waits for you across every conversation and automation ("A conversation
  is waiting for you · 2 new results from your automations") with **Open**, which first checks with
  the gateway that the run still waits; the menu bar icon shows the "needs you" badge for a run
  waiting in another conversation, and its tooltip repeats the line. A run in another conversation
  that stops for your approval or answer while the app is open notifies once.
- One notification per thing on this Mac: the gateway's tray is the default notifier. The desktop app
  stays silent for an item the tray (or Code) on the same Mac showed less than a minute ago, and records
  each notification it shows on your event stream (`channel: "assistant"`, this Mac's device id).

### Changed

- **The web assistant is composed from the UI kit** (`web/`, still run by hand): shell, chat, approvals, tool plan and voice come from `@abstractframework/ui-kit` 0.9.0 and `@abstractframework/panel-chat` 0.5.0 (AbstractUIC 0.7.0) instead of hand-rolled modules (net about 1,200 lines removed). "Allow for this chat" goes through the gateway's session tool policy when the gateway offers it, and is the labeled local grant ("Allow for this run") otherwise.
- An automation says what starts it in words: "When mail arrives in you@example.org", "When Python
  news has a new item", "When Orders is called", "By hand", or the schedule's sentence (the gateway's
  `trigger_text` when it serves one); an automation that runs when something happens shows no next
  run. Runs are called runs everywhere: "Discuss this run (your own copy; the automation's files stay
  read-only)", "This run failed.", "This run is waiting for your answer.", "A run is in progress."
- The automation list is refreshed by the event stream (within a second of a trigger, a result or a
  run) instead of the 60-second / 5-minute full-page polls; a 5-minute check still catches an
  automation created or renamed elsewhere. A gateway without the stream keeps the polls.

- Unified iPhone + independent Watch Store delivery through the existing AbstractAssistant listing, with one human-approved archive and preserved developer identities.

### Fixed

- A message sent with attachments while the gateway could not be reached was reported as "The run
  failed", stayed in the conversation as if sent, and lost its text and attachments. It now says
  "Not sent — <reason>", leaves the conversation, and puts the text and the attachments back in the
  composer. The same applies when the run could not even be prepared (backlog 1056, bug 1).
- When a hold-to-talk transcription fails, the recording is kept: a line under the conversation says
  "Not sent. Your recording is kept", with **Retry** (sends the same recording again) and **Discard**.
  Nothing is sent without your click. The kept recording lives in memory until the app quits
  (backlog 1056, bug 2).

### iPhone

- Native iPhone **0.7.0** follows your event stream: notifications for approvals, questions and
  automation results, with Inbox and Automations tab badges. See the
  [iPhone release history](phone/iphone/CHANGELOG.md).
- Credential-free iPhone CI and manually requested, human-approved App Store Connect uploads,
  with candidate provenance and separate TestFlight/manual App Store release stages.

### Apple Watch

- Apple Watch **0.5.0**: notifications from your event stream, your avatar on the watch face (the
  Assistant complication, at rest, with news, or with what needs you), Approve all for a run's own
  conversation or automation. See the [watch release history](watch/apple/CHANGELOG.md).

## [0.14.3] - 2026-10-19

### Changed

- Built-in orchestrator, revision 8: the routing decision no longer reads or appends the
  conversation's turns (it only decides where a message goes), and a request for a spoken reading of
  a named passage or scene (a recitation, a dramatic reading) routes to the voice route, never to
  audio generation. The desktop app republishes this revision on its next launch.

### iPhone

- Native iPhone **0.6.21** keeps generated image previews visible when you reopen conversations
  or restart the app, shares downloads across message views and offers retry for failed images.
  See the [iPhone release history](phone/iphone/CHANGELOG.md) for native client versions.

## [0.14.2] - 2026-10-18

### Added

- **Voice recordings from the built-in orchestrator.** Asking for spoken audio ("make a voice message saying good morning") now routes to a new `voice` mode: the router writes out the exact words, and the gateway's voice engine (the `output.voice` route that reads replies aloud) speaks them; the reply carries the recording. Before, the router had no mode for speech (workflow revision 6).
- **The orchestrator's routing call follows the run's text provider and model** unless the request selects them explicitly, so routing runs on the same connection as the chat agent instead of the gateway's pooled default (workflow revision 7). The app republishes `abstractassistant-orchestrator` on launch; a gateway that already serves a newer revision keeps it.

## [0.14.1] - 2026-10-18

### Fixed

- **Opening the Assistant from the gateway console on Windows** signs it in. The one-time
  sign-in file was refused ("permissions are 0o666, not 0o600"): Windows reports every writable
  file as 0o666 and protects the file through the user folder's access rights instead, so the
  mode check now applies on macOS and Linux only. On Windows a sign-in file that is a symbolic
  link or junction is refused, as before.

## [0.14.0] - 2026-10-17

### Changed

- **One microphone button, hold to talk.** Hold the composer's microphone while you speak; releasing it stops the recording, transcribes it through the gateway's speech-to-text route and sends the words as your next message (text already in the composer goes with them). A short tap records nothing. The status line says "Listening — release to send", then "Transcribing…"; a failed transcription is reported there and nothing is sent. The former click-to-dictate mode (a hands-free recognizer that kept listening until you said "stop", leaving the words in the composer) is gone, and the waveform button left the composer: the voice conversation starts from ⌘⇧V, the microphone's right-click menu or the tray menu.

## [0.13.2] - 2026-10-15

- Automations: calendar schedules (AbstractGateway R16.1, `schedule@2`). The schedule window's **When** has the AbstractCode / AbstractObserver dialog's words: **Repeat** (the fixed UTC intervals, unchanged) · **Daily** at a time · **Weekly** on the days you pick (day chips, Monday first; a picked day shows a check mark) at a time · **Monthly** on day 1–31 or **last** at a time · **Once at…** · **When an email arrives**. Daily, Weekly, Monthly and Once run at that wall-clock time in your account's time zone: a line shows "in <zone> (your account's time zone)" with an explanatory tooltip and **Change in preferences** (opens Settings → Workflow), and the preview line is the gateway's own sentence (`POST /api/gateway/automations/schedule-preview` → `first_run_sentence`; a refusal shows the gateway's sentence). The days, the month day and the time are kept when you switch kinds. Every create writes `schedule@2` (Repeat as `{"kind": "every", …}`); the window needs the gateway to offer `schedule@2`.
- Automations: an automation's **Edit** box edits a Daily / Weekly / Monthly rule (kind, days, day of the month, time) with the gateway's preview in "this automation's time zone"; the automation keeps its zone and its run limits.
- Automations: the list, the automation view and the **Run now** tooltip show the schedule and the next run the gateway serves (`schedule_rule_text`, `next_run_at`, `next_run_local` cut to `YYYY-MM-DD HH:MM <zone>`, e.g. "next 2026-10-09 08:00 Europe/Paris (in 14 h)"); the Assistant no longer reads `next_fire_at` and computes no next run. Every schedule row (`schedule@1` and `@2`, Repeat with its bounds included) shows the gateway's `schedule_rule_text` verbatim, also on the card, where the schedule has its own line and wraps rather than being cut (a missing one reads "—"); the app composes no schedule words.
- The schedule window's preview line is the gateway's `first_run_sentence` for Repeat too (the trigger carries `start_at` / `count` / `until`), without a time-zone line (a UTC interval); only **When an email arrives** keeps a line of the app's own. `ScheduleSheet` takes the preview as a required `preview=` argument.
- Settings → Workflow: a **Time zone** row: a searchable list of the gateway's time zones, **Gateway default (<zone>)** first; the choice applies at once to your account (`PUT /api/gateway/accounts/me/preferences {"time_zone"}`), shared with the console and AbstractCode. A gateway that serves no time zone leaves the row disabled with "This gateway did not serve a time zone (needs gateway ≥ the round-16 build)." in the theme's error colour. New: `AutomationsClient.schedule_preview`, `AutomationsHub.schedule_preview`, `controller.account_time_zone` / `set_time_zone`.
- Automations: the list works with a gateway that does not serve the round-16 schedule fields (AbstractGateway 0.13.x serves only `next_fire_at`). `AutomationsClient.list` / `get` / `create` pass every summary through `core.automations.served_summary`: `next_run_at`, `next_run_local`, `time_zone`, `schedule_text` and `schedule_rule_text` are optional on read — the schedule reads "—" and the next run is the gateway's `next_fire_at`, shown in UTC. A served value is always shown as served.
- The vendored `assets/automation_controls.json` matches the UI kit's (round 16) byte for byte: it gains the `schedule` block (the "When" words, the time-zone line and tooltip). The test fixtures are the kit's R16.1 fixtures (a `schedule@2` daily row; `schedule@2` in the trigger sources).

### Added

- Settings → Voice shows the gateway's served hint under its speech-input default (for example, on Apple silicon: mlx-whisper runs the model on the GPU).

### Changed

- **No empty reply bubble while the model thinks.** The live reply card appears with the first words of the reply; reasoning alone draws nothing (the thinking strip already says the model is working), so the near-empty "Assistant · sub-agent · reason — Finishing…" bubble that took a third of the window is gone. A reply streamed by a sub-agent is labelled "sub-agent", without the runtime's node name; the "Thinking" toggle is one text line, not a padded button.
- **The orchestrator runs basic-agent for chat.** The built-in orchestrator's chat branch was a second agent inlined in it; it is now a subflow running `basic-agent`, the framework's agent workflow. A subflow is packed into the bundle it is published with, so the app keeps a copy of `basic-agent`'s flows in the gateway's flow store (they declare no interface: a subflow, not a second agent), follows the gateway's latest `basic-agent`, and republishes the orchestrator when it changes (workflow revision 5). Without `basic-agent` on the gateway the orchestrator is not published and Settings → Workflow says why; no inlined stand-in.
- **Editor-clean connections**: the orchestrator's image, video and music provider/model pins are typed (`provider_image`, `provider_video`, `provider_music`, `model`) like the nodes they feed, so AbstractFlow draws all of them (12 were "kept (type not accepted by the editor)").
- The orchestrator's "need a source image" answer now carries `meta` like every other end, as the Assistant interface requires.

## [0.13.1] - 2026-10-08

- Settings → Workflow: the choice belongs to your **account on the gateway** (AbstractGateway 0.13.1+, `GET`/`PUT /api/gateway/accounts/me/preferences`), shared with the console's Accounts → Preferences, AbstractCode and your other Macs ("Saved for your account — applies from the next turn, in every app."; a refusal: "Not saved." + the gateway's sentence). A workflow chosen on this Mac before is uploaded once when your account has none, then removed from `preferences.json` (a choice already made elsewhere wins; a refused one is dropped; a network failure retries later). A gateway older than 0.13.1 keeps the choice in `preferences.json` with "Saved on this device — applies from the next turn." The first row reads **Gateway default (name)**, verbatim from the gateway when it reports it (was "Gateway default → name"). `preferences.json` no longer writes `workflow` when it is the gateway default. New: `GatewayClient.get_account_preferences` / `put_account_preferences`, `controller.account_preferences`, `controller.workflow_choice_storage`; `set_workflow_choice` returns `"account"` or `"device"`.

## [0.13.0] - 2026-10-05

- Settings → Tools: the tools that start processes show the gateway's command-sandbox state on their card (AbstractGateway round 12): the tool's `sandbox` text verbatim (**Sandboxed to this run's workspaces**, or the refused / unsandboxed state) as a state chip, with the gateway's `command_sandbox.sentence` as its tooltip. Nothing is shown for a tool the gateway does not mark.
- Automations: the schedule window (**Schedule this conversation…** / **New automation**) and an automation's **Edit** box have a visible **Workspaces** section. It is the same chooser as Settings → Workspace (kit words), at the run level, in a compact layout for narrow windows (postures stacked, modes under each path). Each change is checked by the gateway (`POST /workspace/effective/me`); a refusal shows the gateway's sentence + "Not saved." and the choice stays. **Create automation** / **Save** stores it as `target.input_data.workspace` (absent = **Use my default**). The automation view shows **Workspaces: <summary>** under the workflow line. New: `GatewayClient.workspace_dry_run`, `controller.workspace_dry_run`, `ui/automation_workspaces.py`.
- Settings → Models → Chat model: **MTP depth** uses the shared route picker's words (AbstractCode, gateway console): **Gateway default (depth N)**, **Off**, **Depth N** per advertised depth, a saved depth the model no longer offers marked **(saved; not available)**, and the same readiness sentences. For a model the gateway reports without MTP the list is shown disabled with the gateway's sentence. The chat route's optional **Provider base URL** is a plain row (the "Advanced (provider base URL)" disclosure is gone).
- Settings → Voice: the **Engines** card is gone — the speech engines are chosen in one place, Models → Voice output (TTS) / Voice input (STT). Output device + Test, Playing on, Read aloud, Voice latency and the conversation options stay.
- Settings → Tools: each category the gateway reports (`toolset`: camera, comms, files, web, …) is a collapsible panel — name, tool count, and **All auto** / **All ask** as pressed-state controls showing whether every tool of the panel is on that mode. Categories are sorted by name and all start collapsed (those holding an override too); a panel you open stays open, and the filter searches every category and opens the panels with a match. A tool's mode applies at once: the page's Save button is gone (a failed save puts the row back with "Not saved.").
- Settings → Appearance → Global shortcut: an **Accessibility** row shows **Granted** / **Not granted**; **Configure** asks macOS for Accessibility access and opens System Settings → Privacy & Security → Accessibility, the state is checked again when you come back, and the shortcut starts once it is granted. The key combination and the window size apply as they change: the page's Save button is gone.
- **New automation** in the switcher's Automations tab opens the same content as the AbstractCode and AbstractObserver schedule dialog: the **Workflow** list has **Gateway default** first and selected (then the gateway's executable assistant workflows; a target the catalog no longer lists stays selectable), **Task** and **Title**, the schedule with **Stop after this many runs** and **Stop at (UTC)** for a repeating schedule, **Context**, **Tools** with **Run without asking** (and its consent line) or **Ask me before each tool call (the run waits for you)**, **Mailbox**, and **Create automation**. Without a gateway default for the assistant, it starts on the workflow a turn would run.
- Settings → **Workflow** is its own page, right after Models (it was a card on the Models page): **Gateway default** first and selected until you pick another of the gateway's executable workflows; the choice applies at once, and a refused save says why with "Not saved.". An **Open in AbstractFlow** icon button appears when the gateway serves AbstractFlow at `/apps/flow/` and opens the selected workflow there, signed in (`POST /api/gateway/apps/flow/open` with AbstractFlow's `?bundle=&version=&flow=` link). The choice stays on this Mac: the gateway has no per-account setting for it.
- Settings → Workspace follows the gateway's round-11 workspace model with the ui-kit WorkspaceChooser's words (the console, AbstractCode, AbstractFlow, AbstractObserver): **My default workspaces** (your account: **Follow the gateway policy**, or your own subset — each change one `PUT /api/gateway/workspace/policy/me`) and **This chat** (the open conversation: **Use my default**, or its own subset — each change one `PUT /api/gateway/sessions/{id}/workspaces`, kept by the gateway on the session so every app opening the conversation sees it). Each shows the **Gateway:** line verbatim, the posture, rows with **Read & write** / **Read-only** / **Refused** (modes above the gateway's cap disabled with **The gateway allows this workspace read-only**), a remove icon, **Add a workspace path** with **Choose…**, and the effective line verbatim; a refused change shows the gateway's sentence with "Not saved.". No shared workspace. Requires the gateway's round-11 workspace API.
- Removed: the access-mode list, the local allowed-folders list, the local check of folders against the policy, launch-folder trust (the gateway decides), and the **Run workspace** row with its `workspace_root` preference — a run's private workspace is automatic (the app reuses the one the gateway gave the chat's first run) and an old saved value is ignored. Runs no longer send `workspace_access_mode` or `workspace_allowed_paths`.
- **Stream replies** is a plain switch, on by default (Settings → Models → Replies); the "Gateway default" choice is gone. Every run carries `_runtime.stream` explicitly — `true` when the switch is on and the gateway advertises live replies (read from the cached discovery answer, never fetched per turn), `false` otherwise — so the gateway's own default applies only to clients that do not say. An older saved `gateway_default` loads as on. `assistant run --stream on|off` overrides the switch for one turn.
- No Settings page has a Save button any more (Workspace was the last one): every page applies on change, and a change that cannot be stored or that the gateway refuses says "Not saved." with the reason. The Connection page keeps **Connect**.

- Asking for a sound effect or music with a length ("a SFX laser gunshot of 3s") gives a clip of that length: the built-in orchestrator's router answers a typed `seconds` argument (null when no length is named) that reaches the sound node's output spec (`duration_s`) and the music node's `duration_s`. Without a length a sound effect is 5 seconds and music 30. Workflow revision 4: the app republishes `abstractassistant-orchestrator` on launch.

- The vendored `assets/automation_controls.json` matches the UI kit's shared automation controls (ui-kit 0.8.0) byte for byte: it gains the Unarchive label and hint used by clients that offer Unarchive.

## [0.12.3] - 2026-10-03

- Choose a workflow when creating an automation or change its workflow in Edit while retaining tools and result-email recipients.

- Automation creation and editing reuse the searchable grouped tool selector, independently of global chat settings. Select no tools explicitly or restore workflow defaults; unavailable discovery is explained.

- Managed Assistant workflow revision 3 supplies baseline file, web and command tools when inputs omit tools; explicit empty selections and narrower permissions remain respected. Existing automations retain their pinned workflow until their target is revised.

## [0.12.2] - 2026-10-02

- Configure the growing-context token budget at automation creation and editing (default 50,000); the field is shown only for Growing context.
- Email result delivers every completed result to the selected Recipients without changing email-tool permissions.

## [0.12.1] - 2026-10-02

### Fixed

- A workflow from the gateway's private registry runs: the Assistant no longer refuses any registry scope the gateway resolves ("Not sent — Unsupported workflow registry_scope for AbstractAssistant: private"). The gateway decides what a user may run.

### Removed

- Settings → Connection: the "Session · Keep the session after this app closes" switch. Sessions belong to the gateway and the runtime; the Assistant never decides how long one is kept.

## [0.12.0] - 2026-10-01

### Changed
- **Settings → Workflow lists only the workflows the gateway lets you run.** The list now comes from
  `GET /api/gateway/bundles?executable_for=abstractassistant.agent.v1` (the admin's availability rules plus
  your own workflows) instead of the tenant catalog filtered by the app; chosen workflows run from the gateway's
  bundle registry. A gateway that does not filter per app is reported in Settings instead of listed. There was
  no "show all workflows" switch in the Assistant, so none is removed.

## [0.11.0] - 2026-10-01

On/off settings are switches labelled by the feature, and automations get an **Active** switch.
Ships `@abstractframework/ui-kit` 0.3.3's `automation_controls.json` (vendored; it gained the
**Active** label and hint). Dependency floors are unchanged.

### Changed
- **On/off settings are switches labelled by the feature**, the same control as the other
  AbstractFramework apps: on shows an accent track with a check mark and a bold label, off is
  plain. This covers **Speak replies automatically**, **Send what you say automatically**, **Ask
  for short, spoken-style replies**, **Summon the assistant from anywhere**, **Keep the session
  after this app closes** and the Schedule window's **Email me the result**.
- A switch that is a saved setting applies the moment you flip it, and the page's feedback line
  names the new state ("Replies are spoken automatically.", "The global shortcut is on."); a failed
  save flips it back and says so. The **Voice** page has no Save button any more: its switches and
  lists (output device, voice latency, barge-in) apply as they change.
- When the global shortcut is switched on but cannot start (another app holds the key combination,
  or hotkey support is missing), the feedback line says so ("The global shortcut is saved as on but
  did not start: …") instead of "The global shortcut is on."
- The Schedule window's email section is titled **Mailbox**, and without a usable mailbox it says
  "Connect a mailbox first — open My email" (the kit's wording; `automation_controls.json` re-synced
  with ui-kit 0.3.3).
- **Automations: an Active switch replaces Pause / Resume.** The automation view's bar leads with
  **Active** (on = runs on its schedule, off = paused) instead of two Pause and Resume buttons,
  and each card in the switcher's Automations tab carries the same switch instead of the
  "Active ▶" / "Paused ⏸" button. The switch shows the gateway's status: after a click it is busy
  until the gateway confirms, and a refusal leaves it where it was with the reason in its
  tooltip. An archived, ended or legacy automation's switch is unavailable, with the reason after
  the label ("Active — Archived") and on hover. The confirmation names the new state ("Active is
  off: scheduled runs are skipped until you switch it back on.").
- An unavailable switch stays focusable and shows why instead of being greyed out: **Email me
  the result** without a usable mailbox says "Connect a mailbox first."
- The run's pause button, the microphone pause and a reply's play/pause stay one-shot buttons
  (they act on something running now).

### Added
- `abstractassistant.ui.switch.AfSwitch` (a `QCheckBox` painted as a switch; Space and Enter
  switch it) and `tests/basic/test_state_switches.py`: every on/off control in Settings and the
  Schedule window is a switch, switches apply at once, unavailable switches ignore clicks and
  keep their reason, dialog labels stay at or under 15 px and weight 600, and no source swaps an
  on/off verb label (`state-toggle-lint: allow` opts a one-shot action out on its line).

## [0.10.0] - 2026-09-30

Ships `@abstractframework/ui-kit` 0.2.0's `automation_controls.json` (vendored). The email options
need AbstractGateway 0.8.0 or later (per-user email: the `email.received@1` trigger and
`/me/email`).

### Added
- **Email automations.** **Schedule this conversation…** offers **When an email arrives** (typed
  filters: from these addresses or domains, sent to these addresses, subject contains,
  attachments; **Check for new mail every**, 1 hour by default, never under 60 s, with the rule
  stated; **At most this many emails per run**, default 100), **Email me the result**
  (`notify.channels: ["console", "email"]`) and **May send email without asking to: Only me /
  Me and these addresses** (`policy.email_allowed_recipients`). The options are enabled only when
  the gateway's `GET /me/email` says your account is usable (and the trigger only when the gateway
  lists `email.received@1`); otherwise the window shows **"Email isn't set up — open My email"**,
  whose link opens the gateway console's Users tab. Nothing email-shaped is sent without a usable
  account. The words are the kit's (`automation_controls.json` → `email`).
- The Schedule window fits a laptop screen: its fields scroll inside a height capped at 900 px
  (less on a smaller screen), and the preview, errors and **Cancel** / **Schedule** stay visible
  below them.
- The automation view's **Edit** changes an email trigger's check interval (the old `start_at` is
  dropped, so no email is read twice); the meta line reads the email trigger ("when an email
  arrives · from … · checked every hour · up to 100 per run").
- `AutomationsClient.my_email()` (`GET /api/gateway/me/email`) and `console_url()`;
  `core/automations.py` mirrors the kit's email rules (`email_trigger_config`,
  `email_allowed_recipients`, `notify_for`, `email_usable`, …); `build_create_request` and
  `revise_changes` take the email options.

### Changed
- **Email tools ask.** The local tool-approval fallback no longer auto-approves `send_email`,
  `list_emails` or `read_email`: sending uses your identity and inbound mail is untrusted, so the
  gateway's recipient rules decide which sends run unattended.
- `abstractassistant/assets/automation_controls.json` is ui-kit 0.2.0's file (adds the `email`
  section).

## [0.9.1] - 2026-09-28

No dependency changed.

### Added
- **Run now has the shared icon and says what it does.** The automation view's **Run now** shows
  the play-in-a-circle glyph of the web clients, and every control's tooltip (and accessible
  description) is the shared AbstractUIC hint: Run now runs once now instead of waiting, the next
  scheduled run keeps its time (or starts right after this run if its time comes first), it does
  not count toward a run limit, works while paused (which stays paused) and is not available while
  a run is in progress; the tooltip adds the next scheduled time and, for a Growing automation,
  that later runs see this run. A disabled control's tooltip first gives the reason. The hints and
  glyph ship as `abstractassistant/assets/automation_controls.json`, a byte-identical copy of the
  kit's file.

## [0.9.0] - 2026-09-28

### Changed
- **Automation cards say their state in words.** In the switcher's Automations tab, the button on
  the right of each card reads **Active ▶** (green) or **Paused ⏸** (amber), the word to the left
  of the glyph, instead of the glyph alone; an archived automation reads **Archived** (grey). The
  word is the gateway's status, with the same wording as the other clients, and changes only once
  the gateway reports the new state.

### Added
- **The macOS app finds a gateway that is not on port 8080.** Without AbstractGateway in its own
  Python (the app bundle), the Assistant reads the local gateway pointer file
  `~/.abstractframework/gateway.json`, written by the AbstractFramework installer and by
  `abstractgateway serve`, after `--gateway-url` and the saved sign-in and before
  `http://127.0.0.1:8080`. A sign-in saved against the old `http://127.0.0.1:8080` default follows
  it. Only a regular file you own and no other user can write, with `schema` 1 and a bare
  loopback `scheme://host:port` URL, is used; any other file (including a pipe, a file over
  64 KiB or unparseable JSON) is ignored with one warning and never delays or stops the launch. A
  missing file is normal. See
  [docs/api.md](docs/api.md#which-gateway-the-app-connects-to).

### Compatibility
- The pointer file is written by the AbstractFramework installer and by `abstractgateway serve`
  from AbstractGateway 0.7.0. With an older gateway and no installer-written file, the app bundle
  connects to `http://127.0.0.1:8080` as before, or to the gateway you name with `--gateway-url`
  or save in Settings → Connection. No dependency changed.

## [0.8.0] - 2026-09-27

### Added
- **+ New automation** in the switcher's Automations tab: the Schedule window, empty, for a task
  that is not the current conversation; the new automation is selected in the tab after creation.
- **Automations.** On a gateway that advertises automations in its capabilities, the session
  switcher has an **Automations** tab: one row per automation with its cadence ("every 8 hours
  (UTC)"), status, context mode, next run, last result, and a `NEW` / `WAITING` badge when
  something needs you. **Automations…** in the tray menu shows the same count
  and opens the switcher. On a gateway without automations, neither appears. See
  [docs/automations.md](docs/automations.md).
- **An automation's runs read as a chat.** Opening an automation shows each run as the task it was
  given and its answer, oldest first: quiet runs dimmed, notable results badged, failures with
  their reason and attempts, runs waiting for you highlighted, older runs on demand. Opening it
  marks the displayed items as seen on the gateway.
- **Controls**: **Pause**, **Resume**, **Run now** (also while paused), **Stop current**, **Edit**
  (title, interval, context) and **Archive** (confirmed in the palette). A request the gateway never
  received can be retried without being applied twice; a request it already had is confirmed as
  "already received". A legacy schedule opens read-only, with a pointer to the Observer.
- **Schedule this conversation…** (clock button in the header, shown on a gateway that offers
  automations): runs the conversation's workflow
  with its last question, editable, every 5 minutes to every 7 days, every N minutes/hours/days, or
  once at a UTC time; Independent (default) or Growing context; and a tools choice: **Tools run
  without asking** (the default: creating the automation is the approval) or **Ask each time**.
- **Answer a waiting run** from the automation, by the kind of answer the gateway says it expects:
  a question with its choices or free text, a tool approval listing the tool calls with **Approve**
  / **Deny**, or an event payload typed as JSON. A wait of unknown kind is shown without answer
  controls.
- **Discuss** a finished run: opens an ordinary chat seeded with the automation's history up to that
  run, with the workflow's normal tools, the automation's files mounted read-only and its own writable
  workspace; it is listed among your chats
  with the badge "about automation <title>", which opens the automation.
- **Tray notifications** for results the workflow marks as notable, runs that failed after all
  retries and runs waiting for you: once each, also across relaunches
  (`~/.abstractassistant/automations_notified.json`), never for ordinary results. The Assistant
  checks every 60 seconds while the palette is visible and every 5 minutes while it is hidden.

### Fixed
- **A picture the run made shows in the answer.** `![Memory over time](memory_curve.png)` used to render as a small, unclickable document icon (Qt's missing-image glyph: the path is relative to the run's workspace, which the renderer never resolved); the picture now appears at the reply's width and a click opens it, read in place on the gateway's machine or fetched through `GET /runs/{id}/workspace/content` from elsewhere, and the files view has **Open file** on every created or modified file.
- **The global summon shortcut never worked.** The default `cmd+shift+space` was rejected by the
  hotkey library (`space` must be written `<space>`), and even a valid combination could not fire
  because keys were compared un-normalised (right ⌘, Space). Both are fixed. On macOS the shortcut
  is only registered when the launching process may read the keyboard (System Settings → Privacy &
  Security → Accessibility / Input Monitoring); otherwise it is not started and the reason is logged.
- **An automation's run list no longer ends in a band of empty space.** Scrolled to the bottom, the
  last run now ends the list; before, every run added about 26 px of blank space below it (over a
  thousand pixels on an automation with a few dozen runs).
- **An automation's runs look exactly like a chat.** Each task is the chat's own message bubble on
  the right, under a small "#86 · schedule … · fired 13:42 UTC" line, and each answer is the chat's
  assistant card on the left, under its status line (completed, failed with its reason, waiting),
  with no extra frame around them and the same edges as a conversation. **Discuss** is a compact
  action under the answer.
- **The global shortcut's macOS permission check is exact.** The Accessibility check reads
  `AXIsProcessTrusted` through `pyobjc-framework-ApplicationServices`, now a declared macOS
  dependency; a failure of the check is reported instead of being read as "allowed".
- **The macOS app builds in a clean environment.** `build-macos-app` ships a PyInstaller hook for
  `webrtcvad-wheels` (the distribution abstractvoice installs), which the stock hook does not
  recognise.

### Changed
- The session switcher lists only the sessions the gateway marks as chats or discussions; the
  sessions an automation runs in are listed under the automation. When the gateway supports it, the
  session list asks for those kinds only.
- The session switcher lists every session on the gateway, whichever client started it (no "All
  gateway sessions" toggle), 100 at a time with **Load more sessions**; it has two tabs,
  **Sessions | Automations** (⌘1 / ⌘2, the last one remembered; archived automations behind
  **Show archived**) and clickable workspace folders that open in the
  file manager when the folder is on this Mac. The folder is the one the gateway reports for the
  session or automation; until the gateway reports it, the control is disabled and says so.
- **Sessions exist only on the gateway.** The switcher no longer offers to remove a session (the
  gateway has no session delete), and there is no `sessions-legacy/` folder, no local-only session
  and no one-time cleanup of old local sessions any more: a session is listed if and only if the
  gateway lists it. An unreadable cached transcript is discarded and rebuilt from the gateway.
- **An automation card looks like a session card**: title and "40 min ago" (when it last ran), a
  "waiting for you" or "failed" chip only when it applies, the last result, then `every 5 min` ·
  `next in 2 min` · `#32` · the folder icon, and one button showing its state (green ▶ with a glow when
  active, amber ⏸ when paused, pulsing while a run is in progress) that pauses or resumes it, with a
  spinner until the gateway confirms. Clicking the
  card opens the automation (Run now, Stop, Edit, Archive and Discuss are there). Session and
  automation cards show the workspace folder as an icon.
- **The Assistant finds this computer's gateway.** Without `--gateway-url` or a saved sign-in, the
  app connects to the gateway the AbstractGateway rule finds on this computer (its running
  server, pinned OS service or stored Network port) when AbstractGateway 0.6.0 or later is
  installed in the same Python environment, so a gateway the installer moved off a busy port 8080
  is found. Otherwise the default stays `http://127.0.0.1:8080`. A sign-in saved against
  `http://127.0.0.1:8080` follows the moved gateway; any other saved URL is kept. A
  `--gateway-url` always wins over a saved sign-in, also when it names the discovered gateway.
  The gateway's rule is only consulted when neither applies; then an installed gateway that
  cannot be imported stops the app with its error. The full order is in
  [docs/api.md](docs/api.md#which-gateway-the-app-connects-to). The macOS app bundle does not
  include AbstractGateway and keeps using its saved sign-in or `http://127.0.0.1:8080`.

## [0.7.0] - 2026-09-27

Sessions are now listed from the gateway, and the local session files are a rebuildable cache. The
first launch migrates local-only sessions to `~/.abstractassistant/sessions-legacy/`; nothing is deleted.

### Changed
- **Sessions come from the gateway.** The session switcher lists the gateway's sessions — the
  root runs of the connected gateway grouped by session — so a session started by the Assistant
  on another device appears too, with its first question as its title, its turn count and whether
  a run is running or waiting for you. **All gateway sessions** in the switcher header also lists
  sessions from AbstractCode and other clients; the choice is kept. Opening a session shows the cached
  transcript at once and replaces it with the gateway's history.
- Renaming a session sets a label on this device. Removing a session hides it from this list and
  moves its local copy to `~/.abstractassistant/sessions-legacy/`; its runs stay on the gateway,
  which has no session delete.
- The files under `~/.abstractassistant/` for sessions (`session_cache.json`, `sessions/`) are a
  cache that can be deleted at any time: only local labels and removals are lost.
- When the gateway cannot be reached, the switcher shows the cached sessions under
  "Cached — gateway unreachable" and deletes nothing.

### Fixed
- An unreadable cached transcript is no longer replaced by an empty one: it is moved to
  `~/.abstractassistant/sessions-legacy/` and rebuilt from the gateway, and the palette says so —
  on every start — until the gateway has rebuilt it.

### Migration
- On first launch the earlier local session index (`sessions.json`, `session.json`) is converted
  and kept in `~/.abstractassistant/sessions-legacy/`. On the first complete list from the gateway,
  sessions the gateway does not know are removed from the list once, with one notice in the
  switcher giving their number; their text is kept in `sessions-legacy/`. Renames of the remaining
  sessions are kept.

## [0.6.1] - 2026-09-27

### Changed
- The default screen edge gap is 12 px (was 28 px). A gap already saved in your preferences (for
  example 28 px from 0.6.0) is kept; change it in Settings → Appearance → Screen edge gap.

### Fixed
- Settings opens fully on screen, inside the menu bar, Dock and screen edge gap: it no longer opens
  with its right side (and the Connect button) past the screen edge, including after a text size
  change. On a screen too small for it, it is shrunk to fit.

## [0.6.0] - 2026-09-26

### Added
- **Open from the gateway console, already signed in.** Clicking **Open** on the assistant's card
  in the AbstractGateway console launches the app with a one-time sign-in (`--gateway-handover-file`);
  the app exchanges it for a gateway session and remembers it. If the sign-in has expired or was
  already used, a banner tells you to open the assistant from the console again or to connect in
  Settings → Connection. An existing working sign-in is kept only when it is for the same gateway
  and the same user who clicked **Open**; a sign-in to another gateway or as another user is
  signed out and replaced, and the banner says who is signed in now and who was signed out. A
  sign-in file that does not name the user is refused and left untouched.
- **Choose the workflow.** Settings → Models → Workflow lists **Gateway default** first (the
  gateway's default for `abstractassistant.agent.v1`, or the built-in orchestrator when the gateway
  sets none), then every assistant workflow in the catalog. The choice applies from the next turn;
  choosing the gateway default follows later changes made on the gateway.
- **Live replies.** When the gateway streams, the answer appears in a bubble that grows while the
  model writes it; the model's reasoning goes in a collapsed **Thinking** area, a sub-agent's
  bubble is labelled, and the finished answer replaces the live text. A step that fails or is
  stopped removes its bubble and says why; a step that cannot stream says why in the status line.
  Settings → Models → **Stream replies** (Gateway default, On, Off) chooses per device; `assistant
  run --stream on|off` does the same for one terminal turn, writing the live text to stderr and the
  final answer once to stdout. On is sent only to a gateway that offers live replies; elsewhere it
  is shown as not supported and a chat notes it once. Off is always sent.
- **About AbstractAssistant.** Settings → About shows the application and version, AbstractFramework,
  author, licence, and links to the website, source, documentation, issue tracker, feedback form
  and contact address, plus the workflow the last turn ran. The menu-bar icon has an
  **About AbstractAssistant…** item.

### Changed
- The window is wider by default (650 px) and keeps a 28 px gap from the screen edges. Settings
  accepts a width of 420–2000 px and a gap of 0–200 px, limited only by the screen; a gap of 0
  is kept. If you still had the previous defaults (500 px,
  18 px) you move to the new ones once; values you changed are kept.
- The app no longer makes its built-in orchestrator the gateway catalog's default workflow; which
  workflow is the default is the gateway operator's setting.
- `--gateway-url` without `--gateway-token` is honoured and uses the sign-in saved for that gateway.
  `assistant run` without a sign-in tells you how to sign in.
- About and `assistant --version` always show the real version, including in the macOS app.
- Requires AbstractCore 2.16.0 or newer.

### Fixed
- The built-in orchestrator is no longer labelled "@0.0.0" in Settings → Models → Workflow and on
  the About page: its real published version is shown, or "(built-in)" when it has none yet. The
  app now publishes its first version explicitly as 0.0.1.
- HTML written by the model (tags such as `<img onerror=…>`, `<a href="javascript:…">`, an unclosed
  `<b>`) is shown as text in replies, live or finished, instead of being handed to the transcript
  as markup. Formatting from Markdown and Mermaid diagrams are unaffected.
- Switching sessions no longer shows the previous conversation underneath the new one, and a
  background attachment refresh can no longer copy one session's messages into another.

## [0.5.0] - 2026-09-23

AbstractAssistant 0.5.0 is the gateway-native release: the desktop app is a thin client of
AbstractGateway, with a redesigned palette, a hands-free voice conversation mode, a settings
window that covers what the gateway lets you configure, and tool approvals that never block the
app.

### Added
- **MTP depth for the chat model.** The chat route in Settings offers Gateway default, Off, or
  any multi-token-prediction depth the gateway's execution capability card advertises for the
  selected provider and model. The choice is sent as `_runtime.speculation`, survives restart,
  and shows when the model's MTP head is not ready or needs a reload.
- **Choose which speaker the assistant talks to.** Settings → Voice lists the devices this Mac
  can play to ("System default" or any device by name), with a **Test** button that plays a
  short tone. The choice is remembered per device, so it survives reboots and reconnections; an
  unplugged device stays selected and is shown as "not connected". AirPlay speakers are chosen in
  the macOS Sound menu with this set to "System default".
- **Clickable files and links in answers.** File paths in a reply become links, and each file
  also appears as a chip under the answer (thumbnail or icon, name, kind, size). Right-click
  offers Open, Show in Finder and Copy Path; ⌘-click shows the file in Finder. Commands and code
  listings that merely mention a path are left as written.
- **A click opens a file, never runs one.** Links in replies are treated as untrusted: media and
  documents open normally, text and source files open in your text editor, and apps, scripts,
  installers and unknown types are only revealed in Finder. Links to files on another computer
  are refused. Action buttons under an answer follow the same rules.
- **Theme picker** under Settings → Appearance, using the colour themes shared with the rest of
  the framework (Tokyo Night, Nord, Dracula, Gruvbox, Catppuccin, Rose Pine, Solarized,
  Everforest and more, dark and light). It applies to every window immediately and is remembered.
- **Measured prompt-cache reuse** in the per-turn statistics tooltip: tokens reused from cache
  versus newly processed, summed across every model call of the turn, when the execution host
  reports it.
- **Live voice histogram in the tray icon** while a reply is spoken (auto-speak, voice
  conversations and the per-message speaker button); it returns to normal when speech ends.
- **Voice conversation mode** (⌘⇧V, the waveform button, or the tray menu): the assistant
  listens, sends what you say, speaks the reply and listens again. A status strip above the
  composer shows listening / heard / thinking / speaking / paused with a live microphone meter,
  pause and end controls, and every failure names its cause. Push-to-dictate on the microphone
  button is unchanged. See [docs/voice.md](docs/voice.md).
- **Chat switcher.** The header's chat control opens a searchable list of chats grouped by
  recency. Each row carries the facts needed to pick one: topic, latest question, last activity,
  turns, tool calls, tokens, running time and workspace folder, with failed tool calls and
  unanswered questions flagged. Chats can be renamed and deleted (transcript included) from the
  row, with confirmation. The metrics are computed from local files and cached by file identity,
  so the list costs no gateway call.
- **Live run activity in the transcript.** While a run works, a card at the bottom of the chat
  shows the current step, elapsed time, and the most recent steps (reasoning cycles, tool calls
  with their arguments and durations, approvals, pauses, reconnects). It can pause, resume or stop
  the run and open the full run log. Runs that were reattached never show an invented total time.
- **Settings window with seven sections**: Connection, Models & reasoning, Voice, Workspace,
  Tools & permissions, Window & shortcuts, About. Every control states where its value comes
  from (gateway default vs. this app) and what is stored on this Mac. See
  [docs/settings.md](docs/settings.md).
- **Reasoning effort** for the chat model (Gateway default, none, minimal, low, medium, high,
  extra high), taken from the gateway's `thinking_control` contract and sent with every run.
  The page shows which model the setting applies to and the reasoning levels that model reports.
- **Workspace settings**: a workspace root, an access mode, and allowed folders that ride each run;
  the gateway's own workspace policy is shown read-only next to them. Without a chosen root,
  the folder the gateway gives the first run of a chat is reused for the rest of that chat, so
  multi-turn file work stays in one place.
- **Tool approvals as a modeless sheet.** Approving tools no longer freezes the palette. Each call
  shows the gateway's risk tier (reads only / makes changes / reaches outside / destructive) and
  capability flags, the promoted command, path or query, a preview for long content, and a
  masked full-call view. `Allow once` is the primary action (Return), `Deny` is secondary (⌘D),
  Esc means "decide later" and the question comes back when you reopen the palette. A batch that
  arrives while the sheet is open is queued. "Always allow this tool on this Mac" writes the
  per-tool preference.
- **Questions from the assistant** open in a modeless dialog with a rendered prompt and a
  multi-line answer (Return sends, Shift+Return adds a line); "Keep waiting" leaves the run
  parked, "Continue without answering" sends an empty reply.
- **Header status**: the palette title shows what the app is doing (Running, Reconnecting,
  Listening, Speaking, Not sent, Failed) and returns to the app name when idle.
- **Keyboard shortcuts**: ⌘N new chat, ⌘, settings, ⌘. stop the run, ⌘⇧V voice conversation,
  Esc stops speech first and hides the palette second.
- **Terminal turns honor the same local overrides as the tray**: chat model pin, media pins,
  reasoning effort and workspace grant apply to `assistant run` too.
- Per-answer statistics under each reply (input/output tokens, tools, files, duration, model),
  with a clickable tools segment ("Tools used") and files segment ("Files affected") hydrated
  from the run ledger.
- Local, persistent model overrides for every route the assistant drives (chat, voice output,
  voice input, image generation/edit/upscale, video, image-to-video, music, sound). Overrides
  are stored in `preferences.json` and sent per request; the gateway's shared defaults are never
  written.
- Multi-attachment layout: images render as a square-tile gallery, other files as wrapping chips;
  the composer attachment tray wraps up to three rows and then scrolls.
- A designed app icon and a coherent Lucide icon set rendered from inline SVG.

### Changed
- Reasoning effort is a row of the chat model's own form in Settings, beside its provider and
  model; it no longer appears to apply to other routes.
- Settings fits at its default size: route actions sit in the page footer, the reasoning ladder
  is a menu, and the window minimum is measured against its widest page.
- Replies use tighter vertical spacing (about 10% shorter with the same type sizes), and the
  default window is 15% shorter. A height you chose earlier is adjusted once.
- Attached files show as small thumbnails (about 56px tall) that open full size in a preview
  window; files without a preview appear as an icon-and-name chip. Generated images keep the
  full gallery.
- **Tool permission defaults come from the gateway.** The Tools page and the run policy use each
  tool's gateway `approval_default` and risk tier; the local allow-lists are only a fallback for
  gateways that do not report them. Tools the gateway has disabled are shown as such and are never
  offered to a run. Migration: tools you had never configured now follow the gateway's default
  ("ask" for anything that sends messages, writes remotely or is destructive). Your saved
  per-tool choices are unchanged.
- One visual system: a shared token-based stylesheet (`ui/styles.py`) drives every secondary
  window; gradients and drop shadows are gone; the user bubble uses the app accent instead of
  indigo; the palette honors the configured size up to the screen and gives the transcript the
  remaining height.
- The palette resizes in place and only snaps to the menu-bar corner when summoned; activating
  a secondary window (settings, approval sheet, run log, tools used) no longer hides the palette.
- Worker errors are shown as a banner and in the run status instead of a modal dialog, and only
  raise a notification when the palette is hidden. A failed attempt to answer a wait is reported
  as a warning while the run keeps going.
- A run the gateway refuses to start (for example a workspace path outside its policy) is shown
  as "Not sent" with the gateway's reason; the message returns to the composer and no phantom
  turn is left in the chat.
- Losing the gateway mid-run shows "Reconnecting…" while the run stays busy, then "Reconnected".
- The voice-style instruction used during a conversation is appended to the workflow's own
  system prompt instead of replacing it.
- Speech-to-text and text-to-speech pins are sent only when you chose an engine; the gateway's
  advertised default is never echoed back as a half-specified pin.
- Long spoken replies start playing within about a second: replies stream from the gateway's
  streaming TTS lane, and a rejected stream retries once without pins before falling back to
  whole-message synthesis (which is announced).
- Speech failures are always visible: the banner names the root cause (rejected model pin,
  timeout, unplayable audio, nothing to read aloud), the affected message card is released, and
  the banner says which output device is playing and warns when the system output is muted or
  very low.
- Conversation memory is replayed by the gateway from the durable session (the client sends only
  the prompt and artifact references).
- The assistant is gateway-native only: the local execution engine, local provider/model
  configuration, the legacy bubble UI and the separate `abstractassistantv2` package were removed.
  `assistant` launches the palette; `import abstractassistant` stays free of Qt and voice
  dependencies.
- Voice ships by default (`abstractvoice[audio-io]`); the "Voice latency" preference maps to the
  gateway's TTS quality preset when the gateway advertises it.
- Copy and tooltips were rewritten for clarity ("New chat", "Tools & permissions", "Switch chat",
  "Reply ready").

### Fixed
- Spoken replies follow the current macOS output device (or the device you picked) instead of
  the one active when the app started. When the chosen device is unavailable, replies fall back
  to the system default and say so. A reply whose audio output stops draining is stopped and
  reported, and the next reply reopens the device.
- Two builds of the app on one Mac no longer republish each other's gateway workflow on every
  launch; the workflow carries a revision and a build never replaces a newer one.
- The per-turn routing step runs without the agent's tools and at its own temperature, which
  removes a multi-second delay before every answer.
- Every tool call of a turn is listed with its own result, even when the model numbers its calls
  per reply.
- "All auto" / "All ask" apply only to tools visible under the search filter; saving tool
  permissions keeps modes for tools the gateway is not currently listing.
- On desktops without a system tray, the app shows its window and explains why instead of running
  invisibly. On Linux the tray menu no longer opens twice. `pyobjc-framework-Cocoa` is a declared
  dependency on macOS.
- The audio meter produces readings again.
- Reopening a session restores its attachments from the runtime, and attachment previews fall
  back to the gateway's stored copy when the local file is gone.
- The header names the current session; the session switcher stays open, renders correctly and
  opens quickly.
- Saving the Appearance page no longer grows the window.
- Typing a message while a voice-conversation reply is speaking or paused starts a new turn.
- The test suite scrubs gateway credentials from the environment and refuses connections to the
  gateway port and to non-local hosts.
- Blanket trust is scoped rather than blocked: "Always allow … on this Mac" is offered for the
  observe and act tiers, and "Allow all enabled tools in this chat" reaches exactly as far as the
  batch it was granted on (the menu item names the scope, so a grant made on a read-only batch
  still asks before an outreach or destructive call). "All auto" on the Tools page leaves those
  tiers on Ask.
- The activity card's "N earlier steps…" link folds the list back to the recent steps.
- In the approval sheet, Return activates the Deny or Decide later button when it has focus
  instead of allowing the batch; the same undecided wait raised twice is shown once.
- The question dialog is modeless: the palette stays usable while a question is open, and a
  deferred question comes back once when the palette is shown again.
- Voice conversation: the microphone is muted while the assistant thinks (the strip said so; now
  it is true), a turn heard while a run is closing waits for the next listening window instead
  of steering the closing run, stopping speech with Esc or the strip resumes listening, and
  ending the mode always closes the microphone.
- The Settings window fetches the gateway's workspace policy, tool inventory, routes and model
  card off the GUI thread before it opens.
- The run log no longer shows each step twice while a run is live.
- A run the gateway refused to start keeps the "Not sent" status when the follower closes, and
  text typed meanwhile is kept below the restored message.
- ⌘. does nothing when no run is active; ⌘N is refused while a run is active.
- Tools page: Save stores only the tools that differ from the gateway default and is disabled
  when the gateway reported none.
- Workspace page: the folder pickers appear only when the gateway runs on this Mac; entries a
  gateway that forbids client grants would refuse are named at Save time.
- Toggling auto-speak in the header no longer erases the saved model and voice overrides.
- Saying "stop" during dictation now closes the microphone instead of only turning the indicator
  off.
- Every route override requires both a provider and a model; half-specified overrides are dropped
  instead of sending a broken pin.
- A second tool-approval request on the same node is no longer swallowed; waits are answered by
  identity (`run_id` + `wait_key`).
- The speaker button no longer freezes the app: synthesis and download run off the GUI thread and
  completion is signalled exactly once.
- Answer statistics are aggregated across the whole run tree and survive history reseeding.
- Banners raised by one source (a workflow problem, a speech notice) are no longer cleared by an
  unrelated refresh.
- Warning banners render as warnings (the `warning` tone alias is honored).
- Test environment: sibling `abstractcore` is preferred alongside sibling `abstractruntime` and
  `abstractvoice` when the monorepo is checked out.

### Removed
- The stand-alone Tools window; it is the Tools & permissions page of Settings.
- The upscale-resolution control and free-form options JSON in the route editor, which were saved
  but never delivered to a run. The chat route keeps its optional provider base URL; the voice
  route keeps its voice picker.
- Dead client-side surfaces (client image-intent pipeline, prompt-cache negotiation, transcript
  summary, legacy selection store) and the unused `markdown`, `pymdown-extensions`, `plyer`,
  `pystray` and `pyperclip` dependencies.

### Packaging
- The macOS bundle declares `NSMicrophoneUsageDescription`, excludes `pygame`, and uses a narrow
  PyInstaller hidden-import surface. `build-macos-app` warns at build time when the local audio
  stack is missing.

### Preferences file
`~/.abstractassistant/preferences.json` gained `reasoning_effort`, `workspace_root`,
`workspace_access_mode`, `workspace_allowed_paths`, `voice_auto_send`, `voice_spoken_replies`,
`voice_mode`, `speculation`, `audio_output_device`, `audio_output_device_name`, `ui_theme`
and the reading-comfort keys (`text_size`, `line_spacing`, `paragraph_spacing`, `bullet_spacing`).
Missing keys keep their defaults (gateway default, no workspace grant, auto-send on,
spoken-style replies on, microphone paused while speaking). Each chat's `session.json` may carry
the `workspace_root` the gateway granted it.

## [0.4.11] - 2026-06-14

### Fixed
- Gateway-backed conversation snapshots now assign stable `message_id` values when persisting or replacing messages, so later UI reconciliation can key history entries deterministically instead of falling back to role/timestamp/content heuristics.
- Assistant v2 history replay now prefers those explicit message ids for deduplication, and the history viewport sync moved to the deferred scroll-apply path so early layout/show events no longer force an extra synchronous viewport pass.

## [0.4.10] - 2026-06-14

### Changed
- The tray app and `assistant run` now use one published gateway workflow, `abstractassistant-orchestrator`, as the runtime path for chat, tools, and media requests.
- Gateway capability-default editing now carries the newer vision route fields end to end, including `count` / `n`, ordered `seeds`, stacked `lora_adapters`, `guidance_2`, and `flow_shift`.
- Public documentation now explains the published assistant workflow and gateway-owned defaults directly, with release history kept in the changelog and only limited compatibility guidance in the FAQ.
- Raised dependency floors to Agent `>=0.3.12`, Voice `>=0.10.18`, and Core `>=2.13.38` so the assistant inherits the published Gateway/Core vision and voice capability surface.

## [0.4.9] - 2026-06-03

### Changed
- Raised dependency floors to Agent `>=0.3.11` and Core `>=2.13.32` so Gateway-mode media, provider-profile, and capability-default configuration inherit the latest framework release boundary.

## [0.4.8] - 2026-05-31

### Changed
- Raised dependency floors to Agent `>=0.3.10` and Core `>=2.13.31` so Gateway-mode media, provider-profile, and vision installs inherit the latest framework release boundary.

## [0.4.7] - 2026-05-29

### Changed
- Raised dependency floors to Agent `>=0.3.9`, Core `>=2.13.30`, and Voice `>=0.10.17` so Gateway-mode media and voice installs inherit the latest framework release boundary.

## [0.4.6] - 2026-05-26

### Changed
- Raised dependency floors to Agent `>=0.3.8`, Core `>=2.13.28`, and Voice `>=0.10.16` so Gateway-mode media settings inherit the latest provider/model/voice catalog contracts.

## [0.4.5] - 2026-05-13

### Fixed
- Media settings now force-refresh Gateway catalogs when opened and include cloned voices alongside provider profiles in the Voice selector.
- Gateway voice discovery now reads the concrete voice catalog route first, deduping profiles, hosted voices, and cloned voices before falling back to capability contracts.
- The media selector now shows a visible catalog error note instead of silently presenting only defaults when Gateway media discovery fails.

### Changed
- Dependency floors now require Core `>=2.13.14` and Voice `>=0.9.4`.


## [0.4.4] - 2026-05-12

### Added
- Media settings now include separate Voice, TTS, STT, and Image selectors populated from Gateway catalog routes.
- Gateway client support for `/api/gateway/audio/transcriptions/models`.

### Fixed
- Generated image messages now render real thumbnails in chat history instead of placeholder icons when the gateway returns image artifacts.
- Media selector parsing now accepts Gateway/Core catalog shapes (`models`, `data`, `tts_models`, `stt_models`, active model fields, voice profiles, and cached/provider image models) and preserves persisted selections.

### Changed
- Dependency floors now require Core `>=2.13.13` and Voice `>=0.9.3`.

## [0.4.0]

### Added
- **Agent host + durability**: new core modules for agent runs and durable state: `agent_host`, `session_index`, `session_store`, `tool_policy`, `transcript_summary`.
- **CLI**: `assistant run` for one-turn agentic runs in terminal; `assistant tray` as the explicit tray-mode entry.
- **Tests**: added basic + integration coverage for the new host/session/tool-policy/summarization components.
- **Reports**: added research notes under `reports/` (dated 2026-02-04).

### Changed
- **Docs & README**: rewritten/updated to reflect the agentic host model, tool approval boundary, and install profiles.
- **Dependencies**: updated `pyproject.toml` (profiles/requirements refined).
- **Qt bubble UI**: significant updates to `qt_bubble.py` (input/action controls, tool allowlist UI, voice-mode behaviors, theming).

### Fixed
- **Qt chat bubble input actions**: Fixed first-open layout race that caused the right-side action buttons to overlap. The action column now deterministically sizes to the input row, keeps strict 1:1 square buttons, and preserves 1px vertical spacing.
- **Tray app shutdown**: Ctrl+C (SIGINT) and SIGTERM now trigger a clean Qt shutdown path (stop timers, hide tray icon, destroy bubble) instead of an abrupt interpreter exit.
- **Voice toggle icon**: The mic indicator now defaults to a clearly struck "mic off" icon when Full Voice Mode is disabled (non-listening default).
- **Voice mode UI switch**: Exiting Full Voice Mode now reliably restores the normal interface; while listening, attachment + tools controls remain available and Send is hidden.
- **Voice mode shutdown**: Stopping Full Voice Mode now force-stops listening/speaking, turns off TTS, restores Ready (green) status, and prevents late STT/TTS callbacks from flipping the UI back to LISTENING.

### Removed
- `ROADMAP.md` (removed from the repository).

## [0.3.5] - 2026-01-07

### Fixed
- **Packaging / installability**: narrowed the default `abstractcore[...]` dependency set to avoid GPU-only stacks (notably vLLM) being installed on macOS, which could break `assistant --help` due to transitive `datasets/pyarrow` incompatibilities.


## [0.3.4] - 2025-10-27

### Improved
- **Chat History Management**: Enhanced message deletion and history dialog handling
  - Streamlined message deletion process with improved error handling
  - Removed excessive debug output for cleaner user experience
  - Enhanced widget management for better performance in history dialog
  - Improved UI consistency during message operations
  - Better error handling and widget lifecycle management

### Fixed
- **Code Cleanup**: Removed debug print statements that cluttered console output
  - Cleaner codebase with reduced unnecessary logging
  - Maintained UI integrity during message deletions
  - Enhanced performance through optimized widget management

## [0.3.3] - 2025-10-24

### Changed
- **Keyboard Behavior**: Reversed Enter/Shift+Enter behavior for more intuitive message sending
  - `Enter`: Send message (previously required Shift+Enter)
  - `Shift+Enter`: Add new line without sending (previously just Enter)
  - Updated both Qt and Tkinter chat interfaces for consistency
  - Improved user experience with standard chat application behavior

### Fixed
- **macOS App Bundle**: Consolidated and improved app bundle creation system
  - Merged `setup_macos_app.py` functionality into `create_app_bundle.py` for cleaner architecture
  - Enhanced Python environment discovery in launch script for better reliability
  - Improved custom icon preservation logic to prevent overwriting user icons
  - Fixed app bundle creation for various Python installation methods (pyenv, system, conda)
  - Removed redundant files and streamlined packaging structure

### Improved
- **Documentation**: Updated all documentation to reflect current features and behavior
  - Fixed keyboard shortcuts documentation across all guides
  - Updated installation instructions with correct app bundle creation commands
  - Verified consistency of Python version requirements (3.9+) across all docs
  - Corrected outdated references to deprecated modules

### Removed
- **Code Cleanup**: Removed deprecated `setup_macos_app.py` after consolidation
  - All functionality moved to `abstractassistant/create_app_bundle.py`
  - Updated PyPI packaging to exclude development artifacts
  - Cleaner project structure with single app bundle creation entry point

## [0.3.0] - 2025-10-22

### Fixed
- **CRITICAL: Session Persistence**: Completely eliminated unwanted session clearing that was destroying chat history
  - Sessions now persist when switching providers or models
  - TTS mode switching preserves chat history
  - Error handling preserves sessions instead of creating new ones
  - System tray actions require user confirmation and cannot bypass session control
  - Only explicit "Clear" button action in UI destroys sessions
  - Separated LLM initialization from session management
  - Added `update_session_mode()` method for history-preserving mode switches
  - Fixed automatic session loading that bypassed user control
  - Bulletproof session control: NO internal process can clear sessions
- **UI Layout**: Fixed window resizing when adding/removing file attachments
  - Window now dynamically resizes to accommodate file attachment widget
  - Base size: 630x196, expands to 630x224 when files are attached (compact)
  - Voice mode properly adjusts: 630x120 base, 630x148 with attachments
  - Maintains proper positioning relative to system tray after resize
- **Session Clearing**: Clear session now also clears attached files
  - When user clicks "Clear" button, both messages and attached files are cleared
  - Updated confirmation dialog to mention attached files will be removed
  - Ensures complete session reset including file attachments
- **File Chip Styling**: Made file attachment chips more compact and space-efficient
  - Reduced font size from 10px to 8px for better space utilization
  - Decreased border radius from 10px to 6px for tighter appearance
  - Minimized padding and margins throughout (50% reduction)
  - Smaller remove buttons (16x16 → 12x12) for cleaner look
  - Window expansion reduced from +40px to +28px (30% space savings)
- **UI Cleanup**: Removed unwanted voice control panel extension
  - Eliminated the play/pause control panel that sometimes appeared at bottom
  - Cleaner interface without unnecessary UI extensions
  - Voice controls still available through existing TTS toggle button
- **File Attachment Persistence & Visual Indicators**: Enhanced file handling for better user experience
  - Files now remain attached after sending messages, allowing for easy reuse in follow-up messages
  - Added visual file attachment indicators (📎) in chat history dialog showing file count per message
  - Enhanced message history structure to track file attachments per message
  - Clear session now properly clears both messages and file attachment tracking
  - Improved file workflow: attach once, use multiple times until manually removed

## [0.2.8] - 2025-10-21

### Added
- **macOS App Bundle**: Native macOS application bundle (`.app`) with Dock integration and system tray support
- **Automated App Creation**: `create-app-bundle` command to generate macOS app bundle post-installation
- **Streamlined Installation**: `install.py` script for one-command macOS setup with app bundle creation
- **Neural Network Icon**: Beautiful AI-inspired icon automatically generated and converted to `.icns` format

### Improved
- **Cross-Environment Compatibility**: Robust Python environment detection supporting pyenv, anaconda, homebrew, and system Python
- **Portable Launch Script**: Smart Python discovery that works across different users and system configurations
- **Error Handling**: User-friendly dialog boxes for installation and launch issues
- **Documentation**: Updated installation guides for macOS App Bundle workflow

### Fixed
- **Python Environment Detection**: Resolved issues with finding correct Python installation in GUI launch context
- **Development vs Production**: Launch script now correctly uses installed package instead of development version
- **PATH Resolution**: Fixed Python executable discovery when launched from Dock vs terminal

### Technical
- Added `MacOSAppBundleGenerator` class for programmatic app bundle creation
- Enhanced `setup_macos_app.py` with comprehensive Python environment detection
- Updated `pyproject.toml` to include app bundle creation tools as console scripts
- Improved launch script with fallback mechanisms for different Python installations
- Added proper `Info.plist` configuration for macOS app bundle standards

### Installation
```bash
# Simple one-command installation for macOS users
python install.py

# Or manual installation
pip install abstractassistant
create-app-bundle
```

### Usage
- Launch from **Applications folder** or **Dock**
- Look for neural network icon in **menu bar** (system tray)
- All existing CLI options remain available

## [0.2.5] - 2025-10-21

### Added
- **File Attachments**: Click the 📎 button to attach images, PDFs, Office docs, or data files to your messages. The AI can now analyze documents, images, spreadsheets, and more.
- **Clickable Messages**: Click any message bubble in the history panel to copy its content to clipboard. A subtle flash confirms the copy.

### Improved
- **Chat History Layout**: Reduced text size (17px → 14px), increased bubble width (320px → 400px), and tightened spacing throughout for better readability and more efficient use of screen space.
- **Markdown Rendering**: Headers, paragraphs, and lists now use minimal spacing to display more content without scrolling.

### Updated
- **AbstractCore 2.4.5**: Upgraded from 2.4.2 to leverage universal media handling system with support for images, PDFs, Office documents (DOCX, XLSX, PPTX), and data files (CSV, JSON).

### Technical
- Added `ClickableBubble` widget with visual feedback for clipboard operations
- Enhanced `LLMManager` and `LLMWorker` to handle media file attachments
- File chips display with type-specific icons and individual remove buttons
- Improved markdown processor with tighter vertical spacing

## [1.1.0] - 2024-10-16

### 🌐 Major UI Overhaul: Beautiful Web Interface

#### Added
- **Modern Web Interface**: Complete replacement of Qt/Tkinter with beautiful HTML/CSS/JavaScript
- **Glassmorphism Design**: Stunning visual effects with backdrop blur and transparency
- **WebSocket Communication**: Real-time bidirectional communication between web UI and Python backend
- **Responsive Design**: Works perfectly on desktop and mobile browsers
- **Advanced Settings Panel**: Theme selection, temperature control, and token limit configuration
- **Smooth Animations**: Professional transitions and loading states
- **Dark/Light Themes**: Automatic system theme detection with manual override

#### Enhanced
- **Web Server**: Full aiohttp-based server with WebSocket support
- **Real-time Status**: Live updates for connection status and processing state
- **Modern Typography**: Inter font family for professional appearance
- **Gradient Buttons**: Beautiful send button with hover effects
- **Message Bubbles**: Elegant chat interface with markdown rendering

#### Technical Improvements
- Added `aiohttp` and `websockets` dependencies
- Created `WebServer` class with async/await support
- Fallback to simple HTTP server if aiohttp unavailable
- Updated system tray to launch web interface instead of Qt bubble
- Maintained backward compatibility with existing configuration

## [1.0.0] - 2024-10-15

### Added
- **System Tray Integration**: Native macOS menu bar icon with neural network-inspired design
- **Modern Chat Bubble UI**: Glassy, translucent interface with 1/6th screen size
- **Multi-Provider Support**: OpenAI, Anthropic, and Ollama integration via AbstractCore
- **Toast Notifications**: Elegant collapsible notifications with markdown rendering
- **TOML Configuration**: Modern configuration management with validation
- **CLI Interface**: `abstractassistant` command with multiple options
- **Real-time Status**: Token counting and execution status display
- **Copy to Clipboard**: One-click result sharing
- **Keyboard Shortcuts**: Cmd+Enter to send, Escape to close
- **Error Handling**: Graceful fallbacks and user-friendly error messages
- **Debug Mode**: Comprehensive debugging and logging capabilities

### Features
- **Universal LLM Support**: Works with any provider supported by AbstractCore
- **Session Management**: Persistent conversation memory
- **Modern Design**: Dark theme with glassy effects and smooth animations
- **Performance Optimized**: Threaded operations and efficient resource usage
- **Cross-Platform Foundation**: Built for future Windows/Linux support

### Technical
- **Modular Architecture**: Clean separation of concerns
- **Robust Error Handling**: Comprehensive exception management
- **Configuration Validation**: Type-safe configuration with defaults
- **Package Structure**: Proper Python package with CLI entry points
- **Development Mode**: Editable installation support

### CLI Commands
```bash
abstractassistant                    # Launch with default settings
abstractassistant --provider openai # Set provider
abstractassistant --model gpt-4o     # Set model
abstractassistant --debug            # Debug mode
abstractassistant --config custom.toml # Custom config
```

### Configuration
- TOML-based configuration with validation
- Environment variable support for API keys
- Customizable UI themes and behavior
- Provider and model defaults

### Dependencies
- AbstractCore 2.4.0+ for universal LLM support
- CustomTkinter for modern UI components
- pystray for cross-platform system tray
- TOML libraries for configuration management
