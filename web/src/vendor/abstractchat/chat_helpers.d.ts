type StorageLike = Pick<Storage, "getItem" | "setItem" | "removeItem">;
/** The stored choice for `key` (false: hidden, the default; also when storage is unavailable). */
export declare function readStoredShowErrors(key: string | null | undefined, storage?: StorageLike | null): boolean;
/** Remembers the choice under `key` (nothing for an empty key; a storage that refuses is ignored). */
export declare function writeStoredShowErrors(key: string | null | undefined, show: boolean, storage?: StorageLike | null): void;
/**
 * The earlier-errors choice remembered per `storageKey` in this browser (e.g. one key per account):
 * hidden by default, the person's choice kept; with no key, or no storage, it lasts for the page view.
 * Returns the chat's controlled pair, to spread on `ChatThread`, `WorkflowChat`, `AutomationChat` or
 * `AutomationView`'s `chat`: `{...useStoredShowErrors(key)}`.
 */
export declare function useStoredShowErrors(storageKey: string | null | undefined): {
    showErrors: boolean;
    onShowErrorsChange: (show: boolean) => void;
};
/**
 * One request id per message, so a Retry of the same words is the SAME request (the gateway's
 * idempotency key): `attempt(scope, text, data)` returns the first attempt's id and `data` (e.g. the
 * run the words were written for) until `done(key)` forgets it, once the message went or was dropped
 * (a message that left `WorkflowChat`'s `onUnsentChange` list). `scope`: where the words go (an
 * automation; an automation and one of its runs).
 */
export declare class ChatSendAttempts<T = undefined> {
    private readonly mint;
    private readonly held;
    constructor(mint?: () => string);
    static keyOf(scope: string, text: string): string;
    attempt(scope: string, text: string, ...data: T extends undefined ? [] : [data: T]): {
        key: string;
        requestId: string;
        data: T;
    };
    done(key: string): void;
    /** Forgets every attempt whose key `keep` does not accept (e.g. not in the unsent list any more). */
    retain(keep: (key: string) => boolean): void;
    get size(): number;
}
export {};
//# sourceMappingURL=chat_helpers.d.ts.map