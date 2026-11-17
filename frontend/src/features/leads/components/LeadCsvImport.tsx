import { useState, type ChangeEvent } from "react";
import { AlertCircle, CheckCircle2, FileSpreadsheet, UploadCloud, X } from "lucide-react";
import { commitLeadCsv, previewLeadCsv,
  LEAD_IMPORT_FIELDS, LEAD_IMPORT_REQUIRED, type LeadImportPreview, type LeadImportResult,
} from "../leadImportApi";
import "../lead-import.css";

type Props = { organizationId: string; onClose: () => void; onImported: () => void };
type Mapping = Record<string, string>;
const maximumBytes = 512 * 1024;

function csvHeaders(contents: string): string[] {
  const result: string[] = [];
  let current = "", quoted = false;
  const data = contents.replace(/^\uFEFF/, "");
  for (let index = 0; index < data.length; index += 1) {
    const ch = data[index];
    if (ch === '"') {
      if (quoted && data[index + 1] === '"') { current += '"'; index += 1; }
      else quoted = !quoted;
    } else if (!quoted && ch === ",") {
      result.push(current.trim()); current = "";
    } else if (!quoted && (ch === "\r" || ch === "\n")) {
      break;
    } else {
      current += ch;
    }
  }
  result.push(current.trim());
  return result.filter(Boolean);
}

function suggestMapping(headers: string[]): Mapping {
  const normalized = (s: string) => s.trim().toLowerCase().replace(/[^a-z0-9]/g, "");
  const aliases: Record<string, string[]> = {
    first_name: ["firstname", "givenname"], last_name: ["lastname", "surname", "familyname"],
    phone: ["phone", "phonenumber", "mobile", "mobilephone"],
    email: ["email", "emailaddress"], property_street: ["propertystreet", "street", "address", "propertyaddress"],
    property_city: ["propertycity", "city", "town"], property_state: ["propertystate", "state", "province"],
    property_postal_code: ["propertypostalcode", "postalcode", "zipcode", "zip", "postcode"],
    source: ["source", "leadsource"], service_needed: ["serviceneeded", "service", "roofingservice"],
  };
  const mapping: Mapping = {};
  for (const field of LEAD_IMPORT_FIELDS) {
    const names = aliases[field.key] ?? [normalized(field.key)];
    const found = headers.find(header => names.includes(normalized(header)) && !Object.values(mapping).includes(header));
    if (found) mapping[field.key] = found;
  }
  return mapping;
}

function errorText(error: unknown): string {
  const typed = error as { response?: { data?: { detail?: string } }; message?: string };
  return typed?.response?.data?.detail || typed?.message || "CSV import request failed. Please retry.";
}

