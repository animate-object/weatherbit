/**
 * Physical-size calibration.
 *
 * The browser exposes no true screen DPI: CSS defines 1in as exactly 96px
 * regardless of the panel, and `devicePixelRatio` only relates CSS px to device
 * px, not to millimetres. So "actual size" is only correct on a ~96 CSS-DPI
 * display unless the user calibrates against a real-world object.
 *
 * We calibrate with an ISO/IEC 7810 ID-1 card (any credit/debit/ID card), which
 * is 85.60 mm wide.
 */
export const CARD_WIDTH_MM = 85.6;

/** CSS px per mm implied by the CSS spec's fixed 96 dpi. */
export const CSS_PX_PER_MM = 96 / 25.4;

const STORAGE_KEY = "ink-sim:px-per-mm";
const COLLAPSED_KEY = "ink-sim:calibration-collapsed";
const PIXEL_PERFECT_KEY = "ink-sim:pixel-perfect";
const PIXEL_PERFECT_SCALE_KEY = "ink-sim:pixel-perfect-scale";
const ENDPOINT_OVERRIDE_KEY = "ink-sim:endpoint-override";
const UNIT_KEY = "ink-sim:unit";

export function loadPxPerMm(): number {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return CSS_PX_PER_MM;
    const value = Number.parseFloat(raw);
    return Number.isFinite(value) && value > 0 ? value : CSS_PX_PER_MM;
  } catch {
    return CSS_PX_PER_MM;
  }
}

export function savePxPerMm(pxPerMm: number): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, String(pxPerMm));
  } catch {
    /* private mode / storage disabled: calibration is session-only */
  }
}

export function clearPxPerMm(): void {
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* ignore */
  }
}

/** Effective physical DPI of the host display implied by a calibration. */
export function pxPerMmToDpi(pxPerMm: number): number {
  return pxPerMm * 25.4 * (window.devicePixelRatio || 1);
}

/** Whether the calibration panel starts collapsed. Defaults to collapsed once
 *  a measurement has been stored, since it is a set-once control. */
export function loadCollapsed(): boolean {
  try {
    const raw = window.localStorage.getItem(COLLAPSED_KEY);
    if (raw !== null) return raw === "true";
  } catch {
    /* ignore */
  }
  return isCalibrated(loadPxPerMm());
}

export function saveCollapsed(collapsed: boolean): void {
  try {
    window.localStorage.setItem(COLLAPSED_KEY, String(collapsed));
  } catch {
    /* ignore */
  }
}

export function isCalibrated(pxPerMm: number): boolean {
  return Math.abs(pxPerMm - CSS_PX_PER_MM) > 1e-6;
}

/** Whether "pixel-perfect" rendering is on: source pixels are snapped to an
 *  integer device-pixel multiple instead of the (usually fractional) exact
 *  physical scale, trading strict mm accuracy for square, artifact-free pixels. */
export function loadPixelPerfect(): boolean {
  try {
    return window.localStorage.getItem(PIXEL_PERFECT_KEY) === "true";
  } catch {
    return false;
  }
}

export function savePixelPerfect(pixelPerfect: boolean): void {
  try {
    window.localStorage.setItem(PIXEL_PERFECT_KEY, String(pixelPerfect));
  } catch {
    /* private mode / storage disabled: session-only */
  }
}

/** Fixed device-pixel multiple to use in pixel-perfect mode ("auto" derives
 *  it from the current mm/zoom target instead), e.g. a flat 2x/4x for dev. */
export function loadPixelPerfectScale(): number | "auto" {
  try {
    const raw = window.localStorage.getItem(PIXEL_PERFECT_SCALE_KEY);
    if (!raw || raw === "auto") return "auto";
    const value = Number.parseInt(raw, 10);
    return Number.isFinite(value) && value > 0 ? value : "auto";
  } catch {
    return "auto";
  }
}

export function savePixelPerfectScale(scale: number | "auto"): void {
  try {
    window.localStorage.setItem(PIXEL_PERFECT_SCALE_KEY, String(scale));
  } catch {
    /* private mode / storage disabled: session-only */
  }
}

/** User-supplied endpoint override, or null to fall back to config.json. */
export function loadEndpointOverride(): string | null {
  try {
    return window.localStorage.getItem(ENDPOINT_OVERRIDE_KEY);
  } catch {
    return null;
  }
}

export function saveEndpointOverride(endpoint: string): void {
  try {
    window.localStorage.setItem(ENDPOINT_OVERRIDE_KEY, endpoint);
  } catch {
    /* private mode / storage disabled: session-only */
  }
}

export function clearEndpointOverride(): void {
  try {
    window.localStorage.removeItem(ENDPOINT_OVERRIDE_KEY);
  } catch {
    /* ignore */
  }
}

export type Unit = "si" | "us";

/** API `unit` query param: "si" (default) or "us". */
export function loadUnit(): Unit {
  try {
    return window.localStorage.getItem(UNIT_KEY) === "us" ? "us" : "si";
  } catch {
    return "si";
  }
}

export function saveUnit(unit: Unit): void {
  try {
    window.localStorage.setItem(UNIT_KEY, unit);
  } catch {
    /* private mode / storage disabled: session-only */
  }
}
