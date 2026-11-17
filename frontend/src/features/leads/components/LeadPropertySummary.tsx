import { useEffect, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { House, MapPin } from "lucide-react";
import { formatLeadLabel, type Lead } from "../leadsApi";
import { getPropertyPhoto, getPropertyThumbnail } from "../propertyPhotoApi";
import "../lead-property-summary.css";

type Props = {
  organizationId: string;
  lead: Lead;
  variant: "detail" | "drawer";
};

/**
 * Read-only, company-scoped property overview shared by full Lead Details and
 * the Leads List drawer. Uses the SAME private thumbnail query as Pipeline.
 * Never inserts a publicly accessible file URL into the DOM.
 */
export default function LeadPropertySummary({ organizationId, lead, variant }: Props) {
  const selection = useQuery({
    queryKey: ["leads", "property-photo", organizationId, lead.id],
    queryFn: () => getPropertyPhoto(organizationId, lead.id),
    enabled: Boolean(organizationId && lead.id),
    staleTime: 30_000,
    retry: false,
  });
  const attachmentId = selection.data?.attachment_id ?? null;
  const thumbnail = useQuery({
    queryKey: ["leads", "property-photo-thumbnail", organizationId, lead.id, attachmentId],
    queryFn: () => getPropertyThumbnail(organizationId, lead.id),
    enabled: Boolean(attachmentId),
    staleTime: 5 * 60_000,
    gcTime: 2 * 60_000,
    retry: false,
  });
  const imageUrl = useMemo(
    () => (thumbnail.data ? URL.createObjectURL(thumbnail.data) : ""),
    [thumbnail.data],
  );
  useEffect(() => () => {
    if (imageUrl) URL.revokeObjectURL(imageUrl);
  }, [imageUrl]);

  const mapAddress = [
    lead.property_street,
    lead.property_unit,
    lead.property_city,
    lead.property_state,
    lead.property_postal_code,
    lead.property_country,
  ].filter(Boolean).join(", ");
  const mapUrl = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(mapAddress)}`;

  return (
    <div className={`cbr-record-property-layout cbr-record-property-layout--${variant}`}>
      <figure className="cbr-record-property-photo">
        {imageUrl ? (
          <img src={imageUrl} alt={`Property for ${lead.first_name} ${lead.last_name}`} loading="lazy" />
        ) : (
          <div className="cbr-record-property-placeholder">
            <House size={20} strokeWidth={1.5} />
            <small>
              {selection.isPending || (attachmentId && thumbnail.isPending)
                ? "Loading photo…"
                : selection.isError || thumbnail.isError
                  ? "Photo unavailable"
                  : "No property photo"}
            </small>
          </div>
        )}
      </figure>
      <div className="cbr-record-property-information">
        <strong>{lead.property_street || "Address not recorded"}</strong>
        {lead.property_unit && <small>Unit / Apt: {lead.property_unit}</small>}
        <small>{[lead.property_city, lead.property_state, lead.property_postal_code].filter(Boolean).join(", ")}</small>
        {lead.property_country && <small>{lead.property_country}</small>}
        <small>{formatLeadLabel(lead.customer_type)} · Roof: {lead.roof_type || "Not recorded"}</small>
        <a href={mapUrl} target="_blank" rel="noopener noreferrer" aria-label="View property location on Google Maps">
          <MapPin size={13} /> View on Map
        </a>
      </div>
    </div>
  );
}