export default function LeadCsvImport({ organizationId, onClose, onImported }: Props) {
  const [fileName, setFileName] = useState("");
  const [contents, setContents] = useState("");
  const [headers, setHeaders] = useState<string[]>([]);
  const [mapping, setMapping] = useState<Mapping>({});
  const [preview, setPreview] = useState<LeadImportPreview | null>(null);
  const [result, setResult] = useState<LeadImportResult | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const missing = LEAD_IMPORT_REQUIRED.filter(field => !mapping[field]);
  const repeated = Object.values(mapping).some((value, idx, values) => value && values.indexOf(value) !== idx);

  async function selectFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    setPreview(null); setResult(null); setError("");
    setContents(""); setHeaders([]); setMapping({}); setFileName("");
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".csv") || file.size > maximumBytes || file.size < 1) {
      setError("Select a .csv file smaller than 512 KB (maximum 250 records).");
      return;
    }
    try {
      const text = await file.text();
      const columns = csvHeaders(text);
      if (columns.length < 2) throw new Error("CSV needs a header row with multiple columns.");
      setContents(text); setHeaders(columns); setMapping(suggestMapping(columns)); setFileName(file.name);
    } catch (e) { setError(errorText(e)); }
  }
  async function previewImport() {
    setWorking(true); setError(""); setPreview(null);
    try { setPreview(await previewLeadCsv(organizationId, contents, mapping)); }
    catch (e) { setError(errorText(e)); }
    finally { setWorking(false); }
  }
  async function confirmImport() {
    if (!preview) return;
    setWorking(true); setError("");
    try {
      const complete = await commitLeadCsv(organizationId, contents, mapping, preview.preview_token);
      setResult(complete); setPreview(null); onImported();
    } catch (e) { setError(errorText(e)); }
    finally { setWorking(false); }
  }

  return <div className="cbr-import-overlay" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget && !working) onClose(); }}>
    <div className="cbr-import-modal" role="dialog" aria-modal="true" aria-labelledby="cbr-import-title">
      <header className="cbr-import-header">
        <div><h2 id="cbr-import-title"><FileSpreadsheet size={19}/> Import Leads from CSV</h2><p>Preview and validate before adding records to this company.</p></div>
        <button className="cbr-import-icon" type="button" aria-label="Close CSV import" disabled={working} onClick={onClose}><X size={18}/></button>
      </header>
      <div className="cbr-import-body">
        {!result && <>
          <label className="cbr-import-upload"><UploadCloud size={23}/><strong>{fileName || "Choose a CSV file"}</strong><small>Up to 250 leads / 512 KB · UTF-8 CSV</small><input type="file" accept=".csv,text/csv" onChange={event => { void selectFile(event); }} disabled={working}/></label>
          {headers.length > 0 && <section className="cbr-import-section"><h3>Match CSV columns</h3><p>Required fields are marked with an asterisk. Unmapped columns will be ignored.</p>
            <div className="cbr-import-fields">{LEAD_IMPORT_FIELDS.map(field => <label key={field.key}><span>{field.label}{LEAD_IMPORT_REQUIRED.includes(field.key) && <b> *</b>}</span><select value={mapping[field.key] || ""} onChange={event => { setMapping(old => ({ ...old, [field.key]: event.target.value })); setPreview(null); }} disabled={working}>
              <option value="">Do not import</option>{headers.map(column => <option value={column} key={column}>{column}</option>)}
            </select></label>)}</div>
          </section>}
          {preview && <section className="cbr-import-section"><h3>Preview results</h3>
            <div className="cbr-import-counts"><span><CheckCircle2 size={14}/> Ready: {preview.counts.valid}</span><span>Duplicates: {preview.counts.duplicate}</span><span>Invalid: {preview.counts.invalid}</span></div>
            <div className="cbr-import-table-area"><table><thead><tr><th>CSV Row</th><th>Name</th><th>Status</th><th>Explanation</th></tr></thead><tbody>
              {preview.rows.map(row => <tr key={row.row}><td>{row.row}</td><td>{row.name}</td><td><span className={`cbr-import-status ${row.status}`}>{row.status}</span></td><td>{row.reason || "Ready to import"}</td></tr>)}
            </tbody></table></div>
          </section>}
        </>}
        {result && <section className="cbr-import-section"><h3>Import complete</h3>
          <div className="cbr-import-counts"><span><CheckCircle2 size={14}/> Created: {result.counts.valid}</span><span>Skipped duplicates: {result.counts.duplicate}</span><span>Invalid: {result.counts.invalid}</span></div>
          <div className="cbr-import-table-area"><table><thead><tr><th>Row</th><th>Name</th><th>Result</th><th>Details</th></tr></thead><tbody>
            {result.rows.map(row => <tr key={row.row}><td>{row.row}</td><td>{row.name}</td><td>{row.status === "valid" ? "Created" : row.status}</td><td>{row.reason || "Created successfully"}</td></tr>)}
          </tbody></table></div>
        </section>}
        {error && <p className="cbr-import-error" role="alert"><AlertCircle size={15}/>{error}</p>}
        {!result && headers.length > 0 && missing.length > 0 && <p className="cbr-import-hint">Missing required mappings: {missing.join(", ").replaceAll("_", " ")}</p>}
        {!result && repeated && <p className="cbr-import-hint">A CSV column can only be used for one field.</p>}
        <p className="cbr-import-hint">Duplicates are skipped, including archived leads. Won deals must be handled in Sales Pipeline. Imported leads start unassigned.</p>
      </div>
      <footer className="cbr-import-footer"><button type="button" onClick={onClose} disabled={working} className="cbr-lead-secondary">{result ? "Done" : "Cancel"}</button>
        {!result && <><button type="button" className="cbr-lead-secondary" disabled={working || !contents || !!missing.length || repeated} onClick={() => void previewImport()}>{working ? "Validating…" : "Preview CSV"}</button>
          <button type="button" className="cbr-lead-primary" disabled={working || !preview || preview.counts.valid === 0} onClick={() => void confirmImport()}>{working ? "Importing…" : `Confirm Import (${preview?.counts.valid || 0})`}</button></>}
      </footer>
    </div>
  </div>;
}
