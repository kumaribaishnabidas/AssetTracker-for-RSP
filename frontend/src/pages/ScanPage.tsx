import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../services/api";

interface DetectedCode { rawValue: string }
interface BrowserBarcodeDetector { detect(source: HTMLVideoElement): Promise<DetectedCode[]> }

export default function ScanPage() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const timerRef = useRef<number | null>(null);
  const [assetId, setAssetId] = useState("");
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [cameraAvailable, setCameraAvailable] = useState(false);

  useEffect(() => {
    const browser = window as unknown as { BarcodeDetector?: new (options: { formats: string[] }) => BrowserBarcodeDetector };
    setCameraAvailable(Boolean(browser.BarcodeDetector && navigator.mediaDevices?.getUserMedia));
    return () => stopCamera();
  }, []);

  const stopCamera = () => {
    if (timerRef.current !== null) window.clearInterval(timerRef.current);
    timerRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  };

  const recordScan = async (value: string) => {
    const match = value.match(/(?:assets\/)?(RSP-[A-Z0-9]+)/i);
    const id = (match?.[1] ?? value).trim().toUpperCase();
    if (!id) return;
    stopCamera();
    setAssetId(id);
    setError(null);
    try {
      await api.scanAsset(id);
      setStatus(`Scan recorded for ${id}. Open the asset register to view its record.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Asset could not be found.");
    }
  };

  const startCamera = async () => {
    setError(null); setStatus(null);
    const browser = window as unknown as { BarcodeDetector?: new (options: { formats: string[] }) => BrowserBarcodeDetector };
    if (!browser.BarcodeDetector) { setError("This browser does not provide native QR detection. Enter the asset ID manually."); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
      streamRef.current = stream;
      if (videoRef.current) { videoRef.current.srcObject = stream; await videoRef.current.play(); }
      const detector = new browser.BarcodeDetector({ formats: ["qr_code"] });
      let busy = false;
      timerRef.current = window.setInterval(async () => {
        if (busy || !videoRef.current) return;
        busy = true;
        try {
          const codes = await detector.detect(videoRef.current);
          if (codes[0]?.rawValue) await recordScan(codes[0].rawValue);
        } catch { /* camera frame may not contain a decodable QR code */ }
        finally { busy = false; }
      }, 650);
    } catch {
      stopCamera();
      setError("Camera access was unavailable. Check browser permission or enter the asset ID manually.");
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    await recordScan(assetId);
  };

  return <div className="mx-auto max-w-2xl space-y-5">
    <div><h1 className="text-2xl font-bold text-slate-900">Scan an asset</h1><p className="text-sm text-slate-500">Scan the asset QR code or enter its identifier to record a lookup.</p></div>
    {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    {status && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{status} <Link className="ml-2 font-semibold underline" to={`/assets?search=${encodeURIComponent(assetId)}`}>Open asset record</Link></div>}
    <section className="card space-y-3">
      <div className="flex flex-wrap gap-2"><button className="btn-primary btn-sm" disabled={!cameraAvailable} onClick={() => void startCamera()}>Start QR camera</button><button className="btn-secondary btn-sm" onClick={stopCamera}>Stop camera</button></div>
      {!cameraAvailable && <p className="text-xs text-slate-500">Native QR scanning is not supported in this browser. Manual lookup is available below.</p>}
      <video ref={videoRef} className="max-h-80 w-full rounded-lg bg-slate-950 object-contain" muted playsInline />
      <form onSubmit={(event) => void submit(event)} className="flex flex-wrap gap-2">
        <input className="input min-w-0 flex-1" value={assetId} onChange={(event) => setAssetId(event.target.value)} placeholder="RSP-XXXXXXXX" aria-label="Asset ID" required />
        <button className="btn-primary btn-sm">Find asset</button>
      </form>
    </section>
  </div>;
}
