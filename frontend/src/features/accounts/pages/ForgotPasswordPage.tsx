import { useState, type FormEvent } from "react";
import { CheckCircle2, LoaderCircle, Mail } from "lucide-react";
import { api, getApiError } from "../../../lib/api";
import PasswordPageLayout from "../components/PasswordPageLayout";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      await api.get("/auth/csrf/");
      const response = await api.post<{ detail: string }>(
        "/auth/password/forgot/", { email }
      );
      setMessage(response.data.detail);
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <PasswordPageLayout
      title="Forgot your password?"
      description="Enter your account email. If password recovery is available, we'll send a secure reset link."
    >
      {message ? (
        <div role="status" className="rounded-xl border border-green-200 bg-green-50 p-4 text-sm leading-6 text-green-800">
          <CheckCircle2 className="mb-2" size={24} />{message}
          <p className="mt-2 text-xs text-green-700">In local development, check the Django runserver terminal for the email.</p>
        </div>
      ) : (
        <form className="space-y-5" onSubmit={(e) => void submit(e)}>
          <div>
            <label htmlFor="recovery-email" className="mb-2 block text-sm font-semibold text-[#243c58]">Email address</label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3.5 top-3.5 text-slate-400" size={19} />
              <input id="recovery-email" type="email" autoComplete="email" required
                value={email} onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="h-12 w-full rounded-xl border border-[#dce4ed] bg-white pl-11 pr-3 text-sm text-[#102743] outline-none focus:border-[#093a8d] focus:ring-2 focus:ring-blue-100" />
            </div>
          </div>
          {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          <button disabled={busy} className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#c8101e] font-semibold text-white transition hover:bg-[#a70e18] disabled:opacity-60">
            {busy && <LoaderCircle className="animate-spin" size={18} />}
            {busy ? "Sending..." : "Send reset link"}
          </button>
        </form>
      )}
    </PasswordPageLayout>
  );
}
