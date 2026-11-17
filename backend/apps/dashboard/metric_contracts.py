"""Module 1C: stable, explicitly-owned contracts for future dashboard metrics.

No business-module database tables or dummy values are created here.
Providers are connected ONLY after their owning module has shipped with
authorization and tenant-isolation tests.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import logging
import re
from uuid import UUID

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MetricSpec:
    key: str
    module: str
    unit: str  # count | money
    time_basis: str  # snapshot (now) | period (selected reporting window)
    management_only: bool = False


# A single source of truth for KPI ownership and timing semantics.
METRIC_CATALOG: tuple[MetricSpec, ...] = (
    MetricSpec("total_leads", "leads", "count", "snapshot", management_only=True),
    MetricSpec("won_deals", "pipeline", "count", "period", management_only=True),
    MetricSpec("pipeline_value", "pipeline", "money", "snapshot", management_only=True),
    MetricSpec("active_projects", "projects", "count", "snapshot"),
    MetricSpec("outstanding_invoices", "finance", "money", "snapshot", management_only=True),
)


@dataclass(frozen=True)
class MetricContext:
    # Providers MUST use organization_id in their DB filters. No cross-tenant
    # aggregate is permitted. The request membership is checked before here.
    organization_id: UUID
    period: str
    since: datetime
    until: datetime


@dataclass(frozen=True)
class MetricReading:
    # Counts: non-negative int, currency=None.
    # Money: non-negative Decimal at cent precision, currency=ISO-like code.
    value: int | Decimal
    currency: str | None = None


def _validated_value(spec: MetricSpec, reading: MetricReading) -> tuple[int | str, str | None]:
    if not isinstance(reading, MetricReading):
        raise ValueError("Provider must return MetricReading.")
    if spec.unit == "count":
        if (not isinstance(reading.value, int)
                or isinstance(reading.value, bool)
                or reading.value < 0
                or reading.currency is not None):
            raise ValueError("Count must be a non-negative integer without currency.")
        return reading.value, None

    if (spec.unit != "money"
            or not isinstance(reading.value, Decimal)
            or isinstance(reading.value, bool)
            or not reading.value.is_finite()
            or reading.value < 0):
        raise ValueError("Money must be a finite, non-negative Decimal.")

    # Do not round provider mistakes silently: financial providers must supply
    # an exact two-decimal-place value, never floating point.
    if reading.value != reading.value.quantize(Decimal("0.01")):
        raise ValueError("Money must have at most two decimal places.")
    if not isinstance(reading.currency, str) or not re.fullmatch(r"[A-Z]{3}", reading.currency):
        raise ValueError("Money requires an uppercase three-letter currency code.")
    return format(reading.value, ".2f"), reading.currency


def build_business_metrics(*, organization_id: UUID, can_manage: bool,
                           period: str, since: datetime, until: datetime) -> dict:
    """Return independent, non-cached DTOs, scoped to one authorized company.

    Errors in ONE owning module do not take down the complete dashboard.
    Do not expose exception details in the response.
    """
    from .metric_providers import METRIC_PROVIDERS

    context = MetricContext(organization_id=organization_id, period=period,
                            since=since, until=until)
    results: dict[str, dict] = {}
    for spec in METRIC_CATALOG:
        record = {
            "value": None,
            "status": "not_implemented",
            "module": spec.module,
            "unit": spec.unit,
            "time_basis": spec.time_basis,
            "currency": None,
        }
        provider = METRIC_PROVIDERS.get(spec.key)
        if provider is not None:
            if spec.management_only and not can_manage:
                record["status"] = "restricted"
            else:
                try:
                    record["value"], record["currency"] = _validated_value(
                        spec, provider(context)
                    )
                    record["status"] = "ready"
                except Exception:
                    logger.exception("Dashboard metric provider failed: %s", spec.key)
                    record["status"] = "unavailable"
        results[spec.key] = record
    return results
