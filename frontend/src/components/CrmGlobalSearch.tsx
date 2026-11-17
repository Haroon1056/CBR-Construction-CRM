import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";
import { FileText, FolderKanban, Search, UsersRound, X } from "lucide-react";
import { api } from "../lib/api";
import "./crm-global-search.css";

type SearchResult = {
  id: string;
  type: "Lead" | "Customer" | "Project" | "Invoice" | "Module";
  title: string;
  subtitle: string;
  to: string;
};

type RecordLike = Record<string, unknown>;
const text = (value: unknown): string => typeof value === "string" ? value : "";
const rows = (value: unknown): RecordLike[] => {
  if (Array.isArray(value)) return value.filter((item): item is RecordLike => typeof item === "object" && item !== null && !Array.isArray(item));
  if (typeof value === "object" && value !== null && "results" in value) return rows((value as RecordLike).results);
  return [];
};
const modules = [
  { title: "Dashboard", to: "/app" }, { title: "Leads", to: "/app/leads" },
  { title: "Customers", to: "/app/customers" }, { title: "Properties", to: "/app/properties" },
  { title: "Sales Pipeline", to: "/app/pipeline" }, { title: "Appointments", to: "/app/appointments" },
  { title: "Inspections", to: "/app/inspections" }, { title: "Estimates", to: "/app/estimates" },
  { title: "Contracts", to: "/app/contracts" }, { title: "Projects", to: "/app/projects" },
  { title: "Crew Management", to: "/app/crews" }, { title: "Materials & Orders", to: "/app/materials" },
  { title: "Invoices & Payments", to: "/app/billing" }, { title: "Reports & Analytics", to: "/app/analytics" },
];
const errorMessage = "Some results could not be loaded. Try again or open the module directly.";

