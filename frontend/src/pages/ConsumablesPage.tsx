import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useAuth } from "../auth";
import { api } from "../services/api";
import type { Consumable, Department } from "../types";

export default function ConsumablesPage() {
  const { user } = useAuth();
  const [items, setItems] = useState<Consumable[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [department, setDepartment] = useState("");
  const [location, setLocation] = useState("");
  const [unit, setUnit] = useState("PCS");
  const [quantity, setQuantity] = useState("0");
  const [threshold, setThreshold] = useState("5");
  const [unitCost, setUnitCost] = useState("");
  const [notes, setNotes] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const canWrite = user?.role === "ADMIN" || user?.role === "STAFF";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [consumableData, departmentData] = await Promise.all([api.consumables(), api.departments()]);
      setItems(consumableData.results);
      setDepartments(departmentData.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load consumables");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const create = async (event: FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await api.createConsumable({
        name: name.trim(), department: department ? Number(department) : null,
        location: location.trim(), unit, quantity_on_hand: quantity,
        reorder_threshold: threshold, unit_cost: unitCost || null, notes: notes.trim(),
      });
      setName(""); setDepartment(""); setLocation(""); setUnit("PCS");
      setQuantity("0"); setThreshold("5"); setUnitCost(""); setNotes("");
      setShowForm(false);
      setNotice("Consumable added.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create consumable");
    } finally {
      setSaving(false);
    }
  };

  const adjust = async (id: number, delta: number) => {
    try {
      await api.adjustConsumable(id, delta);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Adjustment failed");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1 className="text-2xl font-bold text-slate-900">Consumables</h1><p className="text-sm text-slate-500">Track stock levels, reorder thresholds and adjustments.</p></div>
        {canWrite && <button className="btn-primary btn-sm" onClick={() => setShowForm((value) => !value)}>{showForm ? "Close form" : "Add consumable"}</button>}
      </div>
      {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{notice}</div>}
      {showForm && canWrite && (
        <form onSubmit={(event) => void create(event)} className="card grid gap-3 md:grid-cols-4">
          <label className="text-sm md:col-span-2"><span className="mb-1 block text-slate-600">Item name</span><input className="input w-full" required maxLength={150} value={name} onChange={(e) => setName(e.target.value)} /></label>
          <label className="text-sm"><span className="mb-1 block text-slate-600">Department</span><select className="input w-full" value={department} onChange={(e) => setDepartment(e.target.value)}><option value="">Unassigned</option>{departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
          <label className="text-sm"><span className="mb-1 block text-slate-600">Location</span><input className="input w-full" value={location} onChange={(e) => setLocation(e.target.value)} maxLength={150} /></label>
          <label className="text-sm"><span className="mb-1 block text-slate-600">Unit</span><select className="input w-full" value={unit} onChange={(e) => setUnit(e.target.value)}>{[["PCS","Pieces"],["BOX","Box"],["SET","Set"],["L","Litre"],["KG","Kilogram"],["M","Metre"],["ROLL","Roll"]].map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></label>
          <label className="text-sm"><span className="mb-1 block text-slate-600">Opening quantity</span><input className="input w-full" type="number" min="0" step="0.01" required value={quantity} onChange={(e) => setQuantity(e.target.value)} /></label>
          <label className="text-sm"><span className="mb-1 block text-slate-600">Reorder threshold</span><input className="input w-full" type="number" min="0" step="0.01" required value={threshold} onChange={(e) => setThreshold(e.target.value)} /></label>
          <label className="text-sm"><span className="mb-1 block text-slate-600">Unit cost</span><input className="input w-full" type="number" min="0" step="0.01" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} /></label>
          <label className="text-sm md:col-span-2"><span className="mb-1 block text-slate-600">Notes</span><input className="input w-full" value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={255} /></label>
          <div className="md:col-span-4"><button className="btn-primary btn-sm" disabled={saving}>{saving ? "Saving…" : "Save consumable"}</button></div>
        </form>
      )}
      <div className="card overflow-x-auto p-0">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500"><tr><th className="px-4 py-3">Item</th><th className="px-4 py-3">Department</th><th className="px-4 py-3">Quantity</th><th className="px-4 py-3">Reorder level</th><th className="px-4 py-3">Status</th>{canWrite && <th className="px-4 py-3">Adjust</th>}</tr></thead>
          <tbody className="divide-y divide-slate-100">
            {loading && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">Loading…</td></tr>}
            {!loading && items.length === 0 && <tr><td colSpan={6} className="px-4 py-8 text-center text-slate-500">No consumables tracked yet.</td></tr>}
            {items.map((item) => <tr key={item.id} className="hover:bg-slate-50">
              <td className="px-4 py-3"><p className="font-medium text-slate-900">{item.name}</p><p className="text-xs text-slate-500">{item.location || "—"}</p></td>
              <td className="px-4 py-3">{item.department_name ?? "—"}</td>
              <td className="px-4 py-3 font-medium">{Number(item.quantity_on_hand)} {item.unit_display}</td>
              <td className="px-4 py-3">{Number(item.reorder_threshold)}</td>
              <td className="px-4 py-3"><span className={`badge ${item.is_low_stock ? "bg-red-50 text-red-700" : "bg-emerald-50 text-emerald-700"}`}>{item.is_low_stock ? "Low stock" : "OK"}</span></td>
              {canWrite && <td className="px-4 py-3"><div className="flex gap-2"><button className="btn-secondary btn-sm" onClick={() => void adjust(item.id, 1)}>+1</button><button className="btn-secondary btn-sm" onClick={() => void adjust(item.id, -1)}>−1</button></div></td>}
            </tr>)}
          </tbody>
        </table>
      </div>
    </div>
  );
}
