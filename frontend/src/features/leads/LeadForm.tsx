import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CalendarDays, ChevronRight, ClipboardList, Home, Save, ShieldCheck, UserRound, Wrench, X } from "lucide-react";
import { addLeadNote, addLeadTask, findDuplicates, formatLeadLabel, getLead, invalidateLeads, LEAD_SERVICES,
  LEAD_SOURCES, listAssignees, listLeadAttachments, saveLead, uploadLeadAttachments, type Lead, type LeadInput } from "./leadsApi";

import LeadPropertyMap from "./components/LeadPropertyMap";
import LeadPropertyPhoto from "./components/LeadPropertyPhoto";
import { clearPropertyPhoto, selectPropertyPhoto } from "./propertyPhotoApi";
import { LeadAttachmentPicker, LeadSavedAttachments } from "./components/LeadAttachments";

type Props={organizationId:string;editingId?:string;onBack:()=>void;onSaved:(id:string)=>void};
const initial:LeadInput={first_name:"",last_name:"",phone:"",email:"",preferred_contact_methods:["phone"],
 customer_type:"residential",property_street:"",property_unit:"",property_city:"",property_state:"",property_postal_code:"",property_country:"United States",
 source:"website",source_detail:"",status:"new",priority:"medium",service_needed:"roof_repair",roof_type:"",urgency:"",budget_min:null,budget_max:null,
 description:"",expected_close_date:null,team_name:"",tags:[],insurance_related:false,storm_damage:false,assigned_to:null};
function mapFields(lead:Lead):LeadInput{return {
 first_name:lead.first_name,last_name:lead.last_name,phone:lead.phone,email:lead.email,preferred_contact_methods:lead.preferred_contact_methods,
 customer_type:lead.customer_type,property_street:lead.property_street,property_unit:lead.property_unit,property_city:lead.property_city,
 property_state:lead.property_state,property_postal_code:lead.property_postal_code,property_country:lead.property_country,
 source:lead.source,source_detail:lead.source_detail,status:lead.status,priority:lead.priority,service_needed:lead.service_needed,
 roof_type:lead.roof_type,urgency:lead.urgency,budget_min:lead.budget_min,budget_max:lead.budget_max,description:lead.description,
 expected_close_date:lead.expected_close_date,team_name:lead.team_name,tags:lead.tags,insurance_related:lead.insurance_related,
 storm_damage:lead.storm_damage,assigned_to:lead.assigned_to,
};}
const inputError=(error:unknown)=>{
 if(error&&typeof error==="object"&&"response" in error){
  const data=(error as {response?:{data?:{detail?:string;errors?:Record<string,string[]>}}}).response?.data;
  if(data?.detail)return data.detail;
  if(data?.errors)return Object.entries(data.errors).map(([key,val])=>`${key}: ${Array.isArray(val)?val.join(", "):String(val)}`).join("; ");
 }
 return error instanceof Error?error.message:"Request failed. Please check your fields and try again.";
};
// Fetch the existing lead before mounting the editor. This prevents asynchronous
// query results from overwriting form state during an edit and avoids setState in an effect.
export function LeadForm({organizationId,editingId,onBack,onSaved}:Props){
 const {data:existing,isPending:loading,isError:loadError}=useQuery({
  queryKey:["leads","detail",organizationId,editingId],
  queryFn:()=>getLead(organizationId,editingId!),
  enabled:!!editingId,retry:false,
 });
 const {data:assignees=[]}=useQuery({
  queryKey:["leads","assignees",organizationId],
  queryFn:()=>listAssignees(organizationId),retry:false,
 });
 if(editingId&&loading)return <div className="cbr-lead-empty">Loading record for editing…</div>;
 if(editingId&&(loadError||!existing))return <div className="cbr-lead-empty" role="alert">Unable to load this lead for editing. <button type="button" className="cbr-lead-secondary" onClick={onBack}>Back to Leads</button></div>;
 return <LeadFormEditor
  key={`${organizationId}:${editingId??"new"}`}
  organizationId={organizationId}
  editingId={editingId}
  onBack={onBack}
  onSaved={onSaved}
  initialValues={existing?mapFields(existing):initial}
  assignees={assignees}
 />;
}

