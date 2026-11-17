import { useEffect, useState, type ChangeEvent, type MouseEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getApiError } from "../../lib/api";
import { getTrace, patchTrace, traceImage, uploadTraceImage, type Point } from "./roofTraceApi";

const dist=(a:Point,b:Point)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
const area=(p:Point[])=>Math.abs(p.reduce((s,q,i)=>{const n=p[(i+1)%p.length];return s+q[0]*n[1]-n[0]*q[1];},0))/2;
function usePrivateImage(org:string,id:string,available:boolean){
 const query=useQuery({queryKey:["properties",org,id,"roof-trace-image"],queryFn:()=>traceImage(org,id),enabled:available,staleTime:0,retry:false});
 const [url,setUrl]=useState("");
 useEffect(()=>{if(!query.data)return;const object=URL.createObjectURL(query.data);const t=window.setTimeout(()=>setUrl(object),0);return()=>{window.clearTimeout(t);URL.revokeObjectURL(object);};},[query.data]);
 return {url:available?url:"",isLoading:query.isPending};
}
export function RoofTracePreview({org,propertyId}:{org:string;propertyId:string}){
 const query=useQuery({queryKey:["properties",org,propertyId,"roof-trace"],queryFn:()=>getTrace(org,propertyId)});
 const {url}=usePrivateImage(org,propertyId,!!query.data?.has_image);
 const tr=query.data;
 return <div className="p5d-preview">{url&&tr?<div className="p5d-image"><img src={url} alt="Privately stored roof evidence"/><svg viewBox="0 0 1 1" preserveAspectRatio="none">{tr.points.length>=3&&<polygon points={tr.points.map(p=>p.join(",")).join(" ")} fill="#dc172a40" stroke="#dc172a" strokeWidth=".005"/>}</svg></div>:<p>No saved roof diagram.</p>}<small>{tr?.review_state==="reviewed"?"Reviewed roof tracing":"No reviewed roof tracing"} · Not a certified roof survey</small></div>;
}

/** Experimental automated candidate uses brightness segmentation, NOT roof-specific AI. */
async function suggestPolygon(url:string):Promise<Point[]>{
 const image=new Image();image.src=url;await image.decode();
 const canvas=document.createElement("canvas");canvas.width=160;canvas.height=160;
 const ctx=canvas.getContext("2d",{willReadFrequently:true});if(!ctx)throw Error("Image processing is unavailable.");
 ctx.drawImage(image,0,0,160,160);const data=ctx.getImageData(0,0,160,160).data;
 const idx=(x:number,y:number)=>(y*160+x)*4;const center=idx(80,80);
 const color=[data[center],data[center+1],data[center+2]];
 const visited=new Uint8Array(160*160);const stack=[[80,80]];const pixels:[number,number][]=[];
 while(stack.length){const [x,y]=stack.pop()!;if(x<0||x>=160||y<0||y>=160)continue;const pos=y*160+x;if(visited[pos])continue;visited[pos]=1;
 const off=idx(x,y);const delta=Math.hypot(data[off]-color[0],data[off+1]-color[1],data[off+2]-color[2]);if(delta>48)continue;pixels.push([x,y]);if(pixels.length>18000)break;
 stack.push([x+1,y],[x-1,y],[x,y+1],[x,y-1]);}
 if(pixels.length<250||pixels.length>15000)throw Error("No reliable candidate was found. Trace the roof manually or use a clearer overhead image.");
 const boundary=pixels.filter(([x,y])=>x===0||y===0||x===159||y===159||!visited[y*160+x-1]||!visited[y*160+x+1]||!visited[(y-1)*160+x]||!visited[(y+1)*160+x]);
 if(boundary.length<4)throw Error("Cannot identify a candidate boundary.");
 const dirs=12;const cx=pixels.reduce((s,p)=>s+p[0],0)/pixels.length;const cy=pixels.reduce((s,p)=>s+p[1],0)/pixels.length;
 const points:Point[]=[];
 for(let i=0;i<dirs;i++){const angle=2*Math.PI*i/dirs;const dx=Math.cos(angle),dy=Math.sin(angle);const candidate=boundary.reduce((best,p)=>{const dot=(p[0]-cx)*dx+(p[1]-cy)*dy;return dot>best.score?{score:dot,p}:best;},{score:-Infinity,p:boundary[0]});const normalized:Point=[candidate.p[0]/159,candidate.p[1]/159];if(!points.some(p=>dist(p,normalized)<.015))points.push(normalized);}
 if(points.length<3)throw Error("Candidate geometry was insufficient.");return points;
}

