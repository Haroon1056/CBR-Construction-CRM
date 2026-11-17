import { api } from "../../lib/api";

const orgHeader = (org: string) => ({ "X-Organization-ID": org });
async function csrf() { await api.get("/auth/csrf/"); }

export type PropertyPhotoSelection = { attachment_id: string | null; name: string | null };

export async function getPropertyPhoto(org: string, leadId: string): Promise<PropertyPhotoSelection> {
  const { data } = await api.get<PropertyPhotoSelection>(`/leads/${leadId}/property-photo/`, { headers: orgHeader(org) });
  return data;
}
export async function selectPropertyPhoto(org: string, leadId: string, attachmentId: string): Promise<PropertyPhotoSelection> {
  await csrf();
  const { data } = await api.put<PropertyPhotoSelection>(`/leads/${leadId}/property-photo/`,
    { attachment_id: attachmentId }, { headers: orgHeader(org) });
  return data;
}
export async function clearPropertyPhoto(org: string, leadId: string): Promise<void> {
  await csrf();
  await api.delete(`/leads/${leadId}/property-photo/`, { headers: orgHeader(org) });
}
export async function getPropertyThumbnail(org: string, leadId: string): Promise<Blob> {
  const { data } = await api.get<Blob>(`/leads/${leadId}/property-photo/thumbnail/`,
    { headers: orgHeader(org), responseType: "blob" });
  return data;
}
