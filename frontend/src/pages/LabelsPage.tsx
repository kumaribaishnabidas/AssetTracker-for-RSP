import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../services/api";
import type { Asset } from "../types";

export default function LabelsPage() {
  const [params] = useSearchParams();
  const [assets, setAssets] = useState<Asset[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    const ids = (params.get("ids") || "").split(",").map((value) => value.trim()).filter(Boolean);
    if (!ids.length) { setError("Select one or more assets from the asset register to print labels."); setLoading(false); return; }
    Promise.all(ids.map((id) => api.asset(id))).then((rows) => active && setAssets(rows))
      .catch((err) => active && setError(err instanceof Error ? err.message : "Unable to load labels"))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [params]);

  return <div className="space-y-5">
    <div className="flex items-center justify-between print:hidden"><div><h1 className="text-2xl font-bold text-slate-900">QR labels</h1><p className="text-sm text-slate-500">Print asset identification labels.</p></div><button className="btn-primary btn-sm" onClick={() => window.print()} disabled={!assets.length}>Print labels</button></div>
    {loading && <p className="text-sm text-slate-500 print:hidden">Loading labels…</p>}
    {error && <p role="alert" className="text-sm text-red-700 print:hidden">{error}</p>}
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 print:grid-cols-3">
      {assets.map((asset) => <article key={asset.asset_id} className="flex items-center gap-3 rounded-lg border border-slate-300 bg-white p-3 text-slate-900 print:break-inside-avoid">
        {asset.qr_code && <img src={asset.qr_code} alt={`QR code for ${asset.asset_id}`} className="h-24 w-24 object-contain" />}
        <div className="min-w-0"><p className="break-all text-xs font-bold">{asset.asset_id}</p><p className="mt-1 text-sm font-semibold">{asset.name}</p><p className="text-xs text-slate-600">{asset.department_name || "Unassigned"}</p><p className="text-xs text-slate-600">{asset.location}</p></div>
      </article>)}
    </div>
    <style>{`@media print { body { background: white !important; } header, .print\\:hidden { display: none !important; } main { max-width: none !important; padding: 0 !important; } }`}</style>
  </div>;
}
