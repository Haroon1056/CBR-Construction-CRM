import { useEffect, useMemo, useState } from "react";
import { ExternalLink, MapPin } from "lucide-react";

type Props = {
  street?: string; unit?: string; city?: string; state?: string;
  postal?: string; country?: string;
};

/** Google address search. Satellite imagery is NOT a verified rooftop coordinate. */
export default function LeadPropertyMap({ street, unit, city, state, postal, country }: Props) {
  const address = useMemo(
    () => [street, unit, city, state, postal, country].filter(Boolean).join(", "),
    [street, unit, city, state, postal, country],
  );
  const [settled, setSettled] = useState(address);
  useEffect(() => {
    const timer = window.setTimeout(() => setSettled(address), 700);
    return () => window.clearTimeout(timer);
  }, [address]);
  const ready = Boolean(street?.trim() && city?.trim() && settled.trim());
  // t=k requests satellite; z=20 requests a close street/property-scale view.
  // Google can cap zoom or use an approximate place for ambiguous addresses.
  const embed = `https://maps.google.com/maps?q=${encodeURIComponent(settled)}&t=k&z=20&output=embed`;
  const link = `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(address)}`;
  return <aside className="cbr-lead-map" aria-label="Satellite property map preview">
    <div className="cbr-lead-map-viewport">
      {ready ? <iframe key={settled} title="Satellite address preview" loading="lazy"
        src={embed} referrerPolicy="no-referrer-when-downgrade" /> :
        <div className="cbr-lead-map-placeholder"><MapPin size={23} />Enter street and city to view satellite imagery.</div>}
      {ready && <span className="cbr-lead-satellite-label">Satellite · close zoom</span>}
    </div>
    <div className="cbr-lead-map-foot">
      {ready ? <a href={link} target="_blank" rel="noopener noreferrer"><ExternalLink size={12}/> View on Map</a> : <span>Map preview</span>}
      <small>Address match not verified</small>
    </div>
  </aside>;
}
