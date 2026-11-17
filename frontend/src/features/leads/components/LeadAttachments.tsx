import { useCallback, useEffect, useRef, useState, type DragEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Eye, FileImage, FileText, Trash2, UploadCloud, X } from "lucide-react";
import { deleteLeadAttachment, downloadLeadAttachment, listLeadAttachments, type LeadAttachment } from "../leadsApi";

const ACCEPT = ".jpg,.jpeg,.png,.webp,.pdf,.docx,.xlsx";
const EXT = /\.(jpe?g|png|webp|pdf|docx|xlsx)$/i;
const MAX = 10 * 1024 * 1024;
function validateFiles(files: File[], already: number) {
  if (already + files.length > 20) return "A lead can have a maximum of 20 attachments.";
  for (const file of files) {
    if (!EXT.test(file.name)) return `${file.name}: Unsupported file type.`;
    if (file.size === 0 || file.size > MAX) return `${file.name}: Maximum 10 MB per file.`;
  }
  return "";
}
function isImage(name: string, contentType = "") {
  return contentType.startsWith("image/") || /\.(jpe?g|png|webp)$/i.test(name);
}
function sizeLabel(size:number) { return size >= 1024*1024 ? `${(size/1024/1024).toFixed(1)} MB` : `${Math.max(1,Math.round(size/1024))} KB`; }

function PendingTile({file,onRemove,disabled}:{file:File;onRemove:()=>void;disabled:boolean}) {
  const [url,setUrl]=useState("");
  useEffect(()=>{
    if(!isImage(file.name,file.type))return;
    const objectUrl=URL.createObjectURL(file);let mounted=true;
    Promise.resolve().then(()=>{if(mounted)setUrl(objectUrl);});
    return ()=>{mounted=false;URL.revokeObjectURL(objectUrl);};
  },[file]);
  return <div className="cbr-attachment-tile cbr-attachment-tile--pending">
    <div className="cbr-attachment-tile-media">{url?<img src={url} alt={`Ready to upload: ${file.name}`}/>:<FileText size={25}/>}</div>
    <span className="cbr-attachment-tile-title" title={file.name}>{file.name}</span>
    <small>{sizeLabel(file.size)} · unsaved</small>
    <button type="button" className="cbr-attachment-tile-remove" disabled={disabled} onClick={onRemove} aria-label={`Remove ${file.name}`}><X size={14}/></button>
  </div>;
}

type PickerProps = {files: File[];onChange: (next: File[])=>void;disabled?:boolean;storedCount?:number};
export function LeadAttachmentPicker({files,onChange,disabled=false,storedCount=0}:PickerProps) {
  const input=useRef<HTMLInputElement>(null);
  const [error,setError]=useState("");const [drag,setDrag]=useState(false);
  const add=(incoming:File[])=>{
    const unique=incoming.filter(f=>!files.some(x=>x.name===f.name&&x.size===f.size&&x.lastModified===f.lastModified));
    const message=validateFiles(unique,storedCount+files.length);
    if(message){setError(message);return;}setError("");onChange([...files,...unique]);
  };
  const drop=(e:DragEvent<HTMLDivElement>)=>{e.preventDefault();setDrag(false);if(!disabled)add(Array.from(e.dataTransfer.files));};
  return <div className="cbr-attachments-picker">
    <input type="file" ref={input} accept={ACCEPT} multiple hidden disabled={disabled} aria-label="Select lead attachments" onChange={e=>{add(Array.from(e.target.files||[]));e.target.value="";}}/>
    <div role="button" tabIndex={disabled?-1:0} aria-label="Choose or drop attachments" className={`cbr-attachments-drop ${drag?"dragging":""}`}
      onDragOver={e=>{e.preventDefault();if(!disabled)setDrag(true);}} onDragLeave={()=>setDrag(false)} onDrop={drop}
      onClick={()=>{if(!disabled)input.current?.click();}} onKeyDown={e=>{if(!disabled&&(e.key==="Enter"||e.key===" ")){e.preventDefault();input.current?.click();}}}>
      <UploadCloud size={21}/><strong>Click to upload or drop files</strong><small>JPG, PNG, WebP, PDF, Word, Excel · up to 10 MB per file</small>
    </div>
    {error&&<p className="cbr-lead-error" role="alert">{error}</p>}
    {files.length>0&&<div className="cbr-attachments-gallery" aria-label="Files waiting to save">{files.map((file,i)=><PendingTile key={`${file.name}:${file.lastModified}:${i}`} file={file} disabled={disabled} onRemove={()=>onChange(files.filter((_,index)=>index!==i))}/>)}</div>}
  </div>;
}

