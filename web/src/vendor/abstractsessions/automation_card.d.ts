import React from "react";
import type { AutomationSummary } from "@abstractframework/ui-kit";
/** Same facts as the Watch ScheduleLine; never derives a scheduled fire time. */
export declare function automationCardSchedule(s: AutomationSummary): string;
/** A duration UNTIL a gateway-served time, matching the Watch's compact countdown. */
export declare function automationCardNext(at: string | undefined, nowMs: number): string;
export interface AutomationCardProps {
    summary: AutomationSummary;
    selected?: boolean;
    nowMs: number;
    onOpen: () => void;
    onArchive?: () => void;
    archiveDisabled?: boolean;
    archiveTitle?: string;
    disabled?: boolean;
    className?: string;
    /**
     * A stopped automation (status `failed`, `resume` listed): the row shows **Restart**, which calls
     * this (the host sends `automation.resume`). Absent = no button.
     */
    onRestart?: () => void;
    /** The restart is being sent: the button is busy and disabled. */
    restartBusy?: boolean;
    /**
     * The Restart button's words, passed by the host (the kit's `AUTOMATION_EDIT_WORDS.failed.restart`
     * / `.restart_hint`). This card is also exported as a self-contained snapshot for clients on an
     * older kit, so it imports nothing from `automations/`.
     */
    restartLabel?: string;
    restartHint?: string;
}
/** Controlled Watch-style automation row. Pause/resume belongs in the editor, not the list. */
export declare function AutomationCard(p: AutomationCardProps): React.ReactElement;
//# sourceMappingURL=automation_card.d.ts.map