import React from "react";
import { type AutomationHeaderCardProps } from "@abstractframework/ui-kit";
import { type AutomationChatProps } from "./automation_chat.js";
/** The share of the page the runs keep at least. */
export declare const AUTOMATION_THREAD_SHARE = 0.55;
/** Below this height (px) the pane is short: chips on one row, the composer from one line. */
export declare const AUTOMATION_SHORT_PANE_PX = 600;
/** The view's words (panel-chat's own strings; a host may rename them). */
export declare const AUTOMATION_VIEW_WORDS: {
    readonly controls: "Controls";
    readonly hide: "Hide controls";
};
/**
 * Whether the header is the compact row (pure): the full header stays only while what is not the
 * runs (`fixed`: the header, the host's facts, the composer, as measured with the full header) leaves
 * the runs at least `share` of the page's height `pageHeight`.
 */
export declare function automationHeaderCompact(pageHeight: number, fixed: number, share?: number, wasCompact?: boolean): boolean;
/** The extra share the runs must have before a compact header comes back full (hysteresis). */
export declare const AUTOMATION_HEADER_MARGIN = 0.04;
export type AutomationViewProps = {
    /** The header card's props (`AutomationHeaderCard`). */
    header: AutomationHeaderCardProps;
    /** The runs' props (`AutomationChat`). */
    chat: AutomationChatProps;
    /** The host's start of the top row (e.g. "Back to the conversation"); always shown. */
    start?: React.ReactNode;
    /** The host's notes at the end of the top row (a status, "Stop spoken reply"); always shown. */
    notes?: React.ReactNode;
    /** The host's facts under the card (workspaces, folder): part of the full header. */
    facts?: React.ReactNode;
    words?: Partial<typeof AUTOMATION_VIEW_WORDS>;
    className?: string;
};
export declare function AutomationView(props: AutomationViewProps): React.ReactElement;
export default AutomationView;
//# sourceMappingURL=automation_view.d.ts.map