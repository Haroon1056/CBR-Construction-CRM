import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { CheckCircle2, FileSignature, ShieldAlert } from 'lucide-react';
import { getApiError } from '../../lib/api';
import { getPublicContract, signPublicContract } from './contractsApi';
import './contracts.css';

export default function ContractSignPage(){
  const { token='' }=useParams();
  const result=useQuery({queryKey:['public-contract',token],queryFn:()=>getPublicContract(token),enabled:token.length>=30,retry:false});
  const [name,setName]=useState(''); const [consent,setConsent]=useState(false); const [busy,setBusy]=useState(false);
  const [done,setDone]=useState(false);const [error,setError]=useState('');
  const record=result.data;
  async function sign(){if(!consent||name.trim().length<2||busy)return;setBusy(true);setError('');try{await signPublicContract(token,name.trim());setDone(true);}catch(e){setError(getApiError(e));}finally{setBusy(false);}}
  return <main className="m9-public-page"><div className="m9-public-card">
    <header><img src="/brand/cbr-logo.png" alt="CBR Construction"/><div><h1>Contract Signing</h1><p>Review the agreement before applying your typed signature.</p></div></header>
    {done?<div className="m9-success"><CheckCircle2 size={36}/><h2>Signature recorded</h2><p>Your acknowledgment was saved with a timestamp. The contractor may still need to countersign.</p></div>:
    result.isPending?<p>Loading secure agreement…</p>:result.isError?<p role="alert" className="m9-error">{getApiError(result.error)}</p>:record?<>
    <div className="m9-public-info"><strong>{record.number}</strong><span>{record.customer_name}</span><span>{record.property_address}</span><b>${Number(record.amount).toLocaleString('en-US',{minimumFractionDigits:2})}</b></div>
    <h3>Scope of Work</h3><p className="m9-preserve">{record.scope_of_work}</p>
    <h3>Itemized Work</h3><div className="m9-preview-table"><table><thead><tr><th>Work / Materials</th><th>Qty</th><th>Unit Price</th><th>Line Total</th></tr></thead><tbody>{record.items.map((i,index)=><tr key={index}><td>{i.description}</td><td>{i.quantity} {i.unit}</td><td>${Number(i.unit_price).toLocaleString('en-US',{minimumFractionDigits:2})}</td><td>${Number(i.line_total).toLocaleString('en-US',{minimumFractionDigits:2})}</td></tr>)}</tbody></table></div>
    <h3>Schedule & Deposit</h3><p>Scheduled: {record.start_date||'TBD'} to {record.end_date||'TBD'}. Deposit: ${Number(record.deposit_amount).toLocaleString('en-US',{minimumFractionDigits:2})}. Payment method: {record.payment_method}.</p>
    <h3>Payment Terms</h3><p className="m9-preserve">{record.payment_terms}</p>
    <h3>Warranties</h3><p className="m9-preserve">{record.warranty_terms || 'Not specified.'}</p>
    <h3>Terms and Conditions</h3><p className="m9-preserve">{record.terms_and_conditions || 'Not specified.'}</p>
    <section className="m9-public-sign"><h3><FileSignature size={18}/> Customer acknowledgment</h3><label>Full legal name<input value={name} onChange={e=>setName(e.target.value)} maxLength={220} placeholder="Type your full name"/></label>
    <label className="m9-check"><input type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/><span>I have read the complete agreement and intend my typed name to serve as my electronic signature.</span></label>
    <div className="m9-security"><ShieldAlert size={17}/> This link confirms possession, not independent identity verification. Please contact CBR if the agreement is unexpected.</div>
    {error&&<p role="alert" className="m9-error">{error}</p>}
    <button className="m9-primary" disabled={!consent||name.trim().length<2||busy} onClick={()=>void sign()}>{busy?'Signing…':'Sign Agreement'}</button></section>
    </>:null}
  </div></main>;
}
