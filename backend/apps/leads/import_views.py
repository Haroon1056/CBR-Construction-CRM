"""Two-phase Leads CSV import, scoped to a verified manager's selected company.

No background jobs, file persistence, client-supplied tenant or mass-update logic.
Preview is a dry run; committing rechecks all rows and duplicate status under
an organization row lock (PostgreSQL transaction) to serialize imports.
"""
import csv
import hashlib
import io
import re
from collections import Counter
from django.core import signing
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from accounts.models import Organization
from .models import Lead, LeadActivity
from .serializers import LeadSerializer
from .views import (LeadError, MANAGER_ROLES, body_as_json, error,
                    handle_api, log, membership_for_leads)

MAX_BYTES = 512 * 1024
MAX_ROWS = 250
SIGN_SALT = "cbr.leads.csv-import.v1"
TOKEN_AGE = 600
FIELDS = (
    "first_name", "last_name", "phone", "email", "property_street",
    "property_unit", "property_city", "property_state", "property_postal_code",
    "property_country", "source", "source_detail", "service_needed",
    "customer_type", "status", "priority", "roof_type", "urgency",
    "description", "budget_min", "budget_max", "expected_close_date", "team_name",
)
REQUIRED = (
    "first_name", "last_name", "phone", "property_street",
    "property_city", "property_state", "property_postal_code",
    "source", "service_needed",
)
OPTIONAL_DEFAULTS = {"status": Lead.Status.NEW, "priority": Lead.Priority.MEDIUM,
                     "customer_type": Lead.CustomerType.RESIDENTIAL}
CHOICES = {
    "source": Lead.Source, "service_needed": Lead.Service,
    "customer_type": Lead.CustomerType, "status": Lead.Status,
    "priority": Lead.Priority,
}


def import_manager(request):
    member = membership_for_leads(request, write=True)
    if member.role not in MANAGER_ROLES:
        raise LeadError("Only owners, administrators and sales managers can import leads.", 403)
    return member


def read_payload(request):
    if len(request.body) > MAX_BYTES * 2:
        raise LeadError("CSV import request is too large.")
    data = body_as_json(request)
    raw = data.get("csv_text")
    mapping = data.get("mapping")
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_BYTES or not raw.strip():
        raise LeadError("Provide a non-empty UTF-8 CSV of at most 512 KB.")
    if "\x00" in raw:
        raise LeadError("CSV contains invalid characters.")
    if not isinstance(mapping, dict) or any(k not in FIELDS or not isinstance(v, str) for k, v in mapping.items()):
        raise LeadError("Provide a valid column mapping.")
    mapping = {k: v.strip() for k, v in mapping.items() if v.strip()}
    if any(k not in mapping for k in REQUIRED):
        raise LeadError("Map all required fields: " + ", ".join(k for k in REQUIRED if k not in mapping))
    if len(mapping) != len(set(mapping.values())):
        raise LeadError("Each CSV column can be mapped only once.")
    try:
        reader = csv.DictReader(io.StringIO(raw.lstrip("\ufeff"), newline=""), restkey="__extra__", strict=True)
        header = reader.fieldnames
        if not header or len(header) > 80:
            raise LeadError("CSV header is missing or has too many columns.")
        header = [h.strip() if isinstance(h, str) else "" for h in header]
        if any(not h for h in header) or len(set(header)) != len(header):
            raise LeadError("CSV headers must be non-empty and unique.")
        if any(h not in header for h in mapping.values()):
            raise LeadError("Mapped columns must exist in the CSV header.")
        rows = []
        for index, row in enumerate(reader, start=2):
            if len(rows) >= MAX_ROWS:
                raise LeadError(f"Only {MAX_ROWS} records may be imported at once.")
            if "__extra__" in row or None in row or any(v is None for v in row.values()):
                raise LeadError(f"CSV row {index} has a different number of columns.")
            if any(len(value) > 5000 for value in row.values()):
                raise LeadError(f"CSV row {index} has an excessively long cell.")
            if all(not str(v).strip() for v in row.values()):
                continue
            rows.append((index, {header_name.strip(): value.strip() for header_name, value in row.items()}))
    except csv.Error:
        raise LeadError("CSV syntax is invalid. Check quoting and line endings.")
    if not rows:
        raise LeadError("CSV has no data rows.")
    return raw, mapping, header, rows


def normalized_choice(field, raw):
    enum = CHOICES.get(field)
    if enum is None or not raw:
        return raw
    simplified = lambda s: re.sub(r"[^a-z0-9]", "", str(s).casefold())
    for value, label in enum.choices:
        if simplified(raw) in (simplified(value), simplified(label)):
            return value
    return raw


