import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock3, MailPlus, RefreshCw, ShieldCheck, UsersRound, X } from "lucide-react";
import { getApiError } from "../../../lib/api";
import {
  inviteEmployee, listInvitations, listMembers, revokeInvitation, updateMemberRole, setMemberActive,
  roleLabels, type TeamInvitation, type TeamMember,
} from "../teamApi";

type InviteRole = Exclude<TeamMember["role"], "owner">;
const allInviteRoles: InviteRole[] = [
  "admin", "sales_manager", "sales_rep", "inspector", "project_manager", "crew", "accountant",
];
const friendlyDate = (date: string) => new Date(date).toLocaleDateString(undefined, {
  year: "numeric", month: "short", day: "numeric",
});

function InviteDialog({ role, organizationId, onClose, onDone }: {
  role: string;
  organizationId: string;
  onClose: () => void;
  onDone: () => Promise<void>;
}) {
  const [email, setEmail] = useState("");
  const [selectedRole, setSelectedRole] = useState<InviteRole>("crew");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const roles = role === "owner" ? allInviteRoles : allInviteRoles.filter((r) => r !== "admin");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await inviteEmployee(organizationId, { email: email.trim(), role: selectedRole });
      await onDone();
      onClose();
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-[#061327]/65 p-4" role="presentation" onMouseDown={(e) => {
      if (e.target === e.currentTarget && !busy) onClose();
    }}>
      <section role="dialog" aria-modal="true" aria-labelledby="cbr-invite-heading" className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-2xl sm:p-8">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="cbr-invite-heading" className="text-xl font-extrabold text-[#101e35]">Invite a team member</h2>
            <p className="mt-2 text-sm text-slate-500">An invitation link valid for seven days will be sent by email.</p>
          </div>
          <button type="button" className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" aria-label="Close invitation form" onClick={onClose} disabled={busy}><X size={20}/></button>
        </div>
        <form className="mt-6 space-y-5" onSubmit={(e) => void submit(e)}>
          <label className="block space-y-2 text-sm font-semibold text-slate-700">
            <span>Employee email</span>
            <input type="email" autoComplete="email" required maxLength={254} value={email}
              onChange={(e) => setEmail(e.target.value)} placeholder="employee@company.com"
              className="h-12 w-full rounded-xl border border-slate-200 px-4 font-normal outline-none focus:border-[#093a8d]" />
          </label>
          <label className="block space-y-2 text-sm font-semibold text-slate-700">
            <span>Assigned role</span>
            <select value={selectedRole} onChange={(e) => setSelectedRole(e.target.value as InviteRole)}
              className="h-12 w-full rounded-xl border border-slate-200 bg-white px-4 font-normal outline-none focus:border-[#093a8d]">
              {roles.map((item) => <option key={item} value={item}>{roleLabels[item]}</option>)}
            </select>
          </label>
          <p className="rounded-lg bg-blue-50 p-3 text-xs leading-5 text-[#173d77]">The invited person will only receive access to the selected company after accepting the invitation.</p>
          {error && <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</p>}
          <div className="flex justify-end gap-3">
            <button type="button" onClick={onClose} disabled={busy} className="rounded-xl border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700">Cancel</button>
            <button disabled={busy} className="rounded-xl bg-[#c80e1b] px-5 py-3 text-sm font-bold text-white disabled:opacity-60">{busy ? "Sending..." : "Send invitation"}</button>
          </div>
        </form>
      </section>
    </div>
  );
}

