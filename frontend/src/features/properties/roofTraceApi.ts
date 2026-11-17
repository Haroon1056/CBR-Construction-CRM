import { api } from "../../lib/api";
export type Point = [number,number];
export type RoofTrace = {has_image:boolean;points:Point[];scale_points:Point[];known_distance_ft:string|null;overhead_confirmed:boolean;method:"manual"|"experimental";review_state:"draft"|"reviewed";updated_at:string};
const headers=(org:string)=>({"X-Organization-ID":org});
const route=(id:string)=>`/properties/${id}/roof-trace/`;
export async function getTrace(org:string,id:string){const {data}=await api.get<{trace:RoofTrace|null}>(route(id),{headers:headers(org)});return data.trace;}
export async function patchTrace(org:string,id:string,patch:Partial<Omit<RoofTrace,"has_image"|"updated_at">>){await api.get("/auth/csrf/");const {data}=await api.patch<{trace:RoofTrace}>(route(id),patch,{headers:headers(org)});return data.trace;}
export async function uploadTraceImage(org:string,id:string,file:File){await api.get("/auth/csrf/");const form=new FormData();form.append("file",file);const {data}=await api.post<{trace:RoofTrace}>(route(id)+"image/",form,{headers:{...headers(org),"Content-Type":undefined},transformRequest:[value=>value]});return data.trace;}
export async function traceImage(org:string,id:string){const {data}=await api.get<Blob>(route(id)+"image/",{headers:headers(org),responseType:"blob"});return data;}
