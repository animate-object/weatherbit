export interface ScreenInfo {
  id: string;
  label: string;
}

export interface SimConfig {
  /** URL the simulator fetches the packed bitmap from. */
  endpoint: string;
  display: {
    /** Expected device resolution in physical pixels (e.g. 200x200 for M5Stack CoreInk). */
    width: number;
    height: number;
    /**
     * CSS zoom multiplier applied on top of the physical resolution, or
     * "actual" to size the panel by `sizeMm` so it measures 1:1 on a 96 DPI
     * screen at 100% browser zoom.
     */
    scale: number | "actual";
    /** Physical active area of the panel, in millimetres. */
    sizeMm: { width: number; height: number };
  };
}

export const DEFAULT_CONFIG: SimConfig = {
  endpoint: "http://localhost:5000/",
  // M5Stack CoreInk: 1.54" 200x200 panel, 27.6 x 27.6 mm active area.
  display: { width: 200, height: 200, scale: "actual", sizeMm: { width: 27.6, height: 27.6 } },
};

/** Bitmap endpoint URL with the given screen id applied as a query param. */
export function withScreen(endpoint: string, screenId: string): string {
  const url = new URL(endpoint);
  url.searchParams.set("screen", screenId);
  return url.toString();
}

/** Bitmap endpoint URL with the given unit system ("si" default, "us") applied. */
export function withUnit(endpoint: string, unit: "si" | "us"): string {
  const url = new URL(endpoint);
  if (unit === "us") {
    url.searchParams.set("unit", "us");
  } else {
    url.searchParams.delete("unit");
  }
  return url.toString();
}

/** URL of the `/screens` listing endpoint, same origin as the bitmap endpoint. */
export function screensUrl(endpoint: string): string {
  const url = new URL(endpoint);
  url.pathname = "/screens";
  url.search = "";
  return url.toString();
}

/**
 * Loads /config.json at runtime (served from public/, not bundled) so the
 * endpoint and screen size can be edited without a rebuild.
 */
export async function loadConfig(): Promise<SimConfig> {
  try {
    const res = await fetch("/config.json", { cache: "no-store" });
    if (!res.ok) return DEFAULT_CONFIG;
    const json = await res.json();
    return {
      endpoint: typeof json.endpoint === "string" ? json.endpoint : DEFAULT_CONFIG.endpoint,
      display: {
        ...DEFAULT_CONFIG.display,
        ...json.display,
        sizeMm: { ...DEFAULT_CONFIG.display.sizeMm, ...json.display?.sizeMm },
      },
    };
  } catch {
    return DEFAULT_CONFIG;
  }
}
