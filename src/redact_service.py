"""Redact a payment document and decide whether it can enter the archive."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status = status


@dataclass(frozen=True)
class PaymentEvent:
    payment_id: str
    document: str
    contains_pii: bool
    risk_level: str


@dataclass(frozen=True)
class ArchiveDecision:
    payment_id: str
    status: str
    reason: str


def decide_archive(event: PaymentEvent, redacted_pdf: str | None) -> ArchiveDecision:
    """Allow archiving only after PII-bearing documents have a redacted result."""
    if event.contains_pii and not redacted_pdf:
        return ArchiveDecision(event.payment_id, "hold", "redaction_required")
    if event.risk_level == "high":
        return ArchiveDecision(event.payment_id, "review", "risk_review_required")
    return ArchiveDecision(event.payment_id, "archive", "document_cleared")


class InfraiPdfClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc") -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def redact(self, pdf: str, patterns: list[str]) -> str:
        # Infrai capability: pdf.redact
        payload = {"pdf": pdf, "patterns": patterns}
        body = json.dumps(payload).encode("utf-8")
        for attempt in range(4):
            request = urllib.request.Request(
                f"{self.base_url}/v1/pdf/redact",
                data=body,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    status = response.status
                    raw = response.read().decode("utf-8")
                    headers = response.headers
            except urllib.error.HTTPError as error:
                status = error.code
                raw = error.read().decode("utf-8")
                headers = error.headers
            except urllib.error.URLError as error:
                raise InfraiError("TRANSPORT_ERROR", str(error.reason), 0) from error

            envelope = json.loads(raw)
            if status == 429:
                retry_after = headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 2**attempt
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                code = detail.get("code", "REQUEST_REJECTED")
                raise InfraiError(code, detail, status)
            data = envelope.get("data", {})
            result = data.get("pdf") or data.get("url") or data.get("id")
            if not result:
                raise InfraiError("EMPTY_RESULT", data, status)
            return str(result)
        raise InfraiError("RETRY_EXHAUSTED", {"status": 429}, 429)


def redact_payment_document(event: PaymentEvent) -> ArchiveDecision:
    if not event.contains_pii:
        return decide_archive(event, None)
    api_key = os.environ["INFRAI_API_KEY"]
    client = InfraiPdfClient(api_key)
    redacted_pdf = client.redact(event.document, ["email", "phone", "account_number"])
    return decide_archive(event, redacted_pdf)
