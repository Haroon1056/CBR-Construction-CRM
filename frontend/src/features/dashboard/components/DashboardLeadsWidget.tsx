import { Link } from "react-router-dom";
import { useDashboardOverview, type DashboardOverview, type DashboardPeriod } from "../dashboardApi";
import "../dashboard-leads-live.css";

type Insight = {
  status: "ready" | "restricted" | "unavailable";
  total_active?: number;
  created_in_period?: number;
  status_counts?: Record<string, number>;
  source_counts?: Record<string, number>;
  created_trend?: { label: string; end: string; count: number }[];
  recent_leads?: {
    id: string; first_name: string; last_name: string; property_city: string;
    status: string; service_needed: string; created_at: string;
  }[];
};
type Data = DashboardOverview & { leads_insights?: Insight };
type Props = { kind: "trend" | "sources" | "recent"; organizationId?: string; period: DashboardPeriod };

const sourceNames: Record<string, string> = {
  google_ads: "Google Ads", website: "Website", referral: "Referral", facebook: "Facebook",
  phone: "Phone", walk_in: "Walk In", other: "Other",
};
const statusNames: Record<string, string> = {
  new: "New", contacted: "Contacted", inspection_scheduled: "Inspection Scheduled",
  inspection_completed: "Inspection Completed", estimate_sent: "Estimate Sent",
  negotiation: "Negotiation", won: "Won", lost: "Lost",
};
const serviceNames: Record<string, string> = {
  roof_replacement: "Roof Replacement", roof_repair: "Roof Repair", leak_repair: "Leak Repair",
  roof_inspection: "Roof Inspection", gutter_installation: "Gutter Installation",
  storm_damage: "Storm Damage", other: "Other",
};
function number(value: number): string { return value.toLocaleString("en-US"); }

function Empty({ message }: { message: string }) {
  return <div className="cbr-ld-zero">{message}</div>;
}

export default function DashboardLeadsWidget({ kind, organizationId, period }: Props) {
  const query = useDashboardOverview(organizationId, period);
  const data = query.data as Data | undefined;
  if (!organizationId) return <Empty message="Select a company" />;
  if (query.isPending) return <Empty message="Loading lead insights…" />;
  if (query.isError) return <Empty message="Lead insights unavailable" />;
  // Never reuse another tenant's cached data after workspace switches.
  if (!data || data.organization.id !== organizationId || data.filters.period !== period) {
    return <Empty message="Updating workspace…" />;
  }
  const insights = data.leads_insights;
  if (!insights || insights.status === "unavailable") return <Empty message="Lead insights unavailable" />;
  if (insights.status === "restricted") return <Empty message="Available to company owners and administrators" />;
  if (insights.status !== "ready") return <Empty message="Lead insights unavailable" />;

  if (kind === "trend") {
    const trend = insights.created_trend ?? [];
    const max = Math.max(1, ...trend.map(x => x.count));
    return <div className="cbr-ld-trend">
      <div className="cbr-ld-summary"><strong>{number(insights.created_in_period ?? 0)}</strong>
        <span>leads created · last {data.filters.days} days</span>
        <small>{number(insights.total_active ?? 0)} active leads overall</small>
      </div>
      <div className="cbr-ld-bars" role="img" aria-label={`Lead creation over the last ${data.filters.days} days: ${trend.map(x => `${x.label}: ${x.count}`).join(", ")}`}>
        {trend.map((item, idx) => <div className="cbr-ld-bar-slot" key={`${item.label}-${idx}`} title={`${item.label} – ${item.end}: ${item.count} leads`}>
          <div className="cbr-ld-bar-track"><i style={{ height: `${(item.count / max) * 100}%` }} /></div>
          <small>{item.label}</small>
        </div>)}
      </div>
    </div>;
  }
  if (kind === "sources") {
    const palette = ["#2d7bf4", "#12ad83", "#f5a623", "#ed4d68", "#8659ee", "#91a5bf", "#16a8c8"];
    const items = Object.entries(insights.source_counts ?? {})
      .filter(([, value]) => Number.isFinite(value) && value > 0)
      .sort((a, b) => b[1] - a[1]);
    const total = items.reduce((sum, [, count]) => sum + count, 0);
    if (total === 0) return <Empty message={`No leads created in the last ${data.filters.days} days`} />;

    let cursor = 0;
    const segments = items.map(([source, count], index) => {
      const start = cursor;
      cursor += count / total * 100;
      return { source, count, color: palette[index % palette.length], start, end: cursor };
    });
    const gradient = `conic-gradient(${segments.map(s => `${s.color} ${s.start.toFixed(3)}% ${s.end.toFixed(3)}%`).join(", ")})`;
    const description = `Leads created in the last ${data.filters.days} days: ${segments.map(s => `${sourceNames[s.source] ?? s.source} ${s.count}`).join(", ")}`;

    return <div className="cbr-ld-source-donut-layout">
      <div className="cbr-ld-donut-wrap">
        <div className="cbr-ld-donut" style={{ background: gradient }} role="img" aria-label={description}>
          <div className="cbr-ld-donut-hole" aria-hidden="true">
            <strong>{number(total)}</strong><span>Leads</span>
          </div>
        </div>
        <small>Last {data.filters.days} days</small>
      </div>
      <div className="cbr-ld-donut-legend" aria-label="Lead sources">
        {segments.map(({ source, count, color }) => (
          <div className="cbr-ld-donut-legend-row" key={source}>
            <i style={{ backgroundColor: color }} aria-hidden="true"/>
            <span title={sourceNames[source] ?? source}>{sourceNames[source] ?? source.replaceAll("_", " ")}</span>
            <strong>{number(count)}</strong>
            <small>{Math.round(count / total * 100)}%</small>
          </div>
        ))}
      </div>
    </div>;
  }
  const recent = insights.recent_leads ?? [];
  if (!recent.length) return <Empty message="No active leads yet" />;
  return <div className="cbr-ld-recent">
    <div className="cbr-ld-recent-header"><span>Lead</span><span>Location</span><span>Service</span><span>Status</span><span>Date</span></div>
    {recent.map((lead) => <div className="cbr-ld-recent-row" key={lead.id}>
      <Link className="cbr-ld-lead-link" to={`/app/leads?lead=${lead.id}`} title={`Open ${lead.first_name} ${lead.last_name}`}>{lead.first_name} {lead.last_name}</Link>{/* module3c1 */}
      <span title={lead.property_city}>{lead.property_city}</span>
      <span title={serviceNames[lead.service_needed] ?? lead.service_needed}>{serviceNames[lead.service_needed] ?? lead.service_needed}</span>
      <span title={statusNames[lead.status] ?? lead.status}>{statusNames[lead.status] ?? lead.status}</span>
      <span>{new Date(lead.created_at).toLocaleDateString(undefined, {month:"short",day:"numeric"})}</span>
    </div>)}
    <Link to="/app/leads" className="cbr-ld-view-all">View all leads →</Link>
  </div>;
}
