import { useEffect, useState } from "react";
import { api } from "../services/api";
import type { CurrentProfile, Department } from "../types";
import { creationOptions, serializeRegistration } from "../services/webauthn";

export default function ProfilePage() {
  const [profile, setProfile] = useState<CurrentProfile | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [phone, setPhone] = useState("");
  const [department, setDepartment] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [passkeyBusy, setPasskeyBusy] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.all([api.profile(), api.departments()]).then(([data, depts]) => {
      if (!active) return;
      setProfile(data); setDepartments(depts.results);
      setFirstName(data.first_name); setLastName(data.last_name);
      setPhone(data.phone); setDepartment(data.department ? String(data.department) : "");
    }).catch((err) => active && setError(err instanceof Error ? err.message : "Unable to load profile"))
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, []);

  const save = async (event: React.FormEvent) => {
    event.preventDefault(); setSaving(true); setError(null); setNotice(null);
    try {
      const updated = await api.updateProfile({ first_name: firstName, last_name: lastName, phone, department: department ? Number(department) : null });
      setProfile(updated); setNotice("Profile updated.");
    } catch (err) { setError(err instanceof Error ? err.message : "Profile update failed."); }
    finally { setSaving(false); }
  };

  const setupPasskey = async () => {
    setError(null); setNotice(null); setPasskeyBusy(true);
    try {
      if (!window.PublicKeyCredential) throw new Error("This browser does not support passkeys.");
      const options = await api.passkeyRegistrationOptions();
      const credential = await navigator.credentials.create({
        publicKey: creationOptions(options as unknown as Parameters<typeof creationOptions>[0]),
      });
      if (!(credential instanceof PublicKeyCredential)) throw new Error("Passkey setup was cancelled.");
      await api.verifyPasskeyRegistration(options.challenge_token, serializeRegistration(credential));
      const updated = await api.profile();
      setProfile(updated);
      setNotice("Passkey registered on this device.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Passkey setup failed.");
    } finally { setPasskeyBusy(false); }
  };

  if (loading) return <p className="text-sm text-slate-500">Loading profile…</p>;
  if (!profile) return <div role="alert" className="text-sm text-red-700">{error || "Profile unavailable."}</div>;

  return <div className="mx-auto max-w-3xl space-y-5">
    <div><h1 className="text-2xl font-bold text-slate-900">My profile</h1><p className="text-sm text-slate-500">Manage your contact details and review your account permissions.</p></div>
    {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    {notice && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</div>}
    <section className="card">
      <div className="grid gap-3 sm:grid-cols-2">
        <div><p className="text-xs text-slate-500">Employee ID</p><p className="font-semibold text-slate-900">{profile.employee_id}</p></div>
        <div><p className="text-xs text-slate-500">Access role</p><p className="font-semibold text-slate-900">{profile.role}</p></div>
        <div><p className="text-xs text-slate-500">Email address</p><p className="font-semibold text-slate-900">{profile.email}</p></div>
        <div><p className="text-xs text-slate-500">Username</p><p className="font-semibold text-slate-900">{profile.username}</p></div>
        <div><p className="text-xs text-slate-500">Passkey configured</p><p className="font-semibold text-slate-900">{profile.has_passkey ? "Yes" : "No"}</p></div>
      </div>
    </section>
    <section className="card flex flex-wrap items-center justify-between gap-3">
      <div><h2 className="font-semibold text-slate-900">Passkey sign-in</h2><p className="text-xs text-slate-500">Register a device passkey. Email OTP remains required after passkey verification.</p></div>
      <button type="button" className="btn-secondary btn-sm" disabled={passkeyBusy} onClick={() => void setupPasskey()}>{passkeyBusy ? "Setting up…" : profile.has_passkey ? "Replace passkey" : "Set up passkey"}</button>
    </section>
    <form onSubmit={(event) => void save(event)} className="card grid gap-4 sm:grid-cols-2">
      <label className="text-sm"><span className="mb-1 block text-slate-600">First name</span><input className="input w-full" value={firstName} onChange={(e) => setFirstName(e.target.value)} maxLength={150} /></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Last name</span><input className="input w-full" value={lastName} onChange={(e) => setLastName(e.target.value)} maxLength={150} /></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Phone</span><input className="input w-full" value={phone} onChange={(e) => setPhone(e.target.value)} maxLength={15} /></label>
      <label className="text-sm"><span className="mb-1 block text-slate-600">Department</span><select className="input w-full" value={department} onChange={(e) => setDepartment(e.target.value)}><option value="">Unassigned</option>{departments.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      <div className="sm:col-span-2"><p className="mb-3 text-xs text-slate-500">Your access role, Employee ID and email address cannot be changed from this page.</p><button className="btn-primary btn-sm" disabled={saving}>{saving ? "Saving…" : "Save profile"}</button></div>
    </form>
  </div>;
}
