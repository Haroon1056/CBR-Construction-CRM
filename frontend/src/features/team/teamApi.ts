import { api } from "../../lib/api";

type Role =
  | "owner" | "admin" | "sales_manager" | "sales_rep"
  | "inspector" | "project_manager" | "crew" | "accountant";

export type TeamMember = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  role: Role;
  is_active: boolean;
};

export type TeamInvitation = {
  id: string;
  email: string;
  role: Role;
  status: "pending" | "accepted" | "expired" | "revoked";
  created_at: string;
  expires_at: string;
};

export type Workspace = { id: string; name: string; role: Role };
export type InvitationPreview = {
  company_name: string;
  email: string;
  role: Role;
  expires_at: string;
};

export const roleLabels: Record<Role, string> = {
  owner: "Owner",
  admin: "Administrator",
  sales_manager: "Sales Manager",
  sales_rep: "Sales Representative",
  inspector: "Roof Inspector",
  project_manager: "Project Manager",
  crew: "Crew Member",
  accountant: "Accountant",
};

export async function listWorkspaces(): Promise<Workspace[]> {
  const res = await api.get<{ workspaces: Workspace[] }>("/auth/team/workspaces/");
  return res.data.workspaces;
}

export async function listMembers(organizationId: string): Promise<TeamMember[]> {
  const res = await api.get<{ members: TeamMember[] }>("/auth/team/members/", { headers: { "X-Organization-ID": organizationId } });
  return res.data.members;
}

export async function listInvitations(organizationId: string): Promise<TeamInvitation[]> {
  const res = await api.get<{ invitations: TeamInvitation[] }>("/auth/team/invitations/", { headers: { "X-Organization-ID": organizationId } });
  return res.data.invitations;
}

async function csrf() {
  await api.get("/auth/csrf/");
}

export async function inviteEmployee(organizationId: string, payload: { email: string; role: Role }): Promise<TeamInvitation> {
  await csrf();
  const res = await api.post<{ invitation: TeamInvitation }>("/auth/team/invitations/", payload, { headers: { "X-Organization-ID": organizationId } });
  return res.data.invitation;
}

export async function revokeInvitation(organizationId: string, inviteId: string): Promise<void> {
  await csrf();
  await api.post(`/auth/team/invitations/${encodeURIComponent(inviteId)}/revoke/`, {}, { headers: { "X-Organization-ID": organizationId } });
}

export async function previewInvitation(token: string): Promise<InvitationPreview> {
  await csrf();
  const res = await api.post<{ invitation: InvitationPreview }>(
    "/auth/team/invitations/preview/", { token },
  );
  return res.data.invitation;
}

export type AcceptInviteInput = {
  token: string;
  first_name?: string;
  last_name?: string;
  password?: string;
  confirm_password?: string;
};

export async function acceptInvitation(payload: AcceptInviteInput) {
  await csrf();
  const res = await api.post<{
    detail: string;
    organization: Workspace;
  }>("/auth/team/invitations/accept/", payload);
  return res.data;
}

/** Module 0.6C: all membership mutations are scoped to the selected workspace. */
export async function updateMemberRole(
  organizationId: string,
  membershipId: string,
  role: TeamMember["role"],
): Promise<TeamMember> {
  await csrf();
  const response = await api.patch<{ member: TeamMember }>(
    `/auth/team/members/${encodeURIComponent(membershipId)}/role/`,
    { role },
    { headers: { "X-Organization-ID": organizationId } },
  );
  return response.data.member;
}

export async function setMemberActive(
  organizationId: string,
  membershipId: string,
  active: boolean,
): Promise<TeamMember> {
  await csrf();
  const action = active ? "reactivate" : "deactivate";
  const response = await api.post<{ member: TeamMember }>(
    `/auth/team/members/${encodeURIComponent(membershipId)}/${action}/`,
    {},
    { headers: { "X-Organization-ID": organizationId } },
  );
  return response.data.member;
}
