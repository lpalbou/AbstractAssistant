/**
 * The watch's "Allowed for its runs" (AppModel.trustAll / allowedByApproveAll): the tools an
 * Approve all on one of an automation's runs allowed, which this browser then approves when it
 * sees them. What each tool does for its runs is the kit's reader (`automationToolModes`), and the
 * Approve all rule is the kit's (`trustAfterApproveAll`).
 */
import type { ToolMode } from "@abstractframework/ui-kit";

const names = (v: unknown): string[] | null => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : null);

/**
 * The browser may answer this tool approval for the person: every call is a tool an Approve all
 * allowed for the automation and that its runs still use (never Off, never unknown). The
 * automation's own Auto plays no part: only what the person allowed (the watch's poll rule).
 */
export function allowedByApproveAll(modes: Readonly<Record<string, ToolMode>>, trust: readonly string[], calls: readonly string[]): boolean {
  return calls.length > 0 && calls.every((name) => trust.includes(name) && modes[name] !== undefined && modes[name] !== "off");
}

const TRUST_KEY = "abstractassistant.automationTrust";

type TrustBook = Record<string, string[]>;

function readBook(scope: string): TrustBook {
  try {
    const raw = localStorage.getItem(`${TRUST_KEY}:${scope}`);
    const parsed = raw ? (JSON.parse(raw) as unknown) : null;
    return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? (parsed as TrustBook) : {};
  } catch {
    return {};
  }
}

/** The tools an Approve all allowed for an automation's runs, in this browser for this account. */
export function automationTrust(scope: string, automationId: string): string[] {
  return names(readBook(scope)[automationId]) ?? [];
}

/** Sets them (empty: they ask again, from the next call). */
export function setAutomationTrust(scope: string, automationId: string, tools: readonly string[]): void {
  const book = readBook(scope);
  if (tools.length) book[automationId] = [...tools].sort();
  else delete book[automationId];
  try {
    localStorage.setItem(`${TRUST_KEY}:${scope}`, JSON.stringify(book));
  } catch {
    // A browser that keeps nothing: the person approves each call.
  }
}

/** Every automation with a trust list, in this browser for this account. */
export function trustedAutomations(scope: string): string[] {
  return Object.keys(readBook(scope));
}
