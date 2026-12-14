/**
 * A message that could not be sent after the person left its page (another conversation or
 * automation opened while it was being sent): the kit's "Not sent" lives in the page that is gone,
 * so the app keeps it and says so on the page shown now, with the words and a way back.
 */
export type LostSend = {
  /** One per message: where it was going (a conversation or automation) and its words. */
  key: string;
  /** Where it was going, for a person: "“Trip plan”", "a new conversation", "the automation “Daily digest”". */
  where: string;
  text: string;
  reason: string;
  /** Opens that conversation (the words back in its message box) or automation. */
  open: () => void;
};

/** The key of a message: where it was going (`chat:<session>`, `automation:<id>`) and its words. */
export function lostSendKey(place: string, text: string): string {
  return JSON.stringify([place, text.trim()]);
}

/** Keeps a lost message once: the same message lost again (a Retry failed again) replaces it. */
export function keepLostSend(list: readonly LostSend[], lost: LostSend): LostSend[] {
  return list.some((l) => l.key === lost.key) ? list.map((l) => (l.key === lost.key ? lost : l)) : [...list, lost];
}

/** Notes for the lost messages, one each. */
export function LostSendNotes(props: { lost: readonly LostSend[]; onDismiss: (key: string) => void }) {
  return <>{props.lost.map((l) => <LostSendNote key={l.key} lost={l} onDismiss={() => props.onDismiss(l.key)} />)}</>;
}

export function LostSendNote(props: { lost: LostSend; onDismiss: () => void }) {
  const { lost } = props;
  return (
    <p className="aa-note aa-note--error" role="alert" data-lost-send="true">
      Your message to {lost.where} was not sent: {lost.reason} Your words: “{lost.text}”.{" "}
      <button type="button" className="aa-link" onClick={lost.open}>Open it</button>
      <button type="button" className="aa-link" onClick={props.onDismiss}>Dismiss</button>
    </p>
  );
}
