import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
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
type Values = {
  roof_area_sqft: string; perimeter_ft: string; ridge_length_ft: string;
  eave_length_ft: string; pitch_rise: string; facets: string;
  source: Measurements["source"]; measured_on: string; notes: string;
};
const initial: Values = { roof_area_sqft: "", perimeter_ft: "", ridge_length_ft: "", eave_length_ft: "", pitch_rise: "", facets: "", source: "manual", measured_on: "", notes: "" };
const numericFields = ["roof_area_sqft", "perimeter_ft", "ridge_length_ft", "eave_length_ft"] as const;
const labels: Record<typeof numericFields[number], string> = {
  roof_area_sqft: "Roof area (sq ft)", perimeter_ft: "Perimeter (ft)",
  ridge_length_ft: "Ridge length (ft)", eave_length_ft: "Eave length (ft)",
};
function toForm(x: Measurements | null): Values {
  return x ? { roof_area_sqft: x.roof_area_sqft ?? "", perimeter_ft: x.perimeter_ft ?? "", ridge_length_ft: x.ridge_length_ft ?? "", eave_length_ft: x.eave_length_ft ?? "", pitch_rise: x.pitch_rise == null ? "" : String(x.pitch_rise), facets: x.facets == null ? "" : String(x.facets), source: x.source, measured_on: x.measured_on ?? "", notes: x.notes } : { ...initial };
}
export default function RoofMeasurementsPanel({ org, propertyId, canEdit }: { org: string; propertyId: string; canEdit: boolean }) {
  const qc = useQueryClient();
  const key = ["properties", org, propertyId, "measurements"];
  const query = useQuery({ queryKey: key, queryFn: async () => (await api.get<{ measurements: Measurements | null }>(`/properties/${propertyId}/measurements/`, { headers: { "X-Organization-ID": org } })).data.measurements });
  const [draft, setDraft] = useState<Values | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const current = query.data;
  const show = (v: string | number | null | undefined, suffix = "") => v == null || v === "" ? "Not measured" : `${v}${suffix}`;
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!draft || busy) return;
    const patch: Record<string, string | number | null> = { source: draft.source, measured_on: draft.measured_on || null, notes: draft.notes };
    for (const f of numericFields) patch[f] = draft[f].trim() || null;
    for (const f of ["pitch_rise", "facets"] as const) patch[f] = draft[f].trim() === "" ? null : Number(draft[f]);
    setBusy(true); setError("");
    try {
      await api.get("/auth/csrf/");
      await api.patch(`/properties/${propertyId}/measurements/`, patch, { headers: { "X-Organization-ID": org } });
      await qc.invalidateQueries({ queryKey: key });
      await qc.invalidateQueries({ queryKey: ["customers", org] });
      setDraft(null);
    } catch (err) { setError(getApiError(err)); } finally { setBusy(false); }
  }
  if (query.isPending) return <p>Loading roof measurements…</p>;
  if (query.isError) return <p role="alert">{getApiError(query.error)}</p>;
  return <div style={{ display: "grid", gap: 12 }}>
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
      <strong>Verified Roof Measurements</strong>
      {canEdit && draft === null && (
        <button
          type="button"
          onClick={() => setDraft(toForm(current ?? null))}
        >
          Edit Measurements
        </button>
      )}
    </div>
    {draft === null ? <>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(170px,1fr))", gap: 10 }}>
        {numericFields.map(f => <div key={f}><small>{labels[f]}</small><div><strong>{show(current?.[f])}</strong></div></div>)}
        <div><small>Pitch (rise / 12)</small><div><strong>{show(current?.pitch_rise, "/12")}</strong></div></div>
        <div><small>Roof facets</small><div><strong>{show(current?.facets)}</strong></div></div>
        <div><small>Source</small><div><strong>{current?.source || "Not recorded"}</strong></div></div>
        <div><small>Measured on</small><div><strong>{current?.measured_on || "Not recorded"}</strong></div></div>
      </div>
      <p>{current?.notes || "No measurement notes."}</p>
      <small>Values are entered from actual measurements. No figures are automatically estimated.</small>
    </> : <form onSubmit={submit} style={{ display: "grid", gap: 10 }}>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(180px,1fr))", gap: 10 }}>
        {numericFields.map(f => <label key={f}>{labels[f]}<input style={{ width: "100%" }} type="number" step="0.01" min="0.01" max="99999999" value={draft[f]} onChange={e => setDraft(s => s && ({ ...s, [f]: e.target.value }))} /></label>)}
        <label>Pitch rise (/12)<input style={{ width: "100%" }} type="number" min="0" max="24" step="1" value={draft.pitch_rise} onChange={e => setDraft(s => s && ({ ...s, pitch_rise: e.target.value }))} /></label>
        <label>Facets<input style={{ width: "100%" }} type="number" min="1" max="1000" step="1" value={draft.facets} onChange={e => setDraft(s => s && ({ ...s, facets: e.target.value }))} /></label>
        <label>Source<select style={{ width: "100%" }} value={draft.source} onChange={e => setDraft(s => s && ({ ...s, source: e.target.value as Values["source"] }))}><option value="manual">Manual Survey</option><option value="contractor">Contractor Survey</option><option value="imported">Imported Report</option></select></label>
        <label>Measured on<input style={{ width: "100%" }} type="date" max={new Date().toISOString().slice(0, 10)} value={draft.measured_on} onChange={e => setDraft(s => s && ({ ...s, measured_on: e.target.value }))} /></label>
      </div>
      <label>Notes<textarea style={{ width: "100%" }} maxLength={3000} rows={3} value={draft.notes} onChange={e => setDraft(s => s && ({ ...s, notes: e.target.value }))} /></label>
      {error && <p role="alert">{error}</p>}
      <div style={{ display: "flex", gap: 8 }}><button type="button" disabled={busy} onClick={() => setDraft(null)}>Cancel</button><button type="submit" disabled={busy}>{busy ? "Saving…" : "Save Measurements"}</button></div>
    </form>}
  </div>;
}
