import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";

import {
  ArrowLeft,
  Archive,
  CheckCircle2,
  ClipboardList,
  FileText,
  Home,
  Mail,
  MapPin,
  MessageSquare,
  Pencil,
  Phone,
  Plus,
  RefreshCw,
  RotateCcw,
  Tag,
  UserRound,
  Wrench,
} from "lucide-react";

import { LeadSavedAttachments } from "./components/LeadAttachments";
import LeadActivityTimeline from "./components/LeadActivityTimeline";
import LeadPropertySummary from "./components/LeadPropertySummary";
import LinkedAppointments from "../appointments/LinkedAppointments";
import { addLeadNote, addLeadTask, archiveLead, completeLeadTask, formatLeadLabel,
  getLead, getLeadActivity, getLeadNotes, getLeadTasks, invalidateLeads, LEAD_STATUSES,
  saveLead, type LeadStatus } from "./leadsApi";

type Props = {organizationId:string;leadId:string;role?:string;onBack:()=>void;onEdit:(id:string)=>void;initialTab?:DetailTab}; // module3c2
type DetailTab = "activity" | "notes" | "tasks" | "files";
const stamp=(s:string)=>new Date(s).toLocaleString(undefined,{month:"short",day:"numeric",year:"numeric",hour:"numeric",minute:"2-digit"});
const money=(s:string|null)=>s===null?"—":Number(s).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});

