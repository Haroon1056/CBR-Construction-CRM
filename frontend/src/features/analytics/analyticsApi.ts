import {api} from '../../lib/api';

export type Metric={name:string;value:number};
export type Month={month:string;billed:number;collected:number;expenses:number;leads:number;converted:number};
export type CrewReport={name:string;members:number;assignments:number;hours:number;labor_cost:number};
export type ProjectReport={id:string;name:string;customer:string;status:string;value:string;recorded_expenses:string};
export type Report={
 period:{from:string;to:string};
 kpis:{billed:string;collected:string;recorded_expenses:string;cash_less_recorded_expenses:string;leads:number;won_leads:number;lead_cohort_conversion_rate:number;active_projects:number;completed_projects:number;average_new_project_value:string;current_receivables:string;low_stock:number;open_purchase_orders:number};
 trend:Month[];
 lead_sources:Metric[];
 project_statuses:Metric[];
 job_types:Metric[];
 crews:CrewReport[];
 projects:ProjectReport[];
 notes:Record<string,string>;
};
const cfg=(org:string,from:string,to:string)=>({headers:{'X-Organization-ID':org},params:{from,to}});
export const getAnalytics=async(org:string,from:string,to:string)=>(await api.get<Report>('/analytics/overview/',cfg(org,from,to))).data;
export async function downloadAnalytics(org:string,from:string,to:string,section:string){
 const {data}=await api.get<Blob>('/analytics/export/',{...cfg(org,from,to),params:{from,to,section},responseType:'blob'});
 const url=URL.createObjectURL(data);const anchor=document.createElement('a');anchor.href=url;anchor.download=`CBR-${section}-${from}-${to}.csv`;anchor.click();window.setTimeout(()=>URL.revokeObjectURL(url),10000);
}
