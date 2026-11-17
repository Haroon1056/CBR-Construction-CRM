import { useEffect, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  AlertTriangle, ArrowLeft, ArrowRight, CalendarDays, Camera,
  CheckCircle2, ChevronLeft, ChevronRight, ClipboardCheck, Clock3,
  CloudSun, FileDown, FileText, Filter, House, ImagePlus, MapPin,
  Plus, Search, ShieldCheck, Trash2, Upload, UserRound, Wrench,
} from "lucide-react";
import { getApiError } from "../../lib/api";
import {
  inspectionsList, inspectionsOptions, inspectionDetail, inspectionSave,
  inspectionUpload, inspectionRemovePhoto, inspectionPhotoBlob,
  inspectionDownloadPDF, type Inspection, type InspectionDraft,
} from "./inspectionsApi";
import "./inspections.css";

const LOGO = "/brand/cbr-logo.png";
const checks = ["shingles", "structure", "flashing", "chimney", "gutters", "ventilation", "skylights", "penetrations", "drip_edge", "other"];
const conditionValues = ["excellent", "good", "fair", "poor", "needs_repair"];
const titleOf = (value: string) => value.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());
const shortId = (id: string) => `INS-${id.slice(0, 6).toUpperCase()}`;
const niceDate = (value: string | null) => value ? new Date(value).toLocaleString(undefined, { month: "short", day: "numeric", year: "numeric", hour: "numeric", minute: "2-digit" }) : "Not scheduled";
const localDate = (value: string | null) => {
  if (!value) return "";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? "" : `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}T${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
};
const empty = (): InspectionDraft => ({
  customer: "", property: "", lead: null, appointment: null, inspector: null,
  title: "Roof Inspection", inspection_type: "routine", status: "draft",
  condition: "", scheduled_at: null, started_at: null, completed_at: null,
  weather: "", temperature_f: null, roof_material: "", roof_brand: "",
  roof_color: "", roof_age_years: null, roof_area_sqft: null,
  roof_perimeter_ft: null, ridge_length_ft: null, eave_length_ft: null,
  roof_facets: null, pitch: "", checklist: {}, findings: [],
  recommendations: "", summary: "", notes: "",
});
function ConditionBadge({ value }: { value: string }) {
  return <span className={`m7-badge m7-badge--${value || "empty"}`}>{titleOf(value || "Not set")}</span>;
}
function PanelTitle({ number, title, extra }: { number?: number; title: string; extra?: ReactNode }) {
  return <div className="m7-panel-heading"><h3>{number && <span className="m7-step">{number}</span>}{title}</h3>{extra}</div>;
}
function Photo({ org, id, photoId, caption }: { org: string; id: string; photoId: string; caption: string }) {
  const [src, setSrc] = useState("");
  useEffect(() => {
    let alive = true; let url = "";
    inspectionPhotoBlob(org, id, photoId).then((value) => { url = value; if (alive) setSrc(value); else URL.revokeObjectURL(value); }).catch(() => {});
    return () => { alive = false; if (url) URL.revokeObjectURL(url); };
  }, [org, id, photoId]);
  return <figure className="m7-photo">{src ? <img src={src} alt={caption || "Inspection photo"} /> : <div className="m7-photo-placeholder"><Camera size={20} /></div>}<figcaption>{caption || "Inspection photo"}</figcaption></figure>;
}
function InfoRow({ name, value }: { name: string; value: ReactNode }) {
  return <div className="m7-info-row"><span>{name}</span><strong>{value ?? "—"}</strong></div>;
}

export default function InspectionsWorkspace({ organizationId }: { organizationId: string }) {
  const qc = useQueryClient();
  const [view, setView] = useState<"list" | "edit" | "report">("list");
  const [id, setId] = useState<string | null>(null);
  const [draft, setDraft] = useState<InspectionDraft>(empty());
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [condition, setCondition] = useState("");
  const [inspectorFilter, setInspectorFilter] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoCaption, setPhotoCaption] = useState("");
  const list = useQuery({ queryKey: ["inspections", organizationId, page, search, status, condition], queryFn: () => inspectionsList(organizationId, page, search, status, condition), enabled: view === "list" });
  const options = useQuery({ queryKey: ["inspection-options", organizationId], queryFn: () => inspectionsOptions(organizationId) });
  const details = useQuery({ queryKey: ["inspection-detail", organizationId, id], queryFn: () => inspectionDetail(organizationId, id!), enabled: !!id });
  const item = details.data;
  const visible = (list.data?.results ?? []).filter((x) => !inspectorFilter || x.inspector === inspectorFilter);
  const selectedProperty = options.data?.properties.find((p) => p.id === draft.property);
  const selectedCustomer = options.data?.customers.find((c) => c.id === draft.customer);
  function update<K extends keyof InspectionDraft>(key: K, value: InspectionDraft[K]) { setDraft((prev) => ({ ...prev, [key]: value })); }
  function edit(x?: Inspection) {
    setError(""); setPhotoFile(null); setId(x?.id || null);
    setDraft(x ? {
      customer: x.customer, property: x.property, lead: x.lead, appointment: x.appointment,
      inspector: x.inspector, title: x.title, inspection_type: x.inspection_type,
      status: x.status, condition: x.condition, scheduled_at: x.scheduled_at,
      started_at: x.started_at, completed_at: x.completed_at, weather: x.weather,
      temperature_f: x.temperature_f, roof_material: x.roof_material,
      roof_brand: x.roof_brand, roof_color: x.roof_color,
      roof_age_years: x.roof_age_years, roof_area_sqft: x.roof_area_sqft,
      roof_perimeter_ft: x.roof_perimeter_ft, ridge_length_ft: x.ridge_length_ft,
      eave_length_ft: x.eave_length_ft, roof_facets: x.roof_facets, pitch: x.pitch,
      checklist: x.checklist, findings: x.findings, recommendations: x.recommendations,
      summary: x.summary, notes: x.notes,
    } : empty());
    setView("edit");
  }
  async function save(complete = false) {
    setSaving(true); setError("");
    try {
      const payload = { ...draft, status: complete ? "completed" : draft.status, completed_at: complete ? new Date().toISOString() : draft.completed_at };
      const result = await inspectionSave(organizationId, payload, id || undefined);
      setId(result.id);
      await qc.invalidateQueries({ queryKey: ["inspections", organizationId] });
      await qc.invalidateQueries({ queryKey: ["inspection-detail", organizationId, result.id] });
      setView(complete ? "report" : "list");
    } catch (err) { setError(getApiError(err)); } finally { setSaving(false); }
  }
  async function addPhoto() {
    if (!id || !photoFile) return;
    setSaving(true); setError("");
    try {
      await inspectionUpload(organizationId, id, photoFile, photoCaption);
      await qc.invalidateQueries({ queryKey: ["inspection-detail", organizationId, id] });
      setPhotoFile(null); setPhotoCaption("");
    } catch (err) { setError(getApiError(err)); } finally { setSaving(false); }
  }
  const input = (label: string, key: keyof InspectionDraft, type = "text") => <label className="m7-field">{label}<input type={type} value={String(draft[key] ?? "")} onChange={(e) => update(key, (type === "number" ? (e.target.value === "" ? null : Number(e.target.value)) : e.target.value) as never)} /></label>;
  const openReport = (inspectionId: string) => { setError(""); setId(inspectionId); setView("report"); };
  const statusOptions = ["draft", "scheduled", "in_progress", "completed", "cancelled"];

  return <main className="m7-page">
    {view === "list" ? <>
      <header className="m7-title"><div><h1>Roof Inspections</h1><p>Manage and track roof inspections, reports and follow-ups.</p></div><button className="m7-primary" onClick={() => edit()}><Plus size={16} /> New Inspection</button></header>
      <div className="m7-directory-layout"><div className="m7-directory-main">
        <div className="m7-statrow">
          {[
            { label: "Total Inspections", count: list.data?.stats.total, Icon: CalendarDays, tone: "blue" },
            { label: "Completed", count: list.data?.stats.completed, Icon: CheckCircle2, tone: "green" },
            { label: "Scheduled", count: list.data?.stats.scheduled, Icon: Clock3, tone: "purple" },
            { label: "Needs Repair", count: list.data?.stats.needs_repair, Icon: AlertTriangle, tone: "orange" },
          ].map(({ label, count, Icon, tone }) => <div className="m7-stat" key={label}><div className={`m7-stat-icon ${tone}`}><Icon size={22} /></div><span>{label}<strong>{count ?? "—"}</strong><small>Current workspace</small></span></div>)}
        </div>
        <div className="m7-toolbar"><label className="m7-search"><Search size={16} /><input aria-label="Search inspections" placeholder="Search address, customer, inspection..." value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }} /></label><select aria-label="Inspection status" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}><option value="">All statuses</option>{statusOptions.map((s) => <option key={s} value={s}>{titleOf(s)}</option>)}</select><select aria-label="Roof condition" value={condition} onChange={(e) => { setCondition(e.target.value); setPage(1); }}><option value="">All conditions</option>{conditionValues.map((s) => <option key={s} value={s}>{titleOf(s)}</option>)}</select><select aria-label="Inspector" value={inspectorFilter} onChange={(e) => setInspectorFilter(e.target.value)}><option value="">All inspectors</option>{options.data?.members.map((m) => <option value={m.id} key={m.id}>{m.name}</option>)}</select></div>
        <section className="m7-table-wrap"><table><thead><tr><th>Inspection #</th><th>Property</th><th>Customer</th><th>Inspection Date</th><th>Inspector</th><th>Condition</th><th>Findings</th><th>Report</th></tr></thead><tbody>
          {visible.map((x) => <tr key={x.id}><td><button className="m7-link" onClick={() => openReport(x.id)}>{shortId(x.id)}</button></td><td><span className="m7-property-cell"><span className="m7-property-avatar"><House size={18} /></span><span>{x.address || "No address"}</span></span></td><td>{x.customer_name}</td><td>{niceDate(x.scheduled_at)}</td><td>{x.inspector_name || "Unassigned"}</td><td><ConditionBadge value={x.condition || x.status} /></td><td className="m7-table-findings">{x.findings?.[0] || "No findings recorded"}</td><td><button className="m7-outline" onClick={() => openReport(x.id)}>View Report</button></td></tr>)}
          {list.isError && <tr><td colSpan={8} className="m7-error">{getApiError(list.error)}</td></tr>}
          {!list.isPending && !list.isError && visible.length === 0 && <tr><td colSpan={8} className="m7-empty">No matching inspections found. Create an inspection from an existing customer property.</td></tr>}
        </tbody></table></section>
        <div className="m7-pagination"><span>Page {page} · {list.data?.count ?? 0} inspections</span><button aria-label="Previous page" disabled={page <= 1} onClick={() => setPage((n) => n - 1)}><ChevronLeft size={15} /></button><span className="m7-page-number">{page}</span><button aria-label="Next page" disabled={page * 20 >= (list.data?.count ?? 0)} onClick={() => setPage((n) => n + 1)}><ChevronRight size={15} /></button></div>
      </div><aside className="m7-directory-side"><section className="m7-aside"><h3><Filter size={15} /> Filters</h3><label>Status<select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}><option value="">All statuses</option>{statusOptions.map((s) => <option key={s} value={s}>{titleOf(s)}</option>)}</select></label><label>Condition<select value={condition} onChange={(e) => { setCondition(e.target.value); setPage(1); }}><option value="">All conditions</option>{conditionValues.map((s) => <option key={s} value={s}>{titleOf(s)}</option>)}</select></label><button className="m7-outline m7-full" onClick={() => { setStatus(""); setCondition(""); setInspectorFilter(""); setSearch(""); setPage(1); }}>Clear Filters</button></section>
      <section className="m7-aside"><h3><ClipboardCheck size={15} /> Inspection Overview</h3>{visible[0] ? <><p><strong>{shortId(visible[0].id)}</strong></p><p className="m7-side-address">{visible[0].address}</p><InfoRow name="Customer" value={visible[0].customer_name} /><InfoRow name="Inspector" value={visible[0].inspector_name || "Unassigned"} /><InfoRow name="Condition" value={<ConditionBadge value={visible[0].condition} />} /><button className="m7-primary m7-full" onClick={() => openReport(visible[0].id)}>View Full Report <ArrowRight size={14} /></button></> : <p>Select or create an inspection to see its details.</p>}</section>
      <section className="m7-aside"><h3><FileText size={15} /> Recent Inspection Reports</h3>{visible.slice(0, 3).map((x) => <button className="m7-recent-report" key={x.id} onClick={() => openReport(x.id)}><FileText size={16} /><span>{shortId(x.id)}<small>{x.customer_name}</small></span><ArrowRight size={13} /></button>)}{visible.length === 0 && <p>No reports available.</p>}</section></aside></div>
    </> : view === "edit" ? <>
      <header className="m7-title m7-title--editor"><div><button className="m7-back" onClick={() => setView("list")}><ArrowLeft size={14} /> Inspections</button><h1>{id ? "Edit Roof Inspection" : "New Roof Inspection"}</h1><p>Record detailed inspection information, roof measurements, photos and findings.</p></div><div className="m7-actions"><button disabled={saving} onClick={() => void save()}><ClipboardCheck size={15} /> Save as Draft / Changes</button>{id && <button onClick={() => setView("report")}><FileText size={15} /> Preview Report</button>}<button className="m7-primary" disabled={saving} onClick={() => void save(true)}><CheckCircle2 size={15} /> Complete Inspection</button></div></header>
      {error && <p className="m7-error" role="alert">{error}</p>}
      <div className="m7-form-grid">
        <section className="m7-panel"><PanelTitle number={1} title="Property Information" />
          {selectedProperty && <div className="m7-property-preview"><div className="m7-property-preview-icon"><House size={26} /></div><div><strong>{selectedProperty.street}</strong><small><MapPin size={12} /> {selectedProperty.city}</small><small>Customer: {selectedCustomer?.name ?? "—"}</small></div></div>}
          <label>Customer<select value={draft.customer} onChange={(e) => setDraft((old) => ({ ...old, customer: e.target.value, property: "" }))}><option value="">Select customer</option>{options.data?.customers.map((x) => <option key={x.id} value={x.id}>{x.name}</option>)}</select></label><label>Property<select value={draft.property} onChange={(e) => update("property", e.target.value)}><option value="">Select customer property</option>{options.data?.properties.filter((x) => x.customer_id === draft.customer).map((x) => <option key={x.id} value={x.id}>{x.street}, {x.city}</option>)}</select></label>{input("Inspection Title", "title")}
        </section>
        <section className="m7-panel"><PanelTitle number={2} title="Inspection Details" /><div className="m7-fieldgrid"><label>Inspection Date & Time<input type="datetime-local" value={localDate(draft.scheduled_at)} onChange={(e) => update("scheduled_at", e.target.value ? new Date(e.target.value).toISOString() : null)} /></label><label>Inspector<select value={draft.inspector || ""} onChange={(e) => update("inspector", e.target.value || null)}><option value="">Unassigned</option>{options.data?.members.map((x) => <option key={x.id} value={x.id}>{x.name} ({x.role})</option>)}</select></label>{input("Weather Conditions", "weather")}{input("Temperature (°F)", "temperature_f", "number")}{input("Inspection Type", "inspection_type")}</div><p className="m7-hint"><CloudSun size={12} /> Weather is entered manually; no weather service is connected.</p></section>
        <section className="m7-panel"><PanelTitle number={3} title="Overall Condition" /><div className="m7-condition">{conditionValues.map((c) => <button key={c} className={`m7-condition-option ${draft.condition === c ? "active" : ""} ${c}`} onClick={() => update("condition", c)} type="button"><ShieldCheck size={18} />{titleOf(c)}</button>)}</div><label>Condition Summary<textarea rows={5} value={draft.summary} onChange={(e) => update("summary", e.target.value)} placeholder="Summarize the overall roof condition..." /></label></section>
        <section className="m7-panel m7-wide"><PanelTitle number={4} title="Roof Measurements" extra={<span className="m7-hint">Manual entry</span>} /><div className="m7-fieldgrid m7-four">{input("Total Roof Area (sq ft)", "roof_area_sqft", "number")}{input("Perimeter (ft)", "roof_perimeter_ft", "number")}{input("Ridge Length (ft)", "ridge_length_ft", "number")}{input("Eave Length (ft)", "eave_length_ft", "number")}{input("Number of Facets", "roof_facets", "number")}{input("Pitch / Slope", "pitch")}</div><p className="m7-hint">Measurements are manually recorded. Diagram and aerial measurement services are not connected.</p></section>
        <section className="m7-panel"><PanelTitle number={5} title="Roofing Materials" /><div className="m7-fieldgrid">{input("Roof Material", "roof_material")}{input("Brand", "roof_brand")}{input("Color", "roof_color")}{input("Age (years)", "roof_age_years", "number")}</div></section>
        <section className="m7-panel"><PanelTitle number={6} title="Inspection Checklist" />{checks.map((c) => <label className="m7-check" key={c}><span>{titleOf(c)}</span><select className={`m7-check-status ${draft.checklist[c] || "na"}`} value={draft.checklist[c] || "na"} onChange={(e) => update("checklist", { ...draft.checklist, [c]: e.target.value })}>{["na", "good", "fair", "poor", "needs_repair"].map((x) => <option key={x} value={x}>{x === "na" ? "N/A" : titleOf(x)}</option>)}</select></label>)}</section>
        <section className="m7-panel m7-photos-panel"><PanelTitle number={7} title="Inspection Photos" extra={<span className="m7-hint">Up to 30 private images</span>} />
          {id ? <><div className="m7-gallery">{item?.photos.map((p) => <div className="m7-photo-item" key={p.id}><Photo org={organizationId} id={id} photoId={p.id} caption={p.caption} /><button aria-label="Remove photo" className="m7-photo-remove" onClick={async () => { try { await inspectionRemovePhoto(organizationId, id, p.id); await qc.invalidateQueries({ queryKey: ["inspection-detail", organizationId, id] }); } catch (err) { setError(getApiError(err)); } }}><Trash2 size={13} /></button></div>)}</div><div className="m7-upload-row"><label className="m7-upload-drop"><ImagePlus size={24} /><span>{photoFile?.name || "Choose a roof inspection photo"}</span><small>JPG, PNG or WebP</small><input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setPhotoFile(e.target.files?.[0] || null)} /></label><div><label>Photo caption<input value={photoCaption} onChange={(e) => setPhotoCaption(e.target.value)} placeholder="Front view, chimney flashing..." /></label><button disabled={!photoFile || saving} onClick={() => void addPhoto()}><Upload size={14} /> Add Photo</button></div></div></> : <div className="m7-photo-empty"><Camera size={25} /><strong>Save the inspection first</strong><span>Then upload up to 30 private photographs.</span></div>}
        </section>
        <section className="m7-panel m7-notes-panel"><PanelTitle number={8} title="Inspector Notes & Recommendations" /><label>Findings (one per line)<textarea rows={5} value={draft.findings.join("\n")} onChange={(e) => update("findings", e.target.value.split("\n").map((x) => x.trim()).filter(Boolean))} /></label><label>Recommendations<textarea rows={4} value={draft.recommendations} onChange={(e) => update("recommendations", e.target.value)} /></label><label>Internal Inspector Notes<textarea rows={3} value={draft.notes} onChange={(e) => update("notes", e.target.value)} /></label></section>
      </div>
    </> : <>
      <header className="m7-title"><div><button className="m7-back" onClick={() => setView("list")}><ArrowLeft size={14} /> Back to Inspections</button><h1>Roof Inspection Report</h1><p>Professional inspection report with findings, photos and recommendations.</p></div><div className="m7-actions"><button disabled={!item} onClick={() => item && edit(item)}><ClipboardCheck size={15} /> Edit Report</button><button className="m7-primary" disabled={!id} onClick={() => id && void inspectionDownloadPDF(organizationId, id)}><FileDown size={15} /> Download PDF</button></div></header>
      {details.isPending ? <div className="m7-empty">Loading inspection report...</div> : details.isError ? <p className="m7-error" role="alert">{getApiError(details.error)}</p> : item ? <div className="m7-report-layout"><article className="m7-report"><div className="m7-report-head"><div className="m7-report-brand"><img src={LOGO} alt="CBR Construction & Restoration logo" /><span>CBR CONSTRUCTION<br /><small>& RESTORATION</small></span></div><div className="m7-report-heading"><h2>Roof Inspection Report</h2><span>{shortId(item.id)}</span></div><div className="m7-report-location"><strong>{item.address?.split(",")[0] || "Property"}</strong><small>{item.address?.split(",").slice(1).join(",").trim()}</small></div></div>
        <div className="m7-report-overview"><section><h3><UserRound size={15} /> Customer Information</h3><InfoRow name="Name" value={item.customer_name} /><InfoRow name="Property" value={item.address} /></section><section><h3><House size={15} /> Property Information</h3><p>{item.address}</p><Link to="/app/properties">Open Property Directory <ArrowRight size={12} /></Link></section><section><h3><CalendarDays size={15} /> Inspection Details</h3><InfoRow name="Date" value={niceDate(item.scheduled_at)} /><InfoRow name="Inspector" value={item.inspector_name || "Unassigned"} /><InfoRow name="Type" value={titleOf(item.inspection_type)} /><InfoRow name="Weather" value={item.weather || "—"} /><InfoRow name="Temp." value={item.temperature_f == null ? "—" : `${item.temperature_f}°F`} /></section></div>
        <div className="m7-report-metrics"><section className="m7-report-card"><h3><CheckCircle2 size={16} /> Overall Condition</h3><div className={`m7-condition-summary ${item.condition}`}><ShieldCheck size={27} /><strong>{titleOf(item.condition || "Not set")}</strong><p>{item.summary || "No condition summary provided."}</p></div></section><section className="m7-report-card"><h3><Wrench size={16} /> Roof Measurements</h3><InfoRow name="Total Roof Area" value={item.roof_area_sqft ? `${item.roof_area_sqft} sq ft` : "—"} /><InfoRow name="Perimeter" value={item.roof_perimeter_ft ? `${item.roof_perimeter_ft} ft` : "—"} /><InfoRow name="Ridge Length" value={item.ridge_length_ft ? `${item.ridge_length_ft} ft` : "—"} /><InfoRow name="Eave Length" value={item.eave_length_ft ? `${item.eave_length_ft} ft` : "—"} /><InfoRow name="Roof Facets" value={item.roof_facets ?? "—"} /><InfoRow name="Pitch / Slope" value={item.pitch || "—"} /></section><section className="m7-report-card"><h3><House size={16} /> Roofing Materials</h3><InfoRow name="Roof Material" value={item.roof_material || "—"} /><InfoRow name="Brand" value={item.roof_brand || "—"} /><InfoRow name="Color" value={item.roof_color || "—"} /><InfoRow name="Roof Age" value={item.roof_age_years == null ? "—" : `${item.roof_age_years} years`} /></section><section className="m7-report-card"><h3><ClipboardCheck size={16} /> Inspection Checklist</h3>{checks.map((c) => <InfoRow key={c} name={titleOf(c)} value={<ConditionBadge value={item.checklist[c] || "na"} />} />)}</section></div>
        <section className="m7-report-card m7-report-photo-section"><h3><Camera size={16} /> Inspection Photos</h3>{item.photos.length ? <div className="m7-gallery">{item.photos.map((p) => <Photo key={p.id} org={organizationId} id={item.id} photoId={p.id} caption={p.caption} />)}</div> : <p className="m7-hint">No inspection photos have been uploaded.</p>}</section>
        <div className="m7-report-conclusions"><section className="m7-report-card m7-tinted amber"><h3><AlertTriangle size={17} /> Findings</h3>{item.findings.length ? <ul>{item.findings.map((f, i) => <li key={i}>{f}</li>)}</ul> : <p>No findings recorded.</p>}</section><section className="m7-report-card m7-tinted blue"><h3><ClipboardCheck size={17} /> Recommendations</h3><p className="m7-lines">{item.recommendations || "No recommendations recorded."}</p></section><section className="m7-report-card m7-tinted green"><h3><CheckCircle2 size={17} /> Conclusion</h3><p>{item.summary || "No conclusion recorded."}</p><div className="m7-report-signature">Inspector: {item.inspector_name || "Unassigned"}</div></section></div>
      </article><aside className="m7-report-side"><section className="m7-aside"><h3><ShieldCheck size={15} /> Report Actions</h3><button className="m7-primary m7-full" onClick={() => void inspectionDownloadPDF(organizationId, item.id)}><FileDown size={15} /> Download PDF Report</button><button className="m7-full" onClick={() => window.print()}><FileText size={15} /> Print Report</button><button className="m7-full" onClick={() => edit(item)}><ClipboardCheck size={15} /> Edit Inspection</button></section><section className="m7-aside"><h3><House size={15} /> Related Information</h3><InfoRow name="Inspection ID" value={shortId(item.id)} /><InfoRow name="Customer" value={item.customer_name} /><InfoRow name="Property" value={item.address} /><InfoRow name="Date" value={niceDate(item.scheduled_at)} /><InfoRow name="Inspector" value={item.inspector_name || "Unassigned"} /><InfoRow name="Condition" value={<ConditionBadge value={item.condition} />} /><InfoRow name="Status" value={<ConditionBadge value={item.status} />} /></section><section className="m7-aside"><h3><Clock3 size={15} /> Report History</h3>{item.history?.length ? item.history.slice().reverse().map((event, i) => <div className="m7-history-event" key={i}><span className="m7-history-dot" /><div><strong>{titleOf(event.action)}</strong><small>{niceDate(event.at)}</small></div></div>) : <p>No audit history available in this report response.</p>}</section><section className="m7-aside"><h3><Camera size={15} /> Related Documents</h3><p>{item.photos.length} private inspection photo(s) attached.</p><button className="m7-outline m7-full" onClick={() => void inspectionDownloadPDF(organizationId, item.id)}><FileDown size={15} /> Generate PDF</button></section></aside></div> : <p className="m7-error">Inspection not found.</p>}
    </>}
  </main>;
}
