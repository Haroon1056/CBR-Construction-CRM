import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, Building2, CheckCircle2, LockKeyhole, Mail, ShieldCheck } from "lucide-react";
import { getApiError, getCurrentUser, logoutAccount } from "../../../lib/api";
import { acceptInvitation, previewInvitation, roleLabels } from "../teamApi";
import { setActiveWorkspace } from "../workspaceClient";
import { announceAuthenticationChanged } from "../../accounts/authTabEvents";

export const PENDING_INVITE_KEY = "cbr.pending.invitation.token";

export default function AcceptInvitationPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const preview = useQuery({
    queryKey: ["team", "invite-preview", token],
    queryFn: () => previewInvitation(token),
    enabled: !!token, retry: false, staleTime: 0,
  });
  const session = useQuery({
    queryKey: ["auth", "me"],
    queryFn: getCurrentUser,
    retry: false,
  });
  const invite = preview.data;
  const existingUser = session.data?.user;
  const emailMatches = existingUser && invite && existingUser.email.toLowerCase() === invite.email.toLowerCase();

  async function accept(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!token || !invite) return;
    setBusy(true);
    setError("");
    try {
      const payload = existingUser ? { token } : {
        token, first_name: firstName, last_name: lastName,
        password, confirm_password: confirmPassword,
      };
      if (!existingUser && password !== confirmPassword) throw new Error("Passwords do not match.");
      const response = await acceptInvitation(payload);
      setActiveWorkspace(response.organization.id);
      try { sessionStorage.removeItem(PENDING_INVITE_KEY); } catch { /* private mode */ }
      // The invite token is a bearer secret; remove it from the address bar after redemption.
      window.history.replaceState(null, "", "/accept-invite");
      await queryClient.invalidateQueries();
      announceAuthenticationChanged();
      setDone(true);
    } catch (err) {
      setError(err instanceof Error && !("isAxiosError" in err) ? err.message : getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  function signInToAccept() {
    try { sessionStorage.setItem(PENDING_INVITE_KEY, token); } catch { /* private mode */ }
    navigate("/");
  }

  async function changeAccount() {
    setBusy(true);
    setError("");
    try {
      await logoutAccount();
      setActiveWorkspace(null);
      queryClient.clear();
      announceAuthenticationChanged();
      signInToAccept();
    } catch (err) {
      setError(getApiError(err));
      setBusy(false);
    }
  }

  return <main className="flex min-h-screen items-center justify-center bg-[#f3f6fa] px-4 py-10">
    <div className="w-full max-w-lg overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl shadow-[#081d3e]/10">
      <div className="h-2 bg-gradient-to-r from-[#093a8d] via-[#c80e1b] to-[#093a8d]" />
      <div className="p-7 sm:p-9">
        <Link to="/" className="mb-7 inline-flex items-center gap-2 text-sm font-extrabold text-[#101e35]">
          <img className="h-11 w-14 object-contain" src="/brand/cbr-logo-transparent.png" alt="" /> CBR Construction
        </Link>
        {done ? <div role="status" className="text-center">
          <CheckCircle2 className="mx-auto text-green-600" size={48}/>
          <h1 className="mt-4 text-2xl font-extrabold text-[#101e35]">You're on the team!</h1>
          <p className="mt-2 text-sm leading-6 text-slate-600">Your invitation was accepted. Your new company workspace is ready.</p>
          <Link to="/app/team" className="mt-6 inline-flex items-center gap-2 rounded-xl bg-[#c80e1b] px-5 py-3 font-bold text-white">Go to workspace <ArrowRight size={18}/></Link>
        </div> : <>
          <div className="mb-5 flex h-12 w-12 items-center justify-center rounded-xl bg-blue-50 text-[#093a8d]"><Building2 size={25}/></div>
          <h1 className="text-2xl font-extrabold text-[#101e35]">Join your company</h1>
          {!token ? <p role="alert" className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">This invitation link is missing its token. Ask the company owner to send a new invitation.</p> : preview.isPending ? <p className="mt-4 text-sm text-slate-600">Checking the invitation...</p> : preview.isError ? <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{getApiError(preview.error)}</p> : invite && <>
            <div className="mt-5 space-y-2 rounded-xl border border-blue-100 bg-blue-50 p-4 text-sm">
              <p className="flex items-center gap-2 text-[#093a8d]"><Building2 size={17}/><strong>{invite.company_name}</strong></p>
              <p className="flex items-center gap-2 text-slate-700"><Mail size={16}/>{invite.email}</p>
              <p className="flex items-center gap-2 text-slate-700"><ShieldCheck size={16}/>{roleLabels[invite.role]}</p>
              <p className="text-xs text-slate-500">Expires {new Date(invite.expires_at).toLocaleDateString()}</p>
            </div>
            {existingUser && !emailMatches ? <div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm leading-6 text-amber-900">
              You're signed in as <strong>{existingUser.email}</strong>, but this invitation is for <strong>{invite.email}</strong>. Sign out, then sign in with the invited email to accept it. Do not create another company account.
            </div> : <form className="mt-5 space-y-4" onSubmit={(e) => void accept(e)}>
              {existingUser ? <p className="rounded-xl bg-green-50 p-3 text-sm leading-6 text-green-800">Signed in as <strong>{existingUser.email}</strong>. Accept to join this company.</p> : <>
                <p className="text-sm text-slate-600">New here? Set up your employee account below. If you already have an account with this email, sign in instead.</p>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block text-xs font-semibold text-slate-700">First name<input autoComplete="given-name" value={firstName} onChange={(e) => setFirstName(e.target.value)} required maxLength={150} className="mt-2 h-11 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-[#093a8d]" /></label>
                  <label className="block text-xs font-semibold text-slate-700">Last name<input autoComplete="family-name" value={lastName} onChange={(e) => setLastName(e.target.value)} required maxLength={150} className="mt-2 h-11 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-[#093a8d]" /></label>
                </div>
                <label className="block text-xs font-semibold text-slate-700">Password<input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={10} className="mt-2 h-11 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-[#093a8d]" /></label>
                <label className="block text-xs font-semibold text-slate-700">Confirm password<input type="password" autoComplete="new-password" value={confirmPassword} onChange={(e) => setConfirmPassword(e.target.value)} required minLength={10} className="mt-2 h-11 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-[#093a8d]" /></label>
              </>}
              {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
              <button type="submit" disabled={busy} className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#c80e1b] font-bold text-white hover:bg-[#a70e18] disabled:opacity-60"><LockKeyhole size={17}/>{busy ? "Accepting..." : "Accept invitation"}</button>
            </form>}
            {!existingUser && <button type="button" onClick={signInToAccept} className="mt-5 w-full text-center text-sm font-semibold text-[#093a8d] hover:underline">I already have a CBR account — sign in</button>}
            {existingUser && !emailMatches && <button type="button" disabled={busy} onClick={() => void changeAccount()} className="mt-4 w-full rounded-xl bg-[#093a8d] px-4 py-3 text-sm font-bold text-white disabled:opacity-60">Sign out and switch account</button>}
            {existingUser && !emailMatches && error && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          </>}
        </>}
      </div>
    </div>
  </main>;
}