function MemberTable({ members, managerRole, busyId, onRoleChange, onStatusChange }: {
  members: TeamMember[];
  managerRole: string;
  busyId: string | null;
  onRoleChange: (memberId: string, role: TeamMember["role"]) => void;
  onStatusChange: (memberId: string, active: boolean) => void;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-left text-sm">
        <thead className="bg-[#f6f8fb] text-xs font-semibold uppercase tracking-wide text-slate-500"><tr>
          <th scope="col" className="px-5 py-3">Team member</th>
          <th scope="col" className="px-5 py-3">Role</th>
          <th scope="col" className="px-5 py-3">Status</th>
          <th scope="col" className="px-5 py-3 text-right">Access</th>
        </tr></thead>
        <tbody className="divide-y divide-slate-100">
          {members.map((member) => {
            const name = `${member.first_name} ${member.last_name}`.trim() || member.email;
            const mayEdit = member.role !== "owner" && (managerRole === "owner" || member.role !== "admin");
            const choices = allInviteRoles.filter((candidate) => managerRole === "owner" || candidate !== "admin");
            const isBusy = busyId === member.id;
            return <tr key={member.id}>
              <td className="px-5 py-4"><div className="flex min-w-[190px] items-center gap-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-100 font-bold text-[#093a8d]">{name.slice(0, 1).toUpperCase()}</span>
                <div className="min-w-0"><strong className="block font-semibold text-[#101e35]">{name}</strong><span className="block text-xs text-slate-500">{member.email}</span></div>
              </div></td>
              <td className="px-5 py-4 text-slate-700">
                {mayEdit && member.is_active ? (
                  <label className="block"><span className="sr-only">Role for {name}</span>
                    <select aria-label={`Role for ${name}`} className="h-9 rounded-lg border border-slate-200 bg-white px-2 text-xs font-semibold text-[#093a8d] disabled:opacity-60"
                      value={member.role} disabled={busyId !== null} onChange={(event) => onRoleChange(member.id, event.target.value as TeamMember["role"])}>
                      {choices.map((option) => <option key={option} value={option}>{roleLabels[option]}</option>)}
                    </select>
                  </label>
                ) : <span className="text-sm font-medium">{roleLabels[member.role]}</span>}
              </td>
              <td className="px-5 py-4"><span className={`rounded-full px-2.5 py-1 text-xs font-bold ${member.is_active ? "bg-emerald-50 text-emerald-700" : "bg-slate-100 text-slate-500"}`}>{member.is_active ? "Active" : "Inactive"}</span></td>
              <td className="px-5 py-4 text-right">
                {mayEdit ? (
                  <button type="button" disabled={busyId !== null} onClick={() => onStatusChange(member.id, !member.is_active)}
                    className={`rounded-lg border px-3 py-2 text-xs font-bold disabled:opacity-50 ${member.is_active ? "border-red-200 text-[#c80e1b] hover:bg-red-50" : "border-blue-200 text-[#093a8d] hover:bg-blue-50"}`}>
                    {isBusy ? "Saving..." : member.is_active ? "Deactivate" : "Reactivate"}
                  </button>
                ) : <span className="text-xs text-slate-400">Protected</span>}
              </td>
            </tr>;
          })}
        </tbody>
      </table>
      {members.length === 0 && <p className="p-8 text-center text-sm text-slate-500">No team members in this company yet.</p>}
    </div>
  );
}

function InvitationTable({ invitations, onRevoke, busyId }: {
  invitations: TeamInvitation[];
  onRevoke: (id: string) => void;
  busyId: string | null;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full text-left text-sm">
        <thead className="bg-[#f6f8fb] text-xs font-semibold uppercase tracking-wide text-slate-500"><tr>
          <th scope="col" className="px-5 py-3">Email</th><th scope="col" className="px-5 py-3">Role</th><th scope="col" className="px-5 py-3">Status</th><th scope="col" className="px-5 py-3">Expires</th><th scope="col" className="px-5 py-3 text-right">Action</th>
        </tr></thead>
        <tbody className="divide-y divide-slate-100">
          {invitations.map((invitation) => <tr key={invitation.id}>
            <td className="px-5 py-4 font-semibold text-[#101e35]">{invitation.email}</td>
            <td className="px-5 py-4 text-slate-700">{roleLabels[invitation.role]}</td>
            <td className="px-5 py-4"><span className={`rounded-full px-2.5 py-1 text-xs font-semibold capitalize ${invitation.status === "pending" ? "bg-amber-50 text-amber-700" : invitation.status === "accepted" ? "bg-green-50 text-green-700" : "bg-slate-100 text-slate-500"}`}>{invitation.status}</span></td>
            <td className="px-5 py-4 text-slate-600">{friendlyDate(invitation.expires_at)}</td>
            <td className="px-5 py-4 text-right">{invitation.status === "pending" ? <button type="button" disabled={busyId === invitation.id} onClick={() => onRevoke(invitation.id)} className="font-semibold text-[#c80e1b] hover:underline disabled:opacity-60">{busyId === invitation.id ? "Revoking..." : "Revoke"}</button> : <span className="text-xs text-slate-400">—</span>}</td>
          </tr>)}
        </tbody>
      </table>
      {invitations.length === 0 && <p className="p-8 text-center text-sm text-slate-500">No invitations have been sent for this company.</p>}
    </div>
  );
}

