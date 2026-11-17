"""Keep optional Pipeline metadata synchronized when Leads changes an OPEN stage.

Lead.status remains the canonical stage. Closed stage transitions are performed by
Pipeline move(), which records the lost reason and closed_at atomically.
"""
from django.utils import timezone
from .models import Opportunity


def touch_open_stage(lead):
    if lead.status in ('won', 'lost'):
        raise ValueError('Closed stages must be changed using the Pipeline API.')
    # Do not fabricate a new Opportunity for every Lead. Metadata is lazy.
    Opportunity.objects.filter(lead_id=lead.pk).update(
        stage_changed_at=timezone.now(), closed_at=None,
        lost_reason='', updated_at=timezone.now(),
    )
