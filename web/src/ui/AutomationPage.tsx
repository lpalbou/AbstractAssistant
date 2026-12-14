import { AutomationView, ChatSendAttempts, automationAnswerMessageId as answerId, renderAutomationText, type ChatUnsentCopy, type RunContextReader } from "@abstractframework/panel-chat";
import {
  Icon,
  automationToolModes,
  describeToolCall,
  readableKey,
  streamTtsJsonl,
  gatewayVoiceOptions,
  trustAfterApproveAll,
  voiceTtsRequest,
  waitToolCalls,
  type ApiError,
  type AttentionWait,
  type AutomationCommandType,
  type AutomationDefinition,
  type AutomationModelPickerOptions,
  type AutomationSummary,
  type OccurrenceRow,
  type ToolCatalogItem,
  type TriggerSourceEntry,
  type VoiceClientPreferences,
} from "@abstractframework/ui-kit";
import type { ChatMessage } from "../vendor/abstractchat/conversation.js";
import { useGatewayVoice } from "../vendor/abstractvoice/use_gateway_voice.js";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { AssistantHost } from "../host";
import type { GatewayClient } from "../gateway/client";
import { automationTrust, setAutomationTrust } from "../lib/automation_tools";
import { RUNS_SHOWN, approvalSummary, approveLabel, keptTalk, mergeRuns, waitingRun, withKeptLive } from "../lib/automations";
import { LostSendNotes, type LostSend } from "./LostSendNote";
import { listHolds } from "./send_paths";
import { answerToolWait, automationErrorText, type Automations } from "./useAutomations";

/** The automation's task (what it is asked each run), from its definition. */
export function taskOf(definition: AutomationDefinition | null): string {
  const prompt = (definition?.target as { input_data?: { prompt?: unknown } } | undefined)?.input_data?.prompt;
  return typeof prompt === "string" ? prompt : "";
}

/** A refusal as the header card shows it (the kit's words for the gateway's code and message). */
function apiErrorOf(e: unknown): ApiError {
  const inner = e && typeof e === "object" && "status" in e && "code" in e ? e : (e as { error?: unknown } | null)?.error;
  if (inner && typeof inner === "object" && "code" in inner && "message" in inner) return inner as ApiError;
  return { status: 0, code: "client_error", message: automationErrorText(e) };
}

/**
 * One automation, as a chat (operator 2026-11-27: "an automation must read like a chat"): the kit's
 * header card (title and state, the actions, the parameters as chips that open this app's Edit
 * page), then the shared chat of its runs (panel-chat `AutomationChat`: each run's task as your
 * message, its answer as the Assistant's, read aloud like a conversation's). Under the thread, this
 * app's own: a run's tool request with Approve all ("Allowed for its runs", the watch's), and a run
 * waiting for an answer, which opens in the conversation view. Talking here opens a conversation
 * about its latest run.
 */
