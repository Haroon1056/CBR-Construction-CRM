import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, ChevronLeft, ChevronRight, Download, Eye, Mail, Phone, Plus, RefreshCw, Search, Users } from "lucide-react";
import { leadQueryKey, listAssignees, listLeads, downloadLeadCsv,
  LEAD_SOURCES, LEAD_SERVICES, LEAD_STATUSES, formatLeadLabel,
  type Lead, type LeadListQuery } from "./leadsApi";
import { LeadForm } from "./LeadForm";
import { LeadDetails } from "./LeadDetails";
import LeadDrawer from "./components/LeadDrawer";
import LeadBulkToolbar from "./components/LeadBulkToolbar";
import LeadCsvImport from "./components/LeadCsvImport";
import { useSearchParams } from "react-router-dom"; // module3c1
import "./leads.css";

type Props={organizationId:string;role?:string};
const moneyDate=(date:string)=>new Date(date).toLocaleDateString(undefined,{month:"short",day:"numeric",year:"numeric"});
function useDelayed(input:string,delay=300){
  const [value,setValue]=useState(input);
  useEffect(()=>{const t=setTimeout(()=>setValue(input),delay);return()=>clearTimeout(t);},[input,delay]);
  return value;
}
function pill(status:string){return <span className={`cbr-lead-pill ${status}`}>{formatLeadLabel(status)}</span>;}


