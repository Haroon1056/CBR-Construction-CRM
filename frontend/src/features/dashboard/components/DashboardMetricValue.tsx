import {
  DEFAULT_DASHBOARD_PERIOD,
  getCurrentDashboardMetric,
  type DashboardMetricKey,
  type DashboardPeriod,
  useDashboardOverview,
} from "../dashboardApi";
import { formatDashboardMetric } from "../dashboardMetricFormat";

type Props = {
  metricKey: DashboardMetricKey;
  organizationId?: string;
  period?: DashboardPeriod;
};

// Module 1C: opt-in data binding for the approved KPI card values.
// Installed but intentionally not mounted until the owning business modules
// are available. No changes to FoundationDashboard or App.tsx in this milestone.
export default function DashboardMetricValue({
  metricKey,
  organizationId,
  period = DEFAULT_DASHBOARD_PERIOD,
}: Props) {
  const { data, isPending, isError } = useDashboardOverview(organizationId, period);
  const metric = getCurrentDashboardMetric(data, organizationId, period, metricKey);
  let text = "Loading";
  if (isError) text = "Unavailable";
  else if (!organizationId) text = "Select workspace";
  else if (!isPending && metric) text = formatDashboardMetric(metric);

  return <span
    data-dashboard-metric={metricKey}
    data-metric-status={metric?.status ?? (isError ? "unavailable" : "loading")}
    aria-label={`${metricKey.replaceAll("_", " ")}: ${text}`}
    title={metric?.time_basis === "period"
      ? `Filtered by last ${data?.filters.days ?? 7} days`
      : "Current total, independent of reporting period"}
  >{text}</span>;
}
