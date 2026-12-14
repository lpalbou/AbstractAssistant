import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ChatSendAttempts } from "@abstractframework/panel-chat";
import { keptTalk } from "../lib/automations";
import { LostSendNote, keepLostSend, lostSendKey, type LostSend } from "./LostSendNote";

describe("Talk about its latest run: a Retry is the first attempt, until its message leaves the unsent list", () => {
  it("the same words keep the run they were written for and the first request id; a talk no longer in the list is let go", () => {
    let n = 0;
    const talks = new ChatSendAttempts<number>(() => `req-${++n}`);
    const first = talks.attempt("auto-1", "What changed?", 5);
    expect(first).toMatchObject({ requestId: "req-1", data: 5 });
    expect(talks.attempt("auto-1", " What changed? ", 6)).toMatchObject({ requestId: "req-1", data: 5 });
    talks.attempt("auto-1", "Something else", 6);
    // The kit says only "Something else" is still not sent (the first was deleted, or went).
    talks.retain(keptTalk("auto-1", [{ text: "Something else" }]));
    expect(talks.attempt("auto-1", "What changed?", 7)).toMatchObject({ data: 7 });
    expect(talks.attempt("auto-1", "Something else", 7)).toMatchObject({ data: 6 });
  });

  it("a talk still being sent is kept when another message leaves the list", () => {
    const talks = new ChatSendAttempts<number>(() => "req");
    const a = talks.attempt("auto-1", "In flight", 5);
    talks.retain(keptTalk("auto-1", [], new Set([a.key])));
    expect(talks.size).toBe(1);
    talks.retain(keptTalk("auto-1", []));
    expect(talks.size).toBe(0);
  });
});

describe("a message that failed after its page was left is not silent", () => {
  it("says where it was going, why, the words, and offers Open it and Dismiss", () => {
    const html = renderToStaticMarkup(<LostSendNote lost={{ key: "k", where: "“Trip plan”", text: "Book the train", reason: "The gateway is unavailable.", open: () => undefined }} onDismiss={() => undefined} />);
    expect(html).toContain('role="alert"');
    expect(html).toContain("Your message to “Trip plan” was not sent: The gateway is unavailable.");
    expect(html).toContain("“Book the train”");
    expect(html).toMatch(/>Open it<\/button>.*>Dismiss<\/button>/);
  });
});

describe("lost messages: each once, never one that went", () => {
  it("a Retry that fails again replaces its note; another message gets its own", () => {
    const lost = (text: string, reason: string): LostSend => ({ key: lostSendKey("chat:s1", text), where: "“Trip”", text, reason, open: () => undefined });
    let list = keepLostSend([], lost("Book the train", "busy"));
    list = keepLostSend(list, lost(" Book the train ", "still busy"));
    expect(list.map((l) => l.reason)).toEqual(["still busy"]);
    list = keepLostSend(list, lost("And a hotel", "busy"));
    expect(list.map((l) => l.text.trim())).toEqual(["Book the train", "And a hotel"]);
    // The same words sent there afterwards (or the note dismissed): that note goes.
    const went = lostSendKey("chat:s1", "Book the train");
    expect(list.filter((l) => l.key !== went).map((l) => l.text)).toEqual(["And a hotel"]);
    expect(lostSendKey("chat:s2", "Book the train")).not.toBe(went);
  });
});
