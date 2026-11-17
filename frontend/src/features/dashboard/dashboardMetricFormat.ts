import type { BusinessMetric } from "./dashboardApi";

/** Display money without parsing an exact Decimal string into JS Number. */
export function formatDashboardMetric(metric: BusinessMetric): string {
  if (metric.status === "not_implemented") return "Pending";
  if (metric.status === "restricted") return "Restricted";
  if (metric.status === "unavailable") return "Unavailable";
  if (metric.status !== "ready") return "Unavailable";

  if (metric.unit === "count") {
    if (typeof metric.value !== "number" || !Number.isSafeInteger(metric.value)) {
      return "Unavailable";
    }
    return new Intl.NumberFormat("en-US").format(metric.value);
  }

  if (metric.unit !== "money" || typeof metric.value !== "string") {
    return "Unavailable";
  }
  if (!/^(0|[1-9][0-9]*)\.[0-9]{2}$/.test(metric.value) ||
      !metric.currency || !/^[A-Z]{3}$/.test(metric.currency)) {
    return "Unavailable";
  }
  const [whole, cents] = metric.value.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return `${metric.currency} ${grouped}.${cents}`;
}
