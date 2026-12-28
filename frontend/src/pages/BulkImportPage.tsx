import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api";
import type { Department } from "../types";

export default function BulkImportPage() {
  const navigate = useNavigate();
  const [departments, setDepartments] = useState<Department[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [defaultDepartment, setDefaultDepartment] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ count: number; asset_ids: string[] } | null>(null);

  useEffect(() => { api.departments().then((data) => setDepartments(data.results)).catch(() => setDepartments([])); }, []);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!file) return;
    setSaving(true); setError(null); setResult(null);
    try {
      const response = await api.uploadAssets(file, defaultDepartment ? Number(defaultDepartment) : undefined);
      setResult(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The import could not be completed.");
    } finally { setSaving(false); }
  };

  return <div className="mx-auto max-w-3xl space-y-5">
    <div><button className="mb-2 text-sm text-blue-700 hover:underline" onClick={() => navigate("/assets")}>Back to assets</button><h1 className="text-2xl font-bold text-slate-900">Bulk asset import</h1><p className="text-sm text-slate-500">Import a CSV or XLSX inventory file. Each row is validated before records are created.</p></div>
    {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    {result && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800"><p className="font-semibold">Imported {result.count} assets successfully.</p><p className="mt-1">Asset records and audit entries have been created. QR labels can now be printed from the asset register.</p></div>}
    <form onSubmit={(event) => void submit(event)} className="card space-y-4">
      <label className="block text-sm"><span className="mb-1 block font-medium text-slate-700">Inventory file</span><input className="input w-full" type="file" accept=".csv,.xlsx" required onChange={(event) => setFile(event.target.files?.[0] ?? null)} /><span className="mt-1 block text-xs text-slate-500">Maximum 5,000 rows per upload. CSV and Excel XLSX are supported.</span></label>
      <label className="block text-sm"><span className="mb-1 block font-medium text-slate-700">Default department</span><select className="input w-full" value={defaultDepartment} onChange={(event) => setDefaultDepartment(event.target.value)}><option value="">Use each row's department</option>{departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}</select><span className="mt-1 block text-xs text-slate-500">Used when a row has no department value.</span></label>
      <div className="rounded-lg bg-slate-50 p-3 text-xs leading-6 text-slate-600">
        <p className="font-semibold text-slate-800">Supported columns</p>
        <p><code>name</code> (required), <code>category</code>, <code>department</code>, <code>location</code>, <code>status</code>, <code>purchase_date</code>, <code>purchase_cost</code>, <code>useful_life_years</code>, <code>salvage_value_pct</code>, <code>warranty_expiry_date</code>, <code>next_maintenance_date</code>, <code>maintenance_notes</code>.</p>
      </div>
      <button className="btn-primary btn-sm" disabled={!file || saving}>{saving ? "Importing…" : "Import assets"}</button>
    </form>
  </div>;
}