export function AutomationPage(props: {
  client: GatewayClient;
  host: AssistantHost;
  automations: Automations;
  summary: AutomationSummary;
  voicePrefs: VoiceClientPreferences;
  onEdit: () => void;
  /** A conversation was started (about this automation, or a run to answer): open it. */
  onOpenConversation: (sessionId: string, runId: string) => void;
  /** Earlier failed runs shown (the app's one choice, kept per account: panel-chat `useStoredShowErrors`). */
  showErrors: boolean;
  /** Messages not sent, every conversation's (the app's one list): a talk not sent survives leaving. */
  initialUnsent: readonly ChatUnsentCopy[];
  onUnsentChange: (list: ChatUnsentCopy[], conversation: string) => void;
  onShowErrorsChange: (show: boolean) => void;
  /** A "Talk about its latest run" that failed after this page was left: the app keeps it. */
  onSendLost: (text: string, reason: string) => void;
  /** Such messages, from any page, one each: shown with this automation's notes. */
  lostSends: readonly LostSend[];
  onDismissLostSend: (key: string) => void;
  /** A message went: a kept copy of the same words here is no longer lost. */
  onSendWent: (text: string) => void;
}) {
  const { api, replace, catalog, models, approveTrusted, trustScope } = props.automations;
  const { client, host } = props;
  const id = props.summary.automation_id;
  const [summary, setSummary] = useState(props.summary);
  const [definition, setDefinition] = useState<AutomationDefinition | null>(null);
  const [runs, setRuns] = useState<OccurrenceRow[] | null>(null);
  const [cursor, setCursor] = useState<string | null>(null);
  const [earlier, setEarlier] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [note, setNote] = useState("");
  const [starting, setStarting] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [approvalOpen, setApprovalOpen] = useState(false);
  // "Talk about its latest run": one request id per message and the run it was written for, so a
  // Retry is the same request at the same run; let go once the message leaves the unsent list.
  const talks = useRef<ChatSendAttempts<number> | null>(null);
  if (!talks.current) talks.current = new ChatSendAttempts<number>();
  const talking = useRef(new Set<string>());
  const unsentNow = useRef(props.initialUnsent);
  unsentNow.current = props.initialUnsent;
  const [tools, setTools] = useState<ToolCatalogItem[]>([]);
  const [sources, setSources] = useState<TriggerSourceEntry[]>([]);
  const [trust, setTrust] = useState<string[]>(() => automationTrust(trustScope, props.summary.automation_id));
  const [answering, setAnswering] = useState(false);
  useEffect(() => void catalog().then(setTools, () => undefined), [catalog]);
  useEffect(() => void api.listTriggerSources().then((r) => setSources(r.items as TriggerSourceEntry[]), () => undefined), [api]);
  const mounted = useRef(true);
  useEffect(() => () => void (mounted.current = false), []);
  // The list's row carries no live line (the detail route serves it): keep the page's while the
  // row names the same run.
  useEffect(() => setSummary((prev) => withKeptLive(prev, props.summary)), [props.summary]);

  /** Reads it again: the row (to the list too) and its definition. */
  const reread = useCallback(async () => {
    let detail = await api.getAutomation(id);
    // A request its Approve all covers is answered by this browser (the watch's rule).
    if (await approveTrusted([detail.summary]).catch(() => false)) detail = await api.getAutomation(id);
    if (!mounted.current) return detail.summary;
    setSummary(detail.summary);
    setDefinition(detail.definition);
    replace(detail.summary);
    return detail.summary;
  }, [api, id, replace]);

  /** The newest page of its runs, merged into the ones already read (earlier pages stay). */
  const readRuns = useCallback(async (first = false) => {
    const page = await api.listOccurrences(id, { limit: RUNS_SHOWN });
    if (!mounted.current) return;
    setRuns((prev) => mergeRuns(prev ?? [], page.items));
    if (first) setCursor(page.next_cursor ?? null);
  }, [api, id]);

  const loadEarlier = async () => {
    if (!cursor) return;
    setEarlier(true);
    try {
      const page = await api.listOccurrences(id, { limit: RUNS_SHOWN, cursor });
      if (!mounted.current) return;
      setRuns((prev) => mergeRuns(prev ?? [], page.items));
      setCursor(page.next_cursor ?? null);
    } catch (e) {
      setError(apiErrorOf(e));
    } finally {
      if (mounted.current) setEarlier(false);
    }
  };

  // Opening: its runs and the automation as served.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await readRuns(true);
        await reread();
      } catch (e) {
        if (!cancelled) setError(apiErrorOf(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [readRuns, reread]);

  // While a run is in progress (or starting): read it every 3 s; its runs again once it is over.
  const running = Boolean(summary.current_occurrence) || summary.attention.pending_waits > 0;
  // A run that started since its runs were read gets its row, once per run.
  const currentRun = summary.current_occurrence?.run_id ?? null;
  const listedRun = useRef<string | null>(null);
  useEffect(() => {
    if (!currentRun || runs === null || listedRun.current === currentRun || runs.some((r) => r.run_id === currentRun)) return;
    listedRun.current = currentRun;
    void readRuns().catch(() => undefined);
  }, [currentRun, runs, readRuns]);
  useEffect(() => {
    if (!running && starting === null) return;
    const timer = setInterval(() => {
      if (typeof document !== "undefined" && document.visibilityState === "hidden") return;
      void reread().then((fresh) => {
        if (!mounted.current) return;
        if (fresh.current_occurrence) setStarting(null);
        else if (starting === null || Date.now() - starting > 20_000) {
          setStarting(null);
          void readRuns();
        }
      }, () => undefined);
    }, starting !== null ? 1000 : 3000);
    return () => clearInterval(timer);
  }, [running, starting, reread, readRuns]);

  // ---- read aloud, as the conversation page does (the gateway's voice, the person's choice) ----
  const voicePrefs = useRef(props.voicePrefs);
  voicePrefs.current = props.voicePrefs;
  // The run a spoken answer belongs to (the gateway's TTS route is per run); a run that never
  // started has no route: the newest run that did is used.
  const speakRun = useRef("");
  const voice = useGatewayVoice({
    ...gatewayVoiceOptions(props.voicePrefs),
    tts_stream: host.capabilities.audioPlayback.available
      ? async function* (text, signal) {
          const run = speakRun.current;
          if (!run) throw new Error("Read aloud needs a run of this automation on the gateway");
          yield* streamTtsJsonl({
            path: host.gatewayUrl(`runs/${encodeURIComponent(run)}/voice/tts/stream`),
            headers: host.auth.headers(true),
            body: { text, ...voiceTtsRequest(voicePrefs.current) },
            ...(signal ? { signal } : {}),
          });
        }
      : undefined,
    on_error: (message) => setNote(message),
  });
  const started = useMemo(() => (runs ?? []).filter((r) => !(r as OccurrenceRow & { not_started?: boolean }).not_started), [runs]);
  const runOfMessage = useMemo(() => {
    const byId = new Map<string, string>();
    for (const r of started) byId.set(answerId(r.run_id), r.run_id);
    return byId;
  }, [started]);
  const messageProps = useMemo(() => ({
    images: "link" as const,
    ...(voice.tts_supported
      ? {
          onSpeakToggle: (m: ChatMessage) => {
            const newest = [...started].sort((a, b) => b.index - a.index)[0];
            speakRun.current = runOfMessage.get(String(m.id || "")) ?? newest?.run_id ?? "";
            void voice.toggle_tts(String(m.id || ""), m.content);
          },
          getSpeakState: (m: ChatMessage) => (voice.tts_playback.key === String(m.id || "") ? voice.tts_playback.status : "idle"),
        }
      : {}),
  }), [voice, started, runOfMessage]);

  const readRunContext = useMemo<RunContextReader>(() => ({ input_data: (run) => client.inputData(run), run: (run) => client.getRun(run) }), [client]);
  const modelPickerOptions = useMemo<AutomationModelPickerOptions>(() => ({
    fetchProviders: models.fetchProviders, fetchModels: models.fetchModels, fetchModelCapabilities: models.fetchModelCapabilities, fetchGatewayDefault: models.fetchGatewayDefault, reasoningLadder: [],
  }), [models]);

  const onCommand = async (type: string, payload?: Parameters<Automations["api"]["sendAutomationCommand"]>[1]["payload"], meta?: { command_id: string }) => {
    setError(null);
    setBusy(true);
    if (type === "automation.run_now") setStarting(Date.now());
    try {
      const receipt = await api.sendAutomationCommand(id, { type: type as AutomationCommandType, ...(payload ? { payload } : {}), ...(meta ? { command_id: meta.command_id } : {}) });
      await reread();
      return receipt;
    } catch (e) {
      setStarting(null);
      throw e;
    } finally {
      setBusy(false);
    }
  };

  const answer = async (row: OccurrenceRow) => {
    try {
      const r = await client.getRun(row.run_id);
      const session = typeof r.session_id === "string" ? r.session_id : "";
      if (!session) throw new Error("This run has no conversation to open.");
      props.onOpenConversation(session, row.run_id);
    } catch (e) {
      setError(apiErrorOf(e));
    }
  };

  // The run's tool request (the newest), answered here as on the watch's approval page.
  const toolWait: AttentionWait | null = summary.attention.waits.filter((w) => w.kind === "tool_approval" && waitToolCalls(w)).slice(-1)[0] ?? null;
  const calls = toolWait ? waitToolCalls(toolWait) ?? [] : [];
  const modes = definition ? automationToolModes(tools, definition) : null;
  const widened = modes && calls.length && calls.every((c) => modes[c.name] && modes[c.name] !== "off")
    ? trustAfterApproveAll(tools, modes, calls.map((c) => c.name), trust) : null;
  const decide = async (approved: boolean, all = false) => {
    if (!toolWait) return;
    setAnswering(true);
    setError(null);
    try {
      if (all && widened) {
        setAutomationTrust(trustScope, id, widened);
        setTrust(widened);
      }
      await answerToolWait(client, toolWait, approved);
      await reread();
    } catch (e) {
      setError(apiErrorOf(e));
    } finally {
      setAnswering(false);
    }
  };
  const askAgain = () => {
    setAutomationTrust(trustScope, id, []);
    setTrust([]);
  };
  const waiting = toolWait ? null : waitingRun(started);

  // What needs the person (a message not sent, a run's tool request, a run waiting, a refusal) stays
  // in view under the thread: in the compact header the view's notes ride behind Controls.
  const needsYou = toolWait || waiting || note || props.lostSends.length ? (
    <div className="aa-chat__notes">
      {props.lostSends.length ? <LostSendNotes lost={props.lostSends} onDismiss={props.onDismissLostSend} /> : null}
      {toolWait && (
        // On a short pane (panel-chat's AutomationView marks it) the request is ONE row: what is
        // asked, Approve, Deny and Details (the whole list and Approve all), so the runs keep room.
        <div className="aa-approval" role="group" aria-label="A run asks for approval" {...(approvalOpen ? { "data-open": "true" } : {})}>
          <p className="aa-approval__title">A run asks to:</p>
          {(() => {
            const sum = approvalSummary(calls.map((c) => describeToolCall(c).sentence));
            return (
              <p className="aa-approval__line" title={sum.all}>
                {sum.count ? <span className="aa-approval__count">{sum.count}</span> : null}
                <span className="aa-approval__what">{sum.first}</span>
              </p>
            );
          })()}
          <ul className="aa-approval__calls">{calls.map((c, i) => <li key={i}>{describeToolCall(c).sentence}</li>)}</ul>
          <div className="aa-approval__actions">
            <button type="button" className="aa-button aa-approval__deny" disabled={answering} onClick={() => void decide(false)}>Deny</button>
            {widened && <button type="button" className="aa-button aa-approval__all" disabled={answering} onClick={() => void decide(true, true)}>Approve all</button>}
            <button type="button" className="aa-button aa-button--primary aa-approval__approve" disabled={answering} onClick={() => void decide(true)}>{approveLabel(calls.length)}</button>
            <button type="button" className="aa-link aa-approval__details" aria-expanded={approvalOpen} onClick={() => setApprovalOpen((o) => !o)}>{approvalOpen ? "Less" : "Details"}</button>
          </div>
        </div>
      )}
      {waiting ? (
        <p className="aa-note" role="status">
          A run is waiting for you.{" "}
          <button type="button" className="aa-link" onClick={() => void answer(waiting)}>Answer</button>
        </p>
      ) : null}
      {note ? <p className="aa-note aa-note--error" role="alert">{note}</p> : null}
    </div>
  ) : null;
  // What this browser allows for its runs: information, in the view's notes (by the header).
  const allowed = trust.length > 0 ? (
    <div className="aa-chat__notes">
      {(
        <div className="aa-trust" role="group" aria-label="Allowed for its runs">
          <p className="aa-trust__title"><Icon name="check" size={14} /> Allowed for its runs</p>
          <p>{trust.map(readableKey).join(", ")}</p>
          <p className="aa-trust__note">Approved by this browser when it sees them.</p>
          <button type="button" className="aa-button" onClick={askAgain}>Ask again</button>
        </div>
      )}
    </div>
  ) : null;

  return (
    <div className="aa-automation-page" data-automation-id={id}>
      {/* panel-chat's AutomationView: the header card above, the runs below as the page's one scroll
          surface keeping most of the height (one header row with Controls otherwise). What needs the
          person stays under the thread (the chat's footer); "Allowed for its runs" is in the notes. */}
      <AutomationView
        {...(allowed ? { notes: allowed } : {})}
        header={{
          className: "aa-automation-headcard",
          summary,
          ...(definition ? { definition } : {}),
          occurrences: runs ?? [],
          triggerSources: sources,
          busy,
          ...(error ? { error } : {}),
          onRevise: async (changes, expectedRevision, meta) => {
            const receipt = await api.reviseAutomation(id, { changes, ...(expectedRevision !== null ? { expected_revision: expectedRevision } : {}), ...(meta ? { command_id: meta.command_id } : {}) });
            await reread();
            return receipt;
          },
          onCommand,
          modelPickerOptions,
          toolCatalog: tools,
          previewSchedule: api.previewSchedule,
          // Edit is this app's page (its Active switch, the title that follows the task): the card's
          // Edit button and its chips open it, never the card's own dialog.
          editOpen: false,
          onEditOpenChange: (open) => { if (open) props.onEdit(); },
          renderText: renderAutomationText,
        }}
        chat={{
          className: "aa-chat aa-automation-chat",
          summary,
          occurrences: runs ?? [],
          loading: runs === null,
          ...(cursor ? { onLoadEarlier: () => void loadEarlier(), loadingEarlier: earlier } : {}),
          fetchGateway: client.fetchGateway,
          messageProps,
          showErrors: props.showErrors,
          onShowErrorsChange: props.onShowErrorsChange,
          initialUnsent: props.initialUnsent,
          onUnsentChange: (list, conversation) => {
            props.onUnsentChange(list, conversation);
            if (conversation === id) talks.current!.retain(keptTalk(id, list, talking.current));
          },
          onTalk: async (text, index) => {
            // A Retry asks the run the words were written for, with the first attempt's request id.
            const a = talks.current!.attempt(id, text, index);
            talking.current.add(a.key);
            try {
              const s = await api.discuss(id, { occurrence_index: a.data, prompt: text, request_id: a.requestId });
              talks.current!.done(a.key);
              props.onSendWent(text);
              props.onOpenConversation(s.session_id, s.run_id);
            } catch (e) {
              // Not when the kit still holds it in the list (a Retry refused after leaving keeps its bubble).
              if (!mounted.current && !listHolds(unsentNow.current, id, text)) props.onSendLost(text, automationErrorText(e));
              throw e;
            } finally {
              talking.current.delete(a.key);
            }
          },
          readRunContext,
          ...(needsYou ? { footer: needsYou } : {}),
          onSeen: async (seen) => {
            await api.markSeen(id, seen);
            await reread();
          },
        }}
      />
    </div>
  );
}
