"""CSRF-protected tenant-scoped Leads endpoints; no client-supplied tenant IDs."""
import csv
import io
import json
import re
from datetime import date
from uuid import UUID
from django.db import transaction
from django.db.models import Q, Count
from django.http import JsonResponse, HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_GET, require_POST
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from accounts.models import Membership
from accounts.team_service import TeamInviteError
from accounts.team_views import membership_for_request
from .models import Lead, LeadNote, LeadTask, LeadActivity
from .serializers import LeadSerializer, NoteSerializer, TaskSerializer, ActivitySerializer, SALES_ROLES

MANAGER_ROLES = {"owner", "admin", "sales_manager"}
MAX_PAGE_SIZE = 100


class LeadError(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status
        super().__init__(message)


def error(message, status=400):
    return JsonResponse({"detail": message}, status=status)


def body_as_json(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        raise LeadError("Provide a valid JSON object.")
    if not isinstance(data, dict):
        raise LeadError("Expected a JSON object.")
    return data


def membership_for_leads(request, *, write=False):
    membership = membership_for_request(request, manager=False)
    if membership.role not in SALES_ROLES:
        raise LeadError("Your company role does not permit Leads access.", 403)
    if write and not request.user.email_verified:
        raise LeadError("Verify your email before changing leads.", 403)
    return membership


def accessible_leads(membership, *, include_archived=False):
    queryset = Lead.objects.filter(organization_id=membership.organization_id)
    if not include_archived:
        queryset = queryset.filter(archived_at__isnull=True)
    if membership.role not in MANAGER_ROLES:
        queryset = queryset.filter(
            Q(assigned_to_id=membership.pk) | Q(created_by_id=membership.user_id)
        )
    return queryset


def lookup_lead(membership, lead_id, *, include_archived=False):
    return get_object_or_404(
        accessible_leads(membership, include_archived=include_archived).select_related(
            "assigned_to__user", "created_by"
        ), pk=lead_id
    )


def page_number(value, *, default, upper=None):
    if value is None:
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise LeadError("Pagination values must be positive integers.")
    if number < 1 or number > 100_000:
        raise LeadError("Pagination values are out of range.")
    return min(number, upper) if upper else number


def summary_for(membership):
    queryset = accessible_leads(membership)
    by_status = {code: 0 for code, _ in Lead.Status.choices}
    for row in queryset.values("status").annotate(total=Count("id")):
        by_status[row["status"]] = row["total"]
    return {"total": queryset.count(), "by_status": by_status}


def handle_api(fn):
    from functools import wraps
    @wraps(fn)
    def wrapped(request, *args, **kwargs):
        try:
            return fn(request, *args, **kwargs)
        except TeamInviteError as exc:
            return error(str(exc), exc.status)
        except LeadError as exc:
            return error(exc.message, exc.status)
    return wrapped


def log(lead, actor, kind, summary, changes=None):
    LeadActivity.objects.create(
        lead=lead, actor=actor, event_type=kind,
        summary=summary[:250], changes=changes or {},
    )


def serialized(lead, membership):
    return LeadSerializer(lead, context={"membership": membership}).data


@require_http_methods(["GET", "POST"])
@never_cache
@handle_api
def leads_collection(request):
    membership = membership_for_leads(request, write=request.method == "POST")
    if request.method == "GET":
        qs = accessible_leads(membership).select_related("assigned_to__user", "created_by")
        q = (request.GET.get("q") or "").strip()
        if len(q) > 150:
            raise LeadError("Search is too long.")
        if q:
            qs = qs.filter(
                Q(first_name__icontains=q) | Q(last_name__icontains=q)
                | Q(phone__icontains=q) | Q(email__icontains=q)
                | Q(property_city__icontains=q) | Q(property_street__icontains=q)
            )
        choices = {"status": Lead.Status, "source": Lead.Source,
                   "priority": Lead.Priority, "service": Lead.Service}
        for param, enum in choices.items():
            value = request.GET.get(param)
            if value:
                if value not in enum.values:
                    raise LeadError(f"Invalid {param} filter.")
                qs = qs.filter(**{("service_needed" if param == "service" else param): value})
        assignee = request.GET.get("assigned_to")
        if assignee:
            try:
                UUID(assignee)
            except ValueError:
                raise LeadError("Invalid assigned_to filter.")
            qs = qs.filter(assigned_to_id=assignee)
        for key, lookup in (("from", "created_at__date__gte"), ("to", "created_at__date__lte")):
            value = request.GET.get(key)
            if value:
                try:
                    date.fromisoformat(value)
                except ValueError:
                    raise LeadError(f"Invalid {key} date: use YYYY-MM-DD.")
                qs = qs.filter(**{lookup: value})
        ordering = request.GET.get("ordering", "-created_at")
        allowed = {"created_at", "-created_at", "first_name", "-first_name",
                   "updated_at", "-updated_at", "status", "-status", "priority", "-priority"}
        if ordering not in allowed:
            raise LeadError("Invalid sort field.")
        qs = qs.order_by(ordering, "-id")
        page = page_number(request.GET.get("page"), default=1)
        page_size = page_number(request.GET.get("page_size"), default=20, upper=MAX_PAGE_SIZE)
        count = qs.count()
        rows = qs[(page - 1) * page_size: page * page_size]
        return JsonResponse({"count": count, "page": page, "page_size": page_size,
            "results": LeadSerializer(rows, many=True, context={"membership": membership}).data,
            "stats": summary_for(membership)})

    payload = body_as_json(request)
    if any(key in payload for key in ("organization", "organization_id", "created_by", "archived_at")):
        raise LeadError("Read-only fields cannot be set.")
    serializer = LeadSerializer(data=payload, context={"membership": membership})
    if not serializer.is_valid():
        return JsonResponse({"errors": serializer.errors}, status=400)
    if membership.role == Membership.Role.SALES_REP:
        selected = serializer.validated_data.get("assigned_to")
        if selected and selected.pk != membership.pk:
            return error("Sales representatives can assign new leads only to themselves.", 403)
    with transaction.atomic():
        defaults = {"organization": membership.organization, "created_by": request.user}
        if membership.role == Membership.Role.SALES_REP and "assigned_to" not in serializer.validated_data:
            defaults["assigned_to"] = membership
        lead = serializer.save(**defaults)
        log(lead, request.user, LeadActivity.Type.CREATED, "Lead created")
    return JsonResponse({"lead": serialized(lead, membership)}, status=201)


@require_http_methods(["GET", "PATCH"])
@never_cache
@handle_api
def lead_detail(request, lead_id):
    membership = membership_for_leads(request, write=request.method == "PATCH")
    if request.method == "GET":
        lead = lookup_lead(membership, lead_id, include_archived=True)
        return JsonResponse({"lead": serialized(lead, membership)})
    payload = body_as_json(request)
    if any(k in payload for k in ("organization", "organization_id", "created_by", "archived_at")):
        raise LeadError("Read-only fields cannot be changed.")
    with transaction.atomic():
        lead = lookup_lead(membership, lead_id)
        lead = Lead.objects.select_for_update().get(pk=lead.pk)
        if membership.role == Membership.Role.SALES_REP and "assigned_to" in payload:
            selected = payload["assigned_to"]
            if selected != str(lead.assigned_to_id):
                return error("Only a manager can reassign leads.", 403)
        serializer = LeadSerializer(lead, data=payload, partial=True,
                                    context={"membership": membership})
        if not serializer.is_valid():
            return JsonResponse({"errors": serializer.errors}, status=400)
        before = {k: str(getattr(lead, k)) for k in serializer.validated_data}
        lead = serializer.save()
        change_keys = sorted(k for k, old in before.items()
                             if old != str(getattr(lead, k)))
        if change_keys:
            # module3c1: synchronize existing optional Opportunity metadata on open-stage edits.
            if "status" in change_keys:
                from apps.pipeline.workflow import touch_open_stage
                touch_open_stage(lead)
            kind = (LeadActivity.Type.STATUS if "status" in change_keys
                    else LeadActivity.Type.ASSIGNMENT if "assigned_to" in change_keys
                    else LeadActivity.Type.UPDATED)
            # Store only status codes, never names, phone numbers, email or addresses.
            # Older events still contain field names alone; do not infer past values.
            changes = {"fields": change_keys}
            summary = "Updated: " + ", ".join(change_keys)
            if "status" in change_keys:
                old_status = before["status"]
                new_status = lead.status
                changes["status"] = {"from": old_status, "to": new_status}
                old_label = old_status.replace("_", " ").title()
                new_label = new_status.replace("_", " ").title()
                summary = f"Status changed: {old_label} → {new_label}"
            log(lead, request.user, kind, summary, changes)
    return JsonResponse({"lead": serialized(lead, membership)})


@require_POST
@never_cache
@handle_api
def lead_archive(request, lead_id):
    membership = membership_for_leads(request, write=True)
    if membership.role not in MANAGER_ROLES:
        raise LeadError("Only a manager can archive or restore leads.", 403)
    data = body_as_json(request)
    if set(data) - {"restore"} or ("restore" in data and not isinstance(data["restore"], bool)):
        raise LeadError("Only the boolean 'restore' field is accepted.")
    restore = data.get("restore", False)
    with transaction.atomic():
        lead = lookup_lead(membership, lead_id, include_archived=True)
        lead = Lead.objects.select_for_update().get(pk=lead.pk)
        if bool(lead.archived_at) != restore:
            raise LeadError("Lead already has the requested archived state.", 409)
        lead.archived_at = None if restore else timezone.now()
        lead.save(update_fields=["archived_at", "updated_at"])
        log(lead, request.user,
            LeadActivity.Type.RESTORED if restore else LeadActivity.Type.ARCHIVED,
            "Lead restored" if restore else "Lead archived")
    return JsonResponse({"lead": serialized(lead, membership)})


@require_http_methods(["GET", "POST"])
@never_cache
@handle_api
def lead_notes(request, lead_id):
    membership = membership_for_leads(request, write=request.method == "POST")
    lead = lookup_lead(membership, lead_id, include_archived=request.method == "GET")
    if request.method == "GET":
        notes = lead.notes.select_related("author")[:100]
        return JsonResponse({"notes": NoteSerializer(notes, many=True).data})
    s = NoteSerializer(data=body_as_json(request))
    if not s.is_valid():
        return JsonResponse({"errors": s.errors}, status=400)
    with transaction.atomic():
        note = s.save(lead=lead, author=request.user)
        log(lead, request.user, LeadActivity.Type.NOTE, "Internal note added")
    return JsonResponse({"note": NoteSerializer(note).data}, status=201)


@require_http_methods(["GET", "POST"])
@never_cache
@handle_api
def lead_tasks(request, lead_id):
    membership = membership_for_leads(request, write=request.method == "POST")
    lead = lookup_lead(membership, lead_id, include_archived=request.method == "GET")
    if request.method == "GET":
        return JsonResponse({"tasks": TaskSerializer(lead.tasks.all()[:100], many=True).data})
    s = TaskSerializer(data=body_as_json(request), context={"membership": membership})
    if not s.is_valid():
        return JsonResponse({"errors": s.errors}, status=400)
    with transaction.atomic():
        task = s.save(lead=lead, created_by=request.user)
        log(lead, request.user, LeadActivity.Type.TASK, "Task created")
    return JsonResponse({"task": TaskSerializer(task).data}, status=201)


@require_http_methods(["PATCH"])
@never_cache
@handle_api
def lead_task_detail(request, lead_id, task_id):
    membership = membership_for_leads(request, write=True)
    lead = lookup_lead(membership, lead_id)
    with transaction.atomic():
        task = get_object_or_404(LeadTask.objects.select_for_update(), lead=lead, pk=task_id)
        s = TaskSerializer(task, data=body_as_json(request), partial=True,
                           context={"membership": membership})
        if not s.is_valid():
            return JsonResponse({"errors": s.errors}, status=400)
        s.save()
        log(lead, request.user, LeadActivity.Type.TASK, "Task updated")
    return JsonResponse({"task": TaskSerializer(task).data})


@require_GET
@never_cache
@handle_api
def lead_activities(request, lead_id):
    membership = membership_for_leads(request)
    lead = lookup_lead(membership, lead_id, include_archived=True)
    rows = lead.activities.select_related("actor")[:100]
    return JsonResponse({"activities": ActivitySerializer(rows, many=True).data})


@require_GET
@never_cache
@handle_api
def lead_assignees(request):
    membership = membership_for_leads(request)
    qs = Membership.objects.filter(organization_id=membership.organization_id,
        role__in=SALES_ROLES, is_active=True, user__is_active=True).select_related("user").order_by("user__first_name", "user__email")
    return JsonResponse({"assignees": [{"id": str(x.pk), "name": f"{x.user.first_name} {x.user.last_name}".strip() or x.user.email,
        "email": x.user.email, "role": x.role} for x in qs]})


@require_GET
@never_cache
@handle_api
def lead_duplicates(request):
    membership = membership_for_leads(request)
    email = (request.GET.get("email") or "").strip().lower()
    phone = (request.GET.get("phone") or "").strip()
    if not email and not phone:
        raise LeadError("Supply an email or phone number.")
    if len(email) > 254 or len(phone) > 40:
        raise LeadError("Contact details are too long.")
    cond = Q()
    if email:
        cond |= Q(email__iexact=email)
    if phone:
        digits = re.sub(r"\D", "", phone)
        if len(digits) >= 7:
            cond |= Q(phone_digits=digits)
    rows = accessible_leads(membership).filter(cond).order_by("-created_at")[:10]
    return JsonResponse({"matches": [{"id": str(row.id), "name": f"{row.first_name} {row.last_name}",
        "phone": row.phone, "email": row.email} for row in rows]})


def csv_safe(value):
    txt = str(value or "")
    # Mitigate spreadsheet formula injection in exported free-text.
    if txt.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + txt
    return txt


@require_GET
@never_cache
@handle_api
def lead_export(request):
    membership = membership_for_leads(request)
    if membership.role not in MANAGER_ROLES:
        raise LeadError("Only managers can export company leads.", 403)
    stream = io.StringIO()
    writer = csv.writer(stream)
    cols = ["id", "first_name", "last_name", "phone", "email", "source", "status", "priority",
            "service_needed", "property_street", "property_city", "property_state", "property_postal_code", "created_at"]
    writer.writerow(cols)
    for lead in accessible_leads(membership).iterator(chunk_size=300):
        writer.writerow([csv_safe(getattr(lead, key)) for key in cols])
    response = HttpResponse(stream.getvalue(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="cbr-leads.csv"'
    response["Cache-Control"] = "no-store"
    return response
