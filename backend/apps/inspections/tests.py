from django.test import TestCase
from .serializers import CHECK_ITEMS, CHECK_STATES
from .models import Inspection

class InspectionFoundationTests(TestCase):
    def test_checklist_contract(self):
        self.assertIn('shingles', CHECK_ITEMS)
        self.assertIn('needs_repair', CHECK_STATES)
    def test_inspection_status_choices(self):
        self.assertIn('completed', dict(Inspection.STATUS))
    def test_inspection_condition_choices(self):
        self.assertIn('good', dict(Inspection.CONDITION))
