import { describe, expect, it } from "vitest";
import { readShowErrors, writeShowErrors } from "./useAssistantPreferences";

const memory = () => {
  const store = new Map<string, string>();
  return { store, storage: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v), removeItem: (k: string) => void store.delete(k) } };
};

describe("the chats' earlier errors: one choice per account in this browser", () => {
  it("hidden by default; Show is remembered for that account only", () => {
    const { storage } = memory();
    const me = JSON.stringify(["https://gw", "", "me", ""]), other = JSON.stringify(["https://gw", "", "other", ""]);
    expect(readShowErrors(me, storage)).toBe(false);
    writeShowErrors(me, true, storage);
    expect(readShowErrors(me, storage)).toBe(true);
    expect(readShowErrors(other, storage)).toBe(false);
    writeShowErrors(me, false, storage);
    expect(readShowErrors(me, storage)).toBe(false);
  });

  it("no account: nothing is saved; a browser that keeps nothing never throws", () => {
    const { store, storage } = memory();
    writeShowErrors("", true, storage);
    expect(store.size).toBe(0);
    expect(readShowErrors("", storage)).toBe(false);
    const refusing = { getItem: () => { throw new Error("blocked"); }, setItem: () => { throw new Error("blocked"); }, removeItem: () => { throw new Error("blocked"); } };
    expect(() => writeShowErrors("me", true, refusing)).not.toThrow();
    expect(readShowErrors("me", refusing)).toBe(false);
  });
});
