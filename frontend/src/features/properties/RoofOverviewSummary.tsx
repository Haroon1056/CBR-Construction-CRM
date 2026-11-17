import { useQuery } from "@tanstack/react-query";
import { api, getApiError } from "../../lib/api";

type Measurements = {
  roof_area_sqft: string | null;
  perimeter_ft: string | null;
  ridge_length_ft: string | null;
  eave_length_ft: string | null;
  pitch_rise: number | null;
  facets: number | null;
  source: "manual" | "contractor" | "imported";
  measured_on: string | null;
  notes: string;
  updated_at: string;
};

const fields: { key: keyof Measurements; label: string; unit?: string }[] = [
  { key: "roof_area_sqft", label: "Roof Area", unit: "sq ft" },
  { key: "perimeter_ft", label: "Perimeter", unit: "ft" },
  { key: "ridge_length_ft", label: "Ridge Length", unit: "ft" },
  { key: "eave_length_ft", label: "Eave Length", unit: "ft" },
  { key: "pitch_rise", label: "Roof Pitch", unit: "/12" },
  { key: "facets", label: "Roof Facets" },
];

export default function RoofOverviewSummary({ org, propertyId }: { org: string; propertyId: string }) {
  const query = useQuery({
    queryKey: ["properties", org, propertyId, "measurements"],
    queryFn: async () => {
      const { data } = await api.get<{ measurements: Measurements | null }>(
        `/properties/${propertyId}/measurements/`,
        { headers: { "X-Organization-ID": org } },
      );
      return data.measurements;
    },
    staleTime: 15000,
  });

  if (query.isPending) return <p className="p5e-status">Loading saved measurements…</p>;
  if (query.isError) return <p className="p5e-status" role="alert">{getApiError(query.error)}</p>;
  const measurement = query.data;
  if (!measurement) return <p className="p5e-status">No roof measurements recorded. Open Measurements to enter them manually.</p>;

  return (
    <div className="p5e-measure-summary">
      <div className="p5e-measure-grid">
        {fields.map(({ key, label, unit }) => {
          const value = measurement[key];
          const present = value !== null && value !== undefined && value !== "";
          return (
            <div className="p5e-measure-item" key={key}>
              <span>{label}</span>
              <strong>{present ? String(value) : "—"}{present && unit ? <small> {unit}</small> : null}</strong>
            </div>
          );
        })}
      </div>
      <div className="p5e-measure-foot">
        <span>Source: {measurement.source || "Not recorded"}</span>
        {measurement.measured_on && <span>Measured: {measurement.measured_on}</span>}
      </div>
      {measurement.notes && <p className="p5e-measure-note" title={measurement.notes}>{measurement.notes}</p>}
      <small className="p5e-disclaimer">Recorded measurements are entered and maintained manually.</small>
    </div>
  );
}
