/**
 * The app shell, composed from the kit (ADR 0001; backlog 0036): `AfAppShell` = the header
 * (brand · the top-right cluster: docs assistant · appearance · about · identity · connection
 * pill), the drawer system (the docs assistant), and the conversations as its navigation.
 */
import { docsAssistantPanel } from "./vendor/abstractdocs/docs_assistant.js";
import {
  AfAppShell,
  Icon,
  GatewayConnectModal,
  appIdentity,
  useAppearanceSettings,
  useGatewayConnection,
  useVoiceDefaults,
  useVoicePreferences,
  voiceCaptureMode,
  type VoiceDefaults,
  type AfAppShellTopBar,
  type AfDrawerSystemProps,
  type GatewayConnection,
} from "@abstractframework/ui-kit";
import { createSessionReadClient, sessionReadScope, useSessionReads } from "./vendor/abstractsessions/session_cards.js";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { version as APP_VERSION } from "../package.json";
import { GatewayClient } from "./gateway/client";
import { themeGroup } from "./lib/theme";
import type { AssistantHost } from "./host";
import { SessionList } from "./ui/SessionList";
import { AutomationList } from "./ui/AutomationList";
import { AutomationPage } from "./ui/AutomationPage";
import { AutomationEdit } from "./ui/AutomationEdit";
import { NewAutomation } from "./ui/NewAutomation";
import { useAutomations } from "./ui/useAutomations";
import type { AutomationSummary } from "@abstractframework/ui-kit";
import { CAPTURE_DEFAULTS, SettingsPanel } from "./ui/SettingsPanel";
import { useConversations, type AttentionSeen } from "./ui/useConversations";
import { Workspace } from "./ui/Workspace";
import { useAssistantPreferences, type AssistantPreferences } from "./ui/useAssistantPreferences";
import { useStoredShowErrors, type ChatUnsentCopy } from "@abstractframework/panel-chat";
import { keepLostSend, lostSendKey, type LostSend } from "./ui/LostSendNote";
import { restoredDraftFor } from "./ui/send_paths";

function systemPrefersLight(): boolean {
  try {
    return typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: light)").matches;
  } catch {
    return false;
  }
}

type Drawers = Omit<AfDrawerSystemProps, "children">;

function Splash(props: { conn: GatewayConnection }) {
  if (props.conn.phase === "loading")
    return (
      <div className="aa-splash" aria-busy="true">
        <p>Connecting to your gateway…</p>
      </div>
    );
  return (
    <div className="aa-splash">
      <p>Sign in to your gateway to talk with the Assistant.</p>
      <button type="button" className="aa-button aa-button--primary" onClick={props.conn.openModal}>
        Sign in
      </button>
    </div>
  );
}

const VOICE_KEY = "abstractassistant.voice";

type NavTab = "conversations" | "automations";
/** What the main area shows: the conversation, or an automation (its page, Edit) or New automation. */
type MainView = { kind: "chat" } | { kind: "automation"; summary: AutomationSummary } | { kind: "edit"; summary: AutomationSummary } | { kind: "new" };

/** Conversations | Automations: what the navigation lists (the desktop switcher's two tabs). */
function NavChoice(props: { tab: NavTab; onChange: (tab: NavTab) => void }) {
  return (
    <div className="aa-nav-choice" role="group" aria-label="Show">
      <button type="button" aria-pressed={props.tab === "conversations"} onClick={() => props.onChange("conversations")}>Conversations</button>
      <button type="button" aria-pressed={props.tab === "automations"} onClick={() => props.onChange("automations")}>Automations</button>
    </div>
  );
}

