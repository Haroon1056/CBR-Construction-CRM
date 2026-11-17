import { useEffect, useMemo, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { useNavigate } from 'react-router-dom';
import {
  ArrowLeft, CheckCircle2, ChevronLeft, ChevronRight, ClipboardCheck,
  Clock3, Copy, DollarSign, Download, FilePlus2, FileSignature, FileText,
  House, Link2, Paperclip, Pencil, Plus, Search, Send, ShieldCheck, Trash2, XCircle,
} from 'lucide-react';
import { getApiError } from '../../lib/api';
import EstimatePropertyPhoto from '../estimates/EstimatePropertyPhoto';
import { estimateDetail } from '../estimates/estimatesApi';
import {
  addAttachment, contractOptions, createSigningLink, downloadAttachment, getContract,
  getContractPdf, listContracts, removeAttachment, saveContract, setContractStatus, signAsContractor,
  type Contract, type ContractDraft, type ContractItem,
} from './contractsApi';
import './contracts.css';


type Props={organizationId:string;role?:string};
const fmt=(v:unknown)=>Number(v||0).toLocaleString('en-US',{style:'currency',currency:'USD'});
const dateText=(s:string|null)=>s?new Date(`${s}T12:00:00`).toLocaleDateString('en-US',{month:'short',day:'numeric',year:'numeric'}):'—';
const emptyItem=():ContractItem=>({description:'',category:'materials',brand:'',unit:'each',quantity:'1',unit_price:'0',sort_order:0});
const defaultTerms='The contractor will perform the described work using commercially reasonable care. Changes to scope, price, or timeline require documented mutual agreement. Customer must provide reasonable site access. Applicable law governs this agreement.';
const newDraft=():ContractDraft=>{
  const today=new Date();const end=new Date(today);end.setDate(end.getDate()+30);
  return {estimate:null,customer:'',property:'',assigned_to:null,title:'Residential Roofing Contract',template:'residential_roofing',contract_date:today.toISOString().slice(0,10),valid_until:end.toISOString().slice(0,10),start_date:null,end_date:null,
    scope_of_work:'',payment_terms:'50% deposit on acceptance; remaining 50% upon completion.',terms_and_conditions:defaultTerms,warranty_terms:'Warranty coverage to be agreed in writing. Manufacturer warranties, if any, are subject to their applicable terms.',notes:'',deposit_percent:'50',payment_method:'Bank transfer or check',items:[emptyItem()]};
};
function toDraft(c:Contract):ContractDraft{return {estimate:c.estimate,customer:c.customer,property:c.property,assigned_to:c.assigned_to,title:c.title,template:c.template,contract_date:c.contract_date,valid_until:c.valid_until,start_date:c.start_date,end_date:c.end_date,scope_of_work:c.scope_of_work,payment_terms:c.payment_terms,terms_and_conditions:c.terms_and_conditions,warranty_terms:c.warranty_terms,notes:c.notes,deposit_percent:c.deposit_percent,payment_method:c.payment_method,items:c.items.length?c.items:[emptyItem()]};}
const labelled=(value:string)=>value.replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase());

