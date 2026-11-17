import { useState, type FormEvent } from "react";
import { CheckCircle2, KeyRound, LoaderCircle, Save } from "lucide-react";
import { api, getApiError } from "../../../lib/api";

export default function ChangePasswordPanel() {
  const [current, setCurrent] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setError("");
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await api.get("/auth/csrf/");
      const response = await api.post<{ detail: string }>(
        "/auth/password/change/",
        { current_password: current, new_password: password, confirm_password: confirm },
      );
      setCurrent("");
      setPassword("");
      setConfirm("");
      setMessage(response.data.detail);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  const inputClass = "mt-2 h-11 w-full rounded-xl border border-[#dce4ed] px-3.5 text-sm outline-none focus:border-[#093a8d] focus:ring-2 focus:ring-blue-100";
  return (
    <section className="overflow-hidden rounded-[18px] border border-[#e2e8f0] bg-white shadow-sm">
      <div className="flex items-center gap-4 border-b border-[#e9eef4] px-6 py-5 sm:px-8">
        <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-[#093a8d]"><KeyRound size={23} /></span>
        <div><h2 className="text-[17px] font-bold text-[#102743]">Password & Security</h2>
          <p className="mt-1 text-[13px] text-slate-500">Update your account password without signing out of this device.</p></div>
      </div>
      <form onSubmit={(e) => void submit(e)} className="space-y-5 px-6 py-6 sm:px-8">
        <label className="block text-[13px] font-semibold text-[#30445d]">Current password
          <input type="password" autoComplete="current-password" required className={inputClass} value={current} onChange={(e) => setCurrent(e.target.value)} />
        </label>
        <div className="grid gap-5 sm:grid-cols-2">
          <label className="block text-[13px] font-semibold text-[#30445d]">New password
            <input type="password" autoComplete="new-password" minLength={10} required className={inputClass} value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <label className="block text-[13px] font-semibold text-[#30445d]">Confirm new password
            <input type="password" autoComplete="new-password" minLength={10} required className={inputClass} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          </label>
        </div>
        <p className="text-xs leading-5 text-slate-500">If your account was created with Google only, password setup requires a separate Google identity confirmation step.</p>
        {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
        {message && <p role="status" className="flex items-center gap-2 rounded-lg bg-green-50 p-3 text-sm text-green-700"><CheckCircle2 size={17} />{message}</p>}
        <button disabled={busy} type="submit" className="inline-flex min-h-11 items-center gap-2 rounded-xl bg-[#093a8d] px-5 text-sm font-semibold text-white transition hover:bg-[#062e70] disabled:opacity-60">
          {busy ? <LoaderCircle size={17} className="animate-spin" /> : <Save size={17} />}
          {busy ? "Updating..." : "Update password"}
        </button>
      </form>
    </section>
  );
}
