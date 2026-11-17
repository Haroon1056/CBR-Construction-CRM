import { api } from "../../lib/api";
export type PropertyRecord = {
 id:string; customer_id:string; customer_name:string; customer_phone:string;customer_email:string;
 customer_type:"residential"|"commercial";customer_status:string;source_lead_id:string|null;
 street:string;unit:string;city:string;state:string;postal_code:string;country:string;roof_type:string;
 is_primary:boolean;photo_lead_id:string|null;has_photo:boolean;gallery_count:number;created_at:string;
};
export type PropertyList = {count:number;page:number;page_size:number;summary:{total:number;residential:number;commercial:number};results:PropertyRecord[]};
const headers=(org:string)=>({"X-Organization-ID":org});
export async function listProperties(org:string, params:{q:string;customer_type:string;page:number}) {
 const {data}=await api.get<PropertyList>("/properties/",{headers:headers(org),params});return data;
}
export async function getProperty(org:string,id:string){const {data}=await api.get<{property:PropertyRecord}>(`/properties/${id}/`,{headers:headers(org)});return data.property;}

export type RoofAsset = {roof_brand:string;roof_material:string;installation_year:number|null;condition:string;warranty_expiry_year:number|null;roof_color:string;ventilation:string;gutters:string;skylights:number|null;stories:number|null;pitch_description:string;notes:string;updated_at:string};
export type RoofAssetPatch = Partial<Omit<RoofAsset,"updated_at">>;
export async function getRoofAsset(org:string,id:string){const {data}=await api.get<{roof_asset:RoofAsset|null}>(`/properties/${id}/roof-asset/`,{headers:headers(org)});return data.roof_asset;}
export async function updateRoofAsset(org:string,id:string,patch:RoofAssetPatch){await api.get("/auth/csrf/");const {data}=await api.patch<{roof_asset:RoofAsset}>(`/properties/${id}/roof-asset/`,patch,{headers:headers(org)});return data.roof_asset;}