export default function TeamManagementPage({ organizationId, organizationName, role }: {
  organizationId?: string;
  organizationName?: string;
  role?: string;
}) {
  const queryClient = useQueryClient();
  const [inviteOpen, setInviteOpen] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const canManage = role === "owner" || role === "admin";
  const members = useQuery({
    queryKey: ["team", organizationId, "members"], queryFn: () => listMembers(organizationId!),
    enabled: !!organizationId && canManage, retry: false,
  });
  const invitations = useQuery({
    queryKey: ["team", organizationId, "invitations"], queryFn: () => listInvitations(organizationId!),
    enabled: !!organizationId && canManage, retry: false,
  });

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: ["team", organizationId] });
  }

  async function revoke(id: string) {
    if (!organizationId) { setError("Select an active company workspace."); return; }
    if (!window.confirm("Revoke this invitation? The person will no longer be able to use its link.")) return;
    setBusyId(id);
    setError("");
    setNotice("");
    try {
      await revokeInvitation(organizationId, id);
      await refresh();
      setNotice("Invitation revoked.");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusyId(null);
    }
  }

  async function changeRole(memberId: string, newRole: TeamMember["role"]) {
    if (!organizationId) { setError("Select an active company workspace."); return; }
    const member = members.data?.find((item) => item.id === memberId);
    if (!member || member.role === newRole) return;
    if (!window.confirm(`Change ${member.email}'s role to ${roleLabels[newRole]}?`)) return;
    setBusyId(memberId);
    setError("");
    setNotice("");
    try {
      await updateMemberRole(organizationId, memberId, newRole);
      await refresh();
      setNotice("Member role updated.");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusyId(null);
    }
  }

  async function changeAccess(memberId: string, active: boolean) {
    if (!organizationId) { setError("Select an active company workspace."); return; }
    const member = members.data?.find((item) => item.id === memberId);
    if (!member) return;
    if (!window.confirm(`${active ? "Reactivate" : "Deactivate"} access to ${organizationName || "this company"} for ${member.email}?`)) return;
    setBusyId(memberId);
    setError("");
    setNotice("");
    try {
      await setMemberActive(organizationId, memberId, active);
      await refresh();
      setNotice(active ? "Member reactivated." : "Company access deactivated.");
    } catch (err) {
      setError(getApiError(err));
    } finally {
      setBusyId(null);
    }
  }

  if (!organizationId) return <p className="rounded-xl bg-white p-6 text-slate-700">You do not have an active company workspace.</p>;
  if (!canManage) return <div className="rounded-2xl border border-slate-200 bg-white p-8"><ShieldCheck className="text-[#093a8d]" size={29}/><h1 className="mt-3 text-xl font-bold text-[#101e35]">Team management</h1><p className="mt-2 text-sm text-slate-600">Only company owners and administrators can view team records and send invitations.</p></div>;

  return <section className="mx-auto w-full max-w-[1440px] space-y-5 pb-10">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div><p className="mb-1 text-xs font-bold uppercase tracking-[.16em] text-[#093a8d]">People & access</p><h1 className="text-2xl font-extrabold tracking-tight text-[#101e35]">Team Management</h1><p className="mt-1 text-sm text-slate-500">Manage invitations for {organizationName || "your selected company"}.</p></div>
      <div className="flex gap-2"><button type="button" onClick={() => void refresh()} aria-label="Refresh team records" className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm font-semibold text-[#093a8d] hover:bg-blue-50"><RefreshCw size={16}/> Refresh</button>
        <button type="button" onClick={() => setInviteOpen(true)} className="inline-flex items-center gap-2 rounded-xl bg-[#c80e1b] px-5 py-3 text-sm font-bold text-white hover:bg-[#a70e18]"><MailPlus size={18}/> Invite Employee</button></div>
    </div>
    {notice && <div role="status" className="flex items-center gap-2 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-800"><CheckCircle2 size={18}/>{notice}</div>}
    {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
    <div className="grid gap-4 sm:grid-cols-3">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><UsersRound className="text-[#093a8d]" size={21}/><p className="mt-3 text-2xl font-extrabold text-[#101e35]">{members.data?.length ?? "—"}</p><p className="mt-1 text-xs font-medium text-slate-500">Total members</p></div>
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><ShieldCheck className="text-[#093a8d]" size={21}/><p className="mt-3 text-2xl font-extrabold text-[#101e35]">{members.data?.filter((m) => m.is_active).length ?? "—"}</p><p className="mt-1 text-xs font-medium text-slate-500">Active members</p></div>
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"><Clock3 className="text-[#c80e1b]" size={21}/><p className="mt-3 text-2xl font-extrabold text-[#101e35]">{invitations.data?.filter((i) => i.status === "pending").length ?? "—"}</p><p className="mt-1 text-xs font-medium text-slate-500">Pending invitations</p></div>
    </div>
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-100 px-5 py-4"><h2 className="font-extrabold text-[#101e35]">Company members</h2><p className="mt-1 text-xs text-slate-500">Manage role and company access. Owner access is protected; global user accounts are not disabled.</p></div>
      {members.isPending ? <p className="p-7 text-sm text-slate-500">Loading team members...</p> : members.isError ? <p role="alert" className="p-7 text-sm text-red-700">{getApiError(members.error)}</p> : <MemberTable members={members.data ?? []} managerRole={role ?? ""} busyId={busyId} onRoleChange={(id, value) => void changeRole(id, value)} onStatusChange={(id, value) => void changeAccess(id, value)}/>}
    </div>
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-100 px-5 py-4"><h2 className="font-extrabold text-[#101e35]">Invitations</h2><p className="mt-1 text-xs text-slate-500">Recent invitations (up to 100), including pending and revoked links.</p></div>
      {invitations.isPending ? <p className="p-7 text-sm text-slate-500">Loading invitations...</p> : invitations.isError ? <p role="alert" className="p-7 text-sm text-red-700">{getApiError(invitations.error)}</p> : <InvitationTable invitations={invitations.data ?? []} onRevoke={(id) => void revoke(id)} busyId={busyId}/>}
    </div>
    {inviteOpen && <InviteDialog organizationId={organizationId} role={role ?? ""} onClose={() => setInviteOpen(false)} onDone={async () => { await refresh(); setNotice("Invitation sent. Check the Django console while local email delivery is enabled."); }}/>}
  </section>;
}
