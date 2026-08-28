import type { BitmapHeader } from "../bitmap";
import { formatReserved } from "../bitmap";
import PanelHeader from "./PanelHeader";

interface HeaderPanelProps {
  header: BitmapHeader | null;
  byteLength: number | null;
  collapsed: boolean;
  onToggleCollapsed: () => void;
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="readout__row">
      <span className="readout__label">{label}</span>
      <span className="readout__value">{value}</span>
    </div>
  );
}

export default function HeaderPanel({ header, byteLength, collapsed, onToggleCollapsed }: HeaderPanelProps) {
  return (
    <section className="panel">
      <PanelHeader
        title="Header"
        collapsed={collapsed}
        onToggle={onToggleCollapsed}
        bodyId="header-panel-body"
      />
      {!collapsed && (
        <div id="header-panel-body" className="panel__body">
          <div className="readout">
            <Row label="Version" value={header ? `0x${header.version.toString(16).padStart(2, "0")}` : "—"} />
            <Row label="Width" value={header ? `${header.width}px` : "—"} />
            <Row label="Height" value={header ? `${header.height}px` : "—"} />
            <Row label="Reserved" value={header ? formatReserved(header.reserved) : "—"} />
            <Row label="Payload" value={byteLength !== null ? `${byteLength} bytes` : "—"} />
          </div>
        </div>
      )}
    </section>
  );
}
