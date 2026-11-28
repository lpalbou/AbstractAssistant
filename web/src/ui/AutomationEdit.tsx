import {
  AfSwitch,
  AutomationReviseForm,
  automationControls,
  isApiError,
  reviseChanges,
  type AutomationDefinition,
  type AutomationModelPickerOptions,
  type AutomationReviseFormProps,
  type AutomationSummary,
  type MyEmailStatus,
  type ReviseDefinition,
  type ReviseForm,
  type ToolCatalogItem,
} from "@abstractframework/ui-kit";
import { useEffect, useMemo, useState } from "react";

import { AUTOMATION_INTERFACE, titleAfterTask } from "../lib/automations";
import { taskOf } from "./AutomationPage";
import { workflowRequest } from "./NewAutomation";
import { automationErrorText, type Automations } from "./useAutomations";

/** What the Edit page reads before it shows the form (the form takes its starting values once). */
type EditSources = {
  summary: AutomationSummary;
  /** null: it could not be read (the form then edits what the summary holds). */
  definition: AutomationDefinition | null;
  toolCatalog: ToolCatalogItem[] | undefined;
  reasoningLadder: string[];
  emailStatus: MyEmailStatus | null;
};

/**
 * Change an automation with the kit's Edit form (AbstractUIC `AutomationReviseForm`, inline): what
 * it does (title, task, flow), its model, schedule, memory, tools and results. Around it, this
 * app's own: the Active switch (pause, resume, and "turn it back on" for a failed one), and a title
 * that is the task follows the task while the title itself is not edited. Save sends only what
 * changed (`reviseChanges`), with the revision it was read at (a change made elsewhere meanwhile is
 * refused), then the switch's command; leaving with changes asks the form's Discard question.
 */
export function AutomationEdit(props: { automations: Automations; summary: AutomationSummary; onDone: () => void }) {
  const { api, catalog, models } = props.automations;
  const id = props.summary.automation_id;
  const [sources, setSources] = useState<EditSources | null>(null);

  useEffect(() => {
    let cancelled = false;
    void Promise.allSettled([api.getAutomation(id), catalog(), models.fetchReasoningLadder(), api.getMyEmail()]).then(([detail, tools, ladder, email]) => {
      if (cancelled) return;
      setSources({
        summary: detail.status === "fulfilled" ? detail.value.summary : props.summary,
        definition: detail.status === "fulfilled" ? detail.value.definition : null,
        toolCatalog: tools.status === "fulfilled" ? tools.value : undefined,
        reasoningLadder: ladder.status === "fulfilled" ? ladder.value : [],
        emailStatus: email.status === "fulfilled" ? email.value : null,
      });
    });
    return () => {
      cancelled = true;
    };
    // The page reads its automation once, when it opens (a refresh of the list does not reset the form).
  }, [api, catalog, models, id]);

  const workflowPickerOptions = useMemo(() => ({ interfaceId: AUTOMATION_INTERFACE, request: workflowRequest(props.automations.client) }), [props.automations.client]);
  const modelPickerOptions = useMemo<AutomationModelPickerOptions | undefined>(
    () =>
      sources
        ? { fetchProviders: models.fetchProviders, fetchModels: models.fetchModels, fetchModelCapabilities: models.fetchModelCapabilities, fetchGatewayDefault: models.fetchGatewayDefault, reasoningLadder: sources.reasoningLadder }
        : undefined,
    [models, sources],
  );

  if (!sources || !modelPickerOptions) {
    return (
      <div className="aa-form-page" data-page="automation-edit">
        <div className="aa-form aa-edit">
          <h1>Edit</h1>
          <p className="aa-note" role="status">Loading…</p>
        </div>
      </div>
    );
  }
  return (
    <AutomationEditView automations={props.automations} sources={sources} onDone={props.onDone}
      workflowPickerOptions={workflowPickerOptions} modelPickerOptions={modelPickerOptions} />
  );
}

/** The automation an edit starts from: its summary and its definition (null: it could not be read). */
export type EditBase = { summary: AutomationSummary; definition: AutomationDefinition | null };

/**
 * The words for a refused save: "Changed elsewhere meanwhile" only for the gateway's
 * `revision_conflict`; any other refusal (a resume with nothing left to run, a missing flow) in
 * the kit's words with the gateway's own message.
 */
export function editErrorText(error: unknown): string {
  const inner = isApiError(error) ? error : (error as { error?: unknown } | null)?.error;
  return isApiError(inner) && inner.code === "revision_conflict" ? "Changed elsewhere meanwhile. Open it again." : automationErrorText(error);
}

