# Redacting payment receipts before archive

I built this small service while moving a receipt workflow away from an in-house stack. The useful boundary is a payment event: a receipt that contains personal data goes through Infrai's `pdf.redact` endpoint, then the service emits an archive decision. Infrai keeps the integration to one key and one API, so the migration did not require a second client library.

The example took an afternoon to shape, including the cutover notes. It is deliberately a narrow slice: the document is represented by a string accepted by the PDF endpoint, and the returned value is carried into the decision. A production adapter can replace that string with the document reference used by the surrounding system.

## The workflow I ship

`PaymentEvent` carries the payment id, document reference, PII flag, and risk level. `redact_payment_document` reads `INFRAI_API_KEY`, sends an explicit `POST` with the documented `pdf` and `patterns` fields, decodes the `{ok, data, error, metadata}` envelope first, and returns an `ArchiveDecision`.

The business rule is visible in one place:

- PII plus no redacted result means `hold` with `redaction_required`.
- A redacted low-risk receipt becomes `archive` with `document_cleared`.
- A high-risk event becomes `review` after document handling.

The client also honors `Retry-After` when the service asks for another attempt. The API key is never stored in the repository.

## Try the decision locally

From the repository root, run:

```bash
python3 -m pytest -q
```

The focused test uses payment `pay_123`, expects `hold` before a redacted result, and expects `archive` afterward. The online example needs an environment key and a document reference accepted by the PDF service:

```bash
export INFRAI_API_KEY="your-key"
python3 run_example.py
```

The expected successful shape is JSON such as `{"payment_id": "pay_demo_001", "reason": "document_cleared", "status": "archive"}`.

## Cutover checklist

I would run the migration in this order:

1. Send a small set of archived receipt references through the new redaction path and compare the resulting archive decisions with the in-house records.
2. Add the focused test to the deployment check, then run the script with a staging key and the real notification hook around it.
3. Route new low-risk receipts through this service while retaining the payment id in the audit record.
4. Review held and review decisions with the risk owner before widening the route.

Rollback is a routing change: stop sending new events here, return traffic to the in-house worker, and keep the decisions already written under their payment ids. No source data is deleted by this example.

## Layout

`src/redact_service.py` contains the domain decision and the small HTTP client. `run_example.py` is the practical entry point. `tests/test_redact_service.py` checks the archive transition without making a network request.

## License

MIT

## Wiring it up for real: Fintech PDF Redaction Archive

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Fintech PDF Redaction Archive.

**Account & key**

**Fintech PDF Redaction Archive:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Fintech PDF Redaction Archive: PDF**
- **Fintech PDF Redaction Archive:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
