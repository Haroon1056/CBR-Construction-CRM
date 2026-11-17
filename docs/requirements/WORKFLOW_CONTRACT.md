# Module 3C2 Workflow Contract

- **Canonical stage:** `Lead.status`. Pipeline's `move` endpoint alone handles Won/Lost closures and lost reasons.
- **Canonical deal value:** `Opportunity.estimated_value` (nullable; `0` is a legitimate estimate, not absence).
- **Canonical expected close date:** `Lead.expected_close_date`, shared with Pipeline and reporting.
- **Optimistic versions:** `Lead.updated_at` protects stage/date/other lead writes. `Opportunity.updated_at` additionally protects monetary metadata updates. Both are serialized as ISO strings; clients echo the versions they saw.
- **Legacy compatibility:** Version fields are optional at the endpoint but always included by Module 3C2 Pipeline UI. Old non-versioned clients are *not* concurrency safe; do not describe backend protection as universal until a versioned API rollout deprecates them.
- **Transactions:** Both versions are verified under a locked Lead record before any write. If a version is stale, return HTTP 409 with zero partial updates and no activity event.
- **Audit:** Status history keeps its existing `from`/`to` structure. Opportunity value/date changes write before-and-after values into activity metadata. No user phone/email is copied into these changes.
- **Follow-up:** Pipeline uses the preexisting secured Lead Tasks API through `Leads → exact lead → Tasks`. No parallel task store.
- **Dashboard:** Existing Pipeline report and Dashboard metrics use the same Lead and Opportunity rows. In-browser query invalidation happens after writes. Cross-device live push is not yet provided; users can Refresh.
- **Scope:** Fixed CBR Dashboard, Leads and eight-stage Pipeline layouts remain untouched; no database schema changes.
