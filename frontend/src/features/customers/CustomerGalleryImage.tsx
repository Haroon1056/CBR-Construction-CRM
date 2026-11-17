import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getCustomerGalleryImage } from "./customersApi";
type Props={org:string;customerId:string;propertyId:string;photoId:string};
export default function CustomerGalleryImage({org,customerId,propertyId,photoId}:Props){
 const {data,isPending}=useQuery({queryKey:["customers",org,"gallery-image",customerId,propertyId,photoId],queryFn:()=>getCustomerGalleryImage(org,customerId,propertyId,photoId),staleTime:60000});
 const [url,setUrl]=useState("");
 useEffect(()=>{if(!data)return;const u=URL.createObjectURL(data);const task=window.setTimeout(()=>setUrl(u),0);return()=>{window.clearTimeout(task);URL.revokeObjectURL(u);};},[data]);
 return url?<img className="cbr-c4-photo" src={url} alt="Private property gallery photograph"/>:<div className="cbr-c4-photo-missing">{isPending?"Loading…":"Photo unavailable"}</div>;
}
