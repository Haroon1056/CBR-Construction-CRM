import { useState, type FormEvent } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getRoofAsset, updateRoofAsset, type RoofAssetPatch, type RoofAsset } from "./propertiesApi";
import { getApiError } from "../customers/customersApi";

type Props = {org:string; propertyId:string; canEdit:boolean; mode?:"summary"|"full"};
const fields:[keyof RoofAssetPatch,string,"text"|"number"|"select"][] = [
 ["roof_material","Material","text"],["roof_brand","Brand","text"],
 ["installation_year","Installation year","number"],["condition","Roof condition","select"],
 ["warranty_expiry_year","Warranty expiry year","number"],["roof_color","Color","text"],
 ["ventilation","Ventilation","text"],["gutters","Gutters","text"],
 ["skylights","Skylights","number"],["stories","Stories","number"],
 ["pitch_description","Pitch / slope","text"],["notes","Roof notes","text"],
];
const fieldValue=(data:RoofAsset|null,key:keyof RoofAssetPatch)=>data?.[key] == null ? "" : String(data[key]);
export default function RoofAssetPanel({org,propertyId,canEdit,mode="full"}:Props){
 const q=useQuery({queryKey:["properties",org,"roof-asset",propertyId],queryFn:()=>getRoofAsset(org,propertyId),staleTime:15000});
 const client=useQueryClient();
 const [editing,setEditing]=useState(false); const [values,setValues]=useState<Record<string,string>>({}); const [error,setError]=useState("");
 const save=useMutation({mutationFn:(patch:RoofAssetPatch)=>updateRoofAsset(org,propertyId,patch),onSuccess:async()=>{setEditing(false);setError("");await Promise.all([client.invalidateQueries({queryKey:["properties",org,"roof-asset",propertyId]}),client.invalidateQueries({queryKey:["properties",org,"detail",propertyId]})]);}});
 const displayFields=mode==="summary"?fields.slice(0,5):fields;
 function begin(){const draft:Record<string,string>={};for(const [key] of fields)draft[key]=fieldValue(q.data??null,key);setValues(draft);setEditing(true);setError("");}
 function submit(e:FormEvent){e.preventDefault();const patch:RoofAssetPatch={};for(const [key,,kind] of fields){const raw=values[key]??"";if(kind==="number"){(patch as Record<string,unknown>)[key]=raw.trim()===""?null:Number(raw);}else (patch as Record<string,unknown>)[key]=raw;}save.mutate(patch,{onError:e=>setError(getApiError(e))});}
 return <div className="p5c-roof">
  <div className="p5c-roof-top"><strong>Saved roof specifications</strong>{canEdit&&!editing&&<button type="button" onClick={begin}>Edit roof assets</button>}</div>
  {q.isLoading?<p>Loading roof details…</p>:q.isError?<p role="alert">{getApiError(q.error)}</p>:editing?<form onSubmit={submit}>
    <div className="p5c-roof-fields">{fields.map(([key,label,kind])=><label key={key}>{label}{kind==="select"?<select value={values[key]??""} onChange={e=>setValues(v=>({...v,[key]:e.target.value}))}><option value="">Not assessed</option><option value="good">Good</option><option value="fair">Fair</option><option value="poor">Poor</option><option value="unknown">Unknown</option></select>:<input type={kind} min={kind==="number"?0:undefined} max={key.endsWith("year")?2100:undefined} value={values[key]??""} onChange={e=>setValues(v=>({...v,[key]:e.target.value}))}/>}</label>)}</div>
    {error&&<p role="alert" className="p5c-roof-error">{error}</p>}<div className="p5c-roof-actions"><button type="button" onClick={()=>setEditing(false)} disabled={save.isPending}>Cancel</button><button type="submit" disabled={save.isPending}>{save.isPending?"Saving…":"Save roof details"}</button></div>
   </form>:q.data?<div className="p5c-roof-grid">{displayFields.map(([key,label])=><div key={key}><span>{label}</span><b>{fieldValue(q.data,key)||"Not recorded"}</b></div>)}</div>:<p className="p5c-roof-empty">No roof specifications saved. {canEdit?"Choose Edit roof assets to create the first record.":"Ask a workspace manager to record the roof details."}</p>}
  <p className="p5c-roof-note">Roof type and property address remain managed through the linked Customer/Lead record.</p>
 </div>;
}
