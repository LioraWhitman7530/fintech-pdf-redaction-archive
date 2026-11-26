from src.redact_service import PaymentEvent, decide_archive


def test_payment_with_pii_waits_for_redaction_before_archiving() -> None:
    event = PaymentEvent("pay_123", "receipt.pdf", True, "low")

    pending = decide_archive(event, None)
    cleared = decide_archive(event, "redacted-receipt.pdf")

    assert pending.status == "hold"
    assert pending.reason == "redaction_required"
    assert cleared.status == "archive"

