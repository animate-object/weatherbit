import { useEffect, useState } from "react";
import type { ScreenInfo } from "../config";
import type { Unit } from "../calibration";
import PanelHeader from "./PanelHeader";

interface ControlsProps {
  endpoint: string;
  endpointOverridden: boolean;
  onChangeEndpoint: (endpoint: string) => void;
  onResetEndpoint: () => void;
  unit: Unit;
  onChangeUnit: (unit: Unit) => void;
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
  endpointOverridden,
  onChangeEndpoint,
  onResetEndpoint,
  unit,
  onChangeUnit,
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
  const [endpointDraft, setEndpointDraft] = useState(endpoint);

  useEffect(() => {
    setEndpointDraft(endpoint);
  }, [endpoint]);

  const submitEndpoint = () => {
    if (endpointDraft.trim() && endpointDraft.trim() !== endpoint) {
      onChangeEndpoint(endpointDraft);
    }
  };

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
            <div className="readout__row controls__endpoint-row">
              <span className="readout__label">Endpoint</span>
              <input
                className="readout__value readout__value--compact controls__endpoint-input"
                type="text"
                value={endpointDraft}
                onChange={(e) => setEndpointDraft(e.target.value)}
                onBlur={submitEndpoint}
                onKeyDown={(e) => {
                  if (e.key === "Enter") submitEndpoint();
                }}
              />
              {endpointOverridden && (
                <button
                  type="button"
                  className="controls__endpoint-reset"
                  title="Reset to config.json default"
                  onClick={onResetEndpoint}
                >
                  ↺
                </button>
              )}
            </div>
            <div className="readout__row">
              <span className="readout__label">Units</span>
              <div className="controls__unit-toggle">
                <button
                  type="button"
                  className="calib__scale-btn"
                  data-active={unit === "si"}
                  onClick={() => onChangeUnit("si")}
                >
                  SI
                </button>
                <button
                  type="button"
                  className="calib__scale-btn"
                  data-active={unit === "us"}
                  onClick={() => onChangeUnit("us")}
                >
                  US
                </button>
              </div>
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
