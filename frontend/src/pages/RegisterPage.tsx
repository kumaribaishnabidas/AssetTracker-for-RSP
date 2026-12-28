import { useState } from "react";
import type { FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../services/api";

export default function RegisterPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [employeeId, setEmployeeId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault(); setError(null); setSaving(true);
    try {
      const result = await api.register({ email, first_name: firstName, last_name: lastName, password, password_confirm: confirmation });
      setEmployeeId(result.employee_id);
    } catch (err) { setError(err instanceof Error ? err.message : "Registration failed."); }
    finally { setSaving(false); }
  };

  return <div className="flex min-h-screen items-center justify-center bg-slate-950 p-5">
    <div className="w-full max-w-lg rounded-2xl bg-white p-7 shadow-xl">
      <h1 className="text-2xl font-bold text-slate-900">Create your account</h1>
      <p className="mt-1 text-sm text-slate-500">New accounts receive read-only VIEWER access. An administrator can assign additional permissions.</p>
      {error && <div role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
      {employeeId ? <div className="mt-5 space-y-3"><div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800"><p className="font-semibold">Account created successfully.</p><p className="mt-1">Your Employee ID is <strong>{employeeId}</strong>.</p><p className="mt-1">Sign in with your email and password. Email verification is required before access is granted.</p></div><button className="btn-primary w-full" onClick={() => navigate("/login")}>Continue to sign in</button></div> : <form className="mt-5 space-y-3" onSubmit={(event) => void submit(event)}>
        <div className="grid gap-3 sm:grid-cols-2"><label className="text-sm"><span className="mb-1 block text-slate-600">First name</span><input className="input w-full" value={firstName} onChange={(e) => setFirstName(e.target.value)} maxLength={150} /></label><label className="text-sm"><span className="mb-1 block text-slate-600">Last name</span><input className="input w-full" value={lastName} onChange={(e) => setLastName(e.target.value)} maxLength={150} /></label></div>
        <label className="block text-sm"><span className="mb-1 block text-slate-600">Email address</span><input className="input w-full" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label className="block text-sm"><span className="mb-1 block text-slate-600">Password</span><input className="input w-full" type="password" required autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} /><span className="mt-1 block text-xs text-slate-500">Use a unique password that meets the site's password policy.</span></label>
        <label className="block text-sm"><span className="mb-1 block text-slate-600">Confirm password</span><input className="input w-full" type="password" required autoComplete="new-password" value={confirmation} onChange={(e) => setConfirmation(e.target.value)} /></label>
        <button className="btn-primary w-full" disabled={saving}>{saving ? "Creating account…" : "Create account"}</button>
      </form>}
      <p className="mt-5 text-center text-sm text-slate-500">Already registered? <Link className="font-medium text-blue-700 hover:underline" to="/login">Sign in</Link></p>
    </div>
  </div>;
}
