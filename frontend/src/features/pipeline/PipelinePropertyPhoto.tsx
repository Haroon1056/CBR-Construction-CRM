import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { House } from "lucide-react";
import { getPropertyThumbnail } from "../leads/propertyPhotoApi";

type Props = { organizationId: string; leadId: string; attachmentId: string | null; name: string };

/** Private, lazy-loaded thumbnail. No public media URL and no direct <img> request without a company header. */
export default function PipelinePropertyPhoto({ organizationId, leadId, attachmentId, name }: Props) {
  const target = useRef<HTMLSpanElement>(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    if (!attachmentId) return;
    const el = target.current;
    if (!el || typeof IntersectionObserver === "undefined") {
      Promise.resolve().then(() => setVisible(true)); return;
    }
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        setVisible(true); observer.disconnect();
      }
    }, { rootMargin: "80px" });
    observer.observe(el);
    return () => observer.disconnect();
  }, [attachmentId]);
  const query = useQuery({
    queryKey: ["leads", "property-photo-thumbnail", organizationId, leadId, attachmentId],
    queryFn: () => getPropertyThumbnail(organizationId, leadId),
    enabled: Boolean(attachmentId && visible),
    staleTime: 5 * 60_000, gcTime: 2 * 60_000, retry: false,
  });
  const url = useMemo(() => query.data ? URL.createObjectURL(query.data) : "", [query.data]);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  return <span ref={target} className="cbr-pipeline-photo-placeholder">
    {url ? <img className="cbr-pipeline-property-image" loading="lazy" src={url} alt={`Property for ${name}`}/> :
      <><House size={18} strokeWidth={1.6}/><small>{attachmentId ? query.isError ? "Photo unavailable" : "Loading photo…" : "No photo available"}</small></>}
  </span>;
}
