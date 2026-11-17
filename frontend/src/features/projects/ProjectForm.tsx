import {useEffect,useState} from 'react';
import {ArrowLeft,ClipboardCheck,Save} from 'lucide-react';
import type {Project,ProjectDraft,ProjectOptions} from './projectsApi';

const empty=():ProjectDraft=>({contract:null,customer:'',property:'',assigned_to:null,title:'Roof Replacement',project_type:'replacement',description:'',start_date:null,end_date:null,value:'0.00'});
export default function ProjectForm({record,options,busy,onCancel,onSave,initialContract}:{record?:Project;options?:ProjectOptions;busy:boolean;onCancel:()=>void;onSave:(data:ProjectDraft)=>void;initialContract?:string|null}){
 const [form,setForm]=useState<ProjectDraft>(empty);
 useEffect(()=>{void Promise.resolve().then(()=>setForm(record?{contract:record.contract,customer:record.customer,property:record.property,assigned_to:record.assigned_to,title:record.title,project_type:record.project_type,description:record.description,start_date:record.start_date,end_date:record.end_date,value:record.value}:empty()));},[record]);
 useEffect(()=>{if(record||!initialContract||!options)return;const c=options.contracts.find(x=>x.id===initialContract);if(c)void Promise.resolve().then(()=>setForm(p=>({...p,contract:c.id,customer:c.customer,property:c.property,title:c.title,start_date:c.start_date,end_date:c.end_date,value:c.value})));},[initialContract,options,record]);
 const mutate=<K extends keyof ProjectDraft>(key:K,val:ProjectDraft[K])=>setForm(p=>({...p,[key]:val}));
 const linked=Boolean(form.contract);
 const invalid=(!form.title.trim()||!form.customer||!form.property||Number(form.value)<0||!Number.isFinite(Number(form.value))||Boolean(form.start_date&&form.end_date&&form.end_date<form.start_date));
 const unavailable=Boolean(initialContract&&options&&!options.contracts.some(c=>c.id===initialContract));
 return <div className="m10-form-page">
   <div className="m10-toolbar"><button className="m10-back" type="button" onClick={onCancel}><ArrowLeft size={16}/> Projects</button><button className="m10-btn m10-btn-red" disabled={busy||invalid||unavailable||Boolean(initialContract&&!options)} onClick={()=>onSave(form)}><Save size={16}/> {busy?'Saving...':record?'Save Changes':'Create Project'}</button></div>
   <h1>{record?'Edit Project':'Create Project'}</h1><p>Connect a signed contract or create a standalone project record.</p>{unavailable&&<div role="alert" className="m10-error">The selected signed contract is unavailable or already has a project. Return to Contracts or choose New Project to create a standalone record.</div>}
   {form.start_date&&form.end_date&&form.end_date<form.start_date&&<div role="alert" className="m10-error">The target end date must not be earlier than the start date.</div>}
   <div className="m10-form-grid"><section className="m10-card"><h3><ClipboardCheck size={17}/> Contract & Customer</h3>
     <label>Signed contract (optional)<select disabled={!!record||busy} value={form.contract||''} onChange={e=>{const c=options?.contracts.find(x=>x.id===e.target.value);setForm(p=>({...p,contract:c?.id||null,customer:c?.customer||'',property:c?.property||'',title:c?.title||'Roof Replacement',value:c?.value||'0.00',start_date:c?.start_date||null,end_date:c?.end_date||null}));}}><option value="">Manual project (without contract)</option>{options?.contracts.map(c=><option key={c.id} value={c.id}>{c.number} · {c.title}</option>)}{record?.contract&&!options?.contracts.some(c=>c.id===record.contract)&&<option value={record.contract}>{record.contract_number} (linked)</option>}</select></label>
     <label>Customer *<select value={form.customer} disabled={linked||busy||!!record} onChange={e=>setForm(p=>({...p,customer:e.target.value,property:''}))}><option value="">Select customer</option>{options?.customers.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
     <label>Property *<select value={form.property} disabled={linked||busy||!!record} onChange={e=>mutate('property',e.target.value)}><option value="">Select property</option>{options?.properties.filter(p=>p.customer_id===form.customer).map(p=><option key={p.id} value={p.id}>{p.street}, {p.city}</option>)}</select></label>
     <label>Assigned project manager<select value={form.assigned_to||''} onChange={e=>mutate('assigned_to',e.target.value||null)}><option value="">Unassigned</option>{options?.members.filter(m=>['owner','admin','sales_manager','project_manager','sales_rep'].includes(m.role)).map(m=><option key={m.id} value={m.id}>{m.name}</option>)}</select></label>
    </section><section className="m10-card"><h3>Project Information</h3>
    <label>Project name *<input value={form.title} maxLength={180} onChange={e=>mutate('title',e.target.value)}/></label>
    <label>Project type<select value={form.project_type} onChange={e=>mutate('project_type',e.target.value)}>{[['replacement','Roof Replacement'],['repair','Roof Repair'],['installation','New Roof Installation'],['inspection','Roof Inspection'],['gutters','Gutter Installation'],['other','Other']].map(([v,l])=><option value={v} key={v}>{l}</option>)}</select></label>
    <div className="m10-two"><label>Start date<input type="date" value={form.start_date||''} onChange={e=>mutate('start_date',e.target.value||null)}/></label><label>Target end date<input type="date" value={form.end_date||''} onChange={e=>mutate('end_date',e.target.value||null)}/></label></div>
    <label>Contract / Project value (USD)<input type="number" min="0" step="0.01" disabled={linked} value={form.value} onChange={e=>mutate('value',e.target.value)}/></label>
    <label>Project description<textarea rows={5} value={form.description} onChange={e=>mutate('description',e.target.value)} placeholder="Summarize the work and location..."/></label>
    </section></div>
  </div>;
}