function ConnectedApp(props: { client: GatewayClient; host: AssistantHost; conn: GatewayConnection; topBar: AfAppShellTopBar; drawers: Drawers;
  appearance: AssistantPreferences; onSettings: () => void }) {
  const [voicePrefs, setVoicePrefs] = useVoicePreferences(VOICE_KEY);
  const { client, conn } = props;
  const [selected, setSelected] = useState<{ sessionId: string; runId: string }>({ sessionId: "", runId: "" });
  const [seen, setSeen] = useState<AttentionSeen | null>(null);
  const [navOpen, setNavOpen] = useState(false);
  const [selectionEpoch, setSelectionEpoch] = useState(0);
  const onSignedOut = useCallback(() => void conn.refresh(), [conn]);
  const readScope = sessionReadScope(conn.status);
  const scopeRef = useRef(readScope); scopeRef.current = readScope;
  const selectionRef = useRef(selected); selectionRef.current = selected;
  const readRefresh = useRef<() => Promise<void>>(async () => {});
  const conversations = useConversations(client, { scope: readScope, onSignedOut, onAttentionSeen: setSeen, onSessionRead: () => void readRefresh.current() });
  const receipts = useMemo(() => Object.values(conversations.activity).flatMap((a) => a.content), [conversations.activity]);
  const readClient = useMemo(() => createSessionReadClient(client.fetchGateway), [client]);
  const reads = useSessionReads(readScope, receipts, readClient);
  readRefresh.current = reads.refresh;
  const title = selected.sessionId ? conversations.titles[selected.sessionId] || "Conversation" : "New conversation";
  const automations = useAutomations(client, readScope);
  // Earlier errors in every chat of the app: one choice, per account in this browser (default hidden).
  const showErrors = useStoredShowErrors(readScope ? `abstractassistant.showErrors:${readScope}` : "");
  // Messages not sent, every conversation's and automation's (panel-chat `onUnsentChange` replaces one
  // identity's part; `initialUnsent` brings them back when a chat mounts again). This view is keyed by
  // the account: signing out or another account drops the list.
  const [unsent, setUnsent] = useState<ChatUnsentCopy[]>([]);
  const onUnsentChange = useCallback((list: ChatUnsentCopy[], conversation: string) => setUnsent((all) => [...all.filter((c) => c.conversation !== conversation), ...list]), []);
  // A message that could not be sent after the person left its page: kept here, shown on the page
  // shown now with a way back (the kit's "Not sent" lived in the page that is gone).
  // One note per message (`keepLostSend`); gone once opened, dismissed, or the same words went there.
  const [lostSends, setLostSends] = useState<LostSend[]>([]);
  const dropLostSend = (key: string) => setLostSends((list) => list.filter((l) => l.key !== key));
  const [restored, setRestored] = useState<{ epoch: number; text: string } | null>(null);
  const epochRef = useRef(selectionEpoch); epochRef.current = selectionEpoch;
  const [tab, setTab] = useState<NavTab>("conversations");
  const [view, setView] = useState<MainView>({ kind: "chat" });
  const heading = <NavChoice tab={tab} onChange={setTab} />;
  // The automation shown, as the list has it now (its row moves with every read).
  const listed = (id: string) => automations.state.page?.items.find((r) => r.automation_id === id);
  const chatPlace = (sessionId: string) => `chat:${sessionId || "new"}`;
  const lostToChat = (sessionId: string, where: string) => (text: string, reason: string) => setLostSends((list) => keepLostSend(list, {
    key: lostSendKey(chatPlace(sessionId), text), where, text, reason,
    open: () => {
      dropLostSend(lostSendKey(chatPlace(sessionId), text));
      const row = conversations.rows.find((r) => r.session_id === sessionId);
      const next = epochRef.current + 1;
      setRestored({ epoch: next, text });
      setSelectionEpoch(next);
      setNavOpen(false);
      setTab("conversations");
      setView({ kind: "chat" });
      setSelected({ sessionId: row ? sessionId : "", runId: row?.latest_run_id ?? "" });
    },
  }));
  // Opening an automation keeps its note (its words cannot go into the kit's message box there).
  const lostToAutomation = (summary: AutomationSummary) => (text: string, reason: string) => setLostSends((list) => keepLostSend(list, {
    key: lostSendKey(`automation:${summary.automation_id}`, text), where: `the automation “${summary.title}”`, text, reason,
    open: () => { setNavOpen(false); setTab("automations"); setView({ kind: "automation", summary: listed(summary.automation_id) ?? summary }); },
  }));
  const restoredDraft = restoredDraftFor(restored, selectionEpoch);
  const openConversation = (sessionId: string, runId: string) => {
    setSelectionEpoch((n) => n + 1);
    setNavOpen(false);
    setTab("conversations");
    setView({ kind: "chat" });
    setSelected({ sessionId, runId });
    void conversations.refresh();
  };
  return (
    <AfAppShell
      className="aa-shell"
      topBar={props.topBar}
      drawers={props.drawers}
      nav={{
        label: tab === "automations" ? "Automations" : "Conversations",
        width: 264,
        open: navOpen,
        onOpenChange: setNavOpen,
        content: tab === "automations" ? (
          <AutomationList
            automations={automations}
            heading={heading}
            activeId={view.kind === "automation" || view.kind === "edit" ? view.summary.automation_id : ""}
            onOpen={(s) => { setNavOpen(false); setView({ kind: "automation", summary: s }); }}
            onNew={() => { setNavOpen(false); setView({ kind: "new" }); }}
            onSettings={props.onSettings}
          />
        ) : (
          <SessionList
            heading={heading}
            rows={conversations.rows}
            activity={conversations.activity}
            isUnread={(row) => { const a = conversations.activity[row.session_id]; return Boolean(a && a.content.some(reads.isUnread)); }}
            onArchive={async (row) => {
              const owner = readScope;
              await client.archiveSession(row.session_id);
              if (scopeRef.current !== owner) return;
              if (selectionRef.current.sessionId === row.session_id) { setSelectionEpoch((n) => n+1); setSelected({ sessionId: "", runId: "" }); }
              await conversations.refresh();
            }}
            titles={conversations.titles}
            truncated={conversations.truncated}
            error={conversations.error}
            notice={[conversations.notice, reads.error].filter(Boolean).join(" ")}
            activeId={selected.sessionId}
            onOpen={(r) => {
              setSelectionEpoch((n) => n + 1);
              setNavOpen(false);
              setView({ kind: "chat" });
              setSelected({ sessionId: r.session_id, runId: r.latest_run_id });
            }}
            onNew={() => {
              setSelectionEpoch((n) => n + 1);
              setNavOpen(false);
              setView({ kind: "chat" });
              setSelected({ sessionId: "", runId: "" });
            }}
            onRefresh={() => void conversations.refresh()}
            onSettings={props.onSettings}
          />
        ),
      }}
    >
      {view.kind === "automation" ? (
        <AutomationPage key={view.summary.automation_id} client={client} host={props.host} voicePrefs={voicePrefs} automations={automations} summary={listed(view.summary.automation_id) ?? view.summary}
          showErrors={showErrors.showErrors} onShowErrorsChange={showErrors.onShowErrorsChange}
          initialUnsent={unsent} onUnsentChange={onUnsentChange}
          onSendLost={lostToAutomation(view.summary)} lostSends={lostSends} onDismissLostSend={dropLostSend}
          onSendWent={(text) => dropLostSend(lostSendKey(`automation:${view.summary.automation_id}`, text))}
          onEdit={() => setView({ kind: "edit", summary: listed(view.summary.automation_id) ?? view.summary })} onOpenConversation={openConversation} />
      ) : view.kind === "edit" ? (
        <AutomationEdit key={`edit:${view.summary.automation_id}`} automations={automations} summary={view.summary}
          onDone={() => setView({ kind: "automation", summary: listed(view.summary.automation_id) ?? view.summary })} />
      ) : view.kind === "new" ? (
        <NewAutomation client={client} automations={automations} onCreated={(s) => setView({ kind: "automation", summary: s })}
          onCancel={() => setView({ kind: "chat" })} />
      ) : (
      <Workspace
        key={selectionEpoch}
        client={client}
        host={props.host}
        sessionId={selected.sessionId}
        runId={selected.runId}
        title={title}
        seen={seen}
        onRead={reads.markRead}
        sessionActivity={conversations.activity[selected.sessionId]}
        readScope={readScope}
        showErrors={showErrors.showErrors}
        onShowErrorsChange={showErrors.onShowErrorsChange}
        initialUnsent={unsent}
        onUnsentChange={onUnsentChange}
        onSendLost={lostToChat(selected.sessionId, selected.sessionId ? `“${title}”` : "a new conversation")}
        lostSends={lostSends}
        onDismissLostSend={dropLostSend}
        onSendWent={(text) => dropLostSend(lostSendKey(chatPlace(selected.sessionId), text))}
        {...(restoredDraft !== undefined ? { restoredDraft } : {})}
        canConsume={!navOpen && !props.drawers.active}
        eventsNotice={conversations.eventsError}
        voicePrefs={voicePrefs}
        onVoicePrefsChange={setVoicePrefs}
        appearance={props.appearance}
        onSettings={props.onSettings}
        captureMode={voicePrefs.capture_mode ? voiceCaptureMode(voicePrefs.capture_mode) : CAPTURE_DEFAULTS.capture_mode}
        autoSend={typeof voicePrefs.auto_send === "boolean" ? voicePrefs.auto_send : CAPTURE_DEFAULTS.auto_send}
        onStarted={(runId, sessionId) => {
          setSelected({ sessionId, runId });
          void conversations.refresh();
        }}
        onNewChat={() => { setSelectionEpoch((n) => n + 1); setSelected({ sessionId: "", runId: "" }); }}
        onTurnEnded={() => void conversations.refresh()}
        onSignedOut={onSignedOut}
      />
      )}
    </AfAppShell>
  );
}

