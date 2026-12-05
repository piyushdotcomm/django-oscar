import logging

from django.core import mail
from django.contrib.auth import get_user_model
from django.test import TestCase

from oscar.core.loading import get_class, get_model

CommunicationEventType = get_model("communication", "CommunicationEventType")
Dispatcher = get_class("communication.utils", "Dispatcher")

RECIPIENT_EMAIL = "erasure.survivor@example.com"


class CaptureLogsMixin:
    logger_name = "oscar.apps.communication.utils"

    def capture_logs(self, func):
        """Run ``func`` and return the rendered messages of all log records."""
        logger = logging.getLogger(self.logger_name)
        messages = []

        class _ListHandler(logging.Handler):
            def emit(self, record):
                messages.append(record.getMessage())

        handler = _ListHandler()
        logger.addHandler(handler)
        old_level = logger.level
        logger.setLevel(logging.DEBUG)
        try:
            func()
        finally:
            logger.removeHandler(handler)
            logger.setLevel(old_level)
        return messages


class TestDispatcherLogDoesNotLeakEmail(CaptureLogsMixin, TestCase):
    def test_direct_message_log_does_not_contain_recipient_email(self):
        messages = {"subject": "Test", "body": "This is a test.", "html": ""}

        logs = self.capture_logs(
            lambda: Dispatcher().dispatch_direct_messages(RECIPIENT_EMAIL, messages)
        )

        # The email is still sent ...
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [RECIPIENT_EMAIL])
        # ... and the send is still logged ...
        self.assertTrue(
            any("Sending email" in message for message in logs),
            "the dispatcher should still log that an email was sent",
        )
        # ... but the recipient's address must not end up in the log.
        for message in logs:
            self.assertNotIn(RECIPIENT_EMAIL, message)

    def test_user_message_log_does_not_contain_recipient_email(self):
        event_code = "ERASURE_TEST_EVENT"
        CommunicationEventType.objects.create(
            code=event_code,
            name="Erasure Test",
            category=CommunicationEventType.USER_RELATED,
            email_subject_template="Hello {{ user.first_name }}",
            email_body_template="This is a test.",
            email_body_html_template="<p>This is a test.</p>",
        )
        user = get_user_model().objects.create_user(
            "erasureuser", RECIPIENT_EMAIL, "somesimplepassword"
        )
        messages = CommunicationEventType.objects.get_and_render(
            code=event_code, context={"user": user}
        )

        logs = self.capture_logs(
            lambda: Dispatcher().dispatch_user_messages(user, messages)
        )

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [RECIPIENT_EMAIL])
        for message in logs:
            self.assertNotIn(RECIPIENT_EMAIL, message)
