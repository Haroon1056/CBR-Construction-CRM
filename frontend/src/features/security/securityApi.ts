import { api } from "../../lib/api";

/** Only owner/admin users in the requested active organization may read this endpoint. */
export type SecurityAction =
  | "membership.role_changed"
  | "membership.deactivated"
  | "membership.reactivated";

export interface SecurityActor {
  id: string;
  email: string;
}

export interface SecurityAuditEvent {
  id: string;
  action: SecurityAction | (string & {});
  actor: SecurityActor | null;
  target_user: SecurityActor | null;
  target_membership_id: string;
  changes: Record<string, unknown>;
  created_at: string;
}

export async function listSecurityActivity(organizationId: string): Promise<SecurityAuditEvent[]> {
  const response = await api.get<{ events: SecurityAuditEvent[] }>(
    "/auth/team/audit/",
    { headers: { "X-Organization-ID": organizationId } },
  );
  return response.data.events;
}