/** The browser host's sign-in: the kit's ONE connection machine (abstractuic
 * docs/adoption-guide.md, "Gateway connection surface"), against this app server's
 * `api/connection/gateway`. */
function BrowserApp({ host }: { host: AssistantHost }) {
  const conn = useGatewayConnection({ appName: "AbstractAssistant", variant: "blocking" });
  const client = useMemo(() => new GatewayClient(host), [host]);
  const [appearance, setAppearance] = useAppearanceSettings("abstractassistant", { defaults: { theme: systemPrefersLight() ? "light" : "dark" } });
  useEffect(() => {
    document.documentElement.dataset.theme = themeGroup(appearance.theme);
  }, [appearance.theme]);
  const [panel, setPanel] = useState<string | null>(null);
  const identity = useMemo(() => appIdentity("abstractassistant", APP_VERSION), []);
  const [voicePrefs, setVoicePrefs] = useVoicePreferences(VOICE_KEY);
  const companion = useAssistantPreferences();
  const voiceDefaults = useVoiceDefaults(conn.connected ? () => client.voiceDefaults() as Promise<VoiceDefaults> : null, client);
  const panels = useMemo(
    () => [
      docsPanel(),
      ...(conn.connected
        ? [
            {
              id: "settings",
              label: "Settings",
              icon: "settings" as const,
              mode: "drawer" as const,
              defaultWidth: 420,
              content: <SettingsPanel client={client} prefs={voicePrefs} onPrefsChange={setVoicePrefs} defaults={voiceDefaults.value}
                appearance={companion.value} onAppearanceChange={companion.change} preferenceError={companion.error} active={panel === "settings"} />,
            },
          ]
        : []),
    ],
    [client, conn.connected, panel, voicePrefs, setVoicePrefs, voiceDefaults.value, companion.value, companion.change, companion.error],
  );
  // Compatibility with published panel-chat 0.6.4. The shared component now owns
  // this fill/layout fix; remove the wrapper when that package update is adopted.
  function docsPanel() {
    const docs = docsAssistantPanel({ app: "assistant-web", name: "AbstractAssistant" }, client.fetchGateway, {
        connected: conn.connected,
        visible: panel === "docs",
        voicePreferences: voicePrefs,
        placeholder: "Ask about the Assistant…",
        suggestions: ["How do I use voice?", "How do conversations work?", "What can the Assistant do?"],
      });
    return { ...docs, fill: true, content: <div className="aa-docs-panel">{docs.content}<p className="aa-docs-grounding">Answers use the Assistant documentation.</p></div> };
  }
  const topBar: AfAppShellTopBar = {
    brand: { name: "Assistant", mark: <span className="aa-brand-mark"><Icon name="sparkle" size={18} /></span> },
    connection: conn,
    identity: "menu",
    appearance: { value: appearance, onChange: setAppearance },
    about: { identity, fetch: client.fetchGateway },
    docs: { open: panel === "docs", onToggle: () => setPanel((p) => (p === "docs" ? null : "docs")) },
  };
  const drawers: Drawers = {
    panels,
    active: panel,
    onActiveChange: (id) => setPanel(id),
    ariaLabel: "Assistant panels",
    storageKey: "abstractassistant.panels",
    overlay: true,
    restoreActive: false,
  };
  return (
    <>
      <GatewayConnectModal {...conn.modalProps} />
      {conn.connected ? (
        <ConnectedApp key={sessionReadScope(conn.status)} client={client} host={host} conn={conn} topBar={topBar} drawers={drawers}
          appearance={companion.value} onSettings={() => setPanel("settings")} />
      ) : (
        <AfAppShell topBar={topBar} drawers={drawers}>
          <Splash conn={conn} />
        </AfAppShell>
      )}
    </>
  );
}

export function App({ host }: { host: AssistantHost }) {
  if (host.signIn === "app-server-modal") return <BrowserApp host={host} />;
  // A host that signs in natively (the future desktop shell) has not been written: say so
  // instead of rendering a half-connected page.
  throw new Error(`Host sign-in "${host.signIn}" is not implemented in this build (ADR 0007, Hosts).`);
}
