import { api } from "../../lib/api";
import type { LeadPriority, LeadStatus } from "./leadsApi";

export type BulkLeadAction = "status" | "priority" | "assign" | "archive";
export type BulkLeadValue = LeadStatus | LeadPriority | string | null | true;
export type BulkLeadResult = {requested:number;updated:number;unchanged:number;action:BulkLeadAction};

export async function updateLeadsInBulk(
  organizationId:string,
  ids:string[],
  action:BulkLeadAction,
  value:BulkLeadValue,
):Promise<BulkLeadResult>{
  if(ids.length < 1 || ids.length > 50 || new Set(ids).size !== ids.length){
    throw new Error("Choose 1–50 distinct leads from the current page.");
  }
  await api.get("/auth/csrf/");
  const r=await api.post<BulkLeadResult>("/leads/bulk/",{ids,action,value},{
    headers:{"X-Organization-ID":organizationId},
  });
  return r.data;
}
