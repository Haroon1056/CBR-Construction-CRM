import {useEffect,useState} from 'react';
import {useQuery,useQueryClient} from '@tanstack/react-query';
import {Image as ImageIcon,Upload,X} from 'lucide-react';
import {api,getApiError} from '../../lib/api';
import {listFiles,uploadFile,removeFile,type FileRecord} from './materialsApi';

type Props={organizationId:string;entity:'material'|'supplier';id:string;canWrite:boolean};
function Picture({organizationId,record}:{organizationId:string;record:FileRecord}){
  const [src,setSrc]=useState('');
  useEffect(()=>{
    let alive=true;let objectURL='';
    void api.get<Blob>(`/materials/files/${record.id}/`,{headers:{'X-Organization-ID':organizationId},responseType:'blob'})
      .then(({data})=>{objectURL=URL.createObjectURL(data);if(alive)setSrc(objectURL);else URL.revokeObjectURL(objectURL);})
      .catch(()=>{});
    return ()=>{alive=false;if(objectURL)URL.revokeObjectURL(objectURL);};
  },[organizationId,record.id]);
  return src?<img src={src} alt={record.filename} loading="lazy"/>:<div className="m12-photo-placeholder"><ImageIcon size={24}/></div>;
}
export default function MaterialMediaGallery({organizationId,entity,id,canWrite}:Props){
  const qc=useQueryClient();const [busy,setBusy]=useState(false);const [error,setError]=useState('');const [active,setActive]=useState(0);
  const query=useQuery({queryKey:['m12-photo-files',organizationId,entity,id],queryFn:()=>listFiles(organizationId,entity,id)});
  const images=(query.data||[]).filter(f=>f.content_type.startsWith('image/'));
  const selected=images[active]||images[0];
  const upload=async(file:File)=>{
    setError('');if(!['image/png','image/jpeg'].includes(file.type)){setError('Only JPEG or PNG images are supported.');return;}
    if(file.size>10*1024*1024){setError('Maximum image size is 10 MB.');return;}
    setBusy(true);try{await uploadFile(organizationId,entity,id,file);await qc.invalidateQueries({queryKey:['m12-photo-files',organizationId,entity,id]});await qc.invalidateQueries({queryKey:['m12-files',organizationId]});}catch(e){setError(getApiError(e));}finally{setBusy(false);}
  };
  return <section className="m12-card"><div className="m12-card-head"><h2><ImageIcon size={17}/> {entity==='material'?'Product Images':'Supplier Gallery'}</h2>{canWrite&&<label className="m12-mini m12-photo-upload"><Upload size={14}/> {busy?'Uploading':'Add Image'}<input type="file" accept="image/jpeg,image/png" disabled={busy} onChange={e=>{const f=e.target.files?.[0];if(f)void upload(f);e.target.value='';}}/></label>}</div>
    {selected?<div className="m12-feature-image"><Picture organizationId={organizationId} record={selected}/></div>:<div className="m12-photo-placeholder large"><ImageIcon size={28}/><span>No images uploaded</span></div>}
    {images.length>1&&<div className="m12-image-strip">{images.map((f,i)=><button aria-label={`View image ${i+1}`} className={selected?.id===f.id?'chosen':''} key={f.id} onClick={()=>setActive(i)}><Picture organizationId={organizationId} record={f}/></button>)}</div>}
    {canWrite&&selected&&<button className="m12-mini danger" disabled={busy} onClick={()=>{if(!window.confirm(`Delete ${selected.filename}?`))return;setBusy(true);void removeFile(organizationId,selected.id).then(async()=>{setActive(0);await qc.invalidateQueries({queryKey:['m12-photo-files',organizationId,entity,id]});}).catch(e=>setError(getApiError(e))).finally(()=>setBusy(false));}}><X size={14}/> Remove selected image</button>}
    {error&&<p className="m12-negative" role="alert">{error}</p>}
  </section>;
}
