import "../dashboard-readiness.css";
import { Link } from "react-router-dom";
import { ArrowRight, MailCheck, RefreshCw, ShieldCheck, UsersRound } from "lucide-react";
import { getApiError } from "../../../lib/api";
import {
  DEFAULT_DASHBOARD_PERIOD,
  type DashboardPeriod,
  useDashboardOverview,
} from "../dashboardApi";

type Props = {
  organizationId?: string;
  period?: DashboardPeriod;
};

export default function DashboardReadinessPanel({
  organizationId,
  period = DEFAULT_DASHBOARD_PERIOD,
}: Props) {
  const query = useDashboardOverview(organizationId, period);

  if (!organizationId) {
    return <div className="cbr-real-setup" role="status">
      <p className="cbr-dash-status">Select a company in the header to view its dashboard.</p>
    </div>;
  }

  if (query.isPending) {
    return <div className="cbr-real-setup" role="status">
      <p className="cbr-dash-status">Loading your company's live information…</p>
    </div>;
  }

  if (query.isError) {
    return <div className="cbr-real-setup" role="alert">
      <p className="cbr-dash-status">{getApiError(query.error)}</p>
      <button type="button" className="cbr-dash-retry" onClick={() => void query.refetch()}>
        <RefreshCw size={13}/> Retry
      </button>
    </div>;
  }

  const overview = query.data;
  // Never render stale tenant or reporting-period data during a switch.
  if (
    overview.organization.id !== organizationId ||
    overview.filters.period !== period
  ) {
    return <div className="cbr-real-setup" role="status">
      <p className="cbr-dash-status">Updating the selected workspace and period…</p>
    </div>;
  }

  return <div className="cbr-real-setup" aria-label="Live workspace information">
    <div><ShieldCheck size={17}/>
      <span>Workspace: {overview.organization.name}</span>
      <strong>Active</strong>
    </div>
    {overview.team.can_manage ? (
      <>
        <div><UsersRound size={17}/><span>Active team members</span>
          <strong>{overview.team.active_members}</strong>
        </div>
        <div><MailCheck size={17}/><span>Pending invitations</span>
          <strong>{overview.team.pending_invitations}</strong>
        </div>
        <div><ShieldCheck size={17}/>
          <span>Access changes ({overview.filters.days} days)</span>
          <strong>{overview.team.security_events_in_period}</strong>
        </div>
        <Link to="/app/team">Manage team <ArrowRight size={14}/></Link>
      </>
    ) : (
      <>
        <div><UsersRound size={17}/><span>Your role</span>
          <strong>{overview.viewer.role.replaceAll("_", " ")}</strong>
        </div>
        <div><MailCheck size={17}/><span>Email verification</span>
          <strong>{overview.viewer.email_verified ? "Verified" : "Pending"}</strong>
        </div>
        <Link to="/app/settings">Account settings <ArrowRight size={14}/></Link>
      </>
    )}
  </div>;
}
