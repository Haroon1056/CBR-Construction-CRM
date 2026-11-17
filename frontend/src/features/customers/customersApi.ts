import { api, getApiError as getBaseApiError } from "../../lib/api";
import type { QueryClient } from "@tanstack/react-query";
export function getApiError(error: unknown): string {
  if (error instanceof Error && error.name !== "AxiosError") return error.message;
  return getBaseApiError(error);
}
const cfg=(org:string)=>({headers:{"X-Organization-ID":org}});
async function csrf(){await api.get("/auth/csrf/");}
export type CustomerProperty={id:string;source_lead_id:string|null;street:string;unit:string;city:string;state:string;postal_code:string;country:string;roof_type:string;is_primary:boolean;photo_lead_id:string|null;has_photo?:boolean;photo_property_id?:string|null;gallery?:GalleryPhoto[]};
export type CustomerNote={id:string;body:string;author:string;created_at:string};
export type CustomerEvent={id:string;summary:string;at:string;kind:"lead"|"customer"};
export type Customer={id:string;lead_id:string|null;first_name:string;last_name:string;phone:string;email:string;customer_type:"residential"|"commercial";preferred_contact_methods:string[];status:"active"|"inactive";tags:string[];created_at:string;assigned_to:string;assigned_name:string|null;source:string|null;primary_property:CustomerProperty|null;property_count:number;properties?:CustomerProperty[];activity?:CustomerEvent[];notes?:CustomerNote[]};
export type CustomerPayload={first_name:string;last_name:string;phone:string;email:string;customer_type:"residential"|"commercial";preferred_contact_methods:string[];tags:string[];status:"active"|"inactive"};
export type PropertyInput={street:string;unit:string;city:string;state:string;postal_code:string;country:string;roof_type:string;is_primary?:boolean};
export type CustomerFullInput={customer:CustomerPayload;primary_property:PropertyInput|null;source:string;assigned_to:string|null;note:string};
export type CustomerSummary={total:number;residential:number;commercial:number;active:number};
export type CustomerList={count:number;results:Customer[];page:number;page_size:number;summary:CustomerSummary};
export async function listCustomers(org:string,params:{q?:string;page?:number;page_size?:number;status?:string;customer_type?:string;location?:string;assigned_to?:string}){const {data}=await api.get<CustomerList>("/customers/",{...cfg(org),params});return data;}
export async function getCustomer(org:string,id:string){const {data}=await api.get<{customer:Customer}>(`/customers/${id}/`,cfg(org));return data.customer;}
export async function createCustomerFull(org:string,payload:CustomerFullInput){await csrf();const {data}=await api.post<{customer:Customer}>("/customers/create-full/",payload,cfg(org));return data.customer;}
export async function updateCustomer(org:string,id:string,payload:Partial<CustomerPayload>){await csrf();const {data}=await api.patch<{customer:Customer}>(`/customers/${id}/`,payload,cfg(org));return data.customer;}
export async function convertLead(org:string,leadId:string,existingCustomerId?:string){await csrf();const {data}=await api.post<{customer:Customer}>("/customers/convert/",{lead_id:leadId,...(existingCustomerId?{existing_customer_id:existingCustomerId}:{})},cfg(org));return data.customer;}
export async function addCustomerNote(org:string,id:string,body:string){await csrf();const {data}=await api.post<{note:CustomerNote}>(`/customers/${id}/notes/`,{body},cfg(org));return data.note;}
export async function addCustomerProperty(org:string,id:string,payload:PropertyInput){await csrf();const {data}=await api.post<{property:CustomerProperty}>(`/customers/${id}/properties/`,payload,cfg(org));return data.property;}
// CBR4B_PHOTO_UPLOAD_TRANSPORT_FIX
export async function saveCustomerPropertyPhoto(org:string,cid:string,pid:string,file:File){
  const allowed=["image/jpeg","image/png","image/webp"];
  if(file.size===0) throw new Error("The selected photo is empty. Choose another image.");
  if(file.size>5*1024*1024) throw new Error("The selected photo exceeds the 5 MB upload limit.");
  if(file.type&&!allowed.includes(file.type)) throw new Error("Choose a JPG, PNG or WebP photograph.");
  await csrf();
  const form=new FormData();
  form.append("file",file,file.name);
  // The shared Axios instance defaults to application/json. Override it for
  // FormData, and stop the JSON transformer converting the image to JSON.
  // The browser supplies the correct multipart boundary automatically.
  const {data}=await api.post<{property:CustomerProperty}>(
    `/customers/${cid}/properties/${pid}/photo/`,form,
    {headers:{"X-Organization-ID":org,"Content-Type":undefined},transformRequest:[data=>data]},
  );
  return data.property;
}
export async function removeCustomerPropertyPhoto(org:string,cid:string,pid:string){await csrf();await api.delete(`/customers/${cid}/properties/${pid}/photo/`,cfg(org));}
export async function getCustomerPropertyPhotoBlob(org:string,cid:string,pid:string){const {data}=await api.get<Blob>(`/customers/${cid}/properties/${pid}/photo/`,{...cfg(org),responseType:"blob"});return data;}
export async function refreshCustomerViews(q:QueryClient,org:string){await Promise.all([
 q.invalidateQueries({queryKey:["customers",org]}),q.invalidateQueries({queryKey:["leads","list",org]}),q.invalidateQueries({queryKey:["leads","detail",org]}),
 q.invalidateQueries({queryKey:["pipeline","board",org]}),q.invalidateQueries({queryKey:["dashboard","overview",org]})
]);}

export type GalleryPhoto={id:string;created_at:string};
export async function uploadCustomerGallery(org:string,cid:string,pid:string,files:File[]){
 if(!files.length||files.length>10)throw new Error("Choose 1 to 10 photos.");
 for(const f of files){if(!f.size||f.size>5*1024*1024||!(["image/jpeg","image/png","image/webp"].includes(f.type)))throw new Error("Use JPG, PNG or WebP images up to 5 MB each.");}
 await csrf();const form=new FormData();files.forEach(f=>form.append("files",f,f.name));
 const {data}=await api.post<{photos:GalleryPhoto[]}>(`/customers/${cid}/properties/${pid}/gallery/`,form,{headers:{"X-Organization-ID":org,"Content-Type":undefined},transformRequest:[data=>data]});return data.photos;
}
export async function getCustomerGalleryImage(org:string,cid:string,pid:string,id:string){const {data}=await api.get<Blob>(`/customers/${cid}/properties/${pid}/gallery/${id}/`,{...cfg(org),responseType:"blob"});return data;}
export async function deleteCustomerGalleryImage(org:string,cid:string,pid:string,id:string){await csrf();await api.delete(`/customers/${cid}/properties/${pid}/gallery/${id}/`,cfg(org));}

export async function updateCustomerProperty(org:string,cid:string,pid:string,payload:Partial<PropertyInput>){await csrf();const {data}=await api.patch<{property:CustomerProperty}>(`/customers/${cid}/properties/${pid}/`,payload,cfg(org));return data.property;}
export async function deleteCustomerProperty(org:string,cid:string,pid:string){await csrf();await api.delete(`/customers/${cid}/properties/${pid}/`,cfg(org));}
