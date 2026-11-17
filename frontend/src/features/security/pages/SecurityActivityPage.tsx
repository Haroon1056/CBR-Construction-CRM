import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight, CheckCircle2, Clock3, LockKeyhole, RefreshCw,
  ShieldAlert, ShieldCheck, UserCheck, UserRoundX, UsersRound,
} from "lucide-react";
import { getApiError } from "../../../lib/api";
import {
  listSecurityActivity,
  type SecurityAction,
  type SecurityAuditEvent,
} from "../securityApi";

type Filter = "all" | SecurityAction;

const ACTIONS: { key: Filter; label: string }[] = [
  { key: "all", label: "All activity" },
  { key: "membership.role_changed", label: "Role changes" },
  { key: "membership.deactivated", label: "Deactivations" },
  { key: "membership.reactivated", label: "Reactivations" },
];

const ACTION_DESCRIPTIONS: Record<SecurityAction, string> = {
  "membership.role_changed": "Role changed",
  "membership.deactivated": "Company access deactivated",
  "membership.reactivated": "Company access reactivated",
};

const ROLE_NAMES: Record<string, string> = {
  owner: "Owner",
  admin: "Administrator",
  sales_manager: "Sales Manager",
  sales_rep: "Sales Representative",
  inspector: "Roof Inspector",
  project_manager: "Project Manager",
  crew: "Crew Member",
  accountant: "Accountant",
};

function friendlyRole(value: unknown): string {
  if (typeof value !== "string" || !value) return "Unknown";
  return ROLE_NAMES[value] ?? value.replaceAll("_", " ");
}

function friendlyDate(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Date unavailable"
    : date.toLocaleString(undefined, {
      year: "numeric", month: "short", day: "numeric",
      hour: "numeric", minute: "2-digit",
    });
}

function eventDescription(event: SecurityAuditEvent) {
  const changes = event.changes;
  if (event.action === "membership.role_changed") {
    return `${friendlyRole(changes.previous_role)} → ${friendlyRole(changes.new_role)}`;
  }
  if (event.action === "membership.deactivated") {
    return "Membership access disabled for this company";
  }
  if (event.action === "membership.reactivated") {
    return "Membership access restored for this company";
  }
  return "Company membership was updated";
}

function ActivityIcon({ action }: { action: string }) {
  if (action === "membership.deactivated") return <UserRoundX size={17} aria-hidden="true" />;
  if (action === "membership.reactivated") return <UserCheck size={17} aria-hidden="true" />;
  return <UsersRound size={17} aria-hidden="true" />;
}

function ActivityList({ events }: { events: SecurityAuditEvent[] }) {
  if (events.length === 0) {
    return <div className="flex flex-col items-center gap-2 px-6 py-14 text-center">
      <ShieldCheck size={31} className="text-[#093a8d]" aria-hidden="true" />
      <strong className="text-sm text-[#102743]">No matching activity</strong>
      <span className="text-xs text-slate-500">No events match your current filter within the most recent 50 records.</span>
    </div>;
  }

  return <ol className="divide-y divide-slate-100">
    {events.map((event) => (
      <li key={event.id} className="flex items-start gap-4 px-5 py-4 sm:px-7">
        <div className={`mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
          event.action === "membership.deactivated"
            ? "bg-red-50 text-[#c80e1b]"
            : "bg-blue-50 text-[#093a8d]"
        }`}><ActivityIcon action={event.action} /></div>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <h3 className="text-sm font-bold text-[#102743]">
              {ACTION_DESCRIPTIONS[event.action as SecurityAction] ?? event.action}
            </h3>
            <span className="text-xs text-slate-500">{friendlyDate(event.created_at)}</span>
          </div>
          <p className="mt-1 text-[13px] text-slate-600">{eventDescription(event)}</p>
          <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
            <span className="font-semibold text-slate-700">{event.actor?.email || "Former user"}</span>
            <ArrowRight size={12} aria-hidden="true" />
            <span className="font-semibold text-slate-700">{event.target_user?.email || "Former user"}</span>
          </div>
        </div>
      </li>
    ))}
  </ol>;
}

