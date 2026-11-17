import { ArrowRight, CalendarDays, CheckCircle2, ClipboardCheck, FileEdit, MessageSquare, UserRound } from "lucide-react";
import { formatLeadLabel, type LeadActivity } from "../leadsApi";

type Props = { entries: LeadActivity[]; compact?: boolean };
function readTransition(entry: LeadActivity): {from: string; to: string} | null {
  const value = entry.changes?.status;
  if (!value || typeof value !== "object" || Array.isArray(value)) return null;
  const record = value as Record<string, unknown>;
  if (typeof record.from !== "string" || typeof record.to !== "string") return null;
  return {from: formatLeadLabel(record.from), to: formatLeadLabel(record.to)};
}
function eventTitle(entry: LeadActivity): string {
  if (readTransition(entry)) return "Lead status changed";
  if (entry.event_type === "status_changed") return "Lead status updated";
  if (entry.event_type === "created") return "Lead created";
  if (entry.event_type === "note") return "Internal note added";
  if (entry.event_type === "task") return entry.summary === "Task updated" ? "Task updated" : "Follow-up task created";
  if (entry.event_type === "archived") return "Lead archived";
  if (entry.event_type === "restored") return "Lead restored";
  if (entry.event_type === "assigned") return "Lead assignment updated";
  if (entry.event_type === "updated") {
    const fields = entry.changes?.fields;
    if (Array.isArray(fields) && fields.every(v=>typeof v === "string") && fields.length) {
      return `Updated: ${fields.map(field=>formatLeadLabel(field)).join(", ")}`;
    }
  }
  return entry.summary;
}
function EventSymbol({type}:{type:string}) {
  switch (type) {
    case "created": return <CheckCircle2 size={14}/>;
    case "status_changed": return <ArrowRight size={14}/>;
    case "note": return <MessageSquare size={14}/>;
    case "task": return <ClipboardCheck size={14}/>;
    case "assigned": return <UserRound size={14}/>;
    case "archived":case "restored":return <CalendarDays size={14}/>;
    default: return <FileEdit size={14}/>;
  }
}
export default function LeadActivityTimeline({entries,compact=false}:Props) {
  if (!entries.length) return <p className="cbr-lead-muted">No activity recorded yet.</p>;
  return <div className={`cbr-lead-timeline cbr-lead-timeline--events${compact?" is-compact":""}`} aria-label="Lead activity history">
    {entries.map(entry=>{
      const transition = readTransition(entry);
      const time = new Date(entry.created_at);
      return <article className={`cbr-lead-event cbr-lead-event--${entry.event_type}`} key={entry.id}>
        <span className="cbr-lead-event-icon" aria-hidden="true"><EventSymbol type={entry.event_type}/></span>
        <div className="cbr-lead-event-copy">
          <strong>{eventTitle(entry)}</strong>
          {transition&&<div className="cbr-lead-transition"><span>{transition.from}</span><ArrowRight size={12}/><span>{transition.to}</span></div>}
          <small><time dateTime={entry.created_at}>{Number.isNaN(time.getTime())?entry.created_at:time.toLocaleString(undefined,{month:"short",day:"numeric",year:"numeric",hour:"numeric",minute:"2-digit"})}</time> · {entry.actor_email}</small>
        </div>
      </article>;
    })}
  </div>;
}