type FormEditorProps=Props & {
 initialValues:LeadInput;
 assignees:Awaited<ReturnType<typeof listAssignees>>;
};
function LeadFormEditor({organizationId,editingId,onBack,onSaved,initialValues,assignees}:FormEditorProps){
 // Only initialize once at mount; edits made by the user survive query refetches.
 const [form,setForm]=useState<LeadInput>(()=>({
  ...initialValues,
  preferred_contact_methods:[...(initialValues.preferred_contact_methods??[])],
  tags:[...(initialValues.tags??[])],
 }));
 const [note,setNote]=useState("");const [tagText,setTagText]=useState("");
 const [followUp,setFollowUp]=useState(false);const [followUpDate,setFollowUpDate]=useState("");const [followUpTitle,setFollowUpTitle]=useState("Contact lead");
 const [busy,setBusy]=useState(false);const [error,setError]=useState("");
 const [files,setFiles]=useState<File[]>([]);
 const [propertyPhoto,setPropertyPhoto]=useState<File|null>(null);
 const [propertyPhotoUploadId,setPropertyPhotoUploadId]=useState<string|null>(null);
 const [removePropertyPhoto,setRemovePropertyPhoto]=useState(false);
 const [savedLeadId,setSavedLeadId]=useState<string|undefined>(editingId);
 const {data: stored=[]}=useQuery({queryKey:["leads","attachments",organizationId,savedLeadId],
  queryFn:()=>listLeadAttachments(organizationId,savedLeadId!),enabled:!!savedLeadId,retry:false});
 const [duplicates,setDuplicates]=useState<Array<{id:string;name:string;phone:string;email:string}>>([]);
 const queryClient=useQueryClient();
 const change=(key:keyof LeadInput,value:LeadInput[typeof key])=>setForm(old=>({...old,[key]:value}));
 const text=(key:keyof LeadInput,label:string,required=false,placeholder="",type="text")=><label className="cbr-lead-field"><span>{label}{required&&<b> *</b>}</span><input type={type} value={String(form[key]??"")} required={required} placeholder={placeholder} onChange={e=>change(key,(key==="budget_min"||key==="budget_max")&&!e.target.value?null:e.target.value)}/></label>;
 const choice=(key:keyof LeadInput,label:string,options:readonly string[],required=false,disabled=false)=><label className="cbr-lead-field"><span>{label}{required&&<b> *</b>}</span><select value={String(form[key]??"")} required={required} disabled={disabled} onChange={e=>change(key,e.target.value)}>{options.map(s=><option key={s} value={s}>{formatLeadLabel(s)}</option>)}</select></label>; // module3c1
 const checkDuplicate=async()=>{
  const email=(form.email||"").trim();const phone=form.phone||"";
  if(!email&&!phone)return;
  try{const found=await findDuplicates(organizationId,email,phone);setDuplicates(found.filter(x=>x.id!==editingId));}catch{setDuplicates([]);}
 };
 const togglePref=(key:string)=>{
  const next=new Set(form.preferred_contact_methods||[]);
  if(key==="any")change("preferred_contact_methods",next.has(key)?[]:["any"]);
  else{next.delete("any");if(next.has(key))next.delete(key);else next.add(key);change("preferred_contact_methods",Array.from(next));}
 };
 const addTag=()=>{const tag=tagText.trim();if(!tag)return;
  const existingTags=form.tags||[];
  if(existingTags.length>=20||existingTags.some(x=>x.toLowerCase()===tag.toLowerCase())){setTagText("");return;}
  change("tags",[...existingTags,tag.slice(0,40)]);setTagText("");
 };
 const save=async(event:FormEvent<HTMLFormElement>)=>{
  event.preventDefault();setError("");setBusy(true);
  // Track persistence locally as well as in React state: setState is asynchronous.
  // Once a lead is created, retrying inside this form PATCHes the SAME record.
  let persistedId=savedLeadId;
  try{
   const lead=await saveLead(organizationId,form,persistedId);
   persistedId=lead.id;
   setSavedLeadId(lead.id);
   await invalidateLeads(queryClient,organizationId);
   for(const file of files){
    await uploadLeadAttachments(organizationId,lead.id,[file]);
    setFiles(old=>old.filter(f=>f!==file));
    await queryClient.invalidateQueries({queryKey:["leads","attachments",organizationId,lead.id]});
   }
   // Designated property photo uses existing private LeadAttachment storage.
   // Keep the uploaded attachment ID on failure so retry does not upload twice.
   if(propertyPhoto){
    let photoId=propertyPhotoUploadId;
    if(!photoId){
      const attachments=await uploadLeadAttachments(organizationId,lead.id,[propertyPhoto]);
      photoId=attachments[0].id;
      setPropertyPhotoUploadId(photoId);
    }
    await selectPropertyPhoto(organizationId,lead.id,photoId);
    setPropertyPhoto(null);setPropertyPhotoUploadId(null);setRemovePropertyPhoto(false);
    await queryClient.invalidateQueries({queryKey:["leads","property-photo",organizationId,lead.id]});
    await queryClient.invalidateQueries({queryKey:["leads","attachments",organizationId,lead.id]});
    await queryClient.invalidateQueries({queryKey:["pipeline","board",organizationId]});
   } else if(removePropertyPhoto){
    await clearPropertyPhoto(organizationId,lead.id);
    setRemovePropertyPhoto(false);
    await queryClient.invalidateQueries({queryKey:["leads","property-photo",organizationId,lead.id]});
    await queryClient.invalidateQueries({queryKey:["pipeline","board",organizationId]});
   }
   if(note.trim()){
    await addLeadNote(organizationId,lead.id,note.trim());
    setNote("");
   }
   if(followUp){
    await addLeadTask(organizationId,lead.id,{title:followUpTitle.trim()||"Contact lead",due_at:followUpDate?new Date(followUpDate).toISOString():null});
    setFollowUp(false);
   }
   await invalidateLeads(queryClient,organizationId);
   onSaved(lead.id);
  }catch(e){
    const reason=inputError(e);
    setError(persistedId
      ? `Lead record saved. ${reason} Remaining files stay selected. Choose Save again to retry on this same lead, or open the existing lead from the list.`
      : `Lead could not be saved. ${reason}`);
  }finally{setBusy(false);}
 };
 return <form className="cbr-lead-form-page" onSubmit={save}>
  <header className="cbr-leads-top"><div><button type="button" className="cbr-lead-breadcrumb" onClick={onBack}><ArrowLeft size={15}/> Leads <ChevronRight size={14}/>{editingId?"Edit Lead":"Add New Lead"}</button>
    <h1>{editingId?"Edit Lead":"Add New Lead"}</h1><p>Capture roofing inquiries and build a complete lead record.</p></div>
    <div className="cbr-lead-top-actions"><button type="button" className="cbr-lead-secondary" onClick={onBack}><X size={15}/> Cancel</button><button className="cbr-lead-primary" type="submit" disabled={busy}><Save size={16}/>{busy?"Saving…":savedLeadId&&!editingId?"Retry / Finish Save":editingId?"Save Changes":"Save Lead"}</button></div>
  </header>
  {error&&<p role="alert" className="cbr-lead-error">{error}</p>}
  <div className="cbr-lead-steps"><div><b>1</b><span>Customer Information<small>Contact details</small></span></div><div><b>2</b><span>Property Information<small>Job location</small></span></div><div><b>3</b><span>Service Details<small>Roofing work</small></span></div><div><b>4</b><span>Additional Information<small>Source & assignment</small></span></div></div>
  <div className="cbr-lead-form-grid"><div className="cbr-lead-form-main">
    <section className="cbr-lead-card"><h2><UserRound size={19}/> Customer Information</h2><div className="cbr-lead-form-cols cbr-lead-customer-grid">
      {text("first_name","First Name",true,"First name")}{text("last_name","Last Name",true,"Last name")}
      <div className="cbr-lead-field cbr-lead-span2 cbr-lead-pref"><span>Preferred Contact Method</span><div className="cbr-lead-checks">{["phone","email","sms","any"].map(x=><label key={x}><input type="checkbox" checked={(form.preferred_contact_methods||[]).includes(x)} onChange={()=>togglePref(x)}/>{formatLeadLabel(x)}</label>)}</div></div>
      <label className="cbr-lead-field"><span>Phone Number <b>*</b></span><input required type="tel" value={form.phone||""} onChange={e=>change("phone",e.target.value)} onBlur={checkDuplicate} placeholder="(512) 555-0100"/></label>
      <label className="cbr-lead-field"><span>Email Address</span><input type="email" value={form.email||""} onChange={e=>change("email",e.target.value)} onBlur={checkDuplicate} placeholder="client@example.com"/></label>
      <div className="cbr-lead-field cbr-lead-customer-type"><span>Customer Type</span>
       <div className="cbr-lead-priority cbr-lead-type-options">{(["residential","commercial"] as const).map(kind=><button
         key={kind} type="button" aria-pressed={form.customer_type===kind}
         className={form.customer_type===kind?"active residential":""}
         onClick={()=>change("customer_type",kind)}>{formatLeadLabel(kind)}</button>)}</div>
      </div>
    </div>{duplicates.length>0&&<div className="cbr-lead-warning">Possible duplicate: {duplicates.map(d=>d.name).join(", ")}. Verify before saving.</div>}</section>
    <section className="cbr-lead-card"><h2><Home size={19}/> Property Information</h2>
      <div className="cbr-lead-property-layout">
        <div className="cbr-lead-property-fields">
          <div className="cbr-lead-property-street">{text("property_street","Property Address",true,"Street address")}</div>
          <div>{text("property_unit","Apt / Unit",false,"Optional")}</div>
          {text("property_city","City",true)}{text("property_state","State",true)}
          {text("property_postal_code","ZIP / Postal Code",true)}
          <div className="cbr-lead-property-country">{text("property_country","Country",true)}</div>
        </div>
        <LeadPropertyMap street={form.property_street} unit={form.property_unit}
          city={form.property_city} state={form.property_state}
          postal={form.property_postal_code} country={form.property_country}/>
      </div>
      <LeadPropertyPhoto organizationId={organizationId} leadId={savedLeadId}
        selected={propertyPhoto} removed={removePropertyPhoto} disabled={busy}
        onSelect={file=>{setPropertyPhoto(file);setPropertyPhotoUploadId(null);if(file)setRemovePropertyPhoto(false);}}
        onRemoveExisting={()=>{setPropertyPhoto(null);setPropertyPhotoUploadId(null);setRemovePropertyPhoto(true);}}/>
    </section>
    <section className="cbr-lead-card"><h2><Wrench size={19}/> Service Details</h2><div className="cbr-lead-form-cols">
      {choice("service_needed","Service Needed",LEAD_SERVICES,true)}
      {text("roof_type","Roof Type",false,"e.g., Asphalt Shingle")}
      {choice("urgency","Urgency",["","asap","within_1_week","within_1_month","within_1_3_months","flexible"])}
      <div className="cbr-lead-budget-row">{text("budget_min","Estimated Budget Min",false,"0.00","number")}{text("budget_max","Estimated Budget Max",false,"0.00","number")}</div>
      <label className="cbr-lead-field cbr-lead-all"><span>Describe the roofing issue or customer request</span><textarea maxLength={5000} rows={3} value={form.description||""} onChange={e=>change("description",e.target.value)} placeholder="Describe the roof condition, damage or requested work…"/><small>{(form.description||"").length}/5000</small></label>
      <div className="cbr-lead-checks cbr-lead-all"><label><input type="checkbox" checked={!!form.storm_damage} onChange={e=>change("storm_damage",e.target.checked)}/> Storm Damage</label><label><input type="checkbox" checked={!!form.insurance_related} onChange={e=>change("insurance_related",e.target.checked)}/> Insurance Related</label></div>
    </div></section>
    <section className="cbr-lead-card"><h2><CalendarDays size={19}/> Follow-Up & Reminder</h2><label className="cbr-lead-checks"><input type="checkbox" checked={followUp} onChange={e=>setFollowUp(e.target.checked)}/> Create initial follow-up task</label>
      {followUp&&<div className="cbr-lead-form-cols"> <label className="cbr-lead-field"><span>Reminder Title</span><input maxLength={255} value={followUpTitle} onChange={e=>setFollowUpTitle(e.target.value)}/></label>
      <label className="cbr-lead-field"><span>Due Date & Time</span><input type="datetime-local" value={followUpDate} onChange={e=>setFollowUpDate(e.target.value)}/></label></div>}
      <p className="cbr-lead-muted">This creates a real lead task. Inspection appointments become available when Appointments is connected.</p>
    </section>
  </div><aside className="cbr-lead-form-side">
    <section className="cbr-lead-card"><h2><ShieldCheck size={19}/> Lead Source & Status</h2><div className="cbr-lead-form-cols">
      {choice("source","Lead Source",LEAD_SOURCES,true)}
      {choice("status","Lead Stage",["new","contacted","inspection_scheduled","inspection_completed","estimate_sent","negotiation",...(form.status==="won"||form.status==="lost"?[form.status]:[])],true,form.status==="won"||form.status==="lost")}
      <p className="cbr-lead-muted cbr-lead-all">Won/Lost and reopening are handled in Sales Pipeline with closure history.</p>
      <div className="cbr-lead-all">{text("source_detail","Source Detail",false,"Optional referral or campaign")}</div>
      <div className="cbr-lead-field cbr-lead-all"><span>Priority</span><div className="cbr-lead-priority">{["low","medium","high"].map(level=><button key={level} type="button" aria-pressed={form.priority===level} className={form.priority===level?"active "+level:""} onClick={()=>change("priority",level)}>{formatLeadLabel(level)}</button>)}</div></div>
    </div><h2 className="cbr-lead-subtitle"><UserRound size={17}/> Assignment</h2><label className="cbr-lead-field"><span>Assign To</span><select value={form.assigned_to||""} onChange={e=>change("assigned_to",e.target.value||null)}><option value="">Unassigned</option>{assignees.map(a=><option key={a.id} value={a.id}>{a.name} — {formatLeadLabel(a.role)}</option>)}</select></label>
      {text("team_name","Team",false,"Optional sales team")}{text("expected_close_date","Expected Close Date",false,"","date")}
    </section>
    <section className="cbr-lead-card"><h2><ClipboardList size={19}/> Internal Notes</h2><textarea maxLength={5000} rows={5} value={note} onChange={e=>setNote(e.target.value)} placeholder="Add an internal note when saving this lead…"/><p className="cbr-lead-muted">{note.length}/5000</p>
      <h2 className="cbr-lead-subtitle">Tags</h2><div className="cbr-lead-tags">{form.tags?.map(t=><span key={t}>{t}<button type="button" aria-label={`Remove ${t}`} onClick={()=>change("tags",(form.tags||[]).filter(x=>x!==t))}><X size={13}/></button></span>)}</div>
      <div className="cbr-lead-tag-input"><input maxLength={40} placeholder="Add a tag" value={tagText} onChange={e=>setTagText(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"){e.preventDefault();addTag();}}}/><button type="button" className="cbr-lead-secondary" onClick={addTag}>+ Add</button></div>
      <h2 className="cbr-lead-subtitle">Attachments</h2>
      <LeadAttachmentPicker files={files} onChange={setFiles} disabled={busy} storedCount={stored.length}/>
      {savedLeadId && <LeadSavedAttachments organizationId={organizationId} leadId={savedLeadId} canDelete/>}
      <p className="cbr-lead-muted">Selected files upload securely when you save the lead.</p>
    </section>
  </aside></div>
 </form>;
}