export default function RoofTraceWorkspace({org,propertyId,canEdit}:{org:string;propertyId:string;canEdit:boolean}){
 const qc=useQueryClient();const key=["properties",org,propertyId,"roof-trace"];
 const query=useQuery({queryKey:key,queryFn:()=>getTrace(org,propertyId)});
 const tr=query.data;const {url}=usePrivateImage(org,propertyId,!!tr?.has_image);
 const [points,setPoints]=useState<Point[]|null>(null);const [scale,setScale]=useState<Point[]|null>(null);const [ft,setFt]=useState<string|null>(null);const [overhead,setOverhead]=useState<boolean|null>(null);const [method,setMethod]=useState<"manual"|"experimental">("manual");
 const [dimensions,setDimensions]=useState({width:1,height:1});
 const [mode,setMode]=useState<"roof"|"scale">("roof");const [busy,setBusy]=useState(false);const [message,setMessage]=useState("");
 const polygon=points??tr?.points??[];const reference=scale??tr?.scale_points??[];const known=ft??tr?.known_distance_ft??"";const confirmed=overhead??tr?.overhead_confirmed??false;
 const imageDistance=(a:Point,b:Point)=>Math.hypot((a[0]-b[0])*dimensions.width,(a[1]-b[1])*dimensions.height);
 const imageScale=reference.length===2&&imageDistance(reference[0],reference[1])>0&&Number(known)>0?Number(known)/imageDistance(reference[0],reference[1]):0;
 const estimate=confirmed&&imageScale&&polygon.length>=3?{area:area(polygon)*dimensions.width*dimensions.height*imageScale**2,perimeter:polygon.reduce((sum,p,i)=>sum+imageDistance(p,polygon[(i+1)%polygon.length]),0)*imageScale}:null;
 const refresh=async()=>{await Promise.all([qc.invalidateQueries({queryKey:key}),qc.invalidateQueries({queryKey:["properties",org,propertyId,"roof-trace-image"]})]);};
 async function upload(e:ChangeEvent<HTMLInputElement>){const file=e.target.files?.[0];if(!file)return;if(file.size>8*1024*1024||!['image/jpeg','image/png','image/webp'].includes(file.type)){setMessage("Choose JPG/PNG/WebP up to 8 MB.");return;}setBusy(true);setMessage("");try{await uploadTraceImage(org,propertyId,file);setPoints(null);setScale(null);setFt(null);setOverhead(null);await refresh();}catch(err){setMessage(getApiError(err));}finally{setBusy(false);e.target.value="";}}
 function mark(e:MouseEvent<SVGSVGElement>){if(!canEdit)return;const bounds=e.currentTarget.getBoundingClientRect();const point:Point=[Math.max(0,Math.min(1,(e.clientX-bounds.left)/bounds.width)),Math.max(0,Math.min(1,(e.clientY-bounds.top)/bounds.height))];if(mode==="roof")setPoints([...polygon,point]);else setScale(reference.length===2?[point]:[...reference,point]);}
 async function save(review=false){setBusy(true);setMessage("");try{await patchTrace(org,propertyId,{points:polygon,scale_points:reference,known_distance_ft:known||null,overhead_confirmed:confirmed,method,review_state:review?'reviewed':'draft'});setPoints(null);setScale(null);setFt(null);setOverhead(null);await refresh();setMessage(review?"Tracing reviewed and saved. Manual measurements remain unchanged.":"Draft tracing saved.");}catch(err){setMessage(getApiError(err));}finally{setBusy(false);}}
 async function auto(){if(!url)return;setBusy(true);setMessage("");try{const candidate=await suggestPolygon(url);setPoints(candidate);setMethod("experimental");setMessage("Experimental color-based outline proposed. Inspect and correct every corner. Not roof-specific AI.");}catch(err){setMessage(err instanceof Error?err.message:"Automatic suggestion unavailable.");}finally{setBusy(false);}}
 return <section className="p5d-trace"><header><strong>Roof outline & calibration</strong><small>Private evidence · {tr?.review_state??"not saved"}</small></header>
 {canEdit&&<div className="p5d-controls"><label>Upload overhead photo<input type="file" accept="image/jpeg,image/png,image/webp" disabled={busy} onChange={upload}/></label><button type="button" disabled={!url||busy} onClick={()=>void auto()}>Suggest outline (experimental)</button><button type="button" onClick={()=>setMode('roof')}>Draw roof</button><button type="button" onClick={()=>setMode('scale')}>Calibrate</button><button type="button" onClick={()=>mode==='roof'?setPoints(polygon.slice(0,-1)):setScale(reference.slice(0,-1))}>Undo</button><button type="button" onClick={()=>{setPoints([]);setScale([]);}}>Clear</button></div>}
 {url?<div className="p5d-image"><img src={url} alt="Overhead roof evidence" onLoad={e=>{const {naturalWidth,naturalHeight}=e.currentTarget;setDimensions({width:naturalWidth,height:naturalHeight});}}/><svg viewBox="0 0 1 1" preserveAspectRatio="none" onClick={mark} aria-label="Mark roof corners or scale reference">{polygon.length>=3&&<polygon points={polygon.map(p=>p.join(',')).join(' ')} fill="#d5082740" stroke="#d50827" strokeWidth=".004"/>}{polygon.map((p,i)=><circle key={i} cx={p[0]} cy={p[1]} r=".008" fill="#fff" stroke="#d50827" strokeWidth=".003"/>)}{reference.length===2&&<line x1={reference[0][0]} y1={reference[0][1]} x2={reference[1][0]} y2={reference[1][1]} stroke="#ffe600" strokeWidth=".006"/>}{reference.map((p,i)=><circle key={`r${i}`} cx={p[0]} cy={p[1]} r=".009" fill="#ffe600"/>)}</svg></div>:<p>Upload an overhead image. A normal front-facing house picture is not suitable for reliable area calculations.</p>}
 <div className="p5d-controls"><label>Known reference (ft)<input type="number" min=".01" step=".01" disabled={!canEdit} value={known} onChange={e=>setFt(e.target.value)}/></label><label><input type="checkbox" checked={confirmed} disabled={!canEdit} onChange={e=>setOverhead(e.target.checked)}/> Overhead imagery confirmed</label></div>
 <div className="p5d-results"><span>Points: {polygon.length}</span><span>Projected area: {estimate?estimate.area.toFixed(2)+' sq ft':'Not calibrated'}</span><span>Perimeter: {estimate?estimate.perimeter.toFixed(2)+' ft':'Not calibrated'}</span></div>
 {canEdit&&<div className="p5d-controls"><button type="button" disabled={busy||!url} onClick={()=>void save(false)}>Save Draft</button><button type="button" disabled={busy||!url||!estimate} onClick={()=>void save(true)}>Mark Reviewed</button></div>}
 {message&&<p role="status">{message}</p>}<small>Area assumes an undistorted overhead image and uniform pixel scale. Estimated projected area is not measured sloped roof area. Saved manual measurements are never overwritten.</small>
 </section>;
}
