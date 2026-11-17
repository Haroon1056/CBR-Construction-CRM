import { api } from '../../lib/api';
export type EstimateItem = {id?:string;category:string;description:string;brand:string;unit:string;quantity:string;unit_price:string;line_total?:string;sort_order:number};
export type Estimate = {id:string;customer:string;property:string;inspection:string|null;assigned_to:string|null;title:string;status:string;estimate_date:string;expiry_date:string;roof_area_sqft:string|null;roof_pitch:string;roof_facets:number|null;ridge_length_ft:string|null;eave_length_ft:string|null;labor_cost:string;equipment_cost:string;permit_fees:string;subcontractor_cost:string;discount_percent:string;tax_percent:string;material_total:string;subtotal:string;discount_amount:string;tax_amount:string;total:string;project_summary:string;payment_terms:string;notes:string;customer_name:string;property_address:string;inspection_label:string|null;items:EstimateItem[];history?:{action:string;at:string}[]};
export type EstimateDraft = Omit<Estimate,'sent_at'|'created_at'|'updated_at'|'id'|'material_total'|'subtotal'|'discount_amount'|'tax_amount'|'total'|'customer_name'|'property_address'|'inspection_label'|'history'>;
export type Options = {customers:{id:string;name:string}[];properties:{id:string;customer_id:string;street:string;city:string}[];inspections:{id:string;customer_id:string;property_id:string;roof_area_sqft:string|null;roof_pitch:string;roof_facets:number|null;ridge_length_ft:string|null;eave_length_ft:string|null}[];members:{id:string;name:string}[];today:string;default_expiry:string};
export type ListResponse = {results:Estimate[];count:number;page:number;stats:{total:number;draft:number;sent:number;approved:number;declined:number;total_value:string}};
const headers=(org:string)=>({'X-Organization-ID':org});
export async function estimatesList(org:string,page:number,q:string,status:string){const {data}=await api.get<ListResponse>('/estimates/',{headers:headers(org),params:{page,search:q,status}});return data}
export async function estimateOptions(org:string){const {data}=await api.get<Options>('/estimates/options/',{headers:headers(org)});return data}
export async function estimateDetail(org:string,id:string){const {data}=await api.get<Estimate>(`/estimates/${id}/`,{headers:headers(org)});return data}
export async function estimateSave(org:string,payload:Partial<EstimateDraft>,id?:string){await api.get('/auth/csrf/');const {data}=id?await api.patch<Estimate>(`/estimates/${id}/`,payload,{headers:headers(org)}):await api.post<Estimate>('/estimates/',payload,{headers:headers(org)});return data}
export async function estimateStatus(org:string,id:string,status:string){await api.get('/auth/csrf/');const {data}=await api.post<Estimate>(`/estimates/${id}/status/`,{status},{headers:headers(org)});return data}
export async function estimatePdf(org:string,id:string){const {data}=await api.get<Blob>(`/estimates/${id}/proposal.pdf`,{headers:headers(org),responseType:'blob'});const url=URL.createObjectURL(data);const a=document.createElement('a');a.href=url;a.download=`CBR-Estimate-${id.slice(0,8)}.pdf`;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000)}
export async function estimateDelete(
  org: string,
  id: string
): Promise<void> {
  await api.get("/auth/csrf/");

  await api.delete(`/estimates/${id}/`, {
    headers: {
      "X-Organization-ID": org,
    },
  });
}