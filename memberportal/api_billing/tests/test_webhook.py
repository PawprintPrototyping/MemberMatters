import json
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

import stripe
from constance.test.unittest import override_config
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIRequestFactory

from api_billing import views
from api_billing.models import ProcessedStripeEvent
from profile.models import Profile, User


@override_config(
    STRIPE_WEBHOOK_SECRET="whsec_test",
    ENABLE_STRIPE_MEMBERSHIP_PAYMENTS=True,
    TERMS_ACCEPTANCE_CARDS="[]",
    REQUIRE_ACCESS_CARD=False,
    CANVAS_INDUCTION_ENABLED=False,
    MOODLE_INDUCTION_ENABLED=False,
    ENABLE_DOCUSEAL_INTEGRATION=False,
)
class StripeWebhookTests(TestCase):
    def make_profile(
        self,
        *,
        state="noob",
        subscription_status="pending",
        customer_id="cus_test",
        subscription_id="sub_test",
        state_locked=False,
        subscription_first_created=None,
    ):
        suffix = Profile.objects.count() + 1
        user = User.objects.create_user(
            f"stripe-webhook-{suffix}@example.test",
            password="test-password",
        )
        return Profile.objects.create(
            user=user,
            first_name="Stripe",
            last_name=str(suffix),
            state=state,
            state_locked=state_locked,
            subscription_status=subscription_status,
            subscription_first_created=subscription_first_created,
            stripe_customer_id=customer_id,
            stripe_subscription_id=subscription_id,
        )

    def make_event(self, event_type="invoice.paid", event_id="evt_test", **data):
        object_type = {
            "invoice.paid": "invoice",
            "invoice.payment_failed": "invoice",
            "customer.subscription.deleted": "subscription",
            "customer.updated": "customer",
        }.get(event_type, "event")
        payload = {
            "type": event_type,
            "data": {
                "object": {
                    "object": object_type,
                    "customer": "cus_test",
                    "subscription": "sub_test",
                    "status": "paid",
                    **data,
                }
            },
        }
        if event_id is not None:
            payload["id"] = event_id
        return stripe.Event.construct_from(payload, None)

    def make_deleted_event(self, event_id, **data):
        return self.make_event(
            event_type="customer.subscription.deleted",
            event_id=event_id,
            **{"id": "sub_test", "subscription": None, **data},
        )

    def post_request(self, payload=b"signed-payload", signature="sig_test"):
        headers = {}
        if signature is not None:
            headers["HTTP_STRIPE_SIGNATURE"] = signature
        request = APIRequestFactory().post(
            "/api/billing/stripe-webhook/",
            data=payload,
            content_type="application/json",
            **headers,
        )
        return views.StripeWebhook.as_view()(request)

    def post_event(self, event):
        with patch.object(
            views.stripe.Webhook,
            "construct_event",
            return_value=event,
        ):
            return self.post_request()

    def post_event_with_callbacks(self, event):
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            response = self.post_event(event)
        return response, callbacks

    def signed_payload(self):
        return json.dumps(
            {
                "id": "evt_signed",
                "type": "invoice.paid",
                "data": {
                    "object": {
                        "id": "in_signed",
                        "object": "invoice",
                        "customer": "cus_unknown",
                        "subscription": "sub_unknown",
                        "status": "paid",
                    }
                },
            },
            separators=(",", ":"),
        )

    def signature_for(self, payload, timestamp=None):
        return stripe.WebhookSignature.generate_signature_header(
            payload,
            "whsec_test",
            timestamp=timestamp,
        )

    def assert_signature_rejected(self, payload, signature):
        with patch.object(views.logger, "exception") as log, patch.object(
            views, "capture_exception"
        ) as capture:
            response = self.post_request(payload, signature)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            str(response.data["error"]),
            "Error validating Stripe signature.",
        )
        log.assert_called_once_with("Error validating Stripe signature.")
        capture.assert_called_once()

    def assert_event_unclaimed(self, event_id):
        self.assertFalse(
            ProcessedStripeEvent.objects.filter(event_id=event_id).exists()
        )

    def billing_state(self, profile):
        profile.refresh_from_db()
        return (
            profile.subscription_status,
            profile.stripe_subscription_id,
            profile.membership_plan_id,
            profile.subscription_first_created,
        )

    def test_accepts_payload_with_real_stripe_signature_verifier(self):
        payload = self.signed_payload()

        response = self.post_request(payload, self.signature_for(payload))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_rejects_tampered_payload_with_real_stripe_signature_verifier(self):
        payload = self.signed_payload()

        self.assert_signature_rejected(
            payload.replace("cus_unknown", "cus_tampered"),
            self.signature_for(payload),
        )

    def test_rejects_missing_signature_with_real_stripe_signature_verifier(self):
        self.assert_signature_rejected(self.signed_payload(), None)

    def test_rejects_expired_signature_with_real_stripe_signature_verifier(self):
        payload = self.signed_payload()
        expired_timestamp = int(time.time()) - 600

        self.assert_signature_rejected(
            payload,
            self.signature_for(payload, timestamp=expired_timestamp),
        )

    def test_rejects_malformed_signed_payload(self):
        payload = "not-json"

        self.assert_signature_rejected(payload, self.signature_for(payload))

    def test_rejects_events_without_a_signing_secret(self):
        with override_config(STRIPE_WEBHOOK_SECRET=""), patch.object(
            views.stripe.Webhook, "construct_event"
        ) as construct:
            response = self.post_request()

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(response.data, {"error": "Webhook signing not configured."})
        construct.assert_not_called()

    def test_processes_typed_invoice_for_matching_subscription(self):
        profile = self.make_profile(state="active", subscription_status="active")
        event = self.make_event(
            event_id="evt_matching_typed_invoice",
            id="in_matching_typed_invoice",
            parent={"subscription_details": {"subscription": "sub_test"}},
            subscription=None,
        )
        self.assertEqual(type(event["data"]["object"]).__name__, "Invoice")

        with patch.object(User, "log_event"):
            response = self.post_event(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(self.billing_state(profile)[3])
        self.assertTrue(
            ProcessedStripeEvent.objects.filter(
                event_id="evt_matching_typed_invoice"
            ).exists()
        )

    def test_ignores_events_without_a_customer(self):
        event = self.make_event(customer=None)

        with patch.object(views.Profile.objects, "get") as profile_get:
            response = self.post_event(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        profile_get.assert_not_called()

    def test_accepts_new_invoice_subscription_schema_and_deduplicates(self):
        self.make_profile()
        event = self.make_event(
            event_type="invoice.payment_failed",
            event_id="evt_nested_subscription",
            parent={"subscription_details": {"subscription": "sub_test"}},
            subscription=None,
        )

        with patch.object(User, "log_event"), patch.object(
            User, "email_notification"
        ) as email_notification:
            first_response, _ = self.post_event_with_callbacks(event)
            second_response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        email_notification.assert_called_once()
        self.assertEqual(
            ProcessedStripeEvent.objects.filter(
                event_id="evt_nested_subscription"
            ).count(),
            1,
        )

    def test_ignores_out_of_scope_invoice_without_side_effects(self):
        profile = self.make_profile()
        initial_state = self.billing_state(profile)
        event = self.make_event(
            subscription="sub_other",
            event_id="evt_out_of_scope",
        )

        response, callbacks = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(callbacks, [])
        self.assertEqual(self.billing_state(profile), initial_state)
        self.assert_event_unclaimed("evt_out_of_scope")

    def test_paid_invoice_activates_member_and_continues_after_email_failure(self):
        profile = self.make_profile()
        event = self.make_event(event_id="evt_paid_activation")
        error = RuntimeError("email unavailable")

        with patch.object(
            Profile, "can_signup", return_value={"success": True}
        ), patch.object(Profile, "complete_signup") as complete_signup, patch.object(
            User, "log_event"
        ), patch.object(
            User, "email_notification", side_effect=error
        ), patch.object(
            views, "send_email_to_admin"
        ) as send_admin, patch.object(
            views, "capture_exception"
        ) as capture:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[0], "active")
        complete_signup.assert_called_once()
        send_admin.assert_not_called()
        capture.assert_called_once_with(error)

    def test_paid_activation_preserves_callback_order(self):
        profile = self.make_profile()
        event = self.make_event(event_id="evt_paid_callback_order")
        order = []

        with patch.object(
            Profile, "can_signup", return_value={"success": True}
        ), patch.object(
            Profile,
            "complete_signup",
            autospec=True,
            side_effect=lambda *args, **kwargs: order.append("signup"),
        ), patch.object(
            User, "log_event"
        ), patch.object(
            User,
            "email_notification",
            side_effect=lambda *args, **kwargs: order.append("confirmation"),
        ):
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(order, ["confirmation", "signup"])
        self.assertEqual(self.billing_state(profile)[0], "active")

    def test_paid_invoice_holds_state_locked_member(self):
        profile = self.make_profile(state_locked=True)
        event = self.make_event(event_id="evt_locked_paid")

        with patch.object(User, "log_event"), patch.object(
            views, "send_email_to_admin"
        ) as send_admin:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[0], "pending")
        send_admin.assert_called_once()
        self.assertIn("locked member", send_admin.call_args.kwargs["subject"])

    def test_locked_member_admin_email_failure_is_captured(self):
        profile = self.make_profile(state_locked=True)
        event = self.make_event(event_id="evt_locked_admin_email_failure")
        error = RuntimeError("admin email unavailable")

        with patch.object(User, "log_event"), patch.object(
            views, "send_email_to_admin", side_effect=error
        ), patch.object(views, "capture_exception") as capture:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[0], "pending")
        capture.assert_called_once_with(error)

    def test_paid_invoice_marks_ineligible_member_active_and_notifies_admin(self):
        profile = self.make_profile(state="accountonly")
        event = self.make_event(event_id="evt_paid_ineligible")

        with patch.object(
            Profile, "can_signup", return_value={"success": False}
        ), patch.object(User, "log_event"), patch.object(
            User, "email_notification"
        ) as email_notification, patch.object(
            views, "send_email_to_admin"
        ) as send_admin:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[0], "active")
        email_notification.assert_called_once()
        send_admin.assert_called_once_with(
            "Action Required: Verify returning member",
            template_vars={
                "title": "Action Required: Verify returning member",
                "message": (
                    "An existing member (or someone who clicked 'skip signup I "
                    "just want an account') has setup a membership subscription. "
                    "You must now decide whether to enable their site access."
                ),
            },
            reply_to=profile.user.email,
        )

    def test_payment_failed_notifies_member_after_commit(self):
        self.make_profile()
        event = self.make_event(
            event_type="invoice.payment_failed",
            event_id="evt_payment_failed",
        )

        with patch.object(User, "log_event"), patch.object(
            User, "email_notification"
        ) as email_notification:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        email_notification.assert_called_once()
        self.assertEqual(
            email_notification.call_args.args[0],
            "Your membership payment failed",
        )

    def test_subscription_deleted_clears_billing_and_preserves_callback_order(self):
        profile = self.make_profile(state="active", subscription_status="active")
        event = self.make_deleted_event("evt_subscription_deleted")
        order = []
        invoices = SimpleNamespace(
            auto_paging_iter=Mock(return_value=[SimpleNamespace(id="in_open")])
        )

        with patch.object(
            views.stripe.Invoice,
            "list",
            side_effect=lambda **kwargs: (order.append("list"), invoices)[1],
        ), patch.object(
            views.stripe.Invoice,
            "void_invoice",
            side_effect=lambda invoice_id: order.append("void"),
        ), patch.object(
            views,
            "send_email_to_admin",
            side_effect=lambda *args, **kwargs: order.append("admin"),
        ), patch.object(
            Profile,
            "complete_cancel",
            autospec=True,
            side_effect=lambda *args, **kwargs: order.append("cancel"),
        ):
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[:3], ("inactive", None, None))
        self.assertEqual(order, ["list", "void", "admin", "cancel"])

    def test_ignores_unknown_customer_without_claiming_event(self):
        event = self.make_event(event_id="evt_unknown_customer")

        response, callbacks = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(callbacks, [])
        self.assert_event_unclaimed("evt_unknown_customer")

    def test_reports_duplicate_customer_without_side_effects(self):
        profile = self.make_profile(customer_id="cus_safe")
        initial_state = self.billing_state(profile)
        event = self.make_event(
            event_id="evt_duplicate_customer",
            customer="cus_duplicate",
        )
        error = Profile.MultipleObjectsReturned()

        with patch.object(
            views.Profile.objects, "get", side_effect=error
        ), patch.object(views, "capture_exception") as capture:
            response, callbacks = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(callbacks, [])
        capture.assert_called_once_with(error)
        self.assertEqual(self.billing_state(profile), initial_state)
        self.assert_event_unclaimed("evt_duplicate_customer")

    def test_ignores_unsupported_event_without_side_effects(self):
        profile = self.make_profile()
        initial_state = self.billing_state(profile)
        event = self.make_event(
            event_type="customer.updated",
            event_id="evt_unsupported",
        )

        response, callbacks = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(callbacks, [])
        self.assertEqual(self.billing_state(profile), initial_state)
        self.assert_event_unclaimed("evt_unsupported")

    def test_explicit_null_new_schema_subscription_does_not_fall_back_to_legacy(self):
        profile = self.make_profile()
        initial_state = self.billing_state(profile)
        event = self.make_event(
            event_id="evt_explicit_null_subscription",
            parent={"subscription_details": {"subscription": None}},
        )

        response, callbacks = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(callbacks, [])
        self.assertEqual(self.billing_state(profile), initial_state)
        self.assert_event_unclaimed("evt_explicit_null_subscription")

    def test_ignores_deleted_subscription_for_a_different_membership(self):
        profile = self.make_profile()
        initial_state = self.billing_state(profile)
        event = self.make_deleted_event(
            "evt_other_deleted_subscription",
            id="sub_other",
        )

        response, callbacks = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(callbacks, [])
        self.assertEqual(self.billing_state(profile), initial_state)
        self.assert_event_unclaimed("evt_other_deleted_subscription")

    def test_event_without_an_id_is_processed_for_every_delivery(self):
        self.make_profile()
        event = self.make_event(
            event_type="invoice.payment_failed",
            event_id=None,
        )

        with patch.object(User, "log_event"), patch.object(
            User, "email_notification"
        ) as email_notification:
            first_response, _ = self.post_event_with_callbacks(event)
            second_response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(email_notification.call_count, 2)
        self.assertEqual(ProcessedStripeEvent.objects.count(), 0)

    def test_non_paid_invoice_skips_signup_query_and_callbacks(self):
        profile = self.make_profile()
        event = self.make_event(event_id="evt_not_paid", status="open")

        with patch.object(Profile, "can_signup") as can_signup, patch.object(
            User, "log_event"
        ) as log_event, patch.object(
            User, "email_notification"
        ) as email_notification, patch.object(
            views, "send_email_to_admin"
        ) as send_admin, patch.object(
            Profile, "complete_signup"
        ) as complete_signup:
            response, callbacks = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[0], "pending")
        self.assertEqual(callbacks, [])
        can_signup.assert_not_called()
        email_notification.assert_not_called()
        send_admin.assert_not_called()
        complete_signup.assert_not_called()
        log_event.assert_called_once_with("Membership payment received.", "stripe")

    def test_ineligible_noob_member_receives_steps_email_without_admin_notice(self):
        profile = self.make_profile()
        event = self.make_event(event_id="evt_noob_steps")

        with patch.object(
            Profile, "can_signup", return_value={"success": False}
        ), patch.object(User, "log_event"), patch.object(
            User, "email_notification"
        ) as email_notification, patch.object(
            views, "send_email_to_admin"
        ) as send_admin:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[0], "active")
        email_notification.assert_called_once()
        send_admin.assert_not_called()

    def test_failed_payment_email_error_is_captured(self):
        self.make_profile()
        event = self.make_event(
            event_type="invoice.payment_failed",
            event_id="evt_failed_payment_email_error",
        )
        error = RuntimeError("email unavailable")

        with patch.object(User, "log_event"), patch.object(
            User, "email_notification", side_effect=error
        ), patch.object(views, "capture_exception") as capture:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        capture.assert_called_once_with(error)

    def test_subscription_deleted_reports_invoice_list_failure_and_still_cancels(self):
        profile = self.make_profile(state="active", subscription_status="active")
        event = self.make_deleted_event("evt_invoice_list_failure")
        error = views.stripe.error.APIError("invoice list unavailable")

        with patch.object(
            views.stripe.Invoice, "list", side_effect=error
        ), patch.object(
            views.stripe.Invoice, "void_invoice"
        ) as void_invoice, patch.object(
            User, "log_event"
        ) as log_event, patch.object(
            views, "send_email_to_admin"
        ) as send_admin, patch.object(
            Profile, "complete_cancel"
        ) as complete_cancel, patch.object(
            views, "capture_exception"
        ) as capture:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[0], "inactive")
        capture.assert_called_once_with(error)
        void_invoice.assert_not_called()
        self.assertEqual(send_admin.call_count, 2)
        self.assertIn(
            "audit cancelled Stripe subscription",
            send_admin.call_args_list[0].kwargs["subject"],
        )
        log_event.assert_called_once()
        complete_cancel.assert_called_once()

    def test_subscription_deleted_continues_after_one_invoice_void_failure(self):
        self.make_profile(state="active", subscription_status="active")
        event = self.make_deleted_event("evt_invoice_void_failure")
        failed_invoice = SimpleNamespace(id="in_failed")
        succeeding_invoice = SimpleNamespace(id="in_succeeds")
        invoices = SimpleNamespace(
            auto_paging_iter=Mock(return_value=[failed_invoice, succeeding_invoice])
        )
        error = views.stripe.error.APIError("invoice void unavailable")

        def void_invoice(invoice_id):
            if invoice_id == failed_invoice.id:
                raise error

        with patch.object(
            views.stripe.Invoice, "list", return_value=invoices
        ), patch.object(
            views.stripe.Invoice, "void_invoice", side_effect=void_invoice
        ) as void, patch.object(
            User, "log_event"
        ) as log_event, patch.object(
            views, "send_email_to_admin"
        ) as send_admin, patch.object(
            Profile, "complete_cancel"
        ), patch.object(
            views, "capture_exception"
        ) as capture:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(void.call_args_list[0].args, ("in_failed",))
        self.assertEqual(void.call_args_list[1].args, ("in_succeeds",))
        capture.assert_called_once_with(error)
        log_event.assert_called_once()
        self.assertEqual(send_admin.call_count, 2)
        self.assertIn(
            "void Stripe invoice in_failed",
            send_admin.call_args_list[0].kwargs["subject"],
        )

    def test_paid_invoice_for_active_member_has_no_callbacks(self):
        created = timezone.now()
        profile = self.make_profile(
            state="active",
            subscription_status="active",
            subscription_first_created=created,
        )
        initial_state = self.billing_state(profile)
        event = self.make_event(event_id="evt_already_active")

        with patch.object(Profile, "can_signup") as can_signup, patch.object(
            User, "log_event"
        ), patch.object(User, "email_notification") as email_notification, patch.object(
            views, "send_email_to_admin"
        ) as send_admin, patch.object(
            Profile, "complete_signup"
        ) as complete_signup:
            response, callbacks = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(callbacks, [])
        self.assertEqual(self.billing_state(profile), initial_state)
        can_signup.assert_not_called()
        email_notification.assert_not_called()
        send_admin.assert_not_called()
        complete_signup.assert_not_called()

    def test_cancellation_admin_email_failure_is_captured(self):
        profile = self.make_profile(state="active", subscription_status="active")
        event = self.make_deleted_event("evt_cancel_admin_email_failure")
        invoices = SimpleNamespace(auto_paging_iter=Mock(return_value=[]))
        error = RuntimeError("admin email unavailable")

        with patch.object(
            views.stripe.Invoice, "list", return_value=invoices
        ), patch.object(views, "send_email_to_admin", side_effect=error), patch.object(
            Profile, "complete_cancel"
        ) as complete_cancel, patch.object(
            views, "capture_exception"
        ) as capture:
            response, _ = self.post_event_with_callbacks(event)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.billing_state(profile)[0], "inactive")
        capture.assert_called_once_with(error)
        complete_cancel.assert_called_once()
