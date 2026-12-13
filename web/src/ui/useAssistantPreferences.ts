import { useCallback, useEffect, useMemo, useState } from "react";

export type AssistantPreferences = { design: string; animated: boolean };
const KEY = "abstractassistant.companion";
export const DEFAULT_PREFERENCES: AssistantPreferences = { design: "watch-hover", animated: true };

export function parseAssistantPreferences(raw: string | null): AssistantPreferences {
  try {
    const value = JSON.parse(raw || "null");
    return {
      design: typeof value?.design === "string" && /^[a-z][a-z0-9_-]{0,63}$/.test(value.design) ? value.design : "watch-hover",
      animated: typeof value?.animated === "boolean" ? value.animated : true,
    };
  } catch { return DEFAULT_PREFERENCES; }
}

/** Browser presentation preferences only; entity identity and conversations stay on Gateway. */
export function useAssistantPreferences() {
  const [value, setValue] = useState(() => {
    try { return parseAssistantPreferences(localStorage.getItem(KEY)); } catch { return DEFAULT_PREFERENCES; }
  });
  const [error, setError] = useState("");
  const change = useCallback((next: AssistantPreferences) => {
    setValue(next);
    try { localStorage.setItem(KEY, JSON.stringify(next)); setError(""); }
    catch { setError("This browser could not save the choice. It still applies in this tab."); }
  }, []);
  useEffect(() => {
    const sync = (event: StorageEvent) => {
      if (event.key === KEY || event.key === null) {
        try { setValue(parseAssistantPreferences(localStorage.getItem(KEY))); } catch { /* Keep this tab's choice. */ }
      }
    };
    window.addEventListener("storage", sync);
    return () => window.removeEventListener("storage", sync);
  }, []);
  return { value, change, error };
}

const SHOW_ERRORS_KEY = "abstractassistant.showErrors";
type ShowErrorsStorage = Pick<Storage, "getItem" | "setItem" | "removeItem">;
const browserStorage = (): ShowErrorsStorage | null => { try { return localStorage; } catch { return null; } };

/** Whether this account showed the earlier errors of its chats in this browser (default hidden). "" (no account) is never saved. */
export function readShowErrors(scope: string, storage: ShowErrorsStorage | null = browserStorage()): boolean {
  try { return Boolean(scope) && storage?.getItem(`${SHOW_ERRORS_KEY}:${scope}`) === "1"; } catch { return false; }
}

/** Remembers it; a browser that keeps nothing still applies the choice in this tab. */
export function writeShowErrors(scope: string, show: boolean, storage: ShowErrorsStorage | null = browserStorage()): void {
  if (!scope) return;
  try { if (show) storage?.setItem(`${SHOW_ERRORS_KEY}:${scope}`, "1"); else storage?.removeItem(`${SHOW_ERRORS_KEY}:${scope}`); }
  catch { /* Kept for this tab only. */ }
}

/**
 * ONE choice for every chat of the app (conversation, automation): earlier errors shown or hidden
 * behind the kit's line, per account (`sessionReadScope`) in this browser. The kit stores nothing.
 */
export function useShowErrors(scope: string): { value: boolean; change: (show: boolean) => void } {
  const saved = useMemo(() => readShowErrors(scope), [scope]);
  const [chosen, setChosen] = useState<{ scope: string; show: boolean } | null>(null);
  const change = useCallback((show: boolean) => { setChosen({ scope, show }); writeShowErrors(scope, show); }, [scope]);
  return { value: chosen?.scope === scope ? chosen.show : saved, change };
}
