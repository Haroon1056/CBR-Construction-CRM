import { useState, type DragEvent } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight, BarChart3, CalendarDays, ChevronRight, CircleDollarSign,
  DollarSign, RefreshCw, Search, Target, UsersRound, Wrench, X,
} from "lucide-react";
import { listAssignees, formatLeadLabel } from "../leads/leadsApi";
import {
  boardKey, getPipelineBoard, getApiError, movePipelineCard,
  refreshPipeline, saveOpportunityDetails,
  type PipelineCard, type Stage,
} from "./pipelineApi";
import "./pipeline.css";
import PipelinePropertyPhoto from "./PipelinePropertyPhoto";

type Props = { organizationId: string; role?: string };

const ALL_STAGES: Stage[] = [
  "new", "contacted", "inspection_scheduled", "inspection_completed",
  "estimate_sent", "negotiation", "won", "lost",
];
const NAMES: Record<Stage, string> = {
  new: "New Lead", contacted: "Contacted",
  inspection_scheduled: "Inspection Scheduled", inspection_completed: "Inspection Completed",
  estimate_sent: "Estimate Sent", negotiation: "Negotiation", won: "Won", lost: "Lost",
};

function amount(value: string | null) {
  if (value === null) return "Not set";
  return new Intl.NumberFormat("en-US", {
    style: "currency", currency: "USD", maximumFractionDigits: 0,
  }).format(Number(value));
}
function amountTotal(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency", currency: "USD", maximumFractionDigits: 0,
  }).format(value);
}
function dateLabel(date: string | null) {
  if (!date) return "Not scheduled";
  const parsed = new Date(`${date}T12:00:00`);
  return Number.isNaN(parsed.getTime()) ? date : parsed.toLocaleDateString(undefined, {
    month: "short", day: "numeric", year: "numeric",
  });
}
function updatedLabel(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleDateString(undefined, {
    month: "short", day: "numeric",
  });
}
function initials(name: string) {
  return name.trim().split(/\s+/).slice(0, 2).map(piece => piece[0]?.toUpperCase() || "").join("") || "?";
}
export default function SalesPipelineWorkspace({ organizationId, role }: Props) {
  const queryClient = useQueryClient();
  const [q, setQ] = useState("");
  const [showReport, setShowReport] = useState(false);
  const [forecastWindow, setForecastWindow] = useState<"next_30_days" | "next_90_days">("next_30_days");
  const [assignee, setAssignee] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [dragged, setDragged] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [valueEdit, setValueEdit] = useState<string | null>(null);
  const [closeDateEdit, setCloseDateEdit] = useState<string | null>(null); // module3c1
  const [lostTarget, setLostTarget] = useState<{ id: string; from: Stage; to: Stage; version: string } | null>(null); // module3c2
  const [lostReason, setLostReason] = useState("");
  const [moveTarget, setMoveTarget] = useState<{ id: string; from: Stage; to: Stage; version: string } | null>(null);

  const canMove = Boolean(role && ["owner", "admin", "sales_manager", "sales_rep"].includes(role));
  const manager = Boolean(role && ["owner", "admin", "sales_manager"].includes(role));
  const board = useQuery({
    queryKey: boardKey(organizationId, q, assignee),
    queryFn: () => getPipelineBoard(organizationId, q, assignee),
  });
  const users = useQuery({
    queryKey: ["leads", "assignees", organizationId],
    queryFn: () => listAssignees(organizationId),
  });
  const all = board.data ? ALL_STAGES.flatMap(stage => board.data.columns[stage] ?? []) : [];
  const summary = board.data?.summary;
  const active = all.find(card => card.id === selected) || null;
  const canEdit = canMove && board.data?.can_move === true;
  const errorText = error || (board.isError ? getApiError(board.error) : "");
  const limited = Boolean(board.data?.truncated);

  async function doMove(id: string, from: Stage, to: Stage, reason = "", version?: string) {
    if (!canEdit || busy) return;
    setError(""); setInfo(""); setBusy(true);
    try {
      await movePipelineCard(organizationId, id, from, to, reason, version);
      setInfo(`${NAMES[from]} → ${NAMES[to]} saved.`);
      await refreshPipeline(queryClient, organizationId);
    } catch (e) {
      setError(getApiError(e));
      await queryClient.invalidateQueries({ queryKey: ["pipeline", "board", organizationId] });
    } finally {
      setBusy(false); setMoveTarget(null); setLostTarget(null); setLostReason("");
    }
  }
  function requestMove(id: string, from: Stage, to: Stage) {
    if (!canEdit || busy || from === to) return;
    if ((from === "won" || from === "lost") && !manager) {
      setError("Only a manager can reopen a closed opportunity.");
      return;
    }
    const version = all.find(card => card.id === id)?.updated_at; // module3c2
    if (!version) {setError("Refresh the pipeline before changing this opportunity."); return;}
    if (to === "lost") {
      setLostTarget({ id, from, to, version }); setLostReason(""); return;
    }
    setMoveTarget({ id, from, to, version });
  }
  function dragStart(e: DragEvent<HTMLElement>, card: PipelineCard) {
    if (!canEdit || busy || ((card.status === "won" || card.status === "lost") && !manager)) {
      e.preventDefault(); return;
    }
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", card.id);
    setDragged(card.id);
  }
  function drop(e: DragEvent<HTMLElement>, stage: Stage) {
    e.preventDefault();
    const id = e.dataTransfer.getData("text/plain") || dragged;
    setDragged(null);
    const card = all.find(item => item.id === id);
    if (card) requestMove(card.id, card.status, stage);
  }
  async function saveAmount() {
    if (!active || (valueEdit === null && closeDateEdit === null)) return;
    setBusy(true); setError(""); setInfo("");
    try {
      await saveOpportunityDetails(organizationId, active.id, {
        ...(valueEdit !== null ? {estimated_value: valueEdit.trim() === "" ? null : valueEdit.trim()} : {}),
        ...(closeDateEdit !== null ? {expected_close_date: closeDateEdit || null} : {}),
        expected_updated_at: active.updated_at,
        expected_opportunity_updated_at: active.opportunity_updated_at,
      }); // module3c2: both record versions
      await refreshPipeline(queryClient, organizationId);
      setInfo("Opportunity details saved across Leads and Dashboard.");
      setValueEdit(null); setCloseDateEdit(null);
    } catch (e) {
      const conflict = typeof e === "object" && e !== null && "response" in e &&
        (e as {response?:{status?:number}}).response?.status === 409;
      if (conflict) { // module3c2: discard stale edits, refetch current server values
        setValueEdit(null);setCloseDateEdit(null);
        setError("This opportunity changed elsewhere. Latest values reloaded; review them before editing again.");
        await queryClient.invalidateQueries({queryKey:["pipeline","board",organizationId]});
      } else setError(getApiError(e));
    } finally { setBusy(false); }
  }

  return <div className="cbr-pipeline-root">
    <header className="cbr-pipeline-heading">
      <div className="cbr-pipeline-title">
        <div className="cbr-pipeline-crumb"><Link to="/app">CBR</Link><ChevronRight size={12}/>Sales Pipeline</div>
        <h1>Sales Pipeline</h1>
        <p>Drag and drop leads to move them through your sales process.</p>
      </div>
      <div className="cbr-pipeline-header-tools">
        <label className="cbr-pipeline-search">
          <Search size={14}/>
          <input aria-label="Search pipeline" placeholder="Search leads or properties…" value={q} maxLength={120}
            onChange={e => {setQ(e.target.value); setSelected(null);}}/>
        </label>
        <select aria-label="Filter salesperson" value={assignee}
          onChange={e => {setAssignee(e.target.value); setSelected(null);}}>
          <option value="">All sales reps</option>
          <option value="unassigned">Unassigned</option>
          {users.data?.map(user => <option key={user.id} value={user.id}>{user.name}</option>)}
        </select>
        <button type="button" className="cbr-pipeline-report-trigger" disabled={!summary}
          onClick={() => setShowReport(true)}><BarChart3 size={13}/>Insights</button>
        <button type="button" className="cbr-pipeline-refresh" disabled={busy || board.isFetching}
          onClick={() => {setError(""); void board.refetch();}}><RefreshCw size={14}/>Refresh</button>
        <Link className="cbr-pipeline-manage" to="/app/leads">Manage Leads <ArrowRight size={13}/></Link>
      </div>
    </header>

    <div className="cbr-pipeline-stats" aria-label="Pipeline statistics">
      <div className="cbr-pipeline-stat">
        <span className="cbr-pipeline-stat-icon"><UsersRound size={19}/></span>
        <span className="cbr-pipeline-stat-text"><span>Total Opportunities</span><strong>{summary?.total_opportunities ?? "—"}</strong><small>{limited ? "All matching records" : "Active lead records"}</small></span>
      </div>
      <div className="cbr-pipeline-stat">
        <span className="cbr-pipeline-stat-icon"><CircleDollarSign size={19}/></span>
        <span className="cbr-pipeline-stat-text"><span>Pipeline Value</span><strong>{summary ? amountTotal(Number(summary.open_value)) : "—"}</strong><small>{summary ? `${summary.open_unvalued_count} without estimates` : "Loading estimates…"}</small></span>
      </div>
      <div className="cbr-pipeline-stat">
        <span className="cbr-pipeline-stat-icon"><DollarSign size={19}/></span>
        <span className="cbr-pipeline-stat-text"><span>Average Deal Value</span><strong>{summary?.average_open_value != null ? amountTotal(Number(summary.average_open_value)) : "—"}</strong><small>{summary?.open_valued_count ? `${summary.open_valued_count} valued open deals` : "No values recorded"}</small></span>
      </div>
      <div className="cbr-pipeline-stat">
        <span className="cbr-pipeline-stat-icon"><Target size={19}/></span>
        <span className="cbr-pipeline-stat-text"><span>Win Rate</span><strong>{summary?.win_rate != null ? `${summary.win_rate}%` : "—"}</strong><small>{summary?.won_count || summary?.lost_count ? `${summary.won_count} won · ${summary.lost_count} lost` : "No closed deals yet"}</small></span>
      </div>
    </div>

    {errorText && <div className="cbr-pipeline-error" role="alert">{errorText}</div>}
    {info && <div className="cbr-pipeline-notice" role="status">{info}</div>}
    {board.data?.truncated && <div className="cbr-pipeline-warning" role="status">
      Only 500 of {board.data.total} matching cards are displayed. KPIs and stage totals include all matching records.
    </div>}

    <div className="cbr-pipeline-main">
      <div className="cbr-pipeline-kanban" aria-label="Sales pipeline stages">
        {ALL_STAGES.map((stage, index) => {
          const cards = board.data?.columns[stage] ?? [];
          return <section className={`cbr-pipeline-lane cbr-pipeline-lane--${stage}`} key={stage}
            aria-label={`${NAMES[stage]}: ${summary?.stages[stage]?.count ?? cards.length} leads`}
            onDragOver={e => {if (canEdit) e.preventDefault();}}
            onDrop={e => drop(e, stage)}>
            <div className="cbr-pipeline-lane-head">
              <div className="cbr-pipeline-lane-heading">
                <b><span className="cbr-pipeline-index">{index + 1}.</span> {NAMES[stage]}</b>
                <span className="cbr-pipeline-lane-count">{summary?.stages[stage]?.count ?? cards.length}</span>
              </div>
              <div className="cbr-pipeline-lane-total">{(summary?.stages[stage]?.valued ?? 0) > 0 ? amountTotal(Number(summary!.stages[stage].amount)) : "No values set"}</div>
            </div>
            <div className="cbr-pipeline-lane-body" tabIndex={0} aria-label={`${NAMES[stage]} cards, scroll to see more`}>
              {cards.map(card => <button type="button" key={card.id}
                draggable={canEdit && !busy && (manager || (card.status !== "won" && card.status !== "lost"))}
                onDragStart={e => dragStart(e, card)} onDragEnd={() => setDragged(null)}
                onClick={() => {setSelected(card.id); setValueEdit(null); setCloseDateEdit(null); setError("");}}
                className={`cbr-pipeline-card ${selected === card.id ? "is-selected" : ""} ${dragged === card.id ? "is-dragged" : ""}`}
                aria-label={`Open ${card.name}, ${NAMES[card.status]}`}>
                <span className="cbr-pipeline-card-top">
                  <b title={card.name}>{card.name}</b>
                  <span className={`cbr-pipeline-priority priority-${card.priority}`} title={`Priority: ${card.priority}`}>{card.priority}</span>
                </span>
                <span className="cbr-pipeline-address" title={[card.city, card.state].filter(Boolean).join(", ")}>
                  {[card.city, card.state].filter(Boolean).join(", ") || "Address not provided"}
                </span>
                <PipelinePropertyPhoto organizationId={organizationId} leadId={card.id}
                  attachmentId={card.property_photo_attachment_id} name={card.name}/>
                <span className="cbr-pipeline-service"><Wrench size={12}/><span title={formatLeadLabel(card.service)}>{formatLeadLabel(card.service)}</span></span>
                <span className="cbr-pipeline-value">{amount(card.estimated_value)}</span>
                <span className="cbr-pipeline-card-foot">
                  <span className="cbr-pipeline-assignee"><span className="cbr-pipeline-avatar" aria-hidden="true">{initials(card.assigned_name || "Unassigned")}</span><span title={card.assigned_name || "Unassigned"}>{card.assigned_name || "Unassigned"}</span></span>
                  <span className="cbr-pipeline-date"><CalendarDays size={10}/>{updatedLabel(card.updated_at)}</span>
                </span>
              </button>)}
              {cards.length === 0 && <div className="cbr-pipeline-empty">No opportunities</div>}
            </div>
            <Link className="cbr-pipeline-lane-footer" to="/app/leads">+ View Leads</Link>
          </section>;
        })}
      </div>

      {active && <>
        <button type="button" className="cbr-pipeline-detail-scrim" aria-label="Close opportunity details"
          onClick={() => {setSelected(null); setValueEdit(null);}}/>
        <aside className="cbr-pipeline-detail" aria-label="Opportunity details">
          <div className="cbr-pipeline-detail-head"><b>Opportunity Details</b><button type="button" aria-label="Close details" onClick={() => {setSelected(null); setValueEdit(null);}}><X size={16}/></button></div>
          <h2>{active.name}</h2><span className="cbr-pipeline-stage-tag">{NAMES[active.status]}</span>
          <dl>
            <dt>Service</dt><dd>{formatLeadLabel(active.service)}</dd>
            <dt>Property</dt><dd>{active.city}, {active.state}</dd>
            <dt>Assigned to</dt><dd>{active.assigned_name || "Unassigned"}</dd>
            <dt>Target close</dt><dd>{dateLabel(active.expected_close_date)}</dd>
            <dt>Estimated value</dt><dd>{amount(active.estimated_value)}</dd>
            {active.lost_reason && <><dt>Lost reason</dt><dd>{active.lost_reason}</dd></>}
          </dl>
          <div className="cbr-pipeline-editor"><label htmlFor="pipeline-deal-amount">Opportunity value (USD)</label>
            <div><input id="pipeline-deal-amount" type="number" min="0" step="0.01" placeholder="Not set"
              value={valueEdit === null ? active.estimated_value ?? "" : valueEdit}
              disabled={!canEdit || busy} onChange={e => setValueEdit(e.target.value)}/>
              <button type="button" disabled={!canEdit || busy || (valueEdit === null && closeDateEdit === null)} onClick={() => void saveAmount()}>Save</button></div>
            <label htmlFor="pipeline-expected-close">Expected close date (shared with Lead)</label>
            <input id="pipeline-expected-close" type="date" value={closeDateEdit === null ? active.expected_close_date || "" : closeDateEdit}
              disabled={!canEdit || busy} onChange={e => setCloseDateEdit(e.target.value)}/>
          </div>
          <label className="cbr-pipeline-editor cbr-pipeline-stage-select">Change stage
            <select aria-label="Change opportunity stage" value={active.status} disabled={!canEdit || busy}
              onChange={e => requestMove(active.id, active.status, e.target.value as Stage)}>
              {ALL_STAGES.map(stage => <option value={stage} key={stage} disabled={(active.status === "won" || active.status === "lost") && !manager}>{NAMES[stage]}</option>)}
            </select>
          </label>
          <Link className="cbr-pipeline-leads-link" to={`/app/leads?lead=${active.id}`}>Open This Lead Record <ArrowRight size={14}/></Link>
          {active.status === "won" && <Link className="cbr-pipeline-leads-link" to={`/app/customers?lead=${active.id}`}>Convert to Customer <ArrowRight size={14}/></Link>}{/* module4a */}
          <Link className="cbr-pipeline-leads-link" to={`/app/leads?lead=${active.id}&tab=tasks`}>Create Follow-Up Task <ArrowRight size={14}/></Link>{/* module3c2 */}
          <p className="cbr-pipeline-detail-foot"><CalendarDays size={13}/>Opportunity values are estimates, not confirmed revenue.</p>
        </aside>
      </>}
    </div>

    {showReport && summary && <div className="cbr-pipeline-overlay" role="presentation">
      <section className="cbr-pipeline-report" role="dialog" aria-modal="true" aria-label="Pipeline insights">
        <div className="cbr-pipeline-report-head">
          <div><h2>Pipeline Insights</h2><p>Complete totals for the current search and salesperson filters</p></div>
          <button type="button" aria-label="Close insights" onClick={() => setShowReport(false)}><X size={16}/></button>
        </div>
        <div className="cbr-pipeline-report-strip">
          <div><small>Open value</small><b>{amountTotal(Number(summary.open_value))}</b><span>{summary.open_count} open</span></div>
          <div><small>Value coverage</small><b>{summary.open_valued_count}/{summary.open_count}</b><span>{summary.open_unvalued_count} need values</span></div>
          <div><small>Won</small><b>{summary.won_count}</b><span>Current won stage</span></div>
          <div><small>Lost</small><b>{summary.lost_count}</b><span>Current lost stage</span></div>
        </div>
        <div className="cbr-pipeline-report-body">
          <div className="cbr-pipeline-report-stages">
            <h3>Stage Breakdown</h3>
            <div className="cbr-pipeline-report-table">
              <div className="cbr-pipeline-report-tr is-header"><span>Stage</span><span>Leads</span><span>Est. value</span></div>
              {ALL_STAGES.map(stage => <div key={stage} className="cbr-pipeline-report-tr">
                <span>{NAMES[stage]}</span><strong>{summary.stages[stage]?.count ?? 0}</strong>
                <strong>{amountTotal(Number(summary.stages[stage]?.amount ?? 0))}</strong>
              </div>)}
            </div>
          </div>
          <div className="cbr-pipeline-report-forecast">
            <h3>Expected Close Forecast</h3>
            <div className="cbr-pipeline-report-choices" role="group" aria-label="Forecast window">
              <button type="button" aria-pressed={forecastWindow === "next_30_days"} onClick={() => setForecastWindow("next_30_days")}>30 days</button>
              <button type="button" aria-pressed={forecastWindow === "next_90_days"} onClick={() => setForecastWindow("next_90_days")}>90 days</button>
            </div>
            <div className="cbr-pipeline-report-forecast-total"><small>Open, valued deals due in the selected window</small>
              <strong>{amountTotal(Number(summary.forecast[forecastWindow].amount))}</strong>
              <span>{summary.forecast[forecastWindow].count} opportunities</span>
            </div>
            <div className="cbr-pipeline-report-facts"><span>Overdue open deals</span><b>{summary.forecast.overdue.count}</b></div>
            <div className="cbr-pipeline-report-facts"><span>Open deals without close dates</span><b>{summary.forecast.no_expected_close_date.count}</b></div>
            <p className="cbr-pipeline-report-disclaimer">{summary.forecast.definition}</p>
          </div>
        </div>
        <div className="cbr-pipeline-report-foot">{summary.definitions.win_rate} · Values displayed in USD.</div>
      </section>
    </div>}

    {(moveTarget || lostTarget) && <div className="cbr-pipeline-overlay" role="presentation">
      <div role="dialog" aria-modal="true" aria-label="Confirm stage change" className="cbr-pipeline-confirm">
        <h3>Move opportunity?</h3>
        <p>{NAMES[(moveTarget || lostTarget)!.from]} → <b>{NAMES[(moveTarget || lostTarget)!.to]}</b></p>
        {lostTarget && <label>Lost reason <span aria-hidden="true">*</span>
          <textarea value={lostReason} maxLength={250} onChange={e => setLostReason(e.target.value)} placeholder="Why was this opportunity lost?" rows={3}/>
        </label>}
        <div><button type="button" onClick={() => {setMoveTarget(null); setLostTarget(null); setLostReason("");}}>Cancel</button>
          <button type="button" disabled={busy || (Boolean(lostTarget) && !lostReason.trim())}
            onClick={() => {const target = moveTarget || lostTarget; if (target) void doMove(target.id, target.from, target.to, lostReason, target.version);}}>Confirm change</button>
        </div>
      </div>
    </div>}
    <span className="cbr-pipeline-sr"><DollarSign size={1}/> Values are optional estimates, not confirmed revenue.</span>
  </div>;
}