/** Module 0.7C: read-only, organization-scoped security history (latest 50). */
export default function SecurityActivityPage({
  organizationId,
  organizationName,
  role,
}: {
  organizationId?: string;
  organizationName?: string;
  role?: string;
}) {
  const [filter, setFilter] = useState<Filter>("all");
  const queryClient = useQueryClient();
  const canRead = role === "owner" || role === "admin";
  const key = ["security", "audit", organizationId];
  const audit = useQuery({
    queryKey: key,
    queryFn: () => listSecurityActivity(organizationId!),
    enabled: Boolean(organizationId && canRead),
    retry: false,
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  });

  const events = audit.data ?? [];
  const visible = filter === "all" ? events : events.filter((event) => event.action === filter);

  if (!organizationId) return (
    <section className="rounded-2xl border border-slate-200 bg-white p-7 text-slate-700">
      Select an active company workspace to view security activity.
    </section>
  );

  if (!canRead) return (
    <section className="rounded-2xl border border-slate-200 bg-white p-8">
      <LockKeyhole size={27} className="text-[#093a8d]" aria-hidden="true" />
      <h1 className="mt-3 text-xl font-bold text-[#102743]">Security activity</h1>
      <p className="mt-2 text-sm text-slate-600">Only active company owners and administrators can view the audit history.</p>
    </section>
  );

  return <section className="mx-auto w-full max-w-[1440px] space-y-5 pb-10" aria-labelledby="security-heading">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <div className="mb-1 text-xs font-bold uppercase tracking-[.16em] text-[#093a8d]">Access & accountability</div>
        <h1 id="security-heading" className="text-2xl font-extrabold tracking-tight text-[#102743]">Security Activity</h1>
        <p className="mt-1 text-sm text-slate-500">Latest staff-access changes for {organizationName || "the selected company"}.</p>
      </div>
      <button type="button" onClick={() => void queryClient.invalidateQueries({ queryKey: key })}
        disabled={audit.isFetching}
        className="inline-flex min-h-11 items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 text-sm font-semibold text-[#093a8d] hover:bg-blue-50 disabled:opacity-60">
        <RefreshCw size={16} className={audit.isFetching ? "animate-spin" : ""} aria-hidden="true" />
        {audit.isFetching ? "Refreshing…" : "Refresh activity"}
      </button>
    </div>

    <div className="grid gap-4 sm:grid-cols-3">
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <Clock3 size={21} className="text-[#093a8d]" aria-hidden="true" />
        <p className="mt-3 text-2xl font-extrabold text-[#102743]">{!audit.isSuccess ? "—" : events.length}</p>
        <p className="mt-1 text-xs font-medium text-slate-500">Events loaded (up to 50)</p>
      </div>
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <UsersRound size={21} className="text-[#093a8d]" aria-hidden="true" />
        <p className="mt-3 text-2xl font-extrabold text-[#102743]">{!audit.isSuccess ? "—" : events.filter(e => e.action === "membership.role_changed").length}</p>
        <p className="mt-1 text-xs font-medium text-slate-500">Role changes in loaded events</p>
      </div>
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <ShieldAlert size={21} className="text-[#c80e1b]" aria-hidden="true" />
        <p className="mt-3 text-2xl font-extrabold text-[#102743]">{!audit.isSuccess ? "—" : events.filter(e => e.action === "membership.deactivated").length}</p>
        <p className="mt-1 text-xs font-medium text-slate-500">Deactivations in loaded events</p>
      </div>
    </div>

    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 sm:px-7">
        <div>
          <h2 className="font-extrabold text-[#102743]">Staff access history</h2>
          <p className="mt-1 text-xs text-slate-500">Read-only records. Only the latest 50 company events are returned by the API.</p>
        </div>
        <label className="flex items-center gap-2 text-xs font-semibold text-slate-600">
          <span>Show</span>
          <select value={filter} onChange={(event) => setFilter(event.target.value as Filter)}
            className="min-h-10 rounded-lg border border-slate-200 bg-white px-3 text-sm text-[#102743] focus:border-[#093a8d] focus:outline-none">
            {ACTIONS.map((action) => <option key={action.key} value={action.key}>{action.label}</option>)}
          </select>
        </label>
      </div>
      {audit.isPending ? (
        <p className="px-7 py-12 text-sm text-slate-500" role="status">Loading company security activity...</p>
      ) : audit.isError ? (
        <div role="alert" className="flex items-start gap-3 px-7 py-7 text-sm text-red-700">
          <ShieldAlert size={19} className="shrink-0" aria-hidden="true" />
          <div><p className="font-semibold">Unable to load audit records</p><p className="mt-1">{getApiError(audit.error)}</p></div>
        </div>
      ) : (
        <ActivityList events={visible} />
      )}
    </div>
    <p className="flex items-start gap-2 text-xs leading-5 text-slate-500">
      <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-[#093a8d]" aria-hidden="true" />
      This history currently records staff role changes, deactivations, and reactivations. Login and password events are not yet part of this audit feed.
    </p>
  </section>;
}
