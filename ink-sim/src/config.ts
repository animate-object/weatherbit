export interface SimConfig {
  /** URL the simulator fetches the packed bitmap from. */
  endpoint: string;
  display: {
    /** Expected device resolution in physical pixels (e.g. 200x200 for M5Stack CoreInk). */
    width: number;
    height: number;
    /** CSS zoom multiplier applied on top of the physical resolution. */
    scale: number;
  };
}

export const DEFAULT_CONFIG: SimConfig = {
  endpoint: "http://localhost:5000/",
  display: { width: 200, height: 200, scale: 2 },
};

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
      display: { ...DEFAULT_CONFIG.display, ...json.display },
    };
  } catch {
    return DEFAULT_CONFIG;
  }
}
