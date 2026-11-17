"""Integration registry for authoritative business-module Dashboard metrics.

Keep this empty in Module 1C. After an owning domain module (such as Leads)
has been created and thoroughly tested, import its provider here and add ONE
explicit mapping, for example:

    from apps.leads.dashboard_metrics import total_leads_for_dashboard
    METRIC_PROVIDERS = {"total_leads": total_leads_for_dashboard}

Provider signature: (MetricContext) -> MetricReading
Providers MUST filter by context.organization_id, use context.since/until for
period-based metrics, and enforce all module-specific access rules as needed.
They must never accept a company ID from request query parameters. Money is
returned as Decimal with a currency code; never use float.

Do not add that example import until apps.leads actually exists.
"""
from __future__ import annotations

from typing import Callable

from .metric_contracts import MetricContext, MetricReading

MetricProvider = Callable[[MetricContext], MetricReading]
# Connect only the verified Leads domain; pipeline/projects/finance remain pending.
from apps.leads.dashboard_insights import total_leads_for_dashboard
from apps.pipeline.dashboard_metrics import won_deals_for_dashboard, pipeline_value_for_dashboard

METRIC_PROVIDERS: dict[str, MetricProvider] = {
    "total_leads": total_leads_for_dashboard,
    "won_deals": won_deals_for_dashboard,
    "pipeline_value": pipeline_value_for_dashboard,
}
