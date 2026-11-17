import { api } from "../../lib/api";

export type Inspection = {
  id:string; customer:string; property:string; lead:string|null; appointment:string|null; inspector:string|null;
  title:string;inspection_type:string;status:string;condition:string;scheduled_at:string|null;started_at:string|null;completed_at:string|null;
  weather:string;temperature_f:string|null;roof_material:string;roof_brand:string;roof_color:string;roof_age_years:number|null;
  roof_area_sqft:string|null;roof_perimeter_ft:string|null;ridge_length_ft:string|null;eave_length_ft:string|null;roof_facets:number|null;pitch:string;
  checklist:Record<string,string>;findings:string[];recommendations:string;summary:string;notes:string;
  customer_name:string;address:string;inspector_name:string;photos:{id:string;caption:string;url:string}[];
  history?:{action:string;at:string}[];
};
export type InspectionDraft = Omit<Inspection,"id"|"customer_name"|"address"|"inspector_name"|"photos"|"history">;
export type InspectionOptions={customers:{id:string;name:string}[];properties:{id:string;customer_id:string;street:string;city:string}[];members:{id:string;name:string;role:string}[]};
export type InspectionList={results:Inspection[];count:number;page:number;stats:{total:number;completed:number;scheduled:number;needs_repair:number}};
const h=(org:string)=>({"X-Organization-ID":org});
export async function inspectionsList(org:string,page=1,search="",status="",condition=""){
 const {data}=await api.get<InspectionList>("/inspections/",{headers:h(org),params:{page,search,status,condition}});return data;
}
export async function inspectionsOptions(org:string){const {data}=await api.get<InspectionOptions>("/inspections/options/",{headers:h(org)});return data;}
export async function inspectionDetail(org:string,id:string){const {data}=await api.get<Inspection>(`/inspections/${id}/`,{headers:h(org)});return data;}
export async function inspectionSave(org:string,payload:Partial<InspectionDraft>,id?:string){await api.get("/auth/csrf/");const {data}=id?await api.patch<Inspection>(`/inspections/${id}/`,payload,{headers:h(org)}):await api.post<Inspection>("/inspections/",payload,{headers:h(org)});return data;}
export async function inspectionUpload(org:string,id:string,file:File,caption:string){await api.get("/auth/csrf/");const body=new FormData();body.append("file",file);body.append("caption",caption);await api.post(`/inspections/${id}/photos/`,body,{headers:{...h(org),"Content-Type":undefined}});}
export async function inspectionRemovePhoto(org:string,id:string,photoId:string){await api.get("/auth/csrf/");await api.delete(`/inspections/${id}/photos/${photoId}/`,{headers:h(org)});}
export async function inspectionPhotoBlob(org:string,id:string,photoId:string){const {data}=await api.get<Blob>(`/inspections/${id}/photos/${photoId}/`,{headers:h(org),responseType:"blob"});return URL.createObjectURL(data);}
export async function inspectionDownloadPDF(org:string,id:string){const {data}=await api.get<Blob>(`/inspections/${id}/report.pdf`,{headers:h(org),responseType:"blob"});const url=URL.createObjectURL(data);const a=document.createElement("a");a.href=url;a.download=`CBR-Inspection-${id.slice(0,8)}.pdf`;a.click();URL.revokeObjectURL(url);}