function StoredTile({organizationId,leadId,file,canDelete,onDownload,onDelete,busy}:{
  organizationId:string;leadId:string;file:LeadAttachment;canDelete:boolean;
  onDownload:()=>void;onDelete:()=>void;busy:boolean;
}) {
  const root=useRef<HTMLDivElement>(null);
  const [visible,setVisible]=useState(false);
  const [url,setUrl]=useState("");
  const [preview,setPreview]=useState(false);
  const image=isImage(file.name,file.content_type);
  useEffect(()=>{
    const node=root.current;
    if(!image)return;
    if(!node||typeof IntersectionObserver==="undefined"){
      Promise.resolve().then(()=>setVisible(true));return;
    }
    const observer=new IntersectionObserver(entries=>{
      if(entries.some(entry=>entry.isIntersecting)){setVisible(true);observer.disconnect();}
    },{rootMargin:"80px"});
    observer.observe(node);return ()=>observer.disconnect();
  },[image]);
  // Keyed by company, lead, and attachment: repeated gallery instances share
  // one private request, and changes of workspace never reuse another org's key.
  // Caching the Blob avoids repeated multi-MB downloads when switching tabs.
  const imageQuery=useQuery({
    queryKey:["leads","attachment-blob",organizationId,leadId,file.id],
    queryFn:()=>downloadLeadAttachment(organizationId,leadId,file.id),
    enabled:image&&visible,
    staleTime:5*60*1000,
    gcTime:2*60*1000,
    refetchOnWindowFocus:false,
    retry:false,
  });
  useEffect(()=>{
    if(!imageQuery.data)return;
    const objectUrl=URL.createObjectURL(imageQuery.data);
    let active=true;
    Promise.resolve().then(()=>{if(active)setUrl(objectUrl);});
    return ()=>{active=false;URL.revokeObjectURL(objectUrl);};
  },[imageQuery.data]);
  return <div ref={root} className="cbr-attachment-tile">
    <button type="button" className="cbr-attachment-tile-media" aria-label={image?`Preview ${file.name}`:`Download ${file.name}`} onClick={()=>image&&url?setPreview(true):onDownload()}>
      {url?<img loading="lazy" src={url} alt={file.name}/>:image?<FileImage size={25}/>:<FileText size={25}/>}
      {image&&url&&<span className="cbr-attachment-zoom"><Eye size={15}/></span>}
    </button>
    <span className="cbr-attachment-tile-title" title={file.name}>{file.name}</span><small>{sizeLabel(file.size)}</small>
    <div className="cbr-attachment-tile-actions"><button type="button" disabled={busy} onClick={onDownload} title={`Download ${file.name}`} aria-label={`Download ${file.name}`}><Download size={13}/></button>
      {canDelete&&<button type="button" disabled={busy} onClick={onDelete} title={`Delete ${file.name}`} aria-label={`Delete ${file.name}`}><Trash2 size={13}/></button>}</div>
    {preview&&url&&<div className="cbr-lead-lightbox" role="dialog" aria-modal="true" aria-label={`Preview ${file.name}`} onClick={()=>setPreview(false)}>
      <div className="cbr-lead-lightbox-body" onClick={e=>e.stopPropagation()}><button type="button" onClick={()=>setPreview(false)} aria-label="Close preview"><X size={20}/></button><img src={url} alt={file.name}/><p>{file.name}</p></div>
    </div>}
  </div>;
}

export function LeadSavedAttachments({organizationId,leadId,canDelete=false}:{organizationId:string;leadId:string;canDelete?:boolean}) {
  const queryClient=useQueryClient();const key=["leads","attachments",organizationId,leadId] as const;
  const {data=[],isLoading,isError}=useQuery({queryKey:key,queryFn:()=>listLeadAttachments(organizationId,leadId),enabled:!!organizationId&&!!leadId,retry:false});
  const [busy,setBusy]=useState<string|null>(null);const [error,setError]=useState("");
  const download=useCallback(async(file:LeadAttachment)=>{
    setBusy(file.id);setError("");
    try{const blob=await downloadLeadAttachment(organizationId,leadId,file.id);const url=URL.createObjectURL(blob);
      const a=document.createElement("a");a.href=url;a.download=file.name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),3000);
    }catch{setError(`Unable to download ${file.name}.`);}finally{setBusy(null);}
  },[organizationId,leadId]);
  const remove=async(file:LeadAttachment)=>{
    if(!window.confirm(`Permanently delete ${file.name}?`))return;
    setBusy(file.id);setError("");
    try{
      await deleteLeadAttachment(organizationId,leadId,file.id);
      queryClient.removeQueries({queryKey:["leads","attachment-blob",organizationId,leadId,file.id],exact:true});
      await queryClient.invalidateQueries({queryKey:key});
    }
    catch{setError(`Unable to delete ${file.name}.`);}finally{setBusy(null);}
  };
  if(isLoading)return <p className="cbr-lead-muted">Loading attachments…</p>;
  if(isError)return <p className="cbr-lead-error" role="alert">Unable to load attachments.</p>;
  return <div className="cbr-attachments-stored">
    {data.length===0?<p className="cbr-lead-muted">No attachments yet.</p>:<div className="cbr-attachments-gallery" aria-label="Private lead files">
      {data.map(file=><StoredTile key={file.id} organizationId={organizationId} leadId={leadId} file={file} canDelete={canDelete} busy={busy===file.id} onDownload={()=>void download(file)} onDelete={()=>void remove(file)}/>)}
    </div>}
    {error&&<p className="cbr-lead-error" role="alert">{error}</p>}
    <p className="cbr-lead-muted">Only authorized workspace members can load these files. Images can be expanded; other documents can be downloaded.</p>
  </div>;
}
