import { api } from "../../lib/api";

export type LeadImportRow = { row: number; status: "valid" | "duplicate" | "invalid"; name: string; reason: string };
export type LeadImportResult = { counts: { valid: number; duplicate: number; invalid: number }; rows: LeadImportRow[] };
export type LeadImportPreview = LeadImportResult & { headers: string[]; preview_token: string };
export const LEAD_IMPORT_FIELDS = [
  {key:"first_name",label:"First name"}, {key:"last_name",label:"Last name"},
  {key:"phone",label:"Phone"}, {key:"email",label:"Email"},
  {key:"property_street",label:"Property street"}, {key:"property_unit",label:"Unit"},
  {key:"property_city",label:"City"}, {key:"property_state",label:"State"},
  {key:"property_postal_code",label:"Postal code"}, {key:"property_country",label:"Country"},
  {key:"source",label:"Lead source"}, {key:"source_detail",label:"Source detail"},
  {key:"service_needed",label:"Service needed"}, {key:"customer_type",label:"Customer type"},
  {key:"status",label:"Lead status"}, {key:"priority",label:"Priority"},
  {key:"roof_type",label:"Roof type"}, {key:"urgency",label:"Urgency"},
  {key:"description",label:"Description"}, {key:"budget_min",label:"Budget minimum"},
  {key:"budget_max",label:"Budget maximum"}, {key:"expected_close_date",label:"Expected close date"},
  {key:"team_name",label:"Team"},
] as const;
export const LEAD_IMPORT_REQUIRED: string[] = ["first_name","last_name","phone","property_street","property_city","property_state","property_postal_code","source","service_needed"];

const headers = (organizationId:string) => ({"X-Organization-ID":organizationId});
async function csrf(){await api.get("/auth/csrf/");}
export async function previewLeadCsv(organizationId:string,csv_text:string,mapping:Record<string,string>):Promise<LeadImportPreview>{
  await csrf();
  const r=await api.post<LeadImportPreview>("/leads/import/preview/",{csv_text,mapping},{headers:headers(organizationId)});
  return r.data;
}
export async function commitLeadCsv(organizationId:string,csv_text:string,mapping:Record<string,string>,preview_token:string):Promise<LeadImportResult>{
  await csrf();
  const r=await api.post<LeadImportResult>("/leads/import/commit/",{csv_text,mapping,preview_token},{headers:headers(organizationId)});
  return r.data;
}
