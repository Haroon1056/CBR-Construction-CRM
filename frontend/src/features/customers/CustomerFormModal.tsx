import { useState, type FormEvent } from "react";
import { Camera, Check, ChevronRight, X } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { listAssignees } from "../leads/leadsApi";
import { createCustomerFull, updateCustomer, saveCustomerPropertyPhoto, getApiError, type Customer, type CustomerPayload, type PropertyInput } from "./customersApi";

type Props={org:string;customer?:Customer|null;onClose:()=>void;onCompleted:(customer:Customer,warning?:string)=>void};
const blank:CustomerPayload={first_name:"",last_name:"",phone:"",email:"",customer_type:"residential",preferred_contact_methods:["phone"],tags:[],status:"active"};
const emptyProperty:PropertyInput={street:"",unit:"",city:"",state:"",postal_code:"",country:"United States",roof_type:""};
export default function CustomerFormModal({org,customer,onClose,onCompleted}:Props){
 const editing=!!customer;
 const [form,setForm]=useState<CustomerPayload>(customer?{first_name:customer.first_name,last_name:customer.last_name,phone:customer.phone,email:customer.email,customer_type:customer.customer_type,preferred_contact_methods:[...customer.preferred_contact_methods],tags:[...customer.tags],status:customer.status}:{...blank});
 const [property,setProperty]=useState<PropertyInput>({...emptyProperty});
 const [addProperty,setAddProperty]=useState(false);const [photo,setPhoto]=useState<File|null>(null);
 // CBR4B_PHOTO_UPLOAD_TRANSPORT_FIX
 const [photoInvalid,setPhotoInvalid]=useState(false);
 const [note,setNote]=useState("");const [source,setSource]=useState(customer?.source||"");const [assigned,setAssigned]=useState(customer?.assigned_to||"");
 const [tags,setTags]=useState(customer?.tags.join(", ")||"");const [busy,setBusy]=useState(false);const [error,setError]=useState("");
 const reps=useQuery({queryKey:["customers",org,"assignees"],queryFn:()=>listAssignees(org),staleTime:60000});
 const setField=<K extends keyof CustomerPayload>(key:K,value:CustomerPayload[K])=>setForm(old=>({...old,[key]:value}));
 const change=(key:keyof PropertyInput,value:string)=>setProperty(old=>({...old,[key]:value}));
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault();
  if(photoInvalid){setError("Choose a valid JPG, PNG or WebP photo up to 5 MB, or clear the selection before saving.");return;}
  setError("");setBusy(true);
  try{
   const payload={...form,tags:tags.split(",").map(t=>t.trim()).filter(Boolean).slice(0,20)};
   if(editing&&customer){
    const saved=await updateCustomer(org,customer.id,payload);onCompleted(saved);return;
   }
   const includeProperty=addProperty||!!photo;
   const saved=await createCustomerFull(org,{customer:payload,primary_property:includeProperty?property:null,note,source,assigned_to:assigned||null});
   let warning="";
   const first=saved.properties?.[0];
   if(photo){
    if(!first) warning="Customer was created, but its property could not be found for the photo. Open the saved Customer Profile to check the property.";
    else try{await saveCustomerPropertyPhoto(org,saved.id,first.id,photo)}catch(err){warning=`Customer and property were created, but the photo failed: ${getApiError(err)}. Use Upload Photo on the saved property card to retry; do not create the customer again.`;}
   }
   onCompleted(saved,warning);
  }catch(err){setError(getApiError(err))}finally{setBusy(false)}
 }
 return <div className="cbr-c4-shade" role="presentation" onMouseDown={e=>{if(e.target===e.currentTarget&&!busy)onClose()}}>
  <section className="cbr-c4-modal" role="dialog" aria-modal="true" aria-labelledby="cbr-c4-modal-title">
   <header><div><h2 id="cbr-c4-modal-title">{editing?"Edit Customer":"Add New Customer"}</h2><p>{editing?"Update customer contact details":"Contact, primary property and preferences in one customer record"}</p></div><button type="button" className="cbr-c4-quiet" onClick={onClose} disabled={busy} aria-label="Close"><X size={18}/></button></header>
   <form onSubmit={submit} className="cbr-c4-modal-form"><div className="cbr-c4-modal-scroll">
    <h3><span>1</span> Customer Information</h3>
    <div className="cbr-c4-input-grid">
     <label>First name *<input required maxLength={100} value={form.first_name} onChange={e=>setField("first_name",e.target.value)}/></label>
     <label>Last name *<input required maxLength={100} value={form.last_name} onChange={e=>setField("last_name",e.target.value)}/></label>
     <label>Phone number *<input required type="tel" value={form.phone} maxLength={40} onChange={e=>setField("phone",e.target.value)} placeholder="(512) 555-0100"/></label>
     <label>Email address<input type="email" maxLength={254} value={form.email} onChange={e=>setField("email",e.target.value)}/></label>
     <label>Customer type<select value={form.customer_type} onChange={e=>setField("customer_type",e.target.value as CustomerPayload["customer_type"])}><option value="residential">Residential</option><option value="commercial">Commercial</option></select></label>
     <label>Status<select value={form.status} onChange={e=>setField("status",e.target.value as CustomerPayload["status"])}><option value="active">Active</option><option value="inactive">Inactive</option></select></label>
    </div>
    <label className="cbr-c4-group-label">Preferred contact method</label>
    <div className="cbr-c4-methods">{["phone","email","sms"].map(x=><label key={x}><input type="checkbox" checked={form.preferred_contact_methods.includes(x)} onChange={e=>setField("preferred_contact_methods",e.target.checked?[...form.preferred_contact_methods,x]:form.preferred_contact_methods.filter(m=>m!==x))}/>{x.toUpperCase()}</label>)}</div>
    {!editing&&<><h3><span>2</span> Primary Property <small>Optional</small></h3>
     <label className="cbr-c4-switch"><input type="checkbox" checked={addProperty} onChange={e=>{setAddProperty(e.target.checked);if(!e.target.checked){setPhoto(null);setPhotoInvalid(false);setError("")}}}/>Add a property with this customer</label>
     {addProperty&&<div className="cbr-c4-input-grid">
      <label className="wide">Street address *<input required value={property.street} maxLength={255} onChange={e=>change("street",e.target.value)}/></label>
      <label>Unit / apartment<input value={property.unit} maxLength={80} onChange={e=>change("unit",e.target.value)}/></label>
      <label>City *<input required value={property.city} onChange={e=>change("city",e.target.value)}/></label>
      <label>State *<input required value={property.state} onChange={e=>change("state",e.target.value)}/></label>
      <label>ZIP / Postal code *<input required value={property.postal_code} onChange={e=>change("postal_code",e.target.value)}/></label>
      <label>Country<input value={property.country} onChange={e=>change("country",e.target.value)}/></label>
      <label>Roof type<input value={property.roof_type} onChange={e=>change("roof_type",e.target.value)} placeholder="Asphalt Shingle"/></label>
      <label className="wide cbr-c4-filelabel"><Camera size={16}/> Property photo <span>JPG, PNG or WebP · up to 5 MB</span><input aria-label="Select primary property photo" type="file" accept="image/jpeg,image/png,image/webp" onChange={e=>{
       const f=e.target.files?.[0]||null;
       const invalid=!!f&&(f.size===0||f.size>5*1024*1024||!!f.type&&!(["image/jpeg","image/png","image/webp"].includes(f.type)));
       setPhotoInvalid(invalid);setPhoto(invalid?null:f);
       setError(invalid?"Use a non-empty JPG, PNG or WebP image no larger than 5 MB.":"");
      }}/>{photo&&<b>{photo.name} <Check size={14}/></b>}</label>
     </div>}
    <h3><span>3</span> Source & Assignment</h3>
    <div className="cbr-c4-input-grid"><label>Lead / referral source<input maxLength={80} value={source} onChange={e=>setSource(e.target.value)} placeholder="Referral, Website, Walk In…"/></label>
     <label>Assigned sales representative<select value={assigned} onChange={e=>setAssigned(e.target.value)}><option value="">Unassigned</option>{(reps.data||[]).map(r=><option value={r.id} key={r.id}>{r.name||r.email}</option>)}</select></label></div>
    </>}
    <h3><span>{editing?"2":"4"}</span> Tags & Notes</h3>
    <label>Tags (comma-separated)<input value={tags} maxLength={400} onChange={e=>setTags(e.target.value)} placeholder="VIP, Insurance, Repeat Customer"/></label>
    {!editing&&<label>Initial customer note<textarea rows={3} maxLength={3000} value={note} onChange={e=>setNote(e.target.value)} placeholder="Customer preferences, conversations or important details…"/></label>}
    {error&&<div className="cbr-c4-error" role="alert">{error}</div>}
   </div><footer><button type="button" className="cbr-c4-btn" onClick={onClose} disabled={busy}>Cancel</button><button className="cbr-c4-btn red" type="submit" disabled={busy}>{busy?"Saving…":editing?"Save Changes":"Create Customer"}<ChevronRight size={14}/></button></footer></form>
  </section>
 </div>
}
