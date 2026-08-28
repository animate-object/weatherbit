import type { ScreenInfo } from "../config";
import PanelHeader from "./PanelHeader";

interface ControlsProps {
  endpoint: string;
  loading: boolean;
  error: string | null;
  lastFetched: Date | null;
  onRefresh: () => void;
  screens: ScreenInfo[];
  selectedScreen: string;
  onChangeScreen: (screenId: string) => void;
  collapsed: boolean;
  onToggleCollapsed: () => void;
}

export default function Controls({
  endpoint,
  loading,
  error,
  lastFetched,
  onRefresh,
  screens,
  selectedScreen,
  onChangeScreen,
  collapsed,
  onToggleCollapsed,
}: ControlsProps) {
  const status = error ? "ERROR" : loading ? "FETCHING" : lastFetched ? "OK" : "IDLE";

  return (
    <section className="panel">
      <PanelHeader
        title="Controls"
        summary={status}
        collapsed={collapsed}
        onToggle={onToggleCollapsed}
        bodyId="controls-panel-body"
      />

      <div className="readout__row controls__screen-row">
        <span className="readout__label">Screen</span>
        <select
          className="readout__value"
          value={selectedScreen}
          onChange={(e) => onChangeScreen(e.target.value)}
          disabled={loading || screens.length === 0}
        >
          {screens.length === 0 ? (
            <option value={selectedScreen}>{selectedScreen}</option>
          ) : (
            screens.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))
          )}
        </select>
      </div>

      {!collapsed && (
        <div id="controls-panel-body" className="panel__body">
          <div className="readout">
            <div className="readout__row">
              <span className="readout__label">Endpoint</span>
              <span className="readout__value readout__value--wrap readout__value--compact">{endpoint}</span>
            </div>
            <div className="readout__row">
              <span className="readout__label">Last fetch</span>
              <span className="readout__value">{lastFetched ? lastFetched.toLocaleTimeString() : "—"}</span>
            </div>
          </div>
        </div>
      )}

      {error && <div className="error-box">{error}</div>}

      <button className="refresh-btn" onClick={onRefresh} disabled={loading}>
        {loading ? "REFRESHING…" : "⟳ REFRESH"}
      </button>
    </section>
  );
}
