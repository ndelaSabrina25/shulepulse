"""Django email backend for Brevo's transactional email API.

Uses HTTPS so it works on hosts that block outbound SMTP connections.
"""
import json
import logging
import os
from email.utils import parseaddr
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)


class BrevoEmailBackend(BaseEmailBackend):
    """Send Django EmailMessage objects through Brevo's v3 transactional API."""

    api_url = "https://api.brevo.com/v3/smtp/email"

    def __init__(self, fail_silently=False, **kwargs):
        super().__init__(fail_silently=fail_silently)
        self.api_key = os.getenv("BREVO_API_KEY", "").strip()
        self.sender_email = os.getenv("BREVO_SENDER_EMAIL", "").strip()
        self.sender_name = os.getenv("BREVO_SENDER_NAME", "ShulePulse").strip() or "ShulePulse"
        self.timeout = 20

    def open(self):
        if not self.api_key:
            raise RuntimeError("BREVO_API_KEY is not configured.")
        if not self.sender_email:
            raise RuntimeError("BREVO_SENDER_EMAIL is not configured.")
        return True

    def close(self):
        return None

    def _payload_for(self, message):
        sender_email = self.sender_email
        sender_name = self.sender_name
        if not sender_email:
            parsed_name, parsed_email = parseaddr(message.from_email or "")
            sender_email = parsed_email
            sender_name = parsed_name or sender_name
        if not sender_email:
            raise RuntimeError("A verified Brevo sender email must be configured.")

        payload = {
            "sender": {"name": sender_name, "email": sender_email},
            "to": [{"email": address} for address in message.to],
            "subject": message.subject or "",
        }
        if message.body:
            payload["textContent"] = message.body
        if message.cc:
            payload["cc"] = [{"email": address} for address in message.cc]
        if message.bcc:
            payload["bcc"] = [{"email": address} for address in message.bcc]
        if message.reply_to:
            name, address = parseaddr(message.reply_to[0])
            payload["replyTo"] = {"email": address or message.reply_to[0]}
            if name:
                payload["replyTo"]["name"] = name

        for alternative in getattr(message, "alternatives", []):
            content, mimetype = alternative
            if mimetype == "text/html":
                payload["htmlContent"] = content
                break
        return payload

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        if not self.api_key:
            if self.fail_silently:
                return 0
            raise RuntimeError("BREVO_API_KEY is not configured.")
        if not self.sender_email:
            if self.fail_silently:
                return 0
            raise RuntimeError("BREVO_SENDER_EMAIL is not configured and verified in Brevo.")

        sent = 0
        for message in email_messages:
            if not message.recipients():
                continue
            try:
                payload = self._payload_for(message)
                request = Request(
                    self.api_url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={
                        "accept": "application/json",
                        "api-key": self.api_key,
                        "content-type": "application/json",
                    },
                    method="POST",
                )
                with urlopen(request, timeout=self.timeout) as response:
                    if 200 <= response.status < 300:
                        sent += 1
                    else:
                        raise RuntimeError(f"Brevo returned HTTP {response.status}.")
            except HTTPError as exc:
                # Brevo returns a safe JSON error description (for example,
                # invalid API key or insufficient permissions). Log that
                # response body, but never log request headers or credentials.
                try:
                    error_body = exc.read().decode("utf-8", errors="replace")[:1500]
                except Exception:
                    error_body = "(Brevo error response body unavailable)"
                logger.error(
                    "Brevo transactional email rejected (HTTP status: %s, subject: %s, response: %s)",
                    exc.code,
                    message.subject,
                    error_body,
                )
                if not self.fail_silently:
                    raise
            except (URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
                logger.exception(
                    "Brevo transactional email failed (subject: %s)",
                    message.subject,
                )
                if not self.fail_silently:
                    raise
        return sent