/**
 * Saves an edit: the changes (`PATCH` with the revision it was read at), then the automation read
 * again, then the Active switch's command. Returns the base to compare against from now on (the
 * re-read one once the changes are saved) and the reason it stopped, if it did.
 */
export async function saveAutomationEdit(
  api: Pick<Automations["api"], "reviseAutomation" | "getAutomation" | "sendAutomationCommand">,
  base: EditBase,
  changes: Exclude<ReturnType<typeof reviseChanges>, { errors: string[] }>,
  command: "automation.resume" | "automation.pause" | null,
): Promise<{ base: EditBase; error: string | null }> {
  const id = base.summary.automation_id;
  let current = base;
  try {
    if (changes) {
      await api.reviseAutomation(id, { changes, expected_revision: base.definition?.revision ?? base.summary.revision ?? undefined });
      const fresh = await api.getAutomation(id);
      current = { summary: fresh.summary, definition: fresh.definition };
    }
    if (command) await api.sendAutomationCommand(id, { type: command });
    return { base: current, error: null };
  } catch (e) {
    return { base: current, error: editErrorText(e) };
  }
}

/** The Edit page once its automation is read: the Active switch, then the kit's form. */
export function AutomationEditView(props: {
  automations: Pick<Automations, "api" | "refresh">;
  sources: EditSources;
  onDone: () => void;
  workflowPickerOptions: AutomationReviseFormProps["workflowPickerOptions"];
  modelPickerOptions: AutomationModelPickerOptions;
}) {
  const { api, refresh } = props.automations;
  // What Save compares against and the revision it sends: the automation as read, and as read
  // again after a saved edit (so a retry of the switch alone never resends an old revision).
  const [base, setBase] = useState<EditBase>({ summary: props.sources.summary, definition: props.sources.definition });
  const { summary: s, definition } = base;
  const def = definition as unknown as ReviseDefinition | null;
  const initialTask = taskOf(props.sources.definition);
  const [title, setTitle] = useState(s.title || "");
  const [titleEdited, setTitleEdited] = useState(false);
  const [task, setTask] = useState(initialTask);
  // On: it runs on its schedule. A failed automation is off; turning it on sends resume.
  const wasActive = s.status === "active";
  const [active, setActive] = useState(wasActive);
  const activeControl = automationControls(s).active;
  const [saving, setSaving] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);

  const changeTask = (next: string) => {
    setTask(next);
    if (!titleEdited && props.sources.definition) {
      const followed = titleAfterTask(next.trim(), props.sources.definition.title ?? props.sources.summary.title, initialTask);
      if (followed !== null) setTitle(followed);
    }
  };

  const save = async (form: ReviseForm) => {
    const revised = reviseChanges(s, form, def);
    if (revised && "errors" in revised) {
      setErrors(revised.errors);
      return;
    }
    setSaving(true);
    setErrors([]);
    const result = await saveAutomationEdit(api, base, revised, active !== wasActive ? (active ? "automation.resume" : "automation.pause") : null);
    setBase(result.base);
    if (result.error) {
      setErrors([result.error]);
      setSaving(false);
      return;
    }
    await refresh().catch(() => undefined);
    setSaving(false);
    props.onDone();
  };

  return (
    <div className="aa-form-page" data-page="automation-edit">
      <div className="aa-form aa-edit">
        <h1>Edit</h1>
        {!definition ? <p className="aa-note aa-note--error" role="alert">Couldn't load this automation.</p> : null}
        <div className="aa-edit__active">
          <AfSwitch variant="row" label="Active" checked={active} onChange={setActive} action="active" busy={saving}
            unavailableReason={activeControl.enabled ? null : activeControl.reason ?? null} />
        </div>
        <AutomationReviseForm
          presentation="inline"
          heading={null}
          summary={s}
          definition={def}
          busy={saving}
          errors={errors}
          onSubmit={(form) => void save(form)}
          onCancel={props.onDone}
          previewSchedule={api.previewSchedule}
          workflowPickerOptions={props.workflowPickerOptions}
          modelPickerOptions={props.modelPickerOptions}
          toolCatalog={props.sources.toolCatalog}
          emailStatus={props.sources.emailStatus}
          title={title}
          onTitleChange={(v) => { setTitle(v); setTitleEdited(true); }}
          task={task}
          onTaskChange={changeTask}
          hostChanged={active !== wasActive}
        />
      </div>
    </div>
  );
}
