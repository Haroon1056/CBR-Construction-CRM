
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import TestCase
from rest_framework.test import (
    APIRequestFactory,
    force_authenticate,
)

from apps.estimates.views import detail


class EstimateDeletionTests(TestCase):
    """
    Tests the DELETE endpoint without creating
    actual customer or estimate records.

    Uses mocked lookup and membership objects
    to test endpoint response behavior.
    """

    def setUp(self):
        self.factory = APIRequestFactory()

        self.estimate_id = (
            "81d68fb0-5b71-4bc4-85a6-f66c0603186d"
        )

        self.user = SimpleNamespace(
            is_authenticated=True,
            email_verified=True,
        )

    def request(self):
        request = self.factory.delete(
            f"/api/estimates/{self.estimate_id}/"
        )

        force_authenticate(
            request,
            user=self.user,
        )

        return request

    def run_delete(self, estimate_status):
        estimate = Mock()
        estimate.status = estimate_status

        with (
            patch(
                "apps.estimates.views.member"
            ) as membership,
            patch(
                "apps.estimates.views.scoped"
            ) as scoped,
            patch(
                "apps.estimates.views.get_object_or_404",
                return_value=estimate,
            ),
        ):
            membership.return_value = Mock(
                organization_id="test-organization"
            )

            scoped.return_value = Mock()

            response = detail(
                self.request(),
                estimate_id=self.estimate_id,
            )

        return response, estimate

    def test_draft_estimate_can_be_deleted(self):
        response, estimate = self.run_delete("draft")

        self.assertEqual(
            response.status_code,
            204,
        )

        estimate.delete.assert_called_once_with()

    def test_declined_estimate_can_be_deleted(self):
        response, estimate = self.run_delete("declined")

        self.assertEqual(
            response.status_code,
            204,
        )

        estimate.delete.assert_called_once_with()

    def test_sent_estimate_cannot_be_deleted(self):
        response, estimate = self.run_delete("sent")

        self.assertEqual(
            response.status_code,
            409,
        )

        estimate.delete.assert_not_called()

    def test_approved_estimate_cannot_be_deleted(self):
        response, estimate = self.run_delete("approved")

        self.assertEqual(
            response.status_code,
            409,
        )

        estimate.delete.assert_not_called()