export default function CrmGlobalSearch({
  workspaceId, search, onSearch,
}: {
  workspaceId?: string;
  search: string;
  onSearch: (value: string) => void;
}) {
  const navigate = useNavigate();
  const root = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const query = search.trim().slice(0, 100);
  const moduleMatches = useMemo(() => modules
    .filter(m => !query || m.title.toLowerCase().includes(query.toLowerCase()))
    .slice(0, query ? 5 : 7)
    .map(m => ({ id: m.to, type: "Module" as const, title: m.title, subtitle: "Open module", to: m.to })), [query]);
  const displayed = useMemo(() => [...results, ...moduleMatches].slice(0, 17), [results, moduleMatches]);

  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setOpen(true);
        input.current?.focus();
        input.current?.select();
      }
      if (event.key === "Escape") {
        setOpen(false);
        input.current?.blur();
      }
    };
    const outside = (event: MouseEvent) => {
      if (event.target instanceof Node && !root.current?.contains(event.target)) setOpen(false);
    };
    window.addEventListener("keydown", shortcut);
    document.addEventListener("mousedown", outside);
    return () => { window.removeEventListener("keydown", shortcut); document.removeEventListener("mousedown", outside); };
  }, []);

  useEffect(() => {
    setResults([]);
    setActive(0);
    setError("");
    if (!workspaceId || query.length < 2) { setLoading(false); return; }
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      const config = { headers: { "X-Organization-ID": workspaceId }, signal: controller.signal };
      try {
        const requests = await Promise.allSettled([
          api.get<unknown>("/leads/", { ...config, params: { q: query, page: 1, page_size: 5 } }),
          api.get<unknown>("/customers/", { ...config, params: { q: query, page: 1, page_size: 5 } }),
          api.get<unknown>("/projects/", { ...config, params: { search: query, page: 1, status: "" } }),
          api.get<unknown>("/billing/invoices/", config),
        ]);
        if (controller.signal.aborted) return;
        const next: SearchResult[] = [];
        const [leads, customers, projects, invoices] = requests;
        if (leads.status === "fulfilled") for (const r of rows(leads.value.data).slice(0, 5)) {
          const id = text(r.id); if (!id) continue;
          const name = `${text(r.first_name)} ${text(r.last_name)}`.trim();
          next.push({ id, type: "Lead", title: name || "Lead", subtitle: [text(r.property_city), text(r.email)].filter(Boolean).join(" · "), to: `/app/leads?lead=${encodeURIComponent(id)}` });
        }
        if (customers.status === "fulfilled") for (const r of rows(customers.value.data).slice(0, 5)) {
          const id = text(r.id); if (!id) continue;
          const name = `${text(r.first_name)} ${text(r.last_name)}`.trim();
          next.push({ id, type: "Customer", title: name || "Customer", subtitle: text(r.email) || text(r.phone), to: `/app/customers?customer=${encodeURIComponent(id)}&view=profile` });
        }
        if (projects.status === "fulfilled") for (const r of rows(projects.value.data).slice(0, 5)) {
          const id = text(r.id); if (!id) continue;
          next.push({ id, type: "Project", title: text(r.number) || text(r.title) || "Project", subtitle: [text(r.title), text(r.customer_name)].filter(Boolean).join(" · "), to: `/app/projects?project=${encodeURIComponent(id)}` });
        }
        if (invoices.status === "fulfilled") for (const r of rows(invoices.value.data).filter(r =>
          [r.number, r.customer_name, r.project_title].some(v => text(v).toLowerCase().includes(query.toLowerCase()))).slice(0, 5)) {
          const id = text(r.id); if (!id) continue;
          next.push({ id, type: "Invoice", title: text(r.number) || "Invoice", subtitle: [text(r.customer_name), text(r.project_title)].filter(Boolean).join(" · "), to: "/app/billing" });
        }
        setResults(next);
        setError(requests.some(r => r.status === "rejected") ? errorMessage : "");
      } catch {
        if (!controller.signal.aborted) setError(errorMessage);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 250);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [workspaceId, query]);

  function choose(result: SearchResult) {
    setOpen(false);
    onSearch("");
    navigate(result.to);
  }
  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") { event.preventDefault(); setOpen(true); setActive(a => displayed.length ? (a + 1) % displayed.length : 0); }
    if (event.key === "ArrowUp") { event.preventDefault(); setOpen(true); setActive(a => displayed.length ? (a - 1 + displayed.length) % displayed.length : 0); }
    if (event.key === "Enter" && open && displayed.length) { event.preventDefault(); choose(displayed[Math.min(active, displayed.length - 1)]); }
  }
  return <div className="cbr-gsearch" ref={root}>
    <div className={`cbr-header-search cbr-gsearch-field ${open ? "cbr-gsearch-active" : ""}`}>
      <Search size={16} aria-hidden="true" />
      <input ref={input} value={search} onChange={event => { onSearch(event.target.value); setOpen(true); }}
        onFocus={() => setOpen(true)} onKeyDown={onKeyDown}
        role="combobox" aria-expanded={open} aria-controls="cbr-global-results" aria-autocomplete="list"
        placeholder="Search leads, customers, projects..." aria-label="Search CRM records and modules" autoComplete="off" />
      {search ? <button type="button" className="cbr-gsearch-clear" onClick={() => { onSearch(""); input.current?.focus(); }} aria-label="Clear search"><X size={14}/></button>
        : <span className="cbr-shortcut" aria-hidden="true">Ctrl K</span>}
    </div>
    {open && <div id="cbr-global-results" className="cbr-gsearch-popover" role="listbox" aria-label="Global search results">
      <div className="cbr-gsearch-heading">{query.length < 2 ? "Jump to a module" : "Search results"}<span>{loading ? "Searching…" : ""}</span></div>
      {!workspaceId && <p className="cbr-gsearch-hint">Select a workspace to search records.</p>}
      {displayed.map((result, i) => <button key={`${result.type}-${result.id}`} type="button" role="option" aria-selected={active === i}
        className={`cbr-gsearch-option ${active === i ? "selected" : ""}`} onMouseEnter={() => setActive(i)} onClick={() => choose(result)}>
        {result.type === "Project" ? <FolderKanban size={17}/> : result.type === "Invoice" ? <FileText size={17}/> : result.type === "Module" ? <Search size={17}/> : <UsersRound size={17}/>}
        <span><strong>{result.title}</strong><small>{result.type} · {result.subtitle}</small></span>
      </button>)}
      {query.length >= 2 && !loading && results.length === 0 && !error && <p className="cbr-gsearch-hint">No matching records in the searchable modules.</p>}
      {error && <p className="cbr-gsearch-error" role="status">{error}</p>}
      <div className="cbr-gsearch-footer">↑ ↓ Navigate <span>Enter Open</span><span>Esc Close</span></div>
    </div>}
  </div>;
}