export default function LeadsWorkspace({organizationId,role}:Props){
  const [params,setParams]=useSearchParams(); // module3c1
  const directId=params.get("lead");
  const initialId=directId&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(directId)?directId:null;
  const [pageView,setPageView]=useState<"list"|"form"|"details">(initialId?"details":"list");
  const [selectedId,setSelectedId]=useState<string|null>(initialId);
  const [editingId,setEditingId]=useState<string|undefined>();
  const [filters,setFilters]=useState<LeadListQuery>({page:1,page_size:10,ordering:"-created_at"});
  const [search,setSearch]=useState("");
  const q=useDelayed(search);
  // The debounced search term is derived rather than copied into state.
  // Reset the page in the input handler so searching while paginated works.
  const queryFilters:LeadListQuery={...filters,q};
  const {data,isPending,isError,refetch,isFetching}=useQuery({queryKey:leadQueryKey(organizationId,queryFilters),queryFn:()=>listLeads(organizationId,queryFilters),enabled:!!organizationId,retry:false});
  const {data:assignees=[]}=useQuery({queryKey:["leads","assignees",organizationId],queryFn:()=>listAssignees(organizationId),enabled:!!organizationId,retry:false});
  const [downloadError,setDownloadError]=useState("");
  const [checkedRows,setCheckedRows]=useState<string[]>([]);
  const [bulkNotice,setBulkNotice]=useState("");
  const [showCsvImport,setShowCsvImport]=useState(false);
  const queryClient=useQueryClient();
  const setFilter=(key:keyof LeadListQuery,value:string|number)=>{setCheckedRows([]);setBulkNotice("");setFilters(old=>({...old,[key]:value,page:1}));};
  const openNew=()=>{setEditingId(undefined);setPageView("form");};
  const openEdit=(id:string)=>{setEditingId(id);setPageView("form");};
  const openFull=(id:string)=>{setSelectedId(id);setPageView("details");setParams(old=>{const next=new URLSearchParams(old);next.set("lead",id);return next;});};
  const viewList=()=>{setPageView("list");setParams(old=>{const next=new URLSearchParams(old);next.delete("lead");return next;});};
  const canExport=["owner","admin","sales_manager"].includes(role||"");
  const visibleIds=data?.results.map(lead=>lead.id)??[];
  const selectedVisibleIds=visibleIds.filter(id=>checkedRows.includes(id));
  const bulkComplete=(message:string)=>{setBulkNotice(message);setCheckedRows([]);setSelectedId(null);void queryClient.invalidateQueries({queryKey:["leads","list",organizationId]});void queryClient.invalidateQueries({queryKey:["leads","detail",organizationId]});void queryClient.invalidateQueries({queryKey:["dashboard","overview",organizationId]});void queryClient.invalidateQueries({queryKey:["pipeline","board",organizationId]});};
  if(pageView==="form")return <div className="cbr-leads-root"><LeadForm organizationId={organizationId} editingId={editingId} onBack={viewList} onSaved={openFull}/></div>;
  if(pageView==="details"&&selectedId)return <div className="cbr-leads-root"><LeadDetails organizationId={organizationId} leadId={selectedId} role={role} onBack={viewList} onEdit={openEdit} initialTab={params.get("tab")==="tasks"?"tasks":undefined}/>{/* module3c2 */}</div>;
  const s=data?.stats;
  const summary=[{title:"Total Leads",value:s?.total,icon:<Users size={22}/>},
    {title:"New Leads",value:s?.by_status.new,icon:<Plus size={22}/>},
    {title:"Contacted",value:s?.by_status.contacted,icon:<Phone size={22}/>},
    {title:"Inspection Scheduled",value:s?.by_status.inspection_scheduled,icon:<CalendarDays size={22}/>},
    {title:"Estimate Sent",value:s?.by_status.estimate_sent,icon:<Mail size={22}/>}];
  return <div className="cbr-leads-root"><section className="cbr-leads-page" aria-label="Leads Management">
    <header className="cbr-leads-top"><div><h1>Leads</h1><p>Manage and track your roofing leads from inquiry to closed deal.</p></div><div className="cbr-lead-top-actions">
      <button className="cbr-lead-secondary" onClick={()=>refetch()} title="Refresh lead list"><RefreshCw size={16} className={isFetching?"spin":""}/> Refresh</button>
      {canExport&&<button className="cbr-lead-secondary" onClick={()=>setShowCsvImport(true)}>Import CSV</button>}
      {canExport&&<button className="cbr-lead-secondary" onClick={async()=>{setDownloadError("");try{await downloadLeadCsv(organizationId);}catch{setDownloadError("Export failed or is not permitted.");}}}><Download size={16}/> Export</button>}
      <button className="cbr-lead-primary" onClick={openNew}><Plus size={17}/> Add New Lead</button>
    </div></header>
    {showCsvImport&&<LeadCsvImport organizationId={organizationId} onClose={()=>setShowCsvImport(false)} onImported={()=>{void queryClient.invalidateQueries({queryKey:["leads","list",organizationId]});void queryClient.invalidateQueries({queryKey:["dashboard","overview",organizationId]});void queryClient.invalidateQueries({queryKey:["pipeline","board",organizationId]});}}/>}
    {downloadError&&<p className="cbr-lead-error" role="alert">{downloadError}</p>}
    <div className="cbr-lead-summary">{summary.map((item,i)=><div className="cbr-lead-summary-card" key={item.title}><span className={`cbr-lead-summary-icon icon${i}`}>{item.icon}</span><div><small>{item.title}</small><strong>{item.value??"—"}</strong></div></div>)}</div>
    <div className="cbr-lead-toolbar"><label className="cbr-lead-search"><Search size={17}/><input aria-label="Search leads" value={search} placeholder="Search leads…" onChange={e=>{setCheckedRows([]);setBulkNotice("");setSearch(e.target.value);setFilters(old=>({...old,page:1}));}}/></label>
      <select aria-label="Lead source" value={filters.source||""} onChange={e=>setFilter("source",e.target.value)}><option value="">All Sources</option>{LEAD_SOURCES.map(x=><option value={x} key={x}>{formatLeadLabel(x)}</option>)}</select>
      <select aria-label="Lead status" value={filters.status||""} onChange={e=>setFilter("status",e.target.value)}><option value="">All Statuses</option>{LEAD_STATUSES.map(x=><option value={x} key={x}>{formatLeadLabel(x)}</option>)}</select>
      <select aria-label="Service" value={filters.service||""} onChange={e=>setFilter("service",e.target.value)}><option value="">All Services</option>{LEAD_SERVICES.map(x=><option value={x} key={x}>{formatLeadLabel(x)}</option>)}</select>
      <select aria-label="Sales representative" value={filters.assigned_to||""} onChange={e=>setFilter("assigned_to",e.target.value)}><option value="">All Sales Reps</option>{assignees.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select>
      <label className="cbr-lead-date-filter">From <input aria-label="Created from" type="date" value={filters.from||""} onChange={e=>setFilter("from",e.target.value)}/></label>
      <label className="cbr-lead-date-filter">To <input aria-label="Created to" type="date" value={filters.to||""} onChange={e=>setFilter("to",e.target.value)}/></label>
      <button className="cbr-lead-secondary" onClick={()=>{setCheckedRows([]);setBulkNotice("");setSearch("");setFilters({page:1,page_size:10,ordering:"-created_at"});}}>Reset</button>
    </div>
    {canExport&&<LeadBulkToolbar organizationId={organizationId} selectedIds={selectedVisibleIds} assignees={assignees} onClear={()=>setCheckedRows([])} onCompleted={bulkComplete}/>}
    {bulkNotice&&<p className="cbr-bulk-notice" role="status">{bulkNotice}</p>}
    <div className="cbr-lead-content">
      <div className="cbr-lead-table-box">
        {isError?<div className="cbr-lead-empty" role="alert">Unable to load leads. Confirm your account has Leads access and try refreshing.</div>:isPending?<div className="cbr-lead-empty">Loading company leads…</div>:<>
          <div className="cbr-lead-table-scroll"><table className="cbr-lead-table"><thead><tr>{canExport&&<th className="cbr-bulk-select-cell"><input type="checkbox" aria-label="Select all leads on this page" checked={visibleIds.length>0&&visibleIds.every(id=>checkedRows.includes(id))} onChange={e=>{setBulkNotice("");setCheckedRows(e.target.checked?visibleIds:[]);}}/></th>}<th>Name</th><th>Contact</th><th>Location</th><th>Service</th><th>Source</th><th>Status</th><th>Assigned To</th><th><button className="cbr-lead-table-sort" onClick={()=>setFilter("ordering",filters.ordering==="-created_at"?"created_at":"-created_at")}>Date ↕</button></th><th>Actions</th></tr></thead>
            <tbody>{data.results.map((lead:Lead)=><tr key={lead.id} className={selectedId===lead.id?"selected":checkedRows.includes(lead.id)?"cbr-bulk-selected-row":""} onClick={()=>setSelectedId(lead.id)}>{canExport&&<td className="cbr-bulk-select-cell"><input type="checkbox" aria-label={`Select ${lead.first_name} ${lead.last_name}`} checked={checkedRows.includes(lead.id)} onClick={e=>e.stopPropagation()} onChange={e=>{setBulkNotice("");setCheckedRows(old=>e.target.checked?[...old.filter(id=>visibleIds.includes(id)),lead.id]:old.filter(id=>id!==lead.id));}}/></td>}
              <td><div className="cbr-lead-name"><span className="cbr-lead-mini-avatar">{lead.first_name[0]}{lead.last_name[0]}</span><button onClick={e=>{e.stopPropagation();openFull(lead.id)}}>{lead.first_name} {lead.last_name}</button></div></td>
              <td><span>{lead.phone}</span><small>{lead.email}</small></td><td>{lead.property_city}, {lead.property_state}</td><td>{formatLeadLabel(lead.service_needed)}</td><td><span className="cbr-lead-source-chip">{formatLeadLabel(lead.source)}</span></td><td>{pill(lead.status)}</td><td>{lead.assigned_name||"Unassigned"}</td><td>{moneyDate(lead.created_at)}</td>
              <td><button className="cbr-lead-icon-button" title="Open full lead" onClick={e=>{e.stopPropagation();openFull(lead.id)}}><Eye size={17}/></button></td>
            </tr>)}</tbody></table>
            {data.results.length===0&&<div className="cbr-lead-empty">No leads match these filters. Use Add New Lead to create the first record.</div>}</div>
          <footer className="cbr-lead-pagination"><span>Showing {data.count?(data.page-1)*data.page_size+1:0}–{Math.min(data.page*data.page_size,data.count)} of {data.count} leads</span><div><button disabled={data.page<=1} onClick={()=>{setCheckedRows([]);setBulkNotice("");setFilters(old=>({...old,page:data.page-1}));}} aria-label="Previous page"><ChevronLeft size={16}/></button><strong>{data.page}</strong><button disabled={data.page*data.page_size>=data.count} onClick={()=>{setCheckedRows([]);setBulkNotice("");setFilters(old=>({...old,page:data.page+1}));}} aria-label="Next page"><ChevronRight size={16}/></button></div></footer>
        </>}
      </div>
      {selectedId&&<LeadDrawer key={`${organizationId}:${selectedId}`} org={organizationId} id={selectedId} onClose={()=>setSelectedId(null)} onFull={openFull} onEdit={openEdit}/>}
    </div>
  </section></div>;
}
