import { api } from "../../lib/api";
import type { QueryClient } from "@tanstack/react-query";

export type LeadStatus = "new" | "contacted" | "inspection_scheduled" | "inspection_completed" | "estimate_sent" | "negotiation" | "won" | "lost";
export type LeadPriority = "low" | "medium" | "high";
export type LeadSource = "google_ads" | "website" | "referral" | "facebook" | "phone" | "walk_in" | "other";
export type LeadService = "roof_replacement" | "roof_repair" | "leak_repair" | "roof_inspection" | "gutter_installation" | "storm_damage" | "other";
export type Lead = {
  id: string; organization_id: string; first_name: string; last_name: string;
  phone: string; email: string; preferred_contact_methods: string[];
  customer_type: "residential" | "commercial";
  property_street: string; property_unit: string; property_city: string;
  property_state: string; property_postal_code: string; property_country: string;
  source: LeadSource; source_detail: string; status: LeadStatus; priority: LeadPriority;
  service_needed: LeadService; roof_type: string; urgency: string;
  budget_min: string | null; budget_max: string | null; description: string;
  expected_close_date: string | null; team_name: string; tags: string[];
  insurance_related: boolean; storm_damage: boolean;
  assigned_to: string | null; assigned_name: string | null;
  created_by_email: string; archived_at: string | null;
  created_at: string; updated_at: string;
};
export type LeadInput = Partial<Omit<Lead,"id"|"organization_id"|"assigned_name"|"created_by_email"|"archived_at"|"created_at"|"updated_at">>;
export type LeadListQuery = {q?:string; source?:string; status?:string; service?:string; assigned_to?:string; priority?:string; from?:string; to?:string; ordering?:string; page?:number; page_size?:number};
export type LeadStats = {total:number; by_status:Record<LeadStatus,number>};
export type LeadListResponse = {results:Lead[]; count:number; page:number; page_size:number; stats:LeadStats};
export type LeadAssignee = {id:string; name:string; email:string; role:string};
export type LeadNote = {id:string; body:string; author_email:string; created_at:string};
export type LeadTask = {id:string; title:string; status:"open"|"done"; due_at:string|null; assigned_to:string|null; created_at:string; updated_at:string};
export type LeadActivity = {id:string; event_type:string; summary:string; changes:Record<string,unknown>; actor_email:string; created_at:string};

