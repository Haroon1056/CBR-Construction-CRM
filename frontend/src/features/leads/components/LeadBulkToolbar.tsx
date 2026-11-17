import { useState } from "react";
import { Archive, CheckCircle2, LoaderCircle, Users, X } from "lucide-react";
import type { LeadAssignee } from "../leadsApi";
import { updateLeadsInBulk, type BulkLeadAction } from "../leadBulkApi";
import "../lead-bulk.css";

type Props={
  organizationId:string;
  selectedIds:string[];
  assignees:LeadAssignee[];
  onCompleted:(message:string)=>void;
  onClear:()=>void;
};
const STATUSES=[
  ["new","New Lead"], ["contacted","Contacted"],
  ["inspection_scheduled","Inspection Scheduled"],
  ["inspection_completed","Inspection Completed"], ["estimate_sent","Estimate Sent"],
  ["negotiation","Negotiation"], // module3c1: Won/Lost via Pipeline only.
] as const;

export default function LeadBulkToolbar({organizationId,selectedIds,assignees,onCompleted,onClear}:Props){
  const [action,setAction]=useState<BulkLeadAction>("assign");
  const [value,setValue]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  if(selectedIds.length===0)return null;
  const actionable = action === "archive" || value !== "";
  async function confirmBulk(){
    if(!actionable||busy)return;
    if(action==="archive"&&!window.confirm(`Archive ${selectedIds.length} selected leads? They will be hidden from the active Leads list but can be restored later.`))return;
    if(action!=="archive"&&!window.confirm(`Apply ${action} to ${selectedIds.length} selected leads? This updates every selected record and records an activity event.`))return;
    setError("");setBusy(true);
    try{
      const result=await updateLeadsInBulk(organizationId,selectedIds,action,
        action==="archive"?true:action==="assign"&&value==="__unassigned__"?null:value);
      onCompleted(`${result.updated} lead${result.updated===1?"":"s"} updated.${result.unchanged?` ${result.unchanged} unchanged.`:""}`);
    }catch(e:unknown){
      const message=typeof e==="object" && e!==null && "response" in e
        ? (e as {response?:{data?:{detail?:string}}}).response?.data?.detail
        : undefined;
      setError(message || (e instanceof Error?e.message:"Bulk action failed. Refresh and try again."));
    }finally{setBusy(false);}
  }
  return <div className="cbr-bulk-wrap" role="region" aria-label="Selected leads bulk actions">
    <div className="cbr-bulk-bar">
      <span className="cbr-bulk-count"><Users size={14}/>{selectedIds.length} selected <small>· current page only</small></span>
      <label className="cbr-bulk-label">Action <select aria-label="Bulk action" disabled={busy} value={action} onChange={e=>{setAction(e.target.value as BulkLeadAction);setValue("");setError("");}}>
        <option value="assign">Assign representative</option><option value="status">Change status</option>
        <option value="priority">Change priority</option><option value="archive">Archive leads</option>
      </select></label>
      {action==="assign"&&<select aria-label="Bulk assignee" disabled={busy} value={value} onChange={e=>setValue(e.target.value)}>
        <option value="">Select team member</option><option value="__unassigned__">Unassigned</option>
        {assignees.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}
      </select>}
      {action==="status"&&<select aria-label="Bulk lead status" disabled={busy} value={value} onChange={e=>setValue(e.target.value)}><option value="">Choose status</option>
        {STATUSES.map(([v,label])=><option key={v} value={v}>{label}</option>)}
      </select>}
      {action==="priority"&&<select aria-label="Bulk priority" disabled={busy} value={value} onChange={e=>setValue(e.target.value)}><option value="">Choose priority</option><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select>}
      <button type="button" className="cbr-bulk-apply" disabled={busy||!actionable} onClick={()=>void confirmBulk()}>
        {busy?<LoaderCircle className="spin" size={14}/>:action==="archive"?<Archive size={14}/>:<CheckCircle2 size={14}/>}
        {busy?"Saving…":action==="archive"?"Archive selected":"Apply"}
      </button>
      <button type="button" className="cbr-bulk-clear" disabled={busy} onClick={onClear} aria-label="Clear selection"><X size={15}/></button>
    </div>
    {error&&<p className="cbr-bulk-error" role="alert">{error}</p>}
  </div>;
}
