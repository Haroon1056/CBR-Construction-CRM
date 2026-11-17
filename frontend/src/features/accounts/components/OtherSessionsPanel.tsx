import { useState } from "react";
import { CheckCircle2, LoaderCircle, ShieldCheck, MonitorX } from "lucide-react";
import { api, getApiError } from "../../../lib/api";

/** Calls the verified Module 0.7B3A endpoint; current browser remains signed in. */
export default function OtherSessionsPanel() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function revokeOtherSessions() {
    if (busy) return;
    if (!window.confirm(
      "Sign out other devices? Their sessions will end the next time they contact the server. This browser will stay signed in.",
    )) return;

    setBusy(true);
    setError("");
    setSuccess("");
    try {
      // Use the existing CSRF-protected, cookie-authenticated API client.
      await api.get("/auth/csrf/");
      const { data } = await api.post<{ detail: string }>(
        "/auth/sessions/revoke-others/",
        {},
      );
      setSuccess(data.detail || "Other sessions have been revoked.");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section aria-labelledby="other-devices-title" className="overflow-hidden rounded-[18px] border border-[#e2e8f0] bg-white shadow-sm">
      <header className="flex flex-wrap items-center gap-4 border-b border-[#e9eef4] px-6 py-5 sm:px-8">
        <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-[#093a8d]">
          <ShieldCheck size={23} aria-hidden="true" />
        </span>
        <div>
          <h2 id="other-devices-title" className="text-[17px] font-bold text-[#102743]">Active session security</h2>
          <p className="mt-1 text-[13px] text-slate-500">Control where your CBR account remains signed in.</p>
        </div>
      </header>
      <div className="space-y-4 px-6 py-6 sm:px-8">
        <p className="max-w-2xl text-[13px] leading-6 text-slate-600">
          If you used a shared computer or no longer recognize a device, end your other sign-ins.
          This browser stays signed in. Other devices will be signed out on their next server request.
        </p>
        <p className="text-xs leading-5 text-slate-500">
          For security, you must have signed in within the last five minutes. If you have been signed in longer,
          sign out and sign in again before using this action.
        </p>
        {error && (
          <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-[#b20d19]">
            {error}
          </p>
        )}
        {success && (
          <p role="status" className="flex items-start gap-2 rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-800">
            <CheckCircle2 size={18} className="shrink-0" aria-hidden="true" />
            {success}
          </p>
        )}
        <button
          type="button"
          onClick={() => void revokeOtherSessions()}
          disabled={busy}
          className="inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-[#c80e1b] px-5 py-2 text-sm font-bold text-white transition hover:bg-[#a90e19] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#093a8d] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy ? <LoaderCircle size={18} className="animate-spin" aria-hidden="true" /> : <MonitorX size={18} aria-hidden="true" />}
          {busy ? "Signing out devices..." : "Sign out other devices"}
        </button>
      </div>
    </section>
  );
}
