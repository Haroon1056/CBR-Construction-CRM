import { api } from '../../lib/api';
export type ContractItem = {id?:string;description:string;category:string;brand:string;unit:string;quantity:string;unit_price:string;line_total?:string;sort_order:number};
export type ContractEvent = {action:string;detail:string;at:string};
export type ContractAttachment = {id:string;filename:string;created_at:string};
export type Contract = {
  id:string;number:string;organization:string;estimate:string|null;customer:string;property:string;assigned_to:string|null;
  created_by:string;title:string;template:string;status:'draft'|'sent'|'signed'|'void';contract_date:string;valid_until:string;
  start_date:string|null;end_date:string|null;scope_of_work:string;payment_terms:string;terms_and_conditions:string;
  warranty_terms:string;notes:string;material_total:string;labor_cost:string;equipment_cost:string;permit_fees:string;subcontractor_cost:string;subtotal:string;discount_amount:string;tax_amount:string;discount_percent:string;tax_percent:string;amount:string;deposit_percent:string;deposit_amount:string;payment_method:string;
  customer_name:string;property_address:string;customer_email_snapshot:string;customer_signer_name:string;customer_signed_at:string|null;
  contractor_signer_name:string;contractor_signed_at:string|null;sent_at:string|null;voided_at:string|null;
  items:ContractItem[];attachments:ContractAttachment[];history:ContractEvent[];created_at:string;updated_at:string;
};
export type ContractDraft = {
  estimate:string|null;customer:string;property:string;assigned_to:string|null;title:string;template:string;
  contract_date:string;valid_until:string;start_date:string|null;end_date:string|null;
  scope_of_work:string;payment_terms:string;terms_and_conditions:string;warranty_terms:string;notes:string;
  deposit_percent:string;payment_method:string;items:ContractItem[];
};
export type ContractOptions = {
  today:string;customers:{id:string;name:string}[];properties:{id:string;customer_id:string;street:string;city:string}[];
  estimates:{id:string;number:string;customer:string;property:string;title:string;total:string}[];
  members:{id:string;name:string}[];
};
export type ContractList = {results:Contract[];count:number;page:number;stats:{total:number;draft:number;sent:number;signed:number;void:number;total_value:string}};
const hdr=(org:string)=>({'X-Organization-ID':org});
export const listContracts=async(org:string,page:number,search:string,status:string)=> (await api.get<ContractList>('/contracts/',{headers:hdr(org),params:{page,search,status}})).data;
export const contractOptions=async(org:string)=> (await api.get<ContractOptions>('/contracts/options/',{headers:hdr(org)})).data;
export const getContract=async(org:string,id:string)=> (await api.get<Contract>(`/contracts/${id}/`,{headers:hdr(org)})).data;
export async function saveContract(org:string,draft:ContractDraft,id?:string){await api.get('/auth/csrf/');const payload:Partial<ContractDraft>={...draft};if(draft.estimate)delete payload.items;return (id?await api.patch<Contract>(`/contracts/${id}/`,payload,{headers:hdr(org)}):await api.post<Contract>('/contracts/',payload,{headers:hdr(org)})).data;}
export async function setContractStatus(org:string,id:string,status:'sent'|'void'){await api.get('/auth/csrf/');return (await api.post<Contract>(`/contracts/${id}/status/`,{status},{headers:hdr(org)})).data;}
export async function createSigningLink(org:string,id:string){await api.get('/auth/csrf/');return (await api.post<{token:string;expires_at:string}>(`/contracts/${id}/signing-link/`,{},{headers:hdr(org)})).data;}
export async function signAsContractor(org:string,id:string,name:string){await api.get('/auth/csrf/');return (await api.post<Contract>(`/contracts/${id}/contractor-sign/`,{name,consent:true},{headers:hdr(org)})).data;}
export async function getContractPdf(org:string,id:string){const {data}=await api.get<Blob>(`/contracts/${id}/contract.pdf`,{headers:hdr(org),responseType:'blob'});const url=URL.createObjectURL(data);const a=document.createElement('a');a.href=url;a.download=`CBR-Contract-${id.slice(0,8)}.pdf`;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
export async function addAttachment(
  org: string,
  id: string,
  file: File
): Promise<ContractAttachment> {
  if (!file.size || file.size > 10 * 1024 * 1024) {
    throw new Error(
      "Attachment must be larger than 0 bytes and no more than 10 MB."
    );
  }

  const allowedTypes = [
    "application/pdf",
    "image/jpeg",
    "image/png",
  ];

  if (!allowedTypes.includes(file.type)) {
    throw new Error(
      "Only PDF, JPG and PNG attachments are supported."
    );
  }

  await api.get("/auth/csrf/");

  const formData = new FormData();
  formData.append("file", file, file.name);

  const { data } = await api.post<ContractAttachment>(
    `/contracts/${id}/attachments/`,
    formData,
    {
      headers: {
        "X-Organization-ID": org,
        "Content-Type": "multipart/form-data",
      },
    }
  );

  return data;
}
export async function removeAttachment(org:string,id:string,attachment:string){await api.get('/auth/csrf/');await api.delete(`/contracts/${id}/attachments/${attachment}/`,{headers:hdr(org)});}
export async function downloadAttachment(org:string,id:string,a:ContractAttachment){const {data}=await api.get<Blob>(`/contracts/${id}/attachments/${a.id}/`,{headers:hdr(org),responseType:'blob'});const url=URL.createObjectURL(data);const el=document.createElement('a');el.href=url;el.download=a.filename;document.body.appendChild(el);el.click();el.remove();setTimeout(()=>URL.revokeObjectURL(url),30000);}
export type PublicContract = {number:string;title:string;customer_name:string;property_address:string;scope_of_work:string;payment_terms:string;warranty_terms:string;terms_and_conditions:string;amount:string;deposit_amount:string;payment_method:string;start_date:string|null;end_date:string|null;items:{description:string;quantity:string;unit:string;unit_price:string;line_total:string}[];expires_at:string};
export async function getPublicContract(token:string){return (await api.get<PublicContract>(`/contracts/sign/${token}/`)).data;}
export async function signPublicContract(token:string,name:string){await api.get('/auth/csrf/');return (await api.post<{signed:boolean;number:string;status:string}>(`/contracts/sign/${token}/`,{name,consent:true})).data;}