export function LeadDetails({organizationId,leadId,role,onBack,onEdit,initialTab}:Props) {
  const queryClient=useQueryClient();
  const leadQuery=useQuery({queryKey:["leads","detail",organizationId,leadId],queryFn:()=>getLead(organizationId,leadId),retry:false});
  const notes=useQuery({queryKey:["leads","notes",organizationId,leadId],queryFn:()=>getLeadNotes(organizationId,leadId),retry:false});
  const tasks=useQuery({queryKey:["leads","tasks",organizationId,leadId],queryFn:()=>getLeadTasks(organizationId,leadId),retry:false});
  const activity=useQuery({queryKey:["leads","activity",organizationId,leadId],queryFn:()=>getLeadActivity(organizationId,leadId),retry:false});
  const [tab,setTab]=useState<DetailTab>(initialTab||"activity");
  const [note,setNote]=useState(""); const [taskTitle,setTaskTitle]=useState("");const [taskDue,setTaskDue]=useState("");
  const [busy,setBusy]=useState(false);const [error,setError]=useState("");
  const manager=["owner","admin","sales_manager"].includes(role||"");
  const refresh=async()=>{
    await Promise.all([
      invalidateLeads(queryClient,organizationId),
      queryClient.invalidateQueries({queryKey:["leads","notes",organizationId,leadId]}),
      queryClient.invalidateQueries({queryKey:["leads","tasks",organizationId,leadId]}),
      queryClient.invalidateQueries({queryKey:["leads","activity",organizationId,leadId]}),
      queryClient.invalidateQueries({queryKey:["leads","attachments",organizationId,leadId]}),
    ]);
  };
  const perform=async(action:()=>Promise<unknown>)=>{
    setError("");setBusy(true);
    try{await action();await refresh();}
    catch{setError("The action could not be completed. Please check your permissions and retry.");}
    finally{setBusy(false);}
  };
  const submitNote=(e:FormEvent)=>{e.preventDefault();if(!note.trim())return;void perform(async()=>{
    await addLeadNote(organizationId,leadId,note.trim());setNote("");
  });};
  const submitTask=(e:FormEvent)=>{e.preventDefault();if(!taskTitle.trim())return;void perform(async()=>{
    await addLeadTask(organizationId,leadId,{title:taskTitle.trim(),due_at:taskDue?new Date(taskDue).toISOString():null});
    setTaskTitle("");setTaskDue("");
  });};
  if(leadQuery.isPending)return <div className="cbr-lead-empty">Loading lead record…</div>;
  const lead=leadQuery.data;
  if(leadQuery.isError||!lead)return <div className="cbr-lead-empty" role="alert">Record unavailable or access denied. <button className="cbr-lead-secondary" onClick={onBack}>Back to Leads</button></div>;
  const address=[lead.property_street,lead.property_unit,lead.property_city,lead.property_state,lead.property_postal_code].filter(Boolean).join(", ");
  const statuses=LEAD_STATUSES;
  const phoneHref=`tel:${lead.phone.replace(/[^\d+]/g,"")}`;
  return <section className="cbr-lead-details-page cbr-lead-detail-refined" aria-label="Full lead record">
    <header className="cbr-leads-top cbr-lead-detail-header">
      <div><button type="button" className="cbr-lead-breadcrumb" onClick={onBack}><ArrowLeft size={14}/> Leads <span>/</span> {lead.first_name} {lead.last_name}</button>
        <div className="cbr-lead-detail-name"><h1>{lead.first_name} {lead.last_name}</h1><span className={`cbr-lead-pill ${lead.status}`}>{formatLeadLabel(lead.status)}</span></div>
        <p>Created {stamp(lead.created_at)} · Source: {formatLeadLabel(lead.source)}</p>
      </div>
      <div className="cbr-lead-top-actions"><button className="cbr-lead-secondary" disabled={!!lead.archived_at} title={lead.archived_at?"Restore this lead before editing":undefined} onClick={()=>onEdit(lead.id)}><Pencil size={14}/> Edit</button>
        <button className="cbr-lead-secondary" onClick={()=>void refresh()}><RefreshCw size={14}/> Refresh</button>
        {manager&&<button className="cbr-lead-secondary" disabled={busy} onClick={()=>{
          if(window.confirm(lead.archived_at?"Restore this lead?":"Archive this lead?"))void perform(()=>archiveLead(organizationId,lead.id,Boolean(lead.archived_at)));
        }}>{lead.archived_at?<RotateCcw size={14}/>:<Archive size={14}/>} {lead.archived_at?"Restore":"Archive"}</button>}
      </div>
    </header>
    {lead.archived_at&&<div className="cbr-lead-muted" role="status">This lead is archived. Its history, notes, tasks, and saved files are read-only. Restore the lead to make changes.</div>}
    {error&&<div className="cbr-lead-error" role="alert">{error}</div>}
    <nav className="cbr-lead-stage-track" aria-label="Lead lifecycle stages">
      {statuses.map((status,i)=><div key={status} title={formatLeadLabel(status)} className={lead.status===status?"current":""}>
        <b>{i+1}</b><span>{formatLeadLabel(status)}</span>
      </div>)}
    </nav>
    <div className="cbr-lead-detail-grid">
      <div className="cbr-lead-detail-column cbr-lead-detail-left">
        <section className="cbr-lead-card"><h2><UserRound size={16}/> Contact Information <button className="cbr-lead-card-edit" aria-label="Edit lead contact" disabled={!!lead.archived_at} onClick={()=>onEdit(lead.id)}><Pencil size={13}/></button></h2>
          <div className="cbr-lead-person"><span className="cbr-lead-avatar">{lead.first_name[0]}{lead.last_name[0]}</span><div><h3>{lead.first_name} {lead.last_name}</h3><small>{formatLeadLabel(lead.customer_type)} lead</small></div></div>
          <div className="cbr-lead-contact"><a href={phoneHref}><Phone size={14}/>{lead.phone}</a>{lead.email&&<a href={`mailto:${lead.email}`}><Mail size={14}/>{lead.email}</a>}
            <div><MapPin size={14}/><span>{address}</span></div><small>Preferred: {lead.preferred_contact_methods.map(formatLeadLabel).join(", ")||"Not specified"}</small></div>
        </section>
        <section className="cbr-lead-card"><h2><Home size={16}/> Property Information <button className="cbr-lead-card-edit" aria-label="Edit property" disabled={!!lead.archived_at} onClick={()=>onEdit(lead.id)}><Pencil size={13}/></button></h2>
          <LeadPropertySummary organizationId={organizationId} lead={lead} variant="detail" />
        </section>
        <section className="cbr-lead-card"><h2><Wrench size={16}/> Service Details <button className="cbr-lead-card-edit" aria-label="Edit service" disabled={!!lead.archived_at} onClick={()=>onEdit(lead.id)}><Pencil size={13}/></button></h2>
          <dl className="cbr-lead-facts"><div><dt>Service Needed</dt><dd>{formatLeadLabel(lead.service_needed)}</dd></div>
            <div><dt>Roof Type</dt><dd>{lead.roof_type||"—"}</dd></div><div><dt>Urgency</dt><dd>{formatLeadLabel(lead.urgency||"Not set")}</dd></div>
            <div><dt>Budget</dt><dd>{lead.budget_min||lead.budget_max?`${money(lead.budget_min)} – ${money(lead.budget_max)}`:"Not recorded"}</dd></div>
            <div className="cbr-lead-description"><dt>Customer Request</dt><dd>{lead.description||"No description"}</dd></div>
          </dl>
        </section>
        <section className="cbr-lead-card"><h2><Tag size={16}/> Source & Assignment <button className="cbr-lead-card-edit" aria-label="Edit assignment" disabled={!!lead.archived_at} onClick={()=>onEdit(lead.id)}><Pencil size={13}/></button></h2>
          <dl className="cbr-lead-facts"><div><dt>Lead Source</dt><dd>{formatLeadLabel(lead.source)}</dd></div><div><dt>Priority</dt><dd>{formatLeadLabel(lead.priority)}</dd></div>
            <div><dt>Assigned To</dt><dd>{lead.assigned_name||"Unassigned"}</dd></div><div><dt>Expected Close</dt><dd>{lead.expected_close_date||"—"}</dd></div>
            <div><dt>Team</dt><dd>{lead.team_name||"—"}</dd></div><div><dt>Damage / Insurance</dt><dd>{[lead.storm_damage?"Storm Damage":null,lead.insurance_related?"Insurance":null].filter(Boolean).join(", ")||"None"}</dd></div>
          </dl><div className="cbr-lead-tags">{lead.tags.map(t=><span key={t}>{t}</span>)}</div>
        </section>
      </div>
      <div className="cbr-lead-detail-column cbr-lead-detail-center">
        <section className="cbr-lead-card cbr-lead-activity-card">
          <nav className="cbr-lead-tabs" aria-label="Lead record tabs">{(["activity","notes","tasks","files"] as const).map(item=><button key={item} type="button" className={tab===item?"active":""} aria-selected={tab===item} onClick={()=>setTab(item)}>{formatLeadLabel(item)}</button>)}</nav>
          <div className="cbr-lead-tab-content" role="tabpanel">
            {tab==="activity"&&(activity.isPending?<p className="cbr-lead-muted">Loading activity…</p>:activity.isError?<p className="cbr-lead-error">Unable to load activity.</p>:activity.data?.length?<LeadActivityTimeline entries={activity.data}/>:<p className="cbr-lead-muted">No activity yet.</p>)}
            {tab==="notes"&&<><form className="cbr-lead-inline-compose" onSubmit={submitNote}><label htmlFor="detail-note">Add an internal note</label><textarea id="detail-note" rows={3} required disabled={!!lead.archived_at} value={note} maxLength={5000} onChange={e=>setNote(e.target.value)} placeholder="Meeting notes or customer updates…"/><button type="submit" disabled={busy||!!lead.archived_at||!note.trim()} className="cbr-lead-primary"><Plus size={14}/> Save Note</button></form>
              {notes.isPending?<p className="cbr-lead-muted">Loading notes…</p>:notes.isError?<p className="cbr-lead-error">Unable to load notes.</p>:notes.data?.length?notes.data.map(entry=><article className="cbr-lead-note" key={entry.id}><strong>{entry.author_email}</strong><small>{stamp(entry.created_at)}</small><p>{entry.body}</p></article>):<p className="cbr-lead-muted">No notes yet.</p>}</>}
            {tab==="tasks"&&<><form className="cbr-lead-inline-compose" onSubmit={submitTask}><label htmlFor="detail-task">Create follow-up task</label><input id="detail-task" required disabled={!!lead.archived_at} maxLength={255} value={taskTitle} onChange={e=>setTaskTitle(e.target.value)} placeholder="Task title"/><input type="datetime-local" aria-label="Task due date" disabled={!!lead.archived_at} value={taskDue} onChange={e=>setTaskDue(e.target.value)}/><button type="submit" className="cbr-lead-primary" disabled={busy||!!lead.archived_at||!taskTitle.trim()}><Plus size={14}/> Add Task</button></form>
              {tasks.isPending?<p className="cbr-lead-muted">Loading tasks…</p>:tasks.isError?<p className="cbr-lead-error">Unable to load tasks.</p>:tasks.data?.length?tasks.data.map(item=><label className="cbr-lead-task" key={item.id}><input type="checkbox" checked={item.status==="done"} disabled={busy||!!lead.archived_at} onChange={e=>void perform(()=>completeLeadTask(organizationId,leadId,item.id,e.target.checked))}/><span className={item.status==="done"?"done":""}>{item.title}<small>{item.due_at?stamp(item.due_at):"No due date"}</small></span></label>):<p className="cbr-lead-muted">No tasks yet.</p>}</>}
            {tab==="files"&&<LeadSavedAttachments organizationId={organizationId} leadId={leadId} canDelete={manager&&!lead.archived_at}/>}
          </div>
        </section>
        {tab!=="files"&&<section className="cbr-lead-card cbr-lead-photos-card"><div className="cbr-lead-card-heading"><h2><FileText size={16}/> Property Photos & Files</h2><button type="button" onClick={()=>setTab("files")}>View Files</button></div><LeadSavedAttachments organizationId={organizationId} leadId={leadId} canDelete={manager&&!lead.archived_at}/></section>}
      </div>
      <div className="cbr-lead-detail-column cbr-lead-detail-right">
        <div className="cbr-lead-appointments-section">
  <LinkedAppointments
    key={`${organizationId}:${lead.id}`}
    organizationId={organizationId}
    recordType="lead"
    recordId={lead.id}
    title="Upcoming Appointment"
    compact
  />
</div>
        <section className="cbr-lead-card"><h2><CheckCircle2 size={16}/> Tasks <button className="cbr-lead-card-edit" aria-label="Open tasks" disabled={!!lead.archived_at} onClick={()=>setTab("tasks")}><Plus size={14}/></button></h2>
          {tasks.isPending?<p className="cbr-lead-muted">Loading tasks…</p>:tasks.isError?<p role="alert" className="cbr-lead-error">Unable to load tasks.</p>:tasks.data?.length?tasks.data.slice(0,5).map(item=><label className="cbr-lead-task" key={item.id}><input type="checkbox" checked={item.status==="done"} disabled={busy||!!lead.archived_at} onChange={e=>void perform(()=>completeLeadTask(organizationId,leadId,item.id,e.target.checked))}/><span className={item.status==="done"?"done":""}>{item.title}<small>{item.due_at?stamp(item.due_at):"No due date"}</small></span></label>):<p className="cbr-lead-muted">No tasks yet.</p>}
        </section>
        <section className="cbr-lead-card"><h2><Tag size={16}/> Quick Actions</h2><div className="cbr-lead-quick-actions">
          <a href={phoneHref}><Phone size={18}/> Call</a>{lead.email&&<a href={`mailto:${lead.email}`}><Mail size={18}/> Send Email</a>}
          <button disabled={!!lead.archived_at} onClick={()=>setTab("notes")}><MessageSquare size={18}/> Add Note</button><button disabled={!!lead.archived_at} onClick={()=>setTab("tasks")}><ClipboardList size={18}/> Create Task</button>
          <button disabled title="Requires the Estimates module"><FileText size={18}/> Create Estimate</button><button disabled title="Requires the Customers module"><UserRound size={18}/> Convert Customer</button>
        </div><p className="cbr-lead-muted">Call/email opens your device app; automated message logging is not connected yet.</p></section>
        <section className="cbr-lead-card"><h2>Lead Status</h2><select aria-label="Update lead status" value={lead.status} disabled={busy||!!lead.archived_at||lead.status==="won"||lead.status==="lost"} onChange={e=>void perform(()=>saveLead(organizationId,{status:e.target.value as LeadStatus},lead.id))}>
          {statuses.filter(s=>s!=="won"&&s!=="lost").map(s=><option key={s} value={s}>{formatLeadLabel(s)}</option>)}
          {(lead.status==="won"||lead.status==="lost")&&<option value={lead.status}>{formatLeadLabel(lead.status)} — Pipeline managed</option>}{/* module3c2 */}
        </select><p className="cbr-lead-muted">Closing or reopening Won/Lost is managed in Sales Pipeline.</p></section>
      </div>
    </div>
  </section>;
}
