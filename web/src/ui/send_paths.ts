/**
 * The send paths' decisions, kept pure so they can be tested without mounting the conversation.
 */

/**
 * A send that ended after its view was left: the reason to keep it for the person (`LostSendNote`),
 * or null. While the view is mounted the chat shows its own "Not sent"; a send the chat aborted on
 * leaving (`AbortError`) was not refused; a send that went is not lost (it never reaches here).
 */
export function lostReason(error: unknown, mounted: boolean): string | null {
  if (mounted) return null;
  if (error instanceof Error && error.name === "AbortError") return null;
  return error instanceof Error ? error.message : String(error);
}

/**
 * What dictated words do. With "Send what you say automatically" and the chat's own send at hand
 * (panel-chat `sendRef`), they go at once with what was typed before them, and the message box is
 * emptied (a send the chat cannot make now puts them back there); otherwise they join the box.
 */
export function dictationTurn(said: string, draft: string, autoSend: boolean, canSend: boolean): { send: string | null; draft: string } {
  const next = draft.trim() ? `${draft.trim()}\n${said}` : said;
  return autoSend && canSend ? { send: next, draft: "" } : { send: null, draft: next };
}

/** The words a conversation view opened by a lost message's "Open it" starts with: that view only. */
export function restoredDraftFor(restored: { epoch: number; text: string } | null, epoch: number): string | undefined {
  return restored && restored.epoch === epoch ? restored.text : undefined;
}

/** Whether the app's list of messages not sent still holds these words for this conversation (the
 * kit keeps its bubble: no second note for the same message). */
export function listHolds(list: readonly { conversation: string; text: string }[], conversation: string, text: string): boolean {
  return list.some((c) => c.conversation === conversation && c.text.trim() === text.trim());
}

/** Leaving a conversation: its messages not sent that cannot come back with it (it never started, so
 * no view will show its identity again), to be kept as the app's note. A started one keeps them. */
export function unsentLeftBehind<C extends { conversation: string }>(list: readonly C[], conversation: string, started: boolean): C[] {
  return started ? [] : list.filter((c) => c.conversation === conversation);
}
