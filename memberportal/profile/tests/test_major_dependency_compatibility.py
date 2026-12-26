import logging
import os
from unittest.mock import MagicMock, Mock, patch

import sentry_sdk
from constance.test.unittest import override_config
from django.test import TestCase, override_settings
from oidc_provider import settings as oidc_provider_settings
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration

from membermatters import sentry_init
from profile.admin import UserResource
from services import docuseal


class MajorDependencyCompatibilityTests(TestCase):
    @override_settings(IS_PRODUCTION=True, ENVIRONMENT="Production")
    @override_config(SENTRY_DSN_BACKEND="https://public@example.test/1")
    def test_sentry_initialization_preserves_logging_and_data_collection_policy(self):
        real_init = sentry_sdk.init
        self.addCleanup(real_init, dsn=None)

        with patch.object(sentry_init, "_initialised_pid", None):
            with patch.dict(
                os.environ,
                {
                    "SENTRY_RELEASE": "1.2.3",
                    "SENTRY_ENVIRONMENT": "production",
                },
            ):
                with patch.object(
                    sentry_init.sentry_sdk, "init", wraps=real_init
                ) as init:
                    sentry_init.init_sentry_from_constance()

        init.assert_called_once()
        options = init.call_args.kwargs
        self.assertEqual(options["release"], "1.2.3")
        self.assertEqual(options["environment"], "production")
        self.assertEqual(options["dsn"], "https://public@example.test/1")
        self.assertNotIn("enable_logs", options)
        self.assertFalse(options["attach_stacktrace"])
        self.assertEqual(
            options["data_collection"],
            {
                "user_info": True,
                "http_bodies": [],
                "graphql": {"document": False, "variables": False},
                "gen_ai": {"inputs": False, "outputs": False},
                "mcp": {"inputs": False, "outputs": False},
                "database_query_data": True,
                "queues": True,
                "stack_frame_variables": True,
                "http_headers": {
                    "request": {
                        "mode": "denylist",
                        "terms": [
                            "cookie",
                            "referer",
                            "sec-websocket-protocol",
                        ],
                    }
                },
                "cookies": {
                    "mode": "denylist",
                    "terms": ["messages", "remember"],
                },
                "url_query_params": {
                    "mode": "denylist",
                    "terms": [
                        "code",
                        "state",
                        "nonce",
                        "otp",
                        "signature",
                        "sig",
                        "next",
                        "email",
                        "phone",
                    ],
                },
            },
        )

        django_integration = next(
            integration
            for integration in options["integrations"]
            if isinstance(integration, DjangoIntegration)
        )
        logging_integration = next(
            integration
            for integration in options["integrations"]
            if isinstance(integration, LoggingIntegration)
        )
        self.assertIsInstance(django_integration, DjangoIntegration)
        self.assertIsNone(logging_integration._logs_handler)
        self.assertEqual(logging_integration._breadcrumb_handler.level, logging.INFO)
        self.assertEqual(logging_integration._event_handler.level, logging.ERROR)

    @override_config(
        DOCUSEAL_ADDITIONAL_SIGNERS="[]",
        DOCUSEAL_TEMPLATE_ID=123,
        SITE_URL="https://members.example.test",
        DOCUSEAL_URL="https://docuseal.example.test",
        DOCUSEAL_API_KEY="test-token",
    )
    def test_docuseal_rejection_uses_new_scope_and_captures_context(self):
        profile = Mock(
            first_name="Test",
            last_name="Member",
            phone="0400000000",
            user=Mock(email="member@example.test"),
        )
        response = Mock(ok=False, status_code=422, text="invalid submission")
        scope = Mock()
        scope_context = MagicMock()
        scope_context.__enter__.return_value = scope

        with patch.object(
            docuseal.requests, "post", return_value=response
        ) as post_request:
            with patch.object(
                docuseal.sentry_sdk, "new_scope", return_value=scope_context
            ) as new_scope:
                with patch.object(
                    docuseal.sentry_sdk, "capture_exception"
                ) as capture_exception:
                    with self.assertRaisesRegex(
                        ValueError, "DocuSeal returned 422: invalid submission"
                    ) as raised:
                        docuseal.create_submission_for_subscription(profile)

        new_scope.assert_called_once_with()
        context_name, context = scope.set_context.call_args.args
        self.assertEqual(context_name, "docuseal_submission")
        self.assertEqual(context["status_code"], 422)
        self.assertEqual(context["response_body"], "invalid submission")
        self.assertEqual(context["template_id"], 123)
        self.assertEqual(context["request_body"], post_request.call_args.kwargs["data"])
        capture_exception.assert_called_once_with(raised.exception)
        profile.save.assert_not_called()

    def test_import_export_resource_preserves_export_columns(self):
        self.assertEqual(
            tuple(UserResource().fields),
            (
                "email",
                "staff",
                "admin",
                "first_name",
                "last_name",
                "screen_name",
                "rfid",
            ),
        )

    def test_oidc_provider_cors_is_delegated_to_django_cors_headers(self):
        self.assertIs(oidc_provider_settings.get("OIDC_CORS_ENABLE"), False)
