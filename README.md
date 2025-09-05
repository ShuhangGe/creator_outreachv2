## Overview

AI-only implementation of the Conversation Agent Reply pipeline described in `AIapi.txt` / `达人建联方案.txt`.

- Single entrypoint function: `ai_reply(request: dict) -> dict`
- Orchestrated with LangGraph, implementing Nodes 1–9 exactly as defined:
  1) Input Node (validation)
  2) Context Enrichment Node (stubbed; no DB calls)
  3) Status Router Node (behavior embedded in Decision Node)
  4) Content Analysis Node (parse price/intent/tracking/links; safety checks)
  5) Decision Node (business rules → next status + dispatch)
  6) Template Selector Node (map reason_code → template)
  7) Message Generator Node (optional OpenAI JSON Schema; fallback templates)
  8) Output Node (success envelope)
  9) Error Node (error envelope)

- Optional OpenAI JSON Schema structured output for message generation (strict). If `OPENAI_API_KEY` is not set, deterministic templates are used.


## Install

- Python 3.10+
- Install deps:

```bash
pip install -r requirements.txt
```


## Configure (optional)

- To enable LLM-generated messages with strict JSON Schema:

```bash
export OPENAI_API_KEY=sk-...
# optional; defaults to gpt-4o-2024-08-06
export OPENAI_MODEL=gpt-4o-2024-08-06
```


## Usage

Call the function directly; no web server or DB required.

```python
from ai_reply import ai_reply

request = {
  "ticket_id": "t_555",
  "campaignkey": "c_123",
  "creator_id": "cr_001",
  "status": "negotiating",
  "delivery": {"channel": "email"},
  "payload": {
    "text": "My rate is 350 USD for one TikTok video.",
    "brand": {"brand_id": "b1", "budget_max": 300},
    "history": [{"content": "previous"}]
  }
}

response = ai_reply(request)
print(response)  # { ok: true, data: { ... } } or { ok: false, error: { ... } }
```

Quick smoke test from terminal:

```bash
python ai_reply.py
```


## Supported statuses and flows

- connecting → first outreach (ASK_QUOTE) or accept intent (NEGOTIATION_ACCEPT)
- negotiating → parse/accept/counter/decline; >5 turns → HUMAN_REVIEW_REQUIRED
- sample_requesting → TAP link (US) or ask address (non-US)
- shipment_awaiting → TAP approved → BRAND_PING; else CONTACT_REQUEST
- sample_shipped → tracking.parse / brief.remind / notify_creator / shipment update
- sample_delivered → delivery confirm or D1/D3/D7 reminders; parse draft
- draft_submitted → merchant approve/revise
- post_pending → remind brand / notify creator
- posted → parse video link & ads code, remind if missing, merchant notify
- end → close thanks


## Reason codes (selection)

- ASK_QUOTE, PARSE, COUNTER_OFFER, NEGOTIATION_ACCEPT, DECLINE
- SAMPLE_INVITE, CONTACT_REQUEST
- BRAND_PING, SHIPMENT_UPDATE, SHIPMENT_NOTIFY_CREATOR
- DELIVERY_CONFIRM_CHECK, DRAFT_REMINDER_D1/D3/D7, DRAFT_RECEIVED
- MERCHANT_FEEDBACK_REVISION, MERCHANT_REVIEW_APPROVED
- POST_READY, POST_INFO_REMINDER, MERCHANT_NOTIFY_PUBLISHED
- PUBLISH_CAPTURE, CLOSE_THANKS, CLARIFY


## Error codes

- INVALID_INPUT: missing required fields or delivery.channel
- UNSUPPORTED_STATUS: status not in enum
- HUMAN_REVIEW_REQUIRED: sensitive content, >40% over budget, too many negotiation turns
- TAP_FAILED: missing/invalid TAP link when required
- SHIPPING_STATUS_FAILED: tracking info cannot be parsed
- GENERATION_FAILED: LLM generation failed (only if LLM enabled)
- INTERNAL_ERROR: uncaught exception fallback


## Implementation details

- File `ai_reply.py` contains the entire LangGraph pipeline. Status routing is applied inside the Decision Node for simplicity.
- Templates are minimal and safe; when OpenAI is enabled, messages are generated with `response_format = { type: "json_schema" }` (strict), then defaulted with channel/provider.
- No external API calls or database usage in this module.


## Extending

- Add or refine templates in `_template_for`.
- Adjust parsing heuristics in `_parse_price`, `_parse_tracking`, `_parse_links`.
- Extend decision rules in `node_decision` to reflect new business policies.


