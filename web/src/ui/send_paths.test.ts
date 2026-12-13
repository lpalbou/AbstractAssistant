import { describe, expect, it } from "vitest";
import { dictationTurn, lostReason, restoredDraftFor } from "./send_paths";

describe("a send that ends after its view was left", () => {
  it("a refusal is kept with its reason; while the view is there the chat shows its own Not sent", () => {
    expect(lostReason(new Error("The gateway is unavailable."), false)).toBe("The gateway is unavailable.");
    expect(lostReason("refused", false)).toBe("refused");
    expect(lostReason(new Error("The gateway is unavailable."), true)).toBeNull();
  });
  it("a send the chat aborted on leaving was not refused: nothing is kept", () => {
    const abort = Object.assign(new Error("aborted"), { name: "AbortError" });
    expect(lostReason(abort, false)).toBeNull();
  });
});

describe("dictation", () => {
  it("with auto-send, the words (after what was typed) go through the chat's send and the box empties", () => {
    expect(dictationTurn("book the train", "", true, true)).toEqual({ send: "book the train", draft: "" });
    expect(dictationTurn("book the train", "Also: ", true, true)).toEqual({ send: "Also:\nbook the train", draft: "" });
  });
  it("without auto-send, or before the chat can send, the words join the box for review", () => {
    expect(dictationTurn("book the train", "Also:", false, true)).toEqual({ send: null, draft: "Also:\nbook the train" });
    expect(dictationTurn("book the train", "", true, false)).toEqual({ send: null, draft: "book the train" });
  });
});

describe("a lost message's Open it", () => {
  it("puts its words in the box of the view it opened, and in no other", () => {
    expect(restoredDraftFor({ epoch: 4, text: "Book the train" }, 4)).toBe("Book the train");
    expect(restoredDraftFor({ epoch: 4, text: "Book the train" }, 5)).toBeUndefined();
    expect(restoredDraftFor(null, 4)).toBeUndefined();
  });
});
