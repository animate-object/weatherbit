import { CARD_WIDTH_MM, CSS_PX_PER_MM, isCalibrated, pxPerMmToDpi } from "../calibration";
import PanelHeader from "./PanelHeader";

interface CalibrationPanelProps {
  pxPerMm: number;
  collapsed: boolean;
  onChange: (pxPerMm: number) => void;
  onReset: () => void;
  onToggleCollapsed: () => void;
  pixelPerfect: boolean;
  onTogglePixelPerfect: () => void;
  pixelPerfectScale: number | "auto";
  onChangePixelPerfectScale: (scale: number | "auto") => void;
}

const PIXEL_PERFECT_SCALE_OPTIONS: Array<number | "auto"> = ["auto", 2, 4];

export default function CalibrationPanel({
  pxPerMm,
  collapsed,
  onChange,
  onReset,
  onToggleCollapsed,
  pixelPerfect,
  onTogglePixelPerfect,
  pixelPerfectScale,
  onChangePixelPerfectScale,
}: CalibrationPanelProps) {
  const cardWidthPx = pxPerMm * CARD_WIDTH_MM;
  const calibrated = isCalibrated(pxPerMm);

  return (
    <section className="panel">
      <PanelHeader
        title="Physical calibration"
        summary={
          pixelPerfect ? "n/a" : calibrated ? `${pxPerMmToDpi(pxPerMm).toFixed(0)} DPI` : "96 DPI"
        }
        collapsed={collapsed}
        onToggle={onToggleCollapsed}
        bodyId="calibration-body"
      />

      <label className="calib__pixel-perfect">
        <input type="checkbox" checked={pixelPerfect} onChange={onTogglePixelPerfect} />
        <span>
          Pixel-perfect
          <span className="calib__pixel-perfect-hint">
            {pixelPerfect
              ? "snapped to whole device pixels — mm size is approximate"
              : "exact mm size — pixels may blit unevenly"}
          </span>
        </span>
      </label>

      {pixelPerfect && (
        <div className="calib__scale-group" role="group" aria-label="Pixel-perfect scale">
          {PIXEL_PERFECT_SCALE_OPTIONS.map((option) => (
            <button
              key={option}
              type="button"
              className="calib__scale-btn"
              data-active={pixelPerfectScale === option}
              onClick={() => onChangePixelPerfectScale(option)}
            >
              {option === "auto" ? "Auto" : `${option}×`}
            </button>
          ))}
        </div>
      )}

      {!collapsed && !pixelPerfect && (
        <div id="calibration-body" className="panel__body">
          <p className="calib__hint">
            Hold a credit card against the screen and drag until the outline matches its width.
          </p>

          <div className="calib__strip">
            <div
              className="calib__card"
              style={{ width: cardWidthPx, height: (cardWidthPx * 53.98) / CARD_WIDTH_MM }}
            >
              <span>{CARD_WIDTH_MM} mm</span>
            </div>
          </div>

          <input
            className="calib__slider"
            type="range"
            min={CSS_PX_PER_MM * 0.5}
            max={CSS_PX_PER_MM * 3}
            step={0.001}
            value={pxPerMm}
            onChange={(e) => onChange(Number.parseFloat(e.target.value))}
            aria-label="Card width calibration"
          />

          <div className="readout">
            <div className="readout__row">
              <span className="readout__label">CSS px / mm</span>
              <span className="readout__value">{pxPerMm.toFixed(3)}</span>
            </div>
            <div className="readout__row">
              <span className="readout__label">Display DPI</span>
              <span className="readout__value">{pxPerMmToDpi(pxPerMm).toFixed(0)}</span>
            </div>
            <div className="readout__row">
              <span className="readout__label">Source</span>
              <span className="readout__value">{calibrated ? "measured" : "CSS default (96)"}</span>
            </div>
          </div>

          <button className="refresh-btn refresh-btn--ghost" onClick={onReset} disabled={!calibrated}>
            RESET TO 96 DPI
          </button>
        </div>
      )}
    </section>
  );
}
