/** Generic per-panel collapsed-state persistence, keyed by panel name. */

function key(panel: string): string {
  return `ink-sim:panel-collapsed:${panel}`;
}

export function loadPanelCollapsed(panel: string, defaultValue: boolean): boolean {
  try {
    const raw = window.localStorage.getItem(key(panel));
    if (raw !== null) return raw === "true";
  } catch {
    /* ignore */
  }
  return defaultValue;
}

export function savePanelCollapsed(panel: string, collapsed: boolean): void {
  try {
    window.localStorage.setItem(key(panel), String(collapsed));
  } catch {
    /* private mode / storage disabled: session-only */
  }
}