const headers = (organizationId:string) => ({"X-Organization-ID":organizationId});
async function csrf(){await api.get("/auth/csrf/");}
export function leadQueryKey(org:string, filters:LeadListQuery){return ["leads","list",org,filters] as const;}
export async function invalidateLeads(queryClient:QueryClient, org:string){
  await queryClient.invalidateQueries({queryKey:["leads","list",org]});
  await queryClient.invalidateQueries({queryKey:["leads","detail",org]});
  await queryClient.invalidateQueries({queryKey:["dashboard","overview",org]});
  await queryClient.invalidateQueries({queryKey:["pipeline","board",org]}); // module3c1
  await queryClient.invalidateQueries({queryKey:["leads","activity",org]});
}
export async function listLeads(org:string, filters:LeadListQuery):Promise<LeadListResponse>{
  const response=await api.get<LeadListResponse>("/leads/",{params:filters,headers:headers(org)});
  return response.data;
}
export async function getLead(org:string,id:string):Promise<Lead>{
  const r=await api.get<{lead:Lead}>(`/leads/${id}/`,{headers:headers(org)});
  return r.data.lead;
}
export async function saveLead(org:string,payload:LeadInput,id?:string):Promise<Lead>{
  await csrf();
  const r=id
    ? await api.patch<{lead:Lead}>(`/leads/${id}/`,payload,{headers:headers(org)})
    : await api.post<{lead:Lead}>("/leads/",payload,{headers:headers(org)});
  return r.data.lead;
}
export async function archiveLead(org:string,id:string,restore=false){
  await csrf();
  const r=await api.post<{lead:Lead}>(`/leads/${id}/archive/`,{restore},{headers:headers(org)});
  return r.data.lead;
}
export async function listAssignees(org:string):Promise<LeadAssignee[]>{
  const r=await api.get<{assignees:LeadAssignee[]}>("/leads/assignees/",{headers:headers(org)});
  return r.data.assignees;
}
export async function findDuplicates(org:string,email:string,phone:string){
  const r=await api.get<{matches:Array<{id:string;name:string;phone:string;email:string}>}>("/leads/duplicates/",{params:{email,phone},headers:headers(org)});
  return r.data.matches;
}
export async function getLeadNotes(org:string,id:string){
  const r=await api.get<{notes:LeadNote[]}>(`/leads/${id}/notes/`,{headers:headers(org)});
  return r.data.notes;
}
export async function addLeadNote(org:string,id:string,body:string){
  await csrf();
  const r=await api.post<{note:LeadNote}>(`/leads/${id}/notes/`,{body},{headers:headers(org)});
  return r.data.note;
}
export async function getLeadTasks(org:string,id:string){
  const r=await api.get<{tasks:LeadTask[]}>(`/leads/${id}/tasks/`,{headers:headers(org)});
  return r.data.tasks;
}
export async function addLeadTask(org:string,id:string,payload:{title:string;due_at?:string|null;assigned_to?:string|null}){
  await csrf();
  const r=await api.post<{task:LeadTask}>(`/leads/${id}/tasks/`,payload,{headers:headers(org)});
  return r.data.task;
}
export async function completeLeadTask(org:string,id:string,taskId:string,done:boolean){
  await csrf();
  const r=await api.patch<{task:LeadTask}>(`/leads/${id}/tasks/${taskId}/`,{status:done?"done":"open"},{headers:headers(org)});
  return r.data.task;
}
export async function getLeadActivity(org:string,id:string){
  const r=await api.get<{activities:LeadActivity[]}>(`/leads/${id}/activity/`,{headers:headers(org)});
  return r.data.activities;
}
export async function downloadLeadCsv(org:string){
  const r=await api.get<Blob>("/leads/export/",{headers:headers(org),responseType:"blob"});
  const url=URL.createObjectURL(r.data);
  const a=document.createElement("a"); a.href=url;a.download="cbr-leads.csv";
  document.body.appendChild(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),1500);
}
export function formatLeadLabel(raw:string){return raw.replace(/_/g," ").replace(/\b\w/g,c=>c.toUpperCase());}
export const LEAD_SOURCES:LeadSource[]=["google_ads","website","referral","facebook","phone","walk_in","other"];
export const LEAD_SERVICES:LeadService[]=["roof_replacement","roof_repair","leak_repair","roof_inspection","gutter_installation","storm_damage","other"];
export const LEAD_STATUSES:LeadStatus[]=["new","contacted","inspection_scheduled","inspection_completed","estimate_sent","negotiation","won","lost"];

// Module 2B private attachments — all requests use company context + session/CSRF.
export type LeadAttachment = {id:string;name:string;size:number;content_type:string;uploaded_at:string};
export async function listLeadAttachments(org:string, leadId:string):Promise<LeadAttachment[]> {
  const r=await api.get<{attachments:LeadAttachment[]}>(`/leads/${leadId}/attachments/`,{headers:headers(org)});
  return r.data.attachments;
}
export async function uploadLeadAttachments(org:string,leadId:string,files:File[]):Promise<LeadAttachment[]> {
  await csrf();
  const form=new FormData();
  for(const file of files)form.append("files",file,file.name);
  // The shared api instance defaults to application/json for ordinary requests.
  // Override that default for this ONE request. Leaving it in place causes Axios
  // to JSON-serialize FormData and Django receives an empty request.FILES list.
  // undefined removes the inherited content type so the browser can set the
  // multipart/form-data boundary. The identity transform preserves FormData.
  const r=await api.post<{attachments:LeadAttachment[]}>(
    `/leads/${leadId}/attachments/`,
    form,
    {
      headers:{...headers(org),"Content-Type":undefined},
      transformRequest:[(data:FormData)=>data],
    },
  );
  return r.data.attachments;
}
export async function downloadLeadAttachment(org:string,leadId:string,id:string):Promise<Blob> {
  const r=await api.get<Blob>(`/leads/${leadId}/attachments/${id}/download/`,
    {headers:headers(org),responseType:"blob"});
  return r.data;
}
export async function deleteLeadAttachment(org:string,leadId:string,id:string) {
  await csrf();
  await api.delete(`/leads/${leadId}/attachments/${id}/`,{headers:headers(org)});
}
