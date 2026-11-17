import {useQuery} from '@tanstack/react-query';
import {Image as ImageIcon} from 'lucide-react';
import {getProjectPhotoBlob} from './projectsApi';

function toDataUrl(blob:Blob):Promise<string>{return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>typeof reader.result==='string'?resolve(reader.result):reject(new Error('Invalid image'));reader.onerror=()=>reject(new Error('Unable to read image'));reader.readAsDataURL(blob);});}
export default function ProjectPhoto({org,projectId,photoId,alt='',className=''}:{org:string;projectId:string;photoId:string;alt?:string;className?:string}){
  const result=useQuery({queryKey:['project-image',org,projectId,photoId],queryFn:async()=>toDataUrl(await getProjectPhotoBlob(org,projectId,photoId)),staleTime:300000,gcTime:600000,retry:1});
  if(!result.data)return <div className={`m10-photo-placeholder ${className}`}><ImageIcon size={23}/></div>;
  return <img className={className} src={result.data} alt={alt||'Project site photograph'} loading="lazy"/>;
}
