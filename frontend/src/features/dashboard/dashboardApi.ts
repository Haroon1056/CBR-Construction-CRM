import { useQuery, type QueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

export const DASHBOARD_PERIODS = ["7d", "30d", "90d"] as const;
export type DashboardPeriod = (typeof DASHBOARD_PERIODS)[number];
export const DEFAULT_DASHBOARD_PERIOD: DashboardPeriod = "7d";

export const DASHBOARD_METRIC_KEYS = [
  "total_leads", "won_deals", "pipeline_value",
  "active_projects", "outstanding_invoices",
] as const;
export type DashboardMetricKey = (typeof DASHBOARD_METRIC_KEYS)[number];

export type BusinessMetric = {
  // Money is an exact decimal STRING, counts are integer numbers.
  value: number | string | null;
  status: "not_implemented" | "ready" | "restricted" | "unavailable";
  module: string;
  unit: "count" | "money";
  time_basis: "snapshot" | "period";
  currency: string | null;
};

export type DashboardOverview = {
  filters: { period: DashboardPeriod; days: number; since: string; until: string };
  organization: { id: string; name: string };
  viewer: {
    role: string;
    email_verified: boolean;
    company_contact_ready: boolean;
  };
  team: {
    can_manage: boolean;
    active_members: number | null;
    pending_invitations: number | null;
    security_events_last_7_days: number | null;
    security_events_in_period: number | null;
  };
  business_metrics: Record<DashboardMetricKey, BusinessMetric>;
};

// Company and period are BOTH part of the cache key: never reuse another
// workspace's aggregate response or another reporting period by accident.
export function dashboardOverviewQueryKey(
  organizationId: string | undefined,
  period: DashboardPeriod,
) {
  return ["dashboard", "overview", organizationId ?? null, period] as const;
}

export async function fetchDashboardOverview(
  organizationId: string,
  period: DashboardPeriod = DEFAULT_DASHBOARD_PERIOD,
): Promise<DashboardOverview> {
  // The server verifies ACTIVE membership regardless of this client header.
  const response = await api.get<DashboardOverview>("/dashboard/overview/", {
    params: { period },
    headers: { "X-Organization-ID": organizationId },
  });
  return response.data;
}

// Both toolbar action and workspace panel observe ONE shared React Query cache.
// React Query deduplicates the underlying fetch for matching company/period.
export function useDashboardOverview(
  organizationId: string | undefined,
  period: DashboardPeriod = DEFAULT_DASHBOARD_PERIOD,
) {
  return useQuery({
    queryKey: dashboardOverviewQueryKey(organizationId, period),
    queryFn: () => fetchDashboardOverview(organizationId!, period),
    enabled: Boolean(organizationId),
    staleTime: 30_000,
    refetchOnWindowFocus: false,
    retry: false,
  });
}

// Owning modules call this ONLY after a successful write. It invalidates
// every period for this company, but never another company's cached data.
// Example (after Module 2 creates a lead):
//   await invalidateDashboardForOrganization(queryClient, organizationId);
export function invalidateDashboardForOrganization(
  queryClient: QueryClient,
  organizationId: string,
): Promise<void> {
  return queryClient.invalidateQueries({
    queryKey: ["dashboard", "overview", organizationId],
  });
}

// Avoid showing a previous company's metric when the active workspace changes.
export function getCurrentDashboardMetric(
  overview: DashboardOverview | undefined,
  organizationId: string | undefined,
  period: DashboardPeriod,
  key: DashboardMetricKey,
): BusinessMetric | undefined {
  if (!overview || !organizationId
      || overview.organization.id !== organizationId
      || overview.filters.period !== period) {
    return undefined;
  }
  return overview.business_metrics[key];
}
