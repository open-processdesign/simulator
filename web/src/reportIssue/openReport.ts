export const OPEN_REPORT = "opd:open-report";
/** Opens the report window; `item` is the unit or stream the report is about. */
export const openReport = (item?: string) => window.dispatchEvent(new CustomEvent(OPEN_REPORT, { detail: item }));
