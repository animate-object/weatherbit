import { useCallback, useEffect, useState } from "react";
import {
  CSS_PX_PER_MM,
  clearPxPerMm,
  loadCollapsed,
  loadPixelPerfect,
  loadPixelPerfectScale,
  loadPxPerMm,
  saveCollapsed,
  savePixelPerfect,
  savePixelPerfectScale,
  savePxPerMm,
} from "./calibration";
import { decodeBitmap, type BitmapHeader } from "./bitmap";
import { loadPanelCollapsed, savePanelCollapsed } from "./panelState";
import {
  DEFAULT_CONFIG,
  loadConfig,
  screensUrl,
  withScreen,
  type ScreenInfo,
  type SimConfig,
} from "./config";
import EinkScreen from "./components/EinkScreen";
import HeaderPanel from "./components/HeaderPanel";
import Controls from "./components/Controls";
import CalibrationPanel from "./components/CalibrationPanel";

export default function App() {
  const [config, setConfig] = useState<SimConfig>(DEFAULT_CONFIG);
  const [header, setHeader] = useState<BitmapHeader | null>(null);
  const [imageData, setImageData] = useState<ImageData | null>(null);
  const [byteLength, setByteLength] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFetched, setLastFetched] = useState<Date | null>(null);
  const [pxPerMm, setPxPerMm] = useState<number>(() => loadPxPerMm());
  const [calibCollapsed, setCalibCollapsed] = useState<boolean>(() => loadCollapsed());
  const [pixelPerfect, setPixelPerfect] = useState<boolean>(() => loadPixelPerfect());
  const [pixelPerfectScale, setPixelPerfectScale] = useState<number | "auto">(() =>
    loadPixelPerfectScale(),
  );
  const [screens, setScreens] = useState<ScreenInfo[]>([]);
  const [selectedScreen, setSelectedScreen] = useState<string>("dashboard");
  const [headerCollapsed, setHeaderCollapsed] = useState<boolean>(() =>
    loadPanelCollapsed("header", true),
  );
  const [controlsCollapsed, setControlsCollapsed] = useState<boolean>(() =>
    loadPanelCollapsed("controls", false),
  );

  const toggleHeaderCollapsed = useCallback(() => {
    setHeaderCollapsed((prev) => {
      savePanelCollapsed("header", !prev);
      return !prev;
    });
  }, []);

  const toggleControlsCollapsed = useCallback(() => {
    setControlsCollapsed((prev) => {
      savePanelCollapsed("controls", !prev);
      return !prev;
    });
  }, []);

  const togglePixelPerfect = useCallback(() => {
    setPixelPerfect((prev) => {
      savePixelPerfect(!prev);
      return !prev;
    });
  }, []);

  const updatePixelPerfectScale = useCallback((value: number | "auto") => {
    setPixelPerfectScale(value);
    savePixelPerfectScale(value);
  }, []);

  const toggleCalibCollapsed = useCallback(() => {
    setCalibCollapsed((prev) => {
      saveCollapsed(!prev);
      return !prev;
    });
  }, []);

  const updatePxPerMm = useCallback((value: number) => {
    setPxPerMm(value);
    savePxPerMm(value);
  }, []);

  const resetPxPerMm = useCallback(() => {
    setPxPerMm(CSS_PX_PER_MM);
    clearPxPerMm();
  }, []);

  const fetchBitmap = useCallback(async (endpoint: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(endpoint, { cache: "no-store" });
      if (!res.ok) {
        throw new Error(`HTTP ${res.status} ${res.statusText}`);
      }
      const buffer = await res.arrayBuffer();
      const decoded = decodeBitmap(buffer);

      console.log("[ink-sim] header:", {
        version: decoded.header.version,
        width: decoded.header.width,
        height: decoded.header.height,
        reserved: Array.from(decoded.header.reserved),
      });

      setHeader(decoded.header);
      setImageData(decoded.imageData);
      setByteLength(buffer.byteLength);
      setLastFetched(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const cfg = await loadConfig();
      if (cancelled) return;
      setConfig(cfg);
      void fetchBitmap(withScreen(cfg.endpoint, selectedScreen));

      try {
        const res = await fetch(screensUrl(cfg.endpoint), { cache: "no-store" });
        if (!res.ok || cancelled) return;
        const list: ScreenInfo[] = await res.json();
        if (!cancelled) setScreens(list);
      } catch {
        // Screen list is a nicety; the fixed default screen still renders.
      }
    })();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetchBitmap]);

  const changeScreen = useCallback(
    (screenId: string) => {
      setSelectedScreen(screenId);
      void fetchBitmap(withScreen(config.endpoint, screenId));
    },
    [config.endpoint, fetchBitmap],
  );

  return (
    <div className="layout">
      <div className="layout__screen">
        <EinkScreen
          imageData={imageData}
          width={header?.width ?? config.display.width}
          height={header?.height ?? config.display.height}
          scale={config.display.scale}
          sizeMm={config.display.sizeMm}
          pxPerMm={pxPerMm}
          pixelPerfect={pixelPerfect}
          pixelPerfectScale={pixelPerfectScale}
          loading={loading}
          error={error}
        />
      </div>
      <div className="layout__sidebar">
        <Controls
          endpoint={config.endpoint}
          loading={loading}
          error={error}
          lastFetched={lastFetched}
          onRefresh={() => fetchBitmap(withScreen(config.endpoint, selectedScreen))}
          screens={screens}
          selectedScreen={selectedScreen}
          onChangeScreen={changeScreen}
          collapsed={controlsCollapsed}
          onToggleCollapsed={toggleControlsCollapsed}
        />
        <HeaderPanel
          header={header}
          byteLength={byteLength}
          collapsed={headerCollapsed}
          onToggleCollapsed={toggleHeaderCollapsed}
        />
        <div className="layout__sidebar-full">
          <CalibrationPanel
            pxPerMm={pxPerMm}
            collapsed={calibCollapsed}
            onChange={updatePxPerMm}
            onReset={resetPxPerMm}
            onToggleCollapsed={toggleCalibCollapsed}
            pixelPerfect={pixelPerfect}
            onTogglePixelPerfect={togglePixelPerfect}
            pixelPerfectScale={pixelPerfectScale}
            onChangePixelPerfectScale={updatePixelPerfectScale}
          />
        </div>
      </div>
    </div>
  );
}
