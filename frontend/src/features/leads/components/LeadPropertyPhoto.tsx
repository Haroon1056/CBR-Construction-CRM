import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Camera, Image as ImageIcon, X } from "lucide-react";
import { getPropertyPhoto, getPropertyThumbnail } from "../propertyPhotoApi";
import "../property-photo.css";

const MAX = 10 * 1024 * 1024;
const ACCEPTED = /\.(jpg|jpeg|png|webp)$/i;

type Props = {
  organizationId: string; leadId?: string; selected: File | null;
  removed: boolean; disabled: boolean;
  onSelect: (file: File | null) => void; onRemoveExisting: () => void;
};

export default function LeadPropertyPhoto({ organizationId, leadId, selected, removed, disabled, onSelect, onRemoveExisting }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [error, setError] = useState("");
  const current = useQuery({
    queryKey: ["leads", "property-photo", organizationId, leadId],
    queryFn: () => getPropertyPhoto(organizationId, leadId!),
    enabled: Boolean(organizationId && leadId), retry: false,
  });
  const thumbnail = useQuery({
    queryKey: ["leads", "property-photo-thumbnail", organizationId, leadId, current.data?.attachment_id],
    queryFn: () => getPropertyThumbnail(organizationId, leadId!),
    enabled: Boolean(leadId && current.data?.attachment_id && !removed && !selected),
    staleTime: 5 * 60_000, gcTime: 2 * 60_000, retry: false,
  });
  const blob = selected || (!removed ? thumbnail.data : null);
  const photoUrl = useMemo(() => blob ? URL.createObjectURL(blob) : "", [blob]);
  useEffect(() => () => { if (photoUrl) URL.revokeObjectURL(photoUrl); }, [photoUrl]);
  const choose = (file?: File) => {
    if (!file) return;
    if (!ACCEPTED.test(file.name) || !["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setError("Choose a JPG, PNG or WebP image."); return;
    }
    if (file.size === 0 || file.size > MAX) { setError("Photo must be 1 byte–10 MB."); return; }
    setError(""); onSelect(file);
  };
  const hasExisting = Boolean(current.data?.attachment_id && !removed);
  return <div className="cbr-property-photo-field">
    <div className="cbr-property-photo-title"><Camera size={15}/><b>Property Photo</b><span>Shown on Pipeline cards</span></div>
    <div className="cbr-property-photo-controls">
      <div className="cbr-property-photo-preview">
        {photoUrl ? <img src={photoUrl} alt="Selected property"/> : <><ImageIcon size={22}/><small>No property photo</small></>}
      </div>
      <div className="cbr-property-photo-commands">
        <input ref={input} type="file" accept=".jpg,.jpeg,.png,.webp" disabled={disabled} hidden
          aria-label="Choose property photo" onChange={e => { choose(e.target.files?.[0]); e.target.value = ""; }}/>
        <button type="button" disabled={disabled} className="cbr-lead-secondary"
          onClick={() => input.current?.click()}>{selected || hasExisting ? "Change Photo" : "Upload Photo"}</button>
        {selected ? <button type="button" disabled={disabled} className="cbr-property-photo-remove" onClick={() => onSelect(null)}><X size={12}/> Cancel selected</button>
          : hasExisting ? <button type="button" disabled={disabled} className="cbr-property-photo-remove" onClick={onRemoveExisting}><X size={12}/> Remove photo</button> : null}
        <small>JPG / PNG / WebP · up to 10 MB. Save Lead to apply.</small>
      </div>
    </div>
    {error && <p className="cbr-lead-error" role="alert">{error}</p>}
  </div>;
}
