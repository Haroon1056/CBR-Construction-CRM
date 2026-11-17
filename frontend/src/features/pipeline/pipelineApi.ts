import { api, getApiError } from "../../lib/api";
import type { QueryClient } from "@tanstack/react-query";

export type Stage = "new" | "contacted" | "inspection_scheduled" | "inspection_completed" | "estimate_sent" | "negotiation" | "won" | "lost";
export type PipelineCard = {
  id:string;name:string;city:string;state:string;service:string;status:Stage;
  priority:"low"|"medium"|"high";assigned_to:string|null;assigned_name:string|null;
  expected_close_date:string|null;estimated_value:string|null;lost_reason:string;
  closed_at:string|null;updated_at:string;opportunity_updated_at:string|null;property_photo_attachment_id:string|null; // module3c2
};
export type PipelineSummary = {
  currency:string;total_opportunities:number;open_count:number;open_valued_count:number;
  open_unvalued_count:number;open_value:string;average_open_value:string|null;
  won_count:number;lost_count:number;win_rate:number|null;
  stages:Record<Stage,{count:number;amount:string;valued:number}>;
  forecast:{next_30_days:{count:number;amount:string};next_90_days:{count:number;amount:string};
    overdue:{count:number;amount:string};no_expected_close_date:{count:number;amount:string};definition:string};
  definitions:{scope:string;pipeline_value:string;win_rate:string;currency:string};
};
export type BoardResponse = {
  stages:{value:Stage;label:string}[];
  columns:Record<Stage,PipelineCard[]>;
  total:number;shown:number;truncated:boolean;can_move:boolean;summary:PipelineSummary;
};
const orgHeader=(organizationId:string)=>({"X-Organization-ID":organizationId});
async function csrf(){await api.get('/auth/csrf/');}
export function boardKey(org:string,q:string,assignee:string){return ['pipeline','board',org,q,assignee] as const;}
export async function getPipelineBoard(org:string,q:string,assignee:string):Promise<BoardResponse>{
  const r=await api.get<BoardResponse>('/pipeline/board/',{headers:orgHeader(org),params:{q,assigned_to:assignee}});
  return r.data;
}
export async function movePipelineCard(org:string,id:string,from:Stage,to:Stage,lostReason='',expectedUpdatedAt?:string):Promise<PipelineCard>{ // module3c2
  await csrf();
  const r=await api.post<{lead:PipelineCard}>(`/pipeline/${id}/move/`,{
    expected_status:from,status:to,...(to==='lost'?{lost_reason:lostReason}:{}),
    ...(expectedUpdatedAt?{expected_updated_at:expectedUpdatedAt}:{})
  },{headers:orgHeader(org)});
  return r.data.lead;
}
// module3c1: atomic update of Pipeline value and Lead expected close date.
export async function saveOpportunityDetails(
  org:string,id:string,
  payload:{estimated_value?:string|null;expected_close_date?:string|null;
    expected_updated_at?:string;expected_opportunity_updated_at?:string|null},
):Promise<PipelineCard>{
  await csrf();
  const r=await api.patch<{lead:PipelineCard}>(`/pipeline/${id}/details/`,payload,{headers:orgHeader(org)});
  return r.data.lead;
}
export async function setOpportunityValue(org:string,id:string,estimatedValue:string):Promise<PipelineCard>{
  return saveOpportunityDetails(org,id,{estimated_value:estimatedValue.trim()===''?null:estimatedValue.trim()});
}
export async function refreshPipeline(queryClient:QueryClient,org:string){
  await Promise.all([
    queryClient.invalidateQueries({queryKey:['pipeline','board',org]}),
    queryClient.invalidateQueries({queryKey:['leads','list',org]}),
    queryClient.invalidateQueries({queryKey:['leads','detail',org]}),
    queryClient.invalidateQueries({queryKey:['leads','activity',org]}),
    queryClient.invalidateQueries({queryKey:['dashboard','overview',org]}),
  ]);
}
export {getApiError};
