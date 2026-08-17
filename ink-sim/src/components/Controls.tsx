interface ControlsProps {
  endpoint: string;
  loading: boolean;
  error: string | null;
  lastFetched: Date | null;
  onRefresh: () => void;
}

export default function Controls({ endpoint, loading, error, lastFetched, onRefresh }: ControlsProps) {
  const status = error ? "ERROR" : loading ? "FETCHING" : lastFetched ? "OK" : "IDLE";

  return (
    <section className="panel">
      <h2 className="panel__title">Controls</h2>
      <div className="readout">
        <div className="readout__row">
          <span className="readout__label">Endpoint</span>
          <span className="readout__value readout__value--wrap">{endpoint}</span>
        </div>
        <div className="readout__row">
          <span className="readout__label">Status</span>
          <span className={`readout__value status status--${status.toLowerCase()}`}>{status}</span>
        </div>
        <div className="readout__row">
          <span className="readout__label">Last fetch</span>
          <span className="readout__value">{lastFetched ? lastFetched.toLocaleTimeString() : "—"}</span>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      <button className="refresh-btn" onClick={onRefresh} disabled={loading}>
        {loading ? "REFRESHING…" : "⟳ REFRESH"}
      </button>
    </section>
  );
}
