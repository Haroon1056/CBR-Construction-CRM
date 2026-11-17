import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { House } from "lucide-react";
import PipelinePropertyPhoto from "../pipeline/PipelinePropertyPhoto";
import { getPropertyPhoto } from "../leads/propertyPhotoApi";
import { getCustomerPropertyPhotoBlob, type CustomerProperty } from "./customersApi";

type Props={org:string;customerId:string;property:CustomerProperty;name:string};
export default function CustomerPropertyPhoto({org,customerId,property,name}:Props){
 const linked=useQuery({queryKey:["leads","property-photo",org,property.photo_lead_id],queryFn:()=>getPropertyPhoto(org,property.photo_lead_id!),enabled:!!property.photo_lead_id,staleTime:300000});
 const photo=useQuery({queryKey:["customers",org,"property-photo",customerId,property.id],queryFn:()=>getCustomerPropertyPhotoBlob(org,customerId,property.id),enabled:!!property.has_photo&&!property.photo_lead_id,staleTime:60000,retry:1});
 const [url,setUrl]=useState("");
 useEffect(()=>{if(!photo.data)return;const u=URL.createObjectURL(photo.data);const handle=window.setTimeout(()=>setUrl(u),0);return()=>{window.clearTimeout(handle);URL.revokeObjectURL(u);};},[photo.data]);
 if(property.photo_lead_id) return <PipelinePropertyPhoto organizationId={org} leadId={property.photo_lead_id} attachmentId={linked.data?.attachment_id||null} name={name}/>;
 if(property.has_photo&&url)return <img className="cbr-c4-photo" src={url} alt={`Property at ${property.street}`}/>;
 return <div className="cbr-c4-photo-missing"><House size={22}/><small>{property.has_photo&&photo.isLoading?"Loading photo…":"No property photo"}</small></div>;
}
