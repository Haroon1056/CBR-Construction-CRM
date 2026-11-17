import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, MailWarning } from "lucide-react";
import { api, getApiError, getCurrentUser } from "../../../lib/api";

export default function EmailVerificationNotice() {
  const { data } = useQuery({ queryKey: ["auth", "me"], queryFn: getCurrentUser });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  if (!data || data.user.email_verified) return null;

  async function resend() {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await api.get("/auth/csrf/");
      const response = await api.post<{ detail: string }>("/auth/email/resend/", {});
      setMessage(response.data.detail);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="mb-5 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-red-200 bg-red-50 px-5 py-4">
      <div className="flex min-w-0 items-start gap-3">
        <MailWarning size={21} className="mt-0.5 shrink-0 text-[#c80e1b]" />
        <div>
          <h2 className="text-sm font-bold text-slate-900">Verify your email address</h2>
          <p className="mt-1 text-xs leading-5 text-slate-600">
            A verification email is needed for {data.user.email}.
          </p>
          {message && <p role="status" className="mt-2 flex items-center gap-1 text-xs text-green-700"><CheckCircle2 size={14}/>{message}</p>}
          {error && <p role="alert" className="mt-2 text-xs text-red-700">{error}</p>}
        </div>
      </div>
      <button
        type="button"
        disabled={busy}
        onClick={() => void resend()}
        className="min-h-11 rounded-lg bg-[#093a8d] px-4 text-sm font-semibold text-white hover:bg-[#082d6a] disabled:opacity-60"
      >
        {busy ? "Sending..." : "Resend verification email"}
      </button>
    </section>
  );
}
