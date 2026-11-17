import { useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, LoaderCircle } from "lucide-react";
import { api, getApiError } from "../../../lib/api";
import PasswordPageLayout from "../components/PasswordPageLayout";

export default function ResetPasswordPage() {
  // Save parameters once. Clear them from the address bar to avoid accidental sharing.
  const [link] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    return { uid: params.get("uid") ?? "", token: params.get("token") ?? "" };
  });
  useEffect(() => {
    window.history.replaceState(window.history.state, "", "/reset-password");
  }, []);

  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [finished, setFinished] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await api.get("/auth/csrf/");
      await api.post("/auth/password/reset/", {
        uid: link.uid,
        token: link.token,
        new_password: password,
        confirm_password: confirm,
      });
      setFinished(true);
      setPassword("");
      setConfirm("");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <PasswordPageLayout
      title="Reset your password"
      description="Choose a strong new password for your CBR Construction account."
    >
      {!link.uid || !link.token ? (
        <p role="alert" className="rounded-xl bg-red-50 p-4 text-sm text-red-700">This reset link is incomplete. Request a new link from the login page.</p>
      ) : finished ? (
        <div role="status" className="flex gap-3 rounded-xl bg-green-50 p-4 text-sm leading-6 text-green-800">
          <CheckCircle2 size={22} className="shrink-0" />
          Password updated. Return to sign in using your new password.
        </div>
      ) : (
        <form className="space-y-5" onSubmit={(e) => void submit(e)}>
          <div>
            <label htmlFor="new-password" className="mb-2 block text-sm font-semibold text-[#243c58]">New password</label>
            <input id="new-password" type="password" minLength={10} required autoComplete="new-password"
              value={password} onChange={(e) => setPassword(e.target.value)}
              className="h-12 w-full rounded-xl border border-[#dce4ed] px-3.5 text-sm focus:border-[#093a8d] focus:outline-none focus:ring-2 focus:ring-blue-100" />
          </div>
          <div>
            <label htmlFor="confirm-new-password" className="mb-2 block text-sm font-semibold text-[#243c58]">Confirm new password</label>
            <input id="confirm-new-password" type="password" minLength={10} required autoComplete="new-password"
              value={confirm} onChange={(e) => setConfirm(e.target.value)}
              className="h-12 w-full rounded-xl border border-[#dce4ed] px-3.5 text-sm focus:border-[#093a8d] focus:outline-none focus:ring-2 focus:ring-blue-100" />
          </div>
          <p className="text-xs leading-5 text-slate-500">Use a unique password, not one you use on another site.</p>
          {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          <button disabled={busy} className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#c8101e] font-semibold text-white hover:bg-[#a70e18] disabled:opacity-60">
            {busy && <LoaderCircle size={18} className="animate-spin" />}
            {busy ? "Saving..." : "Reset password"}
          </button>
        </form>
      )}
    </PasswordPageLayout>
  );
}
