import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import {
  DEFAULT_DASHBOARD_PERIOD,
  type DashboardPeriod,
  useDashboardOverview,
} from "../dashboardApi";

type Props = { organizationId?: string; period?: DashboardPeriod };

export default function DashboardWorkspaceAction({
  organizationId,
  period = DEFAULT_DASHBOARD_PERIOD,
}: Props) {
  const query = useDashboardOverview(organizationId, period);
  let label = "Workspace Settings";
  if (
    organizationId && query.data &&
    query.data.organization.id === organizationId &&
    query.data.filters.period === period
  ) {
    const { viewer } = query.data;
    const managesWorkspace = viewer.role === "owner" || viewer.role === "admin";
    if (!viewer.email_verified) label = "Verify Your Email";
    else if (managesWorkspace && !viewer.company_contact_ready) label = "Finish Company Setup";
    else if (managesWorkspace) label = "Manage Workspace";
    else label = "My Settings";
  }

  // Fallback deliberately avoids claiming setup is incomplete during loading
  // and errors. This existing route stays the only source for actual settings.
  return <Link to="/app/settings" className="cbr-dashboard-cta">
    <span>{label}</span><ArrowRight size={14}/>
  </Link>;
}
