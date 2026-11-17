import LinkedAppointments from "../appointments/LinkedAppointments";
import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { ArrowLeft, ArrowUpRight, Building2, Camera, ChevronLeft, ChevronRight, ClipboardList, FileText, Home, Images, Layers3, MapPin, Plus, RefreshCcw, Ruler, Search, ShieldCheck, UserRound, Wrench } from "lucide-react";
import CustomerPropertyPhoto from "../customers/CustomerPropertyPhoto";
import CustomerGalleryImage from "../customers/CustomerGalleryImage";
import { getCustomer, getApiError } from "../customers/customersApi";
import RoofMeasurementsPanel from "./RoofMeasurementsPanel";
import RoofOverviewSummary from "./RoofOverviewSummary";
import PropertySatelliteMap from "./PropertySatelliteMap";
import { getProperty, listProperties, type PropertyRecord } from "./propertiesApi";
import "./properties.css";
import "./module5d-append.css";
import RoofAssetPanel from "./RoofAssetPanel";

type Tab = "overview" | "roof" | "measurements" | "photos" | "inspections" | "jobs" | "documents" | "activity";
const name = (p: PropertyRecord) => p.street || "Unnamed property";
const area = (p: PropertyRecord) => [p.city, p.state, p.postal_code].filter(Boolean).join(", ");
const address = (p: PropertyRecord) => [p.street, p.unit && p.unit !== p.street ? p.unit : "", p.city, p.state, p.postal_code, p.country].filter(Boolean).join(", ");
const customerLink = (p: PropertyRecord) => `/app/customers?customer=${p.customer_id}&view=profile`;
const leadLink = (p: PropertyRecord) => `/app/leads?lead=${p.source_lead_id}`;
const mapLink = (p: PropertyRecord) => `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(address(p))}`;
function Photo({org,p}:{org:string;p:PropertyRecord}) {return <CustomerPropertyPhoto org={org} customerId={p.customer_id} property={p} name={p.customer_name}/>;}
function Section({title,icon,children,action}:{title:string;icon?:ReactNode;children:ReactNode;action?:ReactNode}) {return <section className="p5b-card"><div className="p5b-card-title"><strong>{icon}{title}</strong>{action}</div>{children}</section>;}
function KV({k,v}:{k:string;v:ReactNode}) {return <div className="p5b-kv"><span>{k}</span><strong>{v||"Not recorded"}</strong></div>;}
function Empty({label}:{label:string}) {return <div className="p5b-empty"><ClipboardList size={20}/><span>{label}</span></div>;}
function Gallery({org,p,large=false}:{org:string;p:PropertyRecord;large?:boolean}) {
 const info=useQuery({queryKey:["customers",org,"detail",p.customer_id],queryFn:()=>getCustomer(org,p.customer_id),enabled:!!p.customer_id,staleTime:15000});
 const matching=info.data?.properties?.find(x=>x.id===p.id);
 const photos=matching?.gallery||[];
 return <div className={`p5b-gallery ${large?"large":""}`}>
  {(p.has_photo||p.photo_lead_id)&&<div className="p5b-gallery-photo"><Photo org={org} p={p}/><small>Cover photo</small></div>}
  {photos.map(pic=><div className="p5b-gallery-photo" key={pic.id}><CustomerGalleryImage org={org} customerId={p.customer_id} propertyId={p.id} photoId={pic.id}/><small>Property photo</small></div>)}
  {!p.has_photo&&!p.photo_lead_id&&photos.length===0&&<Empty label="No photos uploaded for this property."/>}
  <Link className="p5b-gallery-add" to={customerLink(p)}><Plus size={22}/><span>Manage Photos</span></Link>
 </div>;
}
export default function PropertiesWorkspace({organizationId:org,role}:{organizationId:string;role?:string}) {
 const canEdit = ["owner","admin","sales_manager"].includes(role??"");
 const [params,setParams]=useSearchParams();const selected=params.get("property")||"";const full=params.get("view")==="detail";
 const [query,setQuery]=useState("");const [propertyType,setPropertyType]=useState("");const [page,setPage]=useState(1);const [tab,setTab]=useState<Tab>("overview");
 const list=useQuery({queryKey:["properties",org,"directory",query,propertyType,page],queryFn:()=>listProperties(org,{q:query,customer_type:propertyType,page}),staleTime:12000});
 const detail=useQuery({queryKey:["properties",org,"detail",selected],queryFn:()=>getProperty(org,selected),enabled:!!selected,staleTime:10000});
 const rows=list.data?.results||[];
 const property=detail.data||rows.find(p=>p.id===selected)||null;
 const pages=Math.max(1,Math.ceil((list.data?.count||0)/10));
 const viewed=property;
 function select(p:PropertyRecord,open=false){setTab("overview");setParams(open?{property:p.id,view:"detail"}:{property:p.id});}
 function goBack(){setTab("overview");setParams(selected?{property:selected}:{});}
 const contact=(p:PropertyRecord)=><div className="p5b-contact"><div className="p5b-avatar">{p.customer_name.split(" ").slice(0,2).map(x=>x[0]).join("").toUpperCase()}</div><div><b>{p.customer_name}</b><small>{p.customer_phone||"Phone not recorded"}</small><small>{p.customer_email||"Email not recorded"}</small></div><Link to={customerLink(p)}>View Customer <ArrowUpRight size={12}/></Link></div>;
 const related=(p:PropertyRecord)=><div className="p5b-links"><Link to={customerLink(p)}><UserRound size={15}/> Customer profile <ArrowUpRight size={13}/></Link>{p.source_lead_id&&<Link to={leadLink(p)}><Wrench size={15}/> Original Won Lead <ArrowUpRight size={13}/></Link>}<a href={mapLink(p)} target="_blank" rel="noopener noreferrer"><MapPin size={15}/> View on Google Maps <ArrowUpRight size={13}/></a></div>;
 const roof=(p:PropertyRecord)=><><KV k="Roof type (Customer/Lead)" v={p.roof_type}/><RoofAssetPanel key={p.id} org={org} propertyId={p.id} canEdit={canEdit} mode="summary"/></>;
 const intro=(p:PropertyRecord)=><div className="p5b-intro"><div className="p5b-hero-image"><Photo org={org} p={p}/></div><div className="p5b-intro-details"><h2>{name(p)}</h2><p><MapPin size={14}/>{area(p)}</p><div className="p5b-chips"><span>{p.customer_type}</span><span>{p.roof_type||"Roof type not recorded"}</span>{p.is_primary&&<span>Primary property</span>}</div><KV k="Customer" v={<Link to={customerLink(p)}>{p.customer_name}</Link>}/><KV k="Record type" v={p.source_lead_id?"Linked Won Lead":"Direct Customer"}/><div className="p5b-inline-actions"><Link className="p5b-red" to={customerLink(p)}>Edit via Customer</Link>{p.source_lead_id&&<Link to={leadLink(p)}>View Lead</Link>}</div></div></div>;
 return <main className="p5b-root">
  <header className="p5b-page-heading"><div>{full&&<button type="button" className="p5b-back" onClick={goBack}><ArrowLeft size={14}/> Properties</button>}<h1>{full&&viewed?name(viewed):"Properties"}</h1><p>{full?"Property record, photographs and roof asset information":"Manage customer properties, roof details and linked CRM records."}</p></div><div className="p5b-actions"><button type="button" onClick={()=>{void list.refetch();if(selected)void detail.refetch();}}><RefreshCcw size={14}/> Refresh</button><Link className="p5b-red" to="/app/customers"><Plus size={14}/> Add Property via Customers</Link></div></header>
  {full ? (!viewed ? <div className="p5b-card">{detail.isLoading?"Loading property…":detail.isError?getApiError(detail.error):"Property not found or unavailable."}</div> : <>
  <div className="p5b-detail-top">
   <Section title="Property Overview" icon={<Home size={15}/>}>{intro(viewed)}</Section>
   <Section title="Quick Stats" icon={<Layers3 size={15}/>}><div className="p5b-stats"><div><Camera/> <b>{viewed.gallery_count+(viewed.has_photo||viewed.photo_lead_id?1:0)}</b><small>Photos</small></div><div><ClipboardList/><b>—</b><small>Inspections</small></div><div><Wrench/><b>—</b><small>Jobs</small></div><div><FileText/><b>—</b><small>Estimates</small></div></div><div className="p5b-notice"><ShieldCheck size={15}/> Only connected CRM records are counted. Unbuilt modules show —.</div></Section>
   <Section title="Satellite Map" icon={<MapPin size={15}/>}><PropertySatelliteMap street={viewed.street} unit={viewed.unit} city={viewed.city} state={viewed.state} postal={viewed.postal_code} country={viewed.country}/></Section>
  </div>
  <nav className="p5b-tabs" aria-label="Property sections">{([ ["overview","Overview"],["roof","Roof Details"],["measurements","Measurements"],["photos","Photos"],["inspections","Inspections"],["jobs","Jobs"],["documents","Documents"],["activity","Activity"]] as [Tab,string][]).map(([id,label])=><button key={id} type="button" className={tab===id?"active":""} onClick={()=>setTab(id)}>{label}{id==="photos"&&` (${viewed.gallery_count+(viewed.has_photo||viewed.photo_lead_id?1:0)})`}</button>)}</nav>
  <div className="p5b-detail-scroll">
   {tab==="overview"?<div className="p5b-detail-grid">
    <div className="p5b-stack">
      <Section title="Property Photos" icon={<Images size={15}/>} action={<button type="button" className="p5b-text-btn" onClick={()=>setTab("photos")}>View all</button>}><Gallery org={org} p={viewed}/></Section>
      <Section title="Roof Measurements" icon={<Ruler size={15}/>} action={<button type="button" className="p5b-text-btn" onClick={()=>setTab("measurements")}>View / edit</button>}>
        <RoofOverviewSummary org={org} propertyId={viewed.id}/>
      </Section>
    </div>
    <div className="p5b-stack"><Section title="Roof Details" icon={<Layers3 size={15}/>} action={<button className="p5b-text-btn" onClick={()=>setTab("roof")}>View details</button>}>{roof(viewed)}</Section><Section title="Property Characteristics" icon={<Building2 size={15}/>}><KV k="Property type" v={viewed.customer_type}/><KV k="Address" v={address(viewed)}/><KV k="Country" v={viewed.country}/></Section></div>
    <div className="p5b-stack"><Section title="Customer & Related Records" icon={<UserRound size={15}/>} >{contact(viewed)}{related(viewed)}</Section><LinkedAppointments organizationId={org} recordType="property" recordId={viewed.id} title="Upcoming Property Visits" /><Section title="Jobs, Estimates & Invoices" icon={<FileText size={15}/>}><Empty label="Project and financial records will appear after their modules are implemented."/></Section></div>
   </div> : tab==="photos" ? <Section title="Private Property Photo Gallery" icon={<Images size={15}/>}><Gallery org={org} p={viewed} large/></Section> : tab==="roof" ? <div className="p5b-two"><Section title="Roof Information" icon={<Layers3 size={15}/>} >{<><KV k="Roof type (Customer/Lead)" v={viewed.roof_type}/><RoofAssetPanel key={viewed.id} org={org} propertyId={viewed.id} canEdit={canEdit}/></>}<p className="p5b-muted">The roof specifications above are persisted and permission-protected.</p></Section><Section title="Property Identity" icon={<Home size={15}/>}><KV k="Address" v={address(viewed)}/><KV k="Customer" v={viewed.customer_name}/><KV k="Linked lead" v={viewed.source_lead_id||"None"}/>{related(viewed)}</Section></div> : tab==="measurements" ? <div className="p5b-measure-layout"><Section title="Saved Roof Measurements" icon={<Ruler size={15}/>}><RoofMeasurementsPanel key={viewed.id} org={org} propertyId={viewed.id} canEdit={canEdit}/></Section></div> : <Section title={tab==="inspections"?"Inspection History":tab==="jobs"?"Job History":tab==="documents"?"Property Documents":"Property Activity"}><Empty label={`${tab[0].toUpperCase()+tab.slice(1)} data will appear here when the corresponding persisted module is connected. No sample records are displayed.`}/>{related(viewed)}</Section>}
  </div></>) : <div className="p5b-layout"><div className="p5b-directory">
   <div className="p5b-kpis"><div><Home/><span>Total Properties</span><strong>{list.data?.summary.total??"—"}</strong></div><div><Home/><span>Residential</span><strong>{list.data?.summary.residential??"—"}</strong></div><div><Building2/><span>Commercial</span><strong>{list.data?.summary.commercial??"—"}</strong></div></div>
   <div className="p5b-filters"><label><Search size={15}/><input aria-label="Search properties" placeholder="Search address, customer or city…" value={query} onChange={e=>{setQuery(e.target.value);setPage(1);}}/></label><select aria-label="Filter property type" value={propertyType} onChange={e=>{setPropertyType(e.target.value);setPage(1);}}><option value="">All property types</option><option value="residential">Residential</option><option value="commercial">Commercial</option></select></div>
   <div className="p5b-table-scroll"><table><thead><tr><th>Property</th><th>Customer</th><th>Location</th><th>Type</th><th>Roof type</th><th></th></tr></thead><tbody>{rows.map(p=><tr key={p.id} className={selected===p.id?"selected":""} onClick={()=>select(p)}><td><div className="p5b-table-name"><div className="p5b-thumb"><Photo org={org} p={p}/></div><b>{name(p)}</b></div></td><td>{p.customer_name}</td><td>{[p.city,p.state].filter(Boolean).join(", ")||"—"}</td><td><span className="p5b-pill">{p.customer_type}</span></td><td>{p.roof_type||"—"}</td><td><button type="button" onClick={e=>{e.stopPropagation();select(p,true);}}><ChevronRight size={16}/></button></td></tr>)}</tbody></table>{list.isLoading&&<Empty label="Loading properties…"/>}{list.isError&&<p role="alert" className="p5b-error">{getApiError(list.error)}</p>}{!list.isLoading&&!rows.length&&<Empty label="No matching properties. Add one from a Customer profile."/>}</div>
   <footer className="p5b-pagination"><span>{list.data?.count||0} matching properties</span><div><button type="button" disabled={page===1} onClick={()=>setPage(n=>n-1)}><ChevronLeft size={14}/></button><b>{page} / {pages}</b><button type="button" disabled={page>=pages} onClick={()=>setPage(n=>n+1)}><ChevronRight size={14}/></button></div></footer>
  </div><aside className="p5b-preview">{viewed?<><div className="p5b-preview-hero"><div className="p5b-hero-image"><Photo org={org} p={viewed}/></div><h2>{name(viewed)}</h2><p>{area(viewed)}</p><div className="p5b-chips"><span>{viewed.customer_type}</span><span>{viewed.roof_type||"Roof unspecified"}</span></div><button type="button" className="p5b-open" onClick={()=>select(viewed,true)}>Open Full Property <ArrowUpRight size={14}/></button></div><Section title="Property Details" icon={<Home size={15}/>}><KV k="Address" v={address(viewed)}/><KV k="Roof type" v={viewed.roof_type}/><KV k="Record" v={viewed.source_lead_id?"Linked Won Lead":"Direct Customer"}/></Section><Section title="Customer" icon={<UserRound size={15}/>} >{contact(viewed)}</Section><Section title="Recent Photos" icon={<Images size={15}/>}><Gallery org={org} p={viewed}/></Section><Section title="Quick Links">{related(viewed)}</Section></>:<div className="p5b-empty-preview"><Home size={25}/><strong>Select a property</strong><span>Choose a row to preview its saved photos, roof details and linked customer.</span></div>}</aside></div>}
 </main>;
}
