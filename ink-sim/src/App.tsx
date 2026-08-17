import { useCallback, useEffect, useState } from "react";
import { decodeBitmap, type BitmapHeader } from "./bitmap";
import { DEFAULT_CONFIG, loadConfig, type SimConfig } from "./config";
import EinkScreen from "./components/EinkScreen";
import HeaderPanel from "./components/HeaderPanel";
import Controls from "./components/Controls";

export default function App() {
  const [config, setConfig] = useState<SimConfig>(DEFAULT_CONFIG);
  const [header, setHeader] = useState<BitmapHeader | null>(null);
  const [imageData, setImageData] = useState<ImageData | null>(null);
  const [byteLength, setByteLength] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastFetched, setLastFetched] = useState<Date | null>(null);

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
      void fetchBitmap(cfg.endpoint);
    })();
    return () => {
      cancelled = true;
    };
  }, [fetchBitmap]);

  return (
    <div className="layout">
      <div className="layout__screen">
        <EinkScreen
          imageData={imageData}
          width={header?.width ?? config.display.width}
          height={header?.height ?? config.display.height}
          scale={config.display.scale}
          loading={loading}
          error={error}
        />
      </div>
      <div className="layout__sidebar">
        <HeaderPanel header={header} byteLength={byteLength} />
        <Controls
          endpoint={config.endpoint}
          loading={loading}
          error={error}
          lastFetched={lastFetched}
          onRefresh={() => fetchBitmap(config.endpoint)}
        />
      </div>
    </div>
  );
}
