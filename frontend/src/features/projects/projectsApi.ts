import { api } from '../../lib/api';

export type ProjectStatus = 'scheduled'|'in_progress'|'on_hold'|'completed'|'cancelled';
export type ProjectTask = {id:string;title:string;status:'pending'|'in_progress'|'completed';assigned_to:string|null;assigned_name:string;due_date:string|null;sort_order:number;completed_at:string|null};
export type ProjectMaterial = {id:string;name:string;quantity:string;unit:string;unit_price:string;total:string;status:'planned'|'ordered'|'delivered'|'cancelled';notes:string};
export type ProjectExpense = {id:string;category:string;amount:string;expense_date:string;notes:string;created_at:string};
export type ProjectPhoto = {id:string;stage:'before'|'during'|'after';caption:string;created_at:string};
export type ProjectDocument={id:string;filename:string;created_at:string};
export type ProjectUpdate = {id:string;message:string;author_name:string;created_at:string};
export type ProjectEvent = {action:string;detail:string;at:string};
export type ProjectCrew = {id:string;name:string;role:string;phone:string};
export type Project = {
  id:string;number:string;organization:string;contract:string|null;contract_number:string|null;
  customer:string;property:string;assigned_to:string|null;created_by:string;
  title:string;project_type:string;description:string;status:ProjectStatus;
  start_date:string|null;end_date:string|null;value:string;
  customer_name:string;customer_phone:string;customer_email:string;property_address:string;
  progress:number;task_count:number;completed_tasks:number;expenses_total:string;profit_estimate:string;
  crew_members:ProjectCrew[];tasks:ProjectTask[];materials:ProjectMaterial[];expenses:ProjectExpense[];
  photos:ProjectPhoto[];documents:ProjectDocument[];updates:ProjectUpdate[];history:ProjectEvent[];
  completed_at:string|null;cancelled_at:string|null;created_at:string;updated_at:string;
};
export type ProjectDraft={contract:string|null;customer:string;property:string;assigned_to:string|null;title:string;project_type:string;description:string;start_date:string|null;end_date:string|null;value:string};
export type ProjectList={results:Project[];page:number;count:number;stats:{total:number;scheduled:number;in_progress:number;on_hold:number;completed:number;cancelled:number;total_value:string}};
export type ProjectOptions={today:string;customers:{id:string;name:string}[];properties:{id:string;customer_id:string;street:string;city:string}[];contracts:{id:string;number:string;title:string;customer:string;property:string;value:string;start_date:string|null;end_date:string|null}[];members:{id:string;name:string;role:string}[]};
const cfg=(org:string)=>({headers:{'X-Organization-ID':org}});
async function csrf(){await api.get('/auth/csrf/');}
export type ProjectFilters={project_type?:string;crew?:string;date_from?:string;date_to?:string};
export const listProjects=async(org:string,page:number,search:string,status:string,filters:ProjectFilters={})=>
  (await api.get<ProjectList>('/projects/',{...cfg(org),params:{page,search,status,...filters}})).data;
export const projectOptions=async(org:string)=> (await api.get<ProjectOptions>('/projects/options/',cfg(org))).data;
export const getProject=async(org:string,id:string)=> (await api.get<Project>(`/projects/${id}/`,cfg(org))).data;
export async function saveProject(org:string,payload:ProjectDraft,id?:string){await csrf();return (id?await api.patch<Project>(`/projects/${id}/`,payload,cfg(org)):await api.post<Project>('/projects/',payload,cfg(org))).data;}
export async function setProjectStatus(org:string,id:string,status:ProjectStatus){await csrf();return (await api.post<Project>(`/projects/${id}/status/`,{status},cfg(org))).data;}
export async function addProjectTask(org:string,id:string,data:{title:string;due_date:string|null;assigned_to:string|null;sort_order:number}){await csrf();return (await api.post<ProjectTask>(`/projects/${id}/tasks/`,data,cfg(org))).data;}
export async function changeProjectTask(org:string,id:string,taskId:string,data:Partial<ProjectTask>){await csrf();return (await api.patch<ProjectTask>(`/projects/${id}/tasks/${taskId}/`,data,cfg(org))).data;}
export async function removeProjectTask(org:string,id:string,taskId:string){await csrf();await api.delete(`/projects/${id}/tasks/${taskId}/`,cfg(org));}
export async function addProjectExpense(org:string,id:string,data:{category:string;amount:string;expense_date:string;notes:string}){await csrf();return (await api.post<ProjectExpense>(`/projects/${id}/expenses/`,data,cfg(org))).data;}
export async function removeProjectExpense(org:string,id:string,itemId:string){await csrf();await api.delete(`/projects/${id}/expenses/${itemId}/`,cfg(org));}
export async function addProjectMaterial(org:string,id:string,data:{name:string;quantity:string;unit:string;unit_price:string;status:ProjectMaterial['status'];notes:string}){await csrf();return (await api.post<ProjectMaterial>(`/projects/${id}/materials/`,data,cfg(org))).data;}
export async function changeProjectMaterial(org:string,id:string,itemId:string,data:Partial<ProjectMaterial>){await csrf();return (await api.patch<ProjectMaterial>(`/projects/${id}/materials/${itemId}/`,data,cfg(org))).data;}
export async function removeProjectMaterial(org:string,id:string,itemId:string){await csrf();await api.delete(`/projects/${id}/materials/${itemId}/`,cfg(org));}
export async function setProjectCrew(org:string,id:string,members:string[]){await csrf();return (await api.post<ProjectCrew[]>(`/projects/${id}/crew/`,{members},cfg(org))).data;}
export async function addProjectUpdate(org:string,id:string,message:string){await csrf();return (await api.post<ProjectUpdate>(`/projects/${id}/updates/`,{message},cfg(org))).data;}
export async function addProjectPhoto(org:string,id:string,file:File,stage:ProjectPhoto['stage'],caption:string){
  await csrf();const body=new FormData();body.append('file',file,file.name);body.append('stage',stage);body.append('caption',caption);
  return (await api.post<ProjectPhoto>(`/projects/${id}/photos/`,body,{headers:{'X-Organization-ID':org,'Content-Type':'multipart/form-data'}})).data;
}
export async function removeProjectPhoto(org:string,id:string,photoId:string){await csrf();await api.delete(`/projects/${id}/photos/${photoId}/`,cfg(org));}
export async function getProjectPhotoBlob(org:string,id:string,photoId:string){return (await api.get<Blob>(`/projects/${id}/photos/${photoId}/`,{...cfg(org),responseType:'blob'})).data;}

export async function addProjectDocument(org:string,id:string,file:File){
  await csrf();const body=new FormData();body.append('file',file,file.name);
  return (await api.post<ProjectDocument>(`/projects/${id}/documents/`,body,{headers:{'X-Organization-ID':org,'Content-Type':'multipart/form-data'}})).data;
}
export async function downloadProjectDocument(org:string,id:string,doc:ProjectDocument){
  const {data}=await api.get<Blob>(`/projects/${id}/documents/${doc.id}/`,{...cfg(org),responseType:'blob'});
  const url=URL.createObjectURL(data);const a=document.createElement('a');a.href=url;a.download=doc.filename;
  document.body.appendChild(a);a.click();a.remove();window.setTimeout(()=>URL.revokeObjectURL(url),30000);
}
export async function removeProjectDocument(org:string,id:string,documentId:string){
  await csrf();await api.delete(`/projects/${id}/documents/${documentId}/`,cfg(org));
}