def mapped_data(row, mapping):
    payload = {field: normalized_choice(field, row[col]) for field, col in mapping.items() if row[col] != ""}
    payload.update({key: payload.get(key, default) for key, default in OPTIONAL_DEFAULTS.items()})
    # Numeric/date empty CSV fields should not be sent as invalid empty strings.
    for numeric_or_date in ("budget_min", "budget_max", "expected_close_date"):
        if numeric_or_date in payload and payload[numeric_or_date] == "":
            payload.pop(numeric_or_date)
    return payload


def dup_keys(payload):
    email = str(payload.get("email") or "").strip().lower()
    digits = re.sub(r"\D", "", str(payload.get("phone") or ""))
    return email or None, digits if len(digits) >= 7 else None


def existing_keys(organization_id, requested_emails, requested_phones):
    from django.db.models import Q
    # Only fetch potential matches; do not scan every record in a large tenant.
    selector = Q()
    if requested_emails:
        selector |= Q(email__in=requested_emails)
    if requested_phones:
        selector |= Q(phone_digits__in=requested_phones)
    if not selector:
        return set(), set()
    # Include archived records: do not silently recreate archived customer leads.
    all_leads = Lead.objects.filter(organization_id=organization_id).filter(selector).values_list("email", "phone_digits")
    emails, phones = set(), set()
    for e, p in all_leads.iterator(chunk_size=500):
        if e:
            emails.add(e.lower())
        if p and len(p) >= 7:
            phones.add(p)
    return emails, phones


def validate_rows(rows, mapping, membership, *, create=False, actor=None):
    lookup_keys = [dup_keys(mapped_data(row, mapping)) for _, row in rows]
    search_emails = {e for e, _ in lookup_keys if e}
    search_phones = {p for _, p in lookup_keys if p}
    emails, phones = existing_keys(membership.organization_id, search_emails, search_phones)
    counts = Counter({"valid": 0, "duplicate": 0, "invalid": 0})
    result_rows = []
    for line, raw_row in rows:
        payload = mapped_data(raw_row, mapping)
        serializer = LeadSerializer(data=payload, context={"membership": membership})
        errors = {}
        if not serializer.is_valid():
            errors = {key: "; ".join(str(item) for item in messages)
                      for key, messages in serializer.errors.items()}
        email, phone = dup_keys(payload)
        duplicate = bool((email and email in emails) or (phone and phone in phones))
        if errors:
            status = "invalid"
        elif duplicate:
            status = "duplicate"
        else:
            status = "valid"
            if create:
                lead = serializer.save(organization=membership.organization, created_by=actor)
                log(lead, actor, LeadActivity.Type.CREATED, "Lead imported from CSV")
        counts[status] += 1
        result_rows.append({"row": line, "status": status,
                            "name": f"{payload.get('first_name', '')} {payload.get('last_name', '')}".strip()[:205],
                            "reason": ("Already present in this workspace or earlier in this file" if status == "duplicate"
                                       else "; ".join(f"{k}: {v}" for k, v in errors.items())[:400]),
                            })
        # Valid rows count as already seen so two identical rows in the same file don't both import.
        if status == "valid":
            if email:
                emails.add(email)
            if phone:
                phones.add(phone)
    return {"counts": dict(counts), "rows": result_rows}


def proof(raw, mapping, membership, request):
    return {
        "csv_hash": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        "map_hash": hashlib.sha256(repr(sorted(mapping.items())).encode("utf-8")).hexdigest(),
        "org": str(membership.organization_id), "user": str(request.user.pk),
    }


@require_POST
@never_cache
@handle_api
def preview_csv(request):
    membership = import_manager(request)
    raw, mapping, headers, rows = read_payload(request)
    checked = validate_rows(rows, mapping, membership)
    return JsonResponse({"headers": headers, **checked,
                         "preview_token": signing.dumps(proof(raw, mapping, membership, request), salt=SIGN_SALT)})


@require_POST
@never_cache
@handle_api
def commit_csv(request):
    membership = import_manager(request)
    raw, mapping, _, rows = read_payload(request)
    token = body_as_json(request).get("preview_token")
    if not isinstance(token, str) or len(token) > 1024:
        raise LeadError("Preview the file before importing.")
    try:
        signed = signing.loads(token, salt=SIGN_SALT, max_age=TOKEN_AGE)
    except signing.SignatureExpired:
        raise LeadError("Import preview expired. Preview the CSV again.", 409)
    except signing.BadSignature:
        raise LeadError("Import preview is invalid. Preview the CSV again.", 409)
    if signed != proof(raw, mapping, membership, request):
        raise LeadError("CSV or mapping changed since preview. Preview again.", 409)
    with transaction.atomic():
        # Use the organization row as a cross-request lock for imports within one company.
        Organization.objects.select_for_update().get(pk=membership.organization_id)
        checked = validate_rows(rows, mapping, membership, create=True, actor=request.user)
    return JsonResponse(checked)
