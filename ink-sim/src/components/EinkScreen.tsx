import { useEffect, useRef } from "react";

interface EinkScreenProps {
  imageData: ImageData | null;
  width: number;
  height: number;
  scale: number;
  loading: boolean;
  error: string | null;
}

export default function EinkScreen({ imageData, width, height, scale, loading, error }: EinkScreenProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !imageData) return;
    canvas.width = imageData.width;
    canvas.height = imageData.height;
    const ctx = canvas.getContext("2d");
    ctx?.putImageData(imageData, 0, 0);
  }, [imageData]);

  const cssWidth = width * scale;
  const cssHeight = height * scale;

  return (
    <div className="device">
      <div className="device__led" data-state={error ? "error" : loading ? "busy" : "ok"} />
      <div className="device__bezel">
        <div className="device__screen" style={{ width: cssWidth, height: cssHeight }}>
          <canvas
            ref={canvasRef}
            width={width}
            height={height}
            style={{ width: cssWidth, height: cssHeight }}
            className="device__canvas"
          />
          {!imageData && (
            <div className="device__placeholder">{loading ? "ACQUIRING SIGNAL…" : error ? "NO SIGNAL" : "NO DATA"}</div>
          )}
          <div className="device__glass" />
        </div>
      </div>
      <div className="device__plate">
        <span>E-INK SIM</span>
        <span className="device__plate-sub">
          {width} &times; {height} · MONO
        </span>
      </div>
    </div>
  );
}
