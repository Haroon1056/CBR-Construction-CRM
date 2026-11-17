import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, Eye, Mail, MapPin, Phone, Plus, X } from "lucide-react";
import {
  addLeadNote, addLeadTask, formatLeadLabel, getLead, getLeadActivity, getLeadNotes,
  getLeadTasks, type LeadNote, type LeadTask,
} from "../leadsApi";
import { LeadSavedAttachments } from "./LeadAttachments";
import LeadActivityTimeline from "./LeadActivityTimeline";
import LeadPropertySummary from "./LeadPropertySummary";

type Props = {org:string; id:string; onClose:()=>void; onFull:(id:string)=>void; onEdit:(id:string)=>void};
type Tab = "overview" | "activity" | "notes" | "tasks" | "files";
const time = (raw:string) => new Date(raw).toLocaleString(undefined, {month:"short",day:"numeric",hour:"numeric",minute:"2-digit"});

export default function LeadDrawer({org,id,onClose,onFull,onEdit}:Props) {
  const [tab,setTab]=useState<Tab>("overview");
  const [note,setNote]=useState("");
  const [task,setTask]=useState("");
  const [submitting,setSubmitting]=useState(false);
  const [error,setError]=useState("");
  const queryClient=useQueryClient();
  const detail=useQuery({queryKey:["leads","detail",org,id],queryFn:()=>getLead(org,id),retry:false});
  const activity=useQuery({queryKey:["leads","activity",org,id],queryFn:()=>getLeadActivity(org,id),enabled:tab==="activity",retry:false});
  const notes=useQuery({queryKey:["leads","notes",org,id],queryFn:()=>getLeadNotes(org,id),enabled:tab==="notes",retry:false});
  const tasks=useQuery({queryKey:["leads","tasks",org,id],queryFn:()=>getLeadTasks(org,id),enabled:tab==="tasks",retry:false});
  const lead=detail.data;
  const submitNote=async(e:FormEvent)=>{
    e.preventDefault();if(!note.trim()||submitting)return;
    setSubmitting(true);setError("");
    try{await addLeadNote(org,id,note.trim());setNote("");await Promise.all([
      queryClient.invalidateQueries({queryKey:["leads","notes",org,id]}),
      queryClient.invalidateQueries({queryKey:["leads","activity",org,id]}),
    ]);}catch{setError("Unable to add note. Please retry.");}finally{setSubmitting(false);}
  };
  const submitTask=async(e:FormEvent)=>{
    e.preventDefault();if(!task.trim()||submitting)return;
    setSubmitting(true);setError("");
    try{await addLeadTask(org,id,{title:task.trim()});setTask("");await Promise.all([
      queryClient.invalidateQueries({queryKey:["leads","tasks",org,id]}),
      queryClient.invalidateQueries({queryKey:["leads","activity",org,id]}),
    ]);}catch{setError("Unable to create task. Please retry.");}finally{setSubmitting(false);}
  };
  return <aside className="cbr-lead-drawer cbr-lead-drawer--interactive" aria-label="Lead details preview">
    <header className="cbr-lead-panel-title"><strong>Lead Details</strong><button type="button" className="cbr-lead-icon-button" aria-label="Close lead preview" onClick={onClose}><X size={17}/></button></header>
    {detail.isPending ? <p className="cbr-lead-muted">Loading lead…</p> : detail.isError||!lead ? <p className="cbr-lead-error" role="alert">Unable to load this lead.</p> : <>
      <div className="cbr-lead-person"><span className="cbr-lead-avatar">{lead.first_name[0]}{lead.last_name[0]}</span><div><h3>{lead.first_name} {lead.last_name}</h3><span className={`cbr-lead-pill ${lead.status}`}>{formatLeadLabel(lead.status)}</span></div></div>
      <div className="cbr-lead-contact">
        <a href={`tel:${lead.phone.replace(/[^\d+]/g,"")}`}><Phone size={14}/>{lead.phone}</a>
        {lead.email&&<a href={`mailto:${lead.email}`}><Mail size={14}/>{lead.email}</a>}
        <div><MapPin size={14}/>{[lead.property_street,lead.property_city,lead.property_state].filter(Boolean).join(", ")}</div>
      </div>
      <div className="cbr-lead-drawer-actions"><button className="cbr-lead-primary" onClick={()=>onFull(id)}><Eye size={14}/> Open full record</button><button className="cbr-lead-secondary" onClick={()=>onEdit(id)}>Edit</button></div>
      <nav className="cbr-lead-tabs cbr-lead-drawer-tabs" aria-label="Lead preview tabs">
        {(["overview","activity","notes","tasks","files"] as const).map(name=><button type="button" key={name} aria-selected={tab===name} className={tab===name?"active":""} onClick={()=>{setTab(name);setError("");}}>{formatLeadLabel(name)}</button>)}
      </nav>
      {error&&<p role="alert" className="cbr-lead-error">{error}</p>}
      <div className="cbr-lead-drawer-body" role="tabpanel">
        {tab==="overview"&&<>
          <dl className="cbr-lead-facts">
            <div><dt>Service Needed</dt><dd>{formatLeadLabel(lead.service_needed)}</dd></div><div><dt>Lead Source</dt><dd>{formatLeadLabel(lead.source)}</dd></div>
            <div><dt>Property Type</dt><dd>{formatLeadLabel(lead.customer_type)}</dd></div><div><dt>Priority</dt><dd>{formatLeadLabel(lead.priority)}</dd></div>
            <div><dt>Estimated Budget</dt><dd>{lead.budget_min||lead.budget_max?`${lead.budget_min??"—"} – ${lead.budget_max??"—"}`:"Not specified"}</dd></div><div><dt>Assigned To</dt><dd>{lead.assigned_name||"Unassigned"}</dd></div>
          </dl>
          <div className="cbr-lead-panel-title"><strong>Property Information</strong></div>
          <LeadPropertySummary organizationId={org} lead={lead} variant="drawer" />
          <div className="cbr-lead-panel-title"><strong>Tags</strong></div><div className="cbr-lead-tags">{lead.tags.length?lead.tags.map(t=><span key={t}>{t}</span>):<small>No tags</small>}</div>
        </>}
        {tab==="activity"&&(activity.isPending?<p className="cbr-lead-muted">Loading activity…</p>:activity.isError?<p role="alert" className="cbr-lead-error">Unable to load activity.</p>:activity.data?.length?<LeadActivityTimeline entries={activity.data} compact/>:<p className="cbr-lead-muted">No activity yet.</p>)}
        {tab==="notes"&&<>
          <form className="cbr-lead-drawer-compose" onSubmit={e=>void submitNote(e)}><label htmlFor="cbr-drawer-note">New internal note</label><textarea id="cbr-drawer-note" required maxLength={5000} rows={3} value={note} onChange={e=>setNote(e.target.value)} placeholder="Write a customer update…"/><button className="cbr-lead-primary" type="submit" disabled={submitting||!note.trim()}><Plus size={14}/> Save Note</button></form>
          {notes.isPending?<p className="cbr-lead-muted">Loading notes…</p>:notes.isError?<p className="cbr-lead-error" role="alert">Unable to load notes.</p>:notes.data?.length?<div className="cbr-lead-timeline">{notes.data.map((entry:LeadNote)=><div className="cbr-lead-note" key={entry.id}><strong>{entry.author_email}</strong><small>{time(entry.created_at)}</small><p>{entry.body}</p></div>)}</div>:<p className="cbr-lead-muted">No notes yet.</p>}
        </>}
        {tab==="tasks"&&<><form className="cbr-lead-drawer-compose" onSubmit={e=>void submitTask(e)}><label htmlFor="cbr-drawer-task">New follow-up task</label><input id="cbr-drawer-task" maxLength={255} value={task} onChange={e=>setTask(e.target.value)} required placeholder="Task title"/><button className="cbr-lead-primary" type="submit" disabled={submitting||!task.trim()}><Plus size={14}/> Add Task</button></form>
          {tasks.isPending?<p className="cbr-lead-muted">Loading tasks…</p>:tasks.isError?<p role="alert" className="cbr-lead-error">Unable to load tasks.</p>:tasks.data?.length?tasks.data.map((item:LeadTask)=><div className="cbr-lead-drawer-task" key={item.id}><strong>{item.title}</strong><small>{item.status==="done"?"Completed":"Open"}{item.due_at?` · Due ${time(item.due_at)}`:""}</small></div>):<p className="cbr-lead-muted">No tasks yet.</p>}
        </>}
        {tab==="files"&&<LeadSavedAttachments organizationId={org} leadId={id} />}
        <button type="button" className="cbr-lead-secondary cbr-lead-wide" onClick={()=>onFull(id)}>View full lead and actions <ChevronRight size={15}/></button>
      </div>
    </>}
  </aside>;
}