/** Safe formatted text: renders Markdown emphasis without injecting HTML. */
function ContractFormattedText({value}:{value:string}){
  return <div className="m9-preserve m9-contract-prose">{(value || 'Not specified.').split('\n').map((line,index)=>{
    const trimmed=line.trim();
    const bullet=/^[-*]\s+/.test(trimmed);
    const body=bullet?trimmed.replace(/^[-*]\s+/, ''):trimmed.replace(/^#{1,6}\s+/, '');
    const segments=body.split(/(\*\*[^*]+\*\*|(?<!\*)\*[^*]+\*(?!\*))/g);
    return <p key={index} className={bullet?'m9-prose-bullet':''}>
      {bullet && <span aria-hidden="true">• </span>}
      {segments.map((segment,i)=>segment.startsWith('**')&&segment.endsWith('**')?
        <strong key={i}>{segment.slice(2,-2)}</strong>:
        segment.startsWith('*')&&segment.endsWith('*')?<em key={i}>{segment.slice(1,-1)}</em>:segment)}
    </p>;
  })}</div>;
}

export default function ContractsWorkspace({organizationId,role}:Props){
  const qc=useQueryClient();const navigate = useNavigate();const [params,setParams]=useSearchParams();
  const [view,setView]=useState<'list'|'builder'|'detail'>('list');
  const [selectedId,setSelectedId]=useState<string|null>(null);
  const [rowId,setRowId]=useState<string|null>(null);
  const [draft,setDraft]=useState<ContractDraft>(newDraft);
  const [page,setPage]=useState(1);const [search,setSearch]=useState('');const [statusFilter,setStatusFilter]=useState('');
  const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [notice,setNotice]=useState('');
  const [signName,setSignName]=useState('');const [signConsent,setSignConsent]=useState(false);
  const [shareUrl,setShareUrl]=useState('');
  const conversionRef=useRef('');
  const canWrite=['owner','admin','sales_manager','sales_rep','project_manager'].includes(role||'');
  const manager=['owner','admin','sales_manager'].includes(role||'');
  const list=useQuery({queryKey:['contracts',organizationId,page,search,statusFilter],queryFn:()=>listContracts(organizationId,page,search,statusFilter),enabled:view==='list'});
  const opts=useQuery({queryKey:['contract-options',organizationId],queryFn:()=>contractOptions(organizationId),staleTime:30_000});
  const record=useQuery({queryKey:['contract-detail',organizationId,selectedId],queryFn:()=>getContract(organizationId,selectedId!),enabled:!!selectedId&&(view==='detail'||view==='builder'),staleTime:15_000});
  const rows=list.data?.results||[];
  const active=rows.find(x=>x.id===rowId)||rows[0];
  const activeDetail=useQuery({queryKey:['contract-detail',organizationId,active?.id],queryFn:()=>getContract(organizationId,active!.id),enabled:view==='list'&&!!active?.id,staleTime:30_000});
  const linkedEstimate=opts.data?.estimates.find(x=>x.id===draft.estimate);
  const amount=useMemo(()=>linkedEstimate?Number(linkedEstimate.total):(draft.estimate&&record.data?.estimate===draft.estimate)?Number(record.data.amount):draft.items.reduce((v,i)=>v+Number(i.quantity||0)*Number(i.unit_price||0),0),[linkedEstimate,draft.items,draft.estimate,record.data]);
  const deposit=Math.round(amount*Number(draft.deposit_percent||0))/100;
  const close=()=>{setView('list');setSelectedId(null);setError('');setNotice('');setShareUrl('');};
  const mutate=<K extends keyof ContractDraft>(key:K,value:ContractDraft[K])=>setDraft(previous=>({...previous,[key]:value}));
  const refresh=async(id?:string)=>{await qc.invalidateQueries({queryKey:['contracts',organizationId]});await qc.invalidateQueries({queryKey:['contract-options',organizationId]});if(id)await qc.invalidateQueries({queryKey:['contract-detail',organizationId,id]});};
  const edit=(c?:Contract)=>{setSelectedId(c?.id||null);setDraft(c?toDraft(c):newDraft());setError('');setNotice('');setShareUrl('');setView('builder');};
  const preview=(id:string)=>{setSelectedId(id);setError('');setNotice('');setShareUrl('');setView('detail');};
  async function chooseEstimate(estimateId:string){
    if(!estimateId){setDraft(x=>({...x,estimate:null}));return;}
    setBusy(true);setError('');try{
      const e=await estimateDetail(organizationId,estimateId);
      if(e.status!=='approved')throw new Error('Only approved estimates can be converted.');
      setDraft(x=>({...x,estimate:e.id,customer:e.customer,property:e.property,assigned_to:e.assigned_to,title:e.title.replace('Estimate','Contract'),
        scope_of_work:e.project_summary||e.title,payment_terms:e.payment_terms||x.payment_terms,notes:e.notes,
        items:e.items.map((item,index)=>({category:item.category,description:item.description,brand:item.brand,unit:item.unit,quantity:item.quantity,unit_price:item.unit_price,sort_order:index}))}));
    }catch(err){setError(getApiError(err));}finally{setBusy(false);}
  }
  const estimateFromUrl=params.get('estimate');
  useEffect(()=>{
    if(!estimateFromUrl||conversionRef.current===estimateFromUrl||!organizationId)return;
    conversionRef.current=estimateFromUrl;
    // Async callback, not a synchronous state update inside an effect.
    void estimateDetail(organizationId,estimateFromUrl).then(e=>{
      if(e.status!=='approved')throw new Error('Estimate must be approved to convert into a contract.');
      const d=newDraft();setDraft({...d,estimate:e.id,customer:e.customer,property:e.property,assigned_to:e.assigned_to,title:e.title.replace('Estimate','Contract'),scope_of_work:e.project_summary||e.title,payment_terms:e.payment_terms||d.payment_terms,
        notes:e.notes,items:e.items.map((i,index)=>({description:i.description,category:i.category,brand:i.brand,unit:i.unit,quantity:i.quantity,unit_price:i.unit_price,sort_order:index}))});
      setView('builder');setSelectedId(null);setParams({}, {replace:true});
    }).catch(e=>{setError(getApiError(e));setParams({}, {replace:true});});
  },[estimateFromUrl,organizationId,setParams]);
  async function save(){if(busy)return;setBusy(true);setError('');try{
    const payload:ContractDraft={...draft,items:draft.items.filter(i=>i.description.trim()).map((i,index)=>({...i,sort_order:index}))};
    const c=await saveContract(organizationId,payload,selectedId||undefined);
    setSelectedId(c.id);setNotice('Contract saved successfully.');setView('detail');await refresh(c.id);
  }catch(e){setError(getApiError(e));}finally{setBusy(false);}}
  async function updateStatus(value:'sent'|'void',id:string){if(busy)return;if(value==='void'&&!window.confirm('Void this unsigned contract? This will revoke its signing link.'))return;setBusy(true);setError('');try{await setContractStatus(organizationId,id,value);await refresh(id);setNotice(value==='sent'?'Marked Sent in CRM. No email has been sent.':'Contract voided and signing link revoked.');}catch(e){setError(getApiError(e));}finally{setBusy(false);}}
  async function generateLink(id:string){if(busy)return;setBusy(true);setError('');try{const response=await createSigningLink(organizationId,id);const url=`${window.location.origin}/contract-sign/${response.token}`;setShareUrl(url);setNotice('Customer signing link generated. Copy and share privately; no email was sent.');await refresh(id);}catch(e){setError(getApiError(e));}finally{setBusy(false);}}
  async function contractorSign(id:string){if(busy||!signConsent||signName.trim().length<2)return;setBusy(true);setError('');try{await signAsContractor(organizationId,id,signName.trim());setSignName('');setSignConsent(false);setNotice('Contractor typed signature recorded.');await refresh(id);}catch(e){setError(getApiError(e));}finally{setBusy(false);}}
  async function upload(id:string,file:File){if(busy)return;setBusy(true);setError('');try{await addAttachment(organizationId,id,file);await refresh(id);setNotice('Attachment saved to private contract storage.');}catch(e){setError(getApiError(e));}finally{setBusy(false);}}
  async function deleteAttachment(id:string,attachment:string){if(busy||!window.confirm('Delete this draft attachment?'))return;setBusy(true);setError('');try{await removeAttachment(organizationId,id,attachment);await refresh(id);}catch(e){setError(getApiError(e));}finally{setBusy(false);}}
  const renderLabel=(label:string,key:keyof ContractDraft,type='text')=><label>{label}<input type={type} value={String(draft[key]??'')} onChange={e=>mutate(key,(type==='date'?(e.target.value||null):e.target.value) as never)}/></label>;
  const selected=record.data;
  const customer=opts.data?.customers.find(x=>x.id===draft.customer);
  const property=opts.data?.properties.find(x=>x.id===draft.property);
  const previewRecord=view==='detail'?selected:null;
  const effectiveValue=previewRecord?Number(previewRecord.amount):amount;
  return <div className="m9-page">
    {view==='list'?<>
      <div className="m9-head"><div><h1>Contracts</h1><p>Manage roofing contracts, agreements and signatures.</p></div><div className="m9-actions">{canWrite&&<button className="m9-primary" onClick={()=>edit()}><Plus size={15}/> New Contract</button>}</div></div>
      <div className="m9-directory">
        <div className="m9-directory-main">
          <div className="m9-stats">{[
            {name:'Total Contracts',value:list.data?.stats.total??'—',icon:FileText},
            {name:'Sent for Signature',value:list.data?.stats.sent??'—',icon:Send},
            {name:'Draft',value:list.data?.stats.draft??'—',icon:Clock3},
            {name:'Signed',value:list.data?.stats.signed??'—',icon:CheckCircle2},
            {name:'Void',value:list.data?.stats.void??'—',icon:XCircle},
            {name:'Total Contract Value',value:fmt(list.data?.stats.total_value),icon:DollarSign},
          ].map(v=><div className="m9-stat" key={v.name}><v.icon size={23}/><span>{v.name}<strong>{v.value}</strong></span></div>)}</div>
          <div className="m9-filters"><label><Search size={16}/><input placeholder="Search contracts, customer or address…" value={search} onChange={e=>{setSearch(e.target.value);setPage(1);}}/></label><select value={statusFilter} onChange={e=>{setStatusFilter(e.target.value);setPage(1);}}><option value="">All statuses</option>{['draft','sent','signed','void'].map(s=><option value={s} key={s}>{labelled(s)}</option>)}</select></div>
          <div className="m9-table-wrap"><table className="m9-table"><thead><tr><th>#</th><th>Customer</th><th>Property</th><th>Contract Date</th><th>Start</th><th>End</th><th>Value</th><th>Status</th><th>Actions</th></tr></thead><tbody>
            {rows.map(c=><tr key={c.id} className={active?.id===c.id?'m9-active-row':''}><td><button className="m9-link" onClick={()=>{setRowId(c.id);}}>{c.number}</button></td><td><button className="m9-link m9-customer" onClick={()=>setRowId(c.id)}>{c.customer_name}</button></td><td><div className="m9-property-cell"><EstimatePropertyPhoto organizationId={organizationId} customerId={c.customer} propertyId={c.property}/><span>{c.property_address}</span></div></td><td>{dateText(c.contract_date)}</td><td>{dateText(c.start_date)}</td><td>{dateText(c.end_date)}</td><td><b>{fmt(c.amount)}</b></td><td><span className={`m9-status ${c.status}`}>{labelled(c.status)}</span></td><td><button onClick={()=>preview(c.id)}>View</button></td></tr>)}
            {!list.isPending&&!rows.length&&<tr><td colSpan={9} className="m9-empty">No contracts found. Create one from an approved estimate.</td></tr>}
          </tbody></table></div>
          <div className="m9-pagination"><span>Showing {rows.length} of {list.data?.count||0} contracts · Page {page}</span><button disabled={page<=1} onClick={()=>setPage(x=>x-1)}><ChevronLeft size={15}/></button><button disabled={page*20>=(list.data?.count||0)} onClick={()=>setPage(x=>x+1)}><ChevronRight size={15}/></button></div>
        </div>
        <aside className="m9-directory-side"><section className="m9-panel"><h3>Contract Summary</h3>{active?<><div className="m9-summary-photo"><EstimatePropertyPhoto organizationId={organizationId} customerId={active.customer} propertyId={active.property}/><div><strong>{active.number}</strong><span className={`m9-status ${active.status}`}>{labelled(active.status)}</span><p>{active.property_address}</p></div></div><div className="m9-mini-list"><span>Customer</span><b>{active.customer_name}</b><span>Contract date</span><b>{dateText(active.contract_date)}</b><span>Start / End</span><b>{dateText(active.start_date)} / {dateText(active.end_date)}</b><span>Total value</span><b>{fmt(active.amount)}</b></div><button className="m9-primary m9-wide" onClick={()=>preview(active.id)}>View Contract</button></>:<p>Select a contract to view its summary.</p>}</section>
          <section className="m9-panel"><h3>Contract Actions</h3><div className="m9-side-buttons"><button disabled={!active} onClick={()=>active&&void getContractPdf(organizationId,active.id)}><Download size={15}/> View & Download PDF</button><button disabled={!active||active.status!=='draft'||!canWrite} onClick={()=>active&&edit(active)}><Pencil size={15}/> Edit Contract</button><button disabled={!active||active.status!=='sent'||!canWrite} onClick={()=>active&&preview(active.id)}><Link2 size={15}/> Signing Link</button><button disabled={!active||!['draft','sent'].includes(active.status)||!manager||busy} onClick={()=>active&&void updateStatus('void',active.id)}><XCircle size={15}/> Mark as Void</button></div></section>
          <section className="m9-panel"><h3>Recent Activity</h3>{activeDetail.isPending?<p>Loading…</p>:activeDetail.data?.history?.length?<div className="m9-timeline">{activeDetail.data.history.slice(0,5).map((e,i)=><div key={`${e.at}-${i}`}><i/><strong>{labelled(e.action)}</strong><small>{new Date(e.at).toLocaleString()}</small></div>)}</div>:<p>No recent activity.</p>}</section>
        </aside>
      </div>
    </>:<>
      <div className="m9-head"><div><button className="m9-back" onClick={close}><ArrowLeft size={14}/> Contracts</button><h1>{view==='builder'?(selectedId?'Edit Contract':'Create Contract'):'Contract Preview'}</h1><p>Build and manage a professional agreement from verified CRM records.</p></div><div className="m9-actions">{view==='builder'?<><button disabled={busy||!canWrite} onClick={()=>void save()}>Save as Draft</button>{selectedId&&<button onClick={()=>setView('detail')}>Preview</button>}</>:<><button disabled={!selected||selected.status!=='draft'||!canWrite} onClick={()=>selected&&edit(selected)}><Pencil size={15}/> Edit Contract</button><button disabled={!selected} onClick={()=>selected&&void getContractPdf(organizationId,selected.id)}><Download size={15}/> Download PDF</button></>}</div></div>
      {error&&<div role="alert" className="m9-error">{error}</div>}{notice&&<div role="status" className="m9-notice">{notice}</div>}
      <div className="m9-steps">{['Contract Details','Scope of Work','Pricing & Payment','Terms & Conditions','Review & Sign'].map((s,i)=><div key={s}><b>{i+1}</b><span>{s}</span></div>)}</div>
      <div className="m9-builder-grid">
        <div className="m9-left">
          {view==='builder'?<>
            <section className="m9-panel"><h3><FileText size={17}/> Contract Information</h3><div className="m9-fields">{renderLabel('Contract Title','title')}{renderLabel('Contract Date','contract_date','date')}{renderLabel('Valid Until','valid_until','date')}<label>Contract Type<select value={draft.template} onChange={e=>mutate('template',e.target.value)}><option value="residential_roofing">Residential Roofing</option><option value="commercial_roofing">Commercial Roofing</option><option value="roof_repair">Roof Repair</option></select></label></div><label>Import Approved Estimate<select value={draft.estimate||''} onChange={e=>void chooseEstimate(e.target.value)}><option value="">Manual Contract / No Estimate</option>{opts.data?.estimates.map(e=><option value={e.id} key={e.id}>{e.number} — {e.title} ({fmt(e.total)})</option>)}{draft.estimate&&!opts.data?.estimates.some(e=>e.id===draft.estimate)&&<option value={draft.estimate}>Linked approved estimate</option>}</select></label></section>
            <section className="m9-panel"><h3><House size={17}/> Customer & Property</h3><div className="m9-fields"><label>Customer<select value={draft.customer} disabled={!!draft.estimate} onChange={e=>setDraft(x=>({...x,customer:e.target.value,property:''}))}><option value="">Choose customer</option>{opts.data?.customers.map(c=><option value={c.id} key={c.id}>{c.name}</option>)}</select></label><label>Property<select value={draft.property} disabled={!!draft.estimate} onChange={e=>mutate('property',e.target.value)}><option value="">Choose property</option>{opts.data?.properties.filter(p=>p.customer_id===draft.customer).map(p=><option value={p.id} key={p.id}>{p.street}, {p.city}</option>)}</select></label></div>{draft.customer&&draft.property&&<div className="m9-linked-photo"><EstimatePropertyPhoto organizationId={organizationId} customerId={draft.customer} propertyId={draft.property}/><span>Uses the existing private Property Gallery</span></div>}<label>Sales Representative<select value={draft.assigned_to||''} onChange={e=>mutate('assigned_to',e.target.value||null)}><option value="">Unassigned</option>{opts.data?.members.map(m=><option key={m.id} value={m.id}>{m.name}</option>)}</select></label></section>
            <section className="m9-panel"><h3><ClipboardCheck size={17}/> Scope of Work</h3><textarea rows={7} value={draft.scope_of_work} onChange={e=>mutate('scope_of_work',e.target.value)} placeholder="Describe all roofing work, materials, and completion requirements."/></section>
            <section className="m9-panel"><h3><DollarSign size={17}/> Pricing & Payment</h3>{draft.estimate?<p className="m9-help">Pricing is locked to approved Estimate {linkedEstimate?.number||draft.estimate.slice(0,8)}. Contract line items are copied when saved.</p>:<><p className="m9-help">Add itemized work. Total is calculated from quantity × price.</p><div className="m9-line-items">{draft.items.map((i,index)=><div className="m9-item" key={index}><input aria-label="Item description" value={i.description} placeholder="Description" onChange={e=>mutate('items',draft.items.map((r,j)=>j===index?{...r,description:e.target.value}:r))}/><input aria-label="Item quantity" type="number" min="0.01" step="0.01" value={i.quantity} onChange={e=>mutate('items',draft.items.map((r,j)=>j===index?{...r,quantity:e.target.value}:r))}/><input aria-label="Item unit price" type="number" min="0" step="0.01" value={i.unit_price} onChange={e=>mutate('items',draft.items.map((r,j)=>j===index?{...r,unit_price:e.target.value}:r))}/><strong>{fmt(Number(i.quantity)*Number(i.unit_price))}</strong><button aria-label="Remove item" disabled={draft.items.length===1} onClick={()=>mutate('items',draft.items.filter((_,j)=>j!==index))}><Trash2 size={14}/></button></div>)}</div><button onClick={()=>mutate('items',[...draft.items,emptyItem()])}><Plus size={14}/> Add Line Item</button></>}
              <div className="m9-price-summary"><div>Contract Total <b>{fmt(amount)}</b></div><div>Deposit <b>{fmt(deposit)}</b></div></div><div className="m9-fields">{renderLabel('Deposit (%)','deposit_percent','number')}<label>Payment Method<select value={draft.payment_method} onChange={e=>mutate('payment_method',e.target.value)}><option>Bank transfer or check</option><option>Bank transfer</option><option>Check</option><option>Credit card</option></select></label>{renderLabel('Start Date','start_date','date')}{renderLabel('End Date','end_date','date')}</div><label>Payment Terms<textarea rows={4} value={draft.payment_terms} onChange={e=>mutate('payment_terms',e.target.value)}/></label></section>
            <section className="m9-panel"><h3><ShieldCheck size={17}/> Terms & Warranties</h3><label>Terms and Conditions<textarea rows={5} value={draft.terms_and_conditions} onChange={e=>mutate('terms_and_conditions',e.target.value)}/></label><label>Warranty Terms<textarea rows={3} value={draft.warranty_terms} onChange={e=>mutate('warranty_terms',e.target.value)}/></label><label>Additional Notes<textarea rows={3} value={draft.notes} onChange={e=>mutate('notes',e.target.value)}/></label><button className="m9-primary m9-wide" disabled={busy||!canWrite} onClick={()=>void save()}>{busy?'Saving…':'Save Contract'}</button></section>
          </>:<section className="m9-panel"><h3>Contract Details</h3>{selected?<><div className="m9-mini-list"><span>Contract</span><b>{selected.number}</b><span>Customer</span><b>{selected.customer_name}</b><span>Property</span><b>{selected.property_address}</b><span>Status</span><b>{labelled(selected.status)}</b><span>Value</span><b>{fmt(selected.amount)}</b></div>{selected.status==='draft'&&canWrite&&<button className="m9-primary m9-wide" disabled={busy} onClick={()=>void updateStatus('sent',selected.id)}><Send size={15}/> Mark Sent (manual)</button>}{selected.status==='sent'&&canWrite&&<button className="m9-wide" disabled={busy} onClick={()=>void generateLink(selected.id)}><Link2 size={15}/> Generate Customer Signing Link</button>}{manager&&['draft','sent'].includes(selected.status)&&<button className="m9-wide m9-danger" disabled={busy} onClick={()=>void updateStatus('void',selected.id)}>Void Unsigned Contract</button>}</>:<p>Loading contract…</p>}</section>}
        </div>
        <div className="m9-preview"><section className="m9-panel m9-preview-paper"><h3>Contract Preview</h3><div className="m9-preview-brand"><img src="/brand/cbr-logo.png" alt="CBR"/><div><h2>ROOFING CONTRACT</h2><p>{previewRecord?.number||'DRAFT PREVIEW'}</p><small>{previewRecord?.contract_date||draft.contract_date} · Valid until {previewRecord?.valid_until||draft.valid_until}</small></div></div><div className="m9-preview-info"><div><b>Customer</b><strong>{previewRecord?.customer_name||customer?.name||'Select a customer'}</strong></div><div><b>Property</b><div className="m9-preview-property">{(previewRecord?.customer||draft.customer)&&(previewRecord?.property||draft.property)&&<EstimatePropertyPhoto organizationId={organizationId} customerId={previewRecord?.customer||draft.customer} propertyId={previewRecord?.property||draft.property}/>}<strong>{previewRecord?.property_address||[property?.street,property?.city].filter(Boolean).join(', ')||'Select a property'}</strong></div></div></div>
          <h4>1. Scope of Work</h4><ContractFormattedText value={previewRecord?.scope_of_work||draft.scope_of_work||'Scope will appear here as entered.'}/>
          <h4>2. Materials & Services</h4><div className="m9-preview-table"><table><thead><tr><th>Item</th><th>Qty</th><th>Unit Price</th><th>Total</th></tr></thead><tbody>{(previewRecord?.items||draft.items).map((i,index)=><tr key={i.id||index}><td>{i.description||'New line item'}</td><td>{i.quantity} {i.unit}</td><td>{fmt(i.unit_price)}</td><td>{fmt(Number(i.quantity)*Number(i.unit_price))}</td></tr>)}</tbody></table></div>
          {previewRecord?.estimate&&<div className="m9-pricing-breakdown">{[
            ['Materials',previewRecord.material_total],['Labor',previewRecord.labor_cost],['Equipment',previewRecord.equipment_cost],
            ['Permits',previewRecord.permit_fees],['Subcontractor',previewRecord.subcontractor_cost],['Subtotal',previewRecord.subtotal],
            ['Discount',-Number(previewRecord.discount_amount)],['Tax',previewRecord.tax_amount],
          ].map(([label,value])=><div key={String(label)}><span>{label}</span><b>{fmt(value)}</b></div>)}</div>}
          <div className="m9-preview-total"><span>Contract Total</span><strong>{fmt(effectiveValue)}</strong></div>
          <h4>3. Payment Terms</h4><ContractFormattedText value={previewRecord?.payment_terms||draft.payment_terms}/><h4>4. Warranties</h4><ContractFormattedText value={previewRecord?.warranty_terms||draft.warranty_terms}/><h4>5. Terms & Conditions</h4><ContractFormattedText value={previewRecord?.terms_and_conditions||draft.terms_and_conditions}/><h4>6. Signatures</h4><div className="m9-preview-signatures"><div><b>Customer</b><strong>{previewRecord?.customer_signer_name||'Awaiting signature'}</strong><small>{previewRecord?.customer_signed_at?new Date(previewRecord.customer_signed_at).toLocaleString():''}</small></div><div><b>Contractor</b><strong>{previewRecord?.contractor_signer_name||'Awaiting signature'}</strong><small>{previewRecord?.contractor_signed_at?new Date(previewRecord.contractor_signed_at).toLocaleString():''}</small></div></div>
          <footer>Preview only · Download the saved PDF for the complete printable agreement.</footer></section></div>
        <aside className="m9-right">
          <section className="m9-panel"><h3><FileSignature size={17}/> Recipients & Signatures</h3><div className="m9-signer"><span>Customer</span><strong>{selected?.customer_name||customer?.name||'Not selected'}</strong><b className={`m9-status ${selected?.customer_signed_at?'signed':'draft'}`}>{selected?.customer_signed_at?'Signed':'Pending'}</b></div><div className="m9-signer"><span>Contractor</span><strong>{selected?.contractor_signer_name||'Authorized Manager'}</strong><b className={`m9-status ${selected?.contractor_signed_at?'signed':'draft'}`}>{selected?.contractor_signed_at?'Signed':'Pending'}</b></div>
            {view==='detail'&&selected?.status==='sent'&&manager&&!selected.contractor_signed_at&&<div className="m9-sign-box"><label>Contractor signer's full name<input value={signName} maxLength={220} onChange={e=>setSignName(e.target.value)} placeholder="Full name"/></label><label className="m9-check"><input type="checkbox" checked={signConsent} onChange={e=>setSignConsent(e.target.checked)}/><span>I reviewed the agreement and intend to sign.</span></label><button className="m9-primary m9-wide" disabled={!signConsent||signName.trim().length<2||busy} onClick={()=>void contractorSign(selected.id)}>Record Contractor Signature</button></div>}
            {shareUrl&&<div className="m9-share"><input readOnly value={shareUrl} aria-label="Customer signing link"/><button onClick={()=>void navigator.clipboard.writeText(shareUrl)}><Copy size={14}/> Copy Link</button><small>Sharing this link grants signing access. Send it privately.</small></div>}
          </section>
          <section className="m9-panel"><h3><Paperclip size={17}/> Documents & Attachments</h3>{!selected?<p>Save the contract first to attach documents.</p>:<><div className="m9-attachments">{selected.attachments.map(a=><div key={a.id}><FileText size={18}/><button className="m9-link" onClick={()=>void downloadAttachment(organizationId,selected.id,a)}>{a.filename}</button>{selected.status==='draft'&&canWrite&&<button aria-label="Delete attachment" onClick={()=>void deleteAttachment(selected.id,a.id)}><Trash2 size={14}/></button>}</div>)}{!selected.attachments.length&&<p>No documents attached.</p>}</div>{['draft','sent'].includes(selected.status)&&canWrite&&<label className="m9-upload"><FilePlus2 size={16}/> Add Document<input type="file" accept="application/pdf,image/jpeg,image/png" disabled={busy} onChange={e=>{const f=e.target.files?.[0];if(f)void upload(selected.id,f);e.target.value='';}}/></label>}</>}
          </section>
          <section className="m9-panel"><h3>Contract Options</h3><div className="m9-mini-list"><span>Contract value</span><b>{fmt(effectiveValue)}</b><span>Deposit</span><b>{fmt(selected?.deposit_amount||deposit)}</b><span>Status</span><b>{labelled(selected?.status||'draft')}</b></div>{selected&&<button className="m9-primary m9-wide" onClick={()=>void getContractPdf(organizationId,selected.id)}><Download size={15}/> Download Full PDF</button>}
          {selected?.status === 'signed' && canWrite && (
            <button
              className="m9-primary m9-wide"
              onClick={() => navigate(`/app/projects?contract=${encodeURIComponent(selected.id)}`)}
            >
              Create Project from Signed Contract
            </button>
          )}
          {!selected&&<p className="m9-help">Save the draft to generate a printable PDF and manage signatures.</p>}</section>
          {view==='detail'&&selected&&<section className="m9-panel"><h3>Recent Activity</h3><div className="m9-timeline">{selected.history.map((e,i)=><div key={`${e.at}-${i}`}><i/><strong>{labelled(e.action)}</strong><small>{new Date(e.at).toLocaleString()}</small></div>)}</div></section>}
        </aside>
      </div>
    </>}
  </div>;
}
