import "../dashboard-filters.css";
import { RefreshCw } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import {
  dashboardOverviewQueryKey,
  type DashboardPeriod,
} from "../dashboardApi";

type Props = {
  value: DashboardPeriod;
  onChange: (period: DashboardPeriod) => void;
  organizationId?: string;
};

export default function DashboardPeriodFilter({ value, onChange, organizationId }: Props) {
  const queryClient = useQueryClient();

  return <div className="cbr-dash-period-controls">
    <label className="cbr-dash-period-label" htmlFor="cbr-dashboard-period">Period</label>
    <select
      id="cbr-dashboard-period"
      className="cbr-dash-period-select"
      value={value}
      title="Reporting period. Currently filters access activity; business metrics will follow as their modules launch."
      onChange={event => onChange(event.target.value as DashboardPeriod)}
    >
      <option value="7d">Last 7 days</option>
      <option value="30d">Last 30 days</option>
      <option value="90d">Last 90 days</option>
    </select>
    <button
      type="button"
      className="cbr-dash-refresh"
      title="Refresh live dashboard data"
      aria-label="Refresh live dashboard data"
      disabled={!organizationId}
      onClick={() => {
        void queryClient.invalidateQueries({
          queryKey: dashboardOverviewQueryKey(organizationId, value), exact: true,
        });
      }}
    >
      <RefreshCw size={14}/>
    </button>
  </div>;
}
