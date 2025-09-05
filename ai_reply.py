"""
AI Reply pipeline (AI-only) implementing Nodes 1–9 from AIapi.txt via LangGraph.

Pipeline overview:
1) InputValidation: validate required fields and supported status
2) ContextEnrichment: stub enrichment (e.g., coerce budget to number)
3) ContentAnalysis: parse price/intent/tracking/links and safety checks
4) Decision: business rules → next status + dispatch.reason_code/detail
5) TemplateSelector: map reason_code to a static template
6) MessageGenerator: optional OpenAI JSON Schema message generation; fallback templates
7) Output: success envelope per spec
8) Error: unified error envelope per spec

Note: Status routing is performed inside the Decision node to keep the graph minimal.
This module exposes a single entrypoint function: ai_reply(request: dict) -> dict.
"""
from __future__ import annotations

import os
import re
import json
from datetime import datetime
from typing import Any, Dict, Optional
from typing_extensions import TypedDict, NotRequired, Literal

try:
    # Optional: OpenAI for structured output
    from openai import OpenAI
    _OPENAI_AVAILABLE = True
except Exception:
    OpenAI = None  # type: ignore
    _OPENAI_AVAILABLE = False

try:
    # LangGraph orchestrator
    from langgraph.graph import StateGraph, END
    _LANGGRAPH_AVAILABLE = True
except Exception:
    StateGraph = None  # type: ignore
    END = None  # type: ignore
    _LANGGRAPH_AVAILABLE = False


# -----------------------------
# State definition
# -----------------------------

class ReplyState(TypedDict, total=False):
    """Graph state exchanged between LangGraph nodes.

    Keys:
    - request: original input per AIapi.txt
    - status, delivery, payload: current working context
    - analysis: parsed signals from ContentAnalysis (price, intents, links, tracking)
    - decision: output of Decision node (status + dispatch)
    - parsed: structured fields to return (quote_price, tracking_no, draft_link, ...)
    - message: generated message (subject/body_text/body_html/channel/provider)
    - error: error envelope payload when encountered
    - model_meta: metadata for the model/runtime
    """
    request: Dict[str, Any]
    status: str
    delivery: Dict[str, Any]
    payload: Dict[str, Any]
    analysis: Dict[str, Any]
    decision: Dict[str, Any]
    parsed: Dict[str, Any]
    message: Dict[str, Any]
    error: Dict[str, Any]
    model_meta: Dict[str, Any]


# -----------------------------
# Helpers
# -----------------------------

ALLOWED_STATUSES = {
    "connecting",
    "negotiating",
    "sample_requesting",
    "shipment_awaiting",
    "sample_shipped",
    "sample_delivered",
    "draft_submitted",
    "post_pending",
    "posted",
    "end",
}


SENSITIVE_MARKERS = [
    "exclusive rights",
    "perpetual rights",
    "racial",
    "ethnic",
    "nudity",
    "hate speech",
    "赌博",
    "涉黄",
    "政治",
]


def _now_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


def _default_provider_for_channel(channel: str) -> str:
    if channel == "email":
        return "zoho_campaigns"
    if channel == "feishu":
        return "feishu_im"
    if channel == "whatsapp":
        return "whatsapp_cloud"
    return "zoho_campaigns"


def _extract_first(pattern: str, text: str, flags: int = re.IGNORECASE) -> Optional[str]:
    m = re.search(pattern, text or "", flags)
    return m.group(1) if m else None


def _parse_price(text: str) -> Dict[str, Any]:
    """Parse common price formats from free-form text.

    Supported examples:
    - "$350"
    - "350 USD"
    - "USD 350"
    Returns { quote_price: float, currency: "USD" } when found.
    """
    if not text:
        return {}
    # $350 or 350 USD or USD 350
    price = None
    currency = None
    m = re.search(r"\$\s*(\d+(?:\.\d+)?)", text)
    if m:
        price = float(m.group(1))
        currency = "USD"
    if price is None:
        m = re.search(r"(\d+(?:\.\d+)?)\s*(USD|usd)", text)
        if m:
            price = float(m.group(1))
            currency = "USD"
    if price is None:
        m = re.search(r"(USD|usd)\s*(\d+(?:\.\d+)?)", text)
        if m:
            price = float(m.group(2))
            currency = "USD"
    return {"quote_price": price, "currency": currency} if price is not None else {}


def _parse_tracking(text: str) -> Dict[str, Any]:
    """Parse rough tracking number patterns (UPS-like / USPS-like)."""
    if not text:
        return {}
    # Very rough patterns
    m = re.search(r"\b1Z[0-9A-Z]{16}\b", text)  # UPS-like
    if m:
        return {"tracking_no": m.group(0), "carrier": "UPS"}
    m = re.search(r"\b9\d{21}\b", text)  # USPS-like
    if m:
        return {"tracking_no": m.group(0), "carrier": "USPS"}
    m = re.search(r"\b[0-9]{12,14}\b", text)
    if m:
        return {"tracking_no": m.group(0)}
    return {}


def _parse_links(text: str) -> Dict[str, Any]:
    """Parse draft/video links and ads code heuristically from text."""
    if not text:
        return {}
    url = _extract_first(r"(https?://\S+)", text)
    if not url:
        return {}
    parsed: Dict[str, Any] = {}
    if "tiktok.com" in url:
        parsed["video_link"] = url
    elif "drive.google.com" in url or url.endswith(“.mp4”):
        parsed["draft_link"] = url
    else:
        # Heuristic: if it contains code-like token after 'code'
        if re.search(r"ads\s*code\s*[:=]\s*\w+", text, re.IGNORECASE):
            code = _extract_first(r"ads\s*code\s*[:=]\s*(\w+)", text, re.IGNORECASE)
            if code:
                parsed["ads_code"] = code
    return parsed


def _detect_intents(text: str) -> Dict[str, Any]:
    """Detect simple accept/decline intents from text."""
    if not text:
        return {"accept_intent": False, "decline_intent": False}
    t = text.lower()
    accept = any(k in t for k in ["accept", "sounds good", "agree", "okay for", "works for me"])
    decline = any(k in t for k in ["decline", "not interested", "no thanks", "cannot proceed"])
    return {"accept_intent": accept, "decline_intent": decline}


def _contains_sensitive(text: str) -> bool:
    if not text:
        return False
    t = text.lower()
    for m in SENSITIVE_MARKERS:
        if m.lower() in t:
            return True
    return False


def _history_count(payload: Dict[str, Any]) -> int:
    history = payload.get("history") or []
    return len(history)


def _safe_get(d: Dict[str, Any], path: str, default: Any = None) -> Any:
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def _llm_generate_message(reason_code: str, state: ReplyState) -> Optional[Dict[str, Any]]:
    if not (_OPENAI_AVAILABLE and os.getenv("OPENAI_API_KEY")):
        return None
    try:
        client = OpenAI()
        schema = {
            "name": "reply_message",
            "schema": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "subject": {"type": "string"},
                    "body_text": {"type": "string"},
                    "body_html": {"type": "string"},
                    "channel": {"type": "string", "enum": ["email", "feishu", "whatsapp", "feishu_group"]},
                    "provider": {"type": "string"},
                    "chat_id": {"type": "string"}
                },
                "required": ["subject", "body_text", "body_html", "channel", "provider"]
            },
            "strict": True
        }
        delivery = state.get("delivery", {})
        payload = state.get("payload", {})
        parsed = state.get("parsed", {})
        channel = delivery.get("channel") or "email"
        provider = delivery.get("provider") or _default_provider_for_channel(channel)
        sys_prompt = (
            "You are an assistant generating short, clear outreach messages."
            " Always output strictly following the given JSON schema."
        )
        usr_prompt = json.dumps({
            "reason_code": reason_code,
            "delivery": delivery,
            "payload": payload,
            "parsed": parsed
        })
        model = os.getenv("OPENAI_MODEL", "gpt-4o-2024-08-06")
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": usr_prompt},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": schema
            }
        )
        content = resp.choices[0].message.content or "{}"
        msg = json.loads(content)
        # Ensure channel/provider defaults
        msg.setdefault("channel", channel)
        msg.setdefault("provider", provider)
        if msg.get("channel") == "feishu" and delivery.get("chat_id"):
            msg.setdefault("chat_id", delivery.get("chat_id"))
        return msg
    except Exception:
        return None


# -----------------------------
# Templates
# -----------------------------

def _template_for(reason_code: str, state: ReplyState) -> Optional[Dict[str, Any]]:
    delivery = state.get("delivery", {})
    payload = state.get("payload", {})
    parsed = state.get("parsed", {})
    channel = delivery.get("channel") or "email"
    provider = delivery.get("provider") or _default_provider_for_channel(channel)

    if reason_code == "ASK_QUOTE":
        subject = "Collaboration opportunity with our brand"
        body_text = (
            "Hi, we'd love to explore a collaboration. Could you share your rate card or typical pricing?"
        )
        body_html = (
            "<p>Hi, we'd love to explore a collaboration.</p><p>Could you share your rate card or typical pricing?</p>"
        )
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": channel, "provider": provider}

    if reason_code == "COUNTER_OFFER":
        offer = _safe_get(state, "decision.counter_offer", None)
        if offer is None:
            offer = _safe_get(payload, "brand.budget_max", None)
        subject = "Re: Collaboration proposal"
        if offer is not None:
            body_text = f"Hi, thanks for the quote. Based on our budget, we can proceed at {offer} USD for one TikTok video. If that works, we can move forward immediately."
            body_html = f"<p>Hi, thanks for the quote. Based on our budget, we can proceed at <b>{offer} USD</b> for one TikTok video. If that works, we can move forward immediately.</p>"
        else:
            body_text = "Hi, thanks for the quote. Could you consider a lower rate aligned with our budget?"
            body_html = "<p>Hi, thanks for the quote. Could you consider a lower rate aligned with our budget?</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": channel, "provider": provider}

    if reason_code == "NEGOTIATION_ACCEPT":
        subject = "Confirm the contract"
        price = parsed.get("quote_price") or _safe_get(payload, "pricing_rule.quote_price")
        price_str = f" at {price} USD" if price else ""
        body_text = f"Hi, thanks for the quote. Based on our budget, we can proceed{price_str}. If that works, we can move forward immediately."
        body_html = f"<p>Hi, thanks for the quote. Based on our budget, we can proceed{price_str}.</p><p>If that works, we can move forward immediately.</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": channel, "provider": provider}

    if reason_code == "SAMPLE_INVITE":
        link = _safe_get(payload, "tap.link") or "#"
        subject = "Sample request invitation"
        body_text = f"Hi, please click the link below to request your product sample: {link}"
        body_html = f"<p>Hi, please click the link below to request your product sample:</p><a href='{link}'>Request Sample</a>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": channel, "provider": provider}

    if reason_code == "CONTACT_REQUEST":
        subject = "Ask for your shipping address"
        body_text = "Hi, could you please share your shipping address so we can arrange delivery?"
        body_html = "<p>Hi, could you please share your shipping address so we can arrange delivery?</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": channel, "provider": provider}

    if reason_code == "BRAND_PING":
        subject = ""
        body_text = "Please prepare shipment / validate Brief for the creator."
        body_html = ""
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "feishu", "provider": _default_provider_for_channel("feishu"), "chat_id": delivery.get("chat_id")}

    if reason_code == "SHIPMENT_UPDATE":
        subject = "Shipment update"
        tracking = parsed.get("tracking_no") or _safe_get(state, "payload.logistics.tracking_no")
        carrier = parsed.get("carrier") or _safe_get(state, "payload.logistics.carrier")
        eta = _safe_get(state, "payload.logistics.eta")
        body_text = f"Hi, your product sample has been shipped via {carrier or 'carrier'}. Tracking No: {tracking or 'TBD'}. Estimated delivery: {eta or 'TBD'}."
        body_html = f"<p>Hi, your product sample has been shipped via {carrier or 'carrier'}.</p><p>Tracking No: {tracking or 'TBD'}<br/>Estimated delivery: {eta or 'TBD'}</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    if reason_code in {"DRAFT_REMINDER_D1", "DRAFT_REMINDER_D3", "DRAFT_REMINDER_D7"}:
        day = {"DRAFT_REMINDER_D1": 1, "DRAFT_REMINDER_D3": 3, "DRAFT_REMINDER_D7": 7}[reason_code]
        subject = "Reminder: Please submit your draft"
        body_text = f"Hi, it's been {day} day(s) since delivery. Please remember to submit your draft as soon as possible."
        body_html = f"<p>Hi, it's been {day} day(s) since delivery. Please remember to submit your draft as soon as possible.</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    if reason_code == "MERCHANT_FEEDBACK_REVISION":
        fb = _safe_get(state, "decision.merchant_feedback") or "Please revise per comments."
        subject = "Revision Required: Please Update Your Draft"
        body_text = f"Hi, the merchant requested changes: {fb}"
        body_html = f"<p>Hi, the merchant requested changes:</p><p><b>{fb}</b></p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    if reason_code == "MERCHANT_REVIEW_APPROVED":
        subject = "Draft Approved - Proceed to Posting"
        body_text = "Hi, your draft has been approved by the merchant. Please proceed with posting according to the schedule."
        body_html = "<p>Hi, your draft has been <b>approved</b> by the merchant. Please proceed with posting according to the schedule.</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    if reason_code == "POST_READY":
        deadline = _safe_get(state, "payload.posted_info.deadline") or "TBD"
        subject = "Ready to publish your content"
        body_text = f"Hi, your draft has been approved. Please post by {deadline} using the caption and hashtags provided, and share the video link along with the Ads Code."
        body_html = f"<p>Hi, your draft has been approved. Please post by <b>{deadline}</b> using the caption and hashtags provided, and share the video link along with the Ads Code.</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    if reason_code == "POST_INFO_REMINDER":
        deadline = _safe_get(state, "payload.posted_info.deadline") or "TBD"
        subject = "Reminder: Please publish your content"
        body_text = f"Hi, this is a friendly reminder to publish your video by {deadline} and share the link and Ads Code with us."
        body_html = f"<p>Hi, this is a friendly reminder to publish your video by <b>{deadline}</b> and share the link and Ads Code with us.</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    if reason_code == "MERCHANT_NOTIFY_PUBLISHED":
        subject = ""
        body_text = "The creator has published the campaign content. Video link and Ads Code have been recorded in the system."
        body_html = ""
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "feishu", "provider": _default_provider_for_channel("feishu"), "chat_id": state.get("delivery", {}).get("chat_id")}

    if reason_code == "SHIPMENT_NOTIFY_CREATOR":
        subject = "Your sample has been shipped"
        tracking = parsed.get("tracking_no") or _safe_get(state, "payload.logistics.tracking_no")
        eta = _safe_get(state, "payload.logistics.eta")
        body_text = f"Hi, your product sample has been shipped. Tracking No: {tracking or 'TBD'}. Estimated delivery: {eta or 'TBD'}."
        body_html = f"<p>Hi, your product sample has been shipped.</p><p>Tracking No: {tracking or 'TBD'}<br/>Estimated delivery: {eta or 'TBD'}</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    if reason_code in {"PUBLISH_CAPTURE", "DRAFT_RECEIVED", "PARSE"}:
        # Parsing/ack stages may not require outward-facing message from AI here.
        return None

    if reason_code == "CLOSE_THANKS":
        subject = "Thanks for your collaboration"
        body_text = "Thanks for collaborating with us! Looking forward to future opportunities."
        body_html = "<p>Thanks for collaborating with us! Looking forward to future opportunities.</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    if reason_code == "DECLINE":
        subject = "Re: Collaboration proposal"
        body_text = "Understood. Thanks for your time. We'll keep you posted on future opportunities."
        body_html = "<p>Understood. Thanks for your time. We'll keep you posted on future opportunities.</p>"
        return {"subject": subject, "body_text": body_text, "body_html": body_html, "channel": "email", "provider": _default_provider_for_channel("email")}

    return None


# -----------------------------
# Nodes (1-9 per AIapi.txt)
# -----------------------------

def node_input_validation(state: ReplyState) -> ReplyState:
    """Node 1: InputValidation.

    - Validate required top-level fields and delivery.channel
    - Ensure status is supported by current pipeline
    - On failure, set state.error (INVALID_INPUT/UNSUPPORTED_STATUS)
    """
    req = state.get("request", {})
    ticket_id = req.get("ticket_id")
    campaignkey = req.get("campaignkey")
    creator_id = req.get("creator_id")
    status = req.get("status")
    delivery = req.get("delivery", {}) or {}
    payload = req.get("payload", {}) or {}

    if not campaignkey or not creator_id or not status:
        state["error"] = {"ticket_id": ticket_id, "code": "INVALID_INPUT", "message": "Missing required fields: campaignkey/creator_id/status"}
        return state
    if status not in ALLOWED_STATUSES:
        state["error"] = {"ticket_id": ticket_id, "code": "UNSUPPORTED_STATUS", "message": f"Unsupported status: {status}"}
        return state
    if not delivery or not delivery.get("channel"):
        state["error"] = {"ticket_id": ticket_id, "code": "INVALID_INPUT", "message": "Missing delivery.channel"}
        return state

    state["status"] = status
    state["delivery"] = delivery
    state["payload"] = payload
    return state


def node_context_enrichment(state: ReplyState) -> ReplyState:
    """Node 2: ContextEnrichment.

    Stub enrichment/coercion. If brand.budget_max is a numeric string, coerce to float.
    """
    # Stub: keep as-is, but ensure dict presence
    payload = state.get("payload", {}) or {}
    brand = payload.get("brand") or {}
    if "budget_max" in brand:
        try:
            # Coerce to number when possible
            if isinstance(brand["budget_max"], str) and brand["budget_max"].strip() != "":
                brand["budget_max"] = float(brand["budget_max"])  # type: ignore
        except Exception:
            pass
    payload["brand"] = brand
    state["payload"] = payload
    return state


def node_content_analysis(state: ReplyState) -> ReplyState:
    """Node 4: ContentAnalysis.

    - Parse price/intent/tracking/links from payload.text
    - Safety checks: sensitive markers, negotiation turn limit, >40% budget guard
    - On tripwire, set state.error = HUMAN_REVIEW_REQUIRED
    """
    payload = state.get("payload", {})
    text = (payload.get("text") or "").strip()
    analysis: Dict[str, Any] = {}

    price_info = _parse_price(text)
    analysis.update(price_info)
    analysis.update(_detect_intents(text))
    analysis.update(_parse_tracking(text))
    analysis.update(_parse_links(text))

    # Safety checks
    if _contains_sensitive(text):
        state["error"] = {"ticket_id": state.get("request", {}).get("ticket_id"), "code": "HUMAN_REVIEW_REQUIRED", "message": "Sensitive content detected"}
        return state

    # Negotiation fatigue
    if state.get("status") == "negotiating" and _history_count(payload) > 5:
        state["error"] = {"ticket_id": state.get("request", {}).get("ticket_id"), "code": "HUMAN_REVIEW_REQUIRED", "message": "Negotiation exceeded turn threshold"}
        return state

    # Over budget 40% guard
    budget = _safe_get(payload, "brand.budget_max")
    quote = analysis.get("quote_price")
    if budget is not None and quote is not None:
        try:
            if float(quote) > float(budget) * 1.4:
                state["error"] = {"ticket_id": state.get("request", {}).get("ticket_id"), "code": "HUMAN_REVIEW_REQUIRED", "message": ">40% over budget"}
                return state
        except Exception:
            pass

    state["analysis"] = analysis
    # Also expose as parsed baseline
    state["parsed"] = {**(state.get("parsed") or {}), **analysis}
    return state


def node_decision(state: ReplyState) -> ReplyState:
    """Node 5: Decision.

    Apply business rules across statuses to produce next status and dispatch.reason_code.
    Covers connecting, negotiating, sample_requesting, shipment_awaiting, sample_shipped,
    sample_delivered, draft_submitted, post_pending, posted, end.
    """
    status = state.get("status")
    payload = state.get("payload", {})
    analysis = state.get("analysis", {})
    decision: Dict[str, Any] = {}

    def set_decision(new_status: str, code: str, detail: str) -> None:
        decision["status"] = new_status
        decision["dispatch"] = {"reason_code": code, "reason_detail": detail}

    # Apply explicit pricing_rule when provided
    pr = payload.get("pricing_rule") or {}

    if status == "connecting":
        # Initial outreach or accept intent
        if analysis.get("accept_intent"):
            set_decision("connecting", "NEGOTIATION_ACCEPT", "Offer accepted. Proceed to confirm details.")
        else:
            set_decision("connecting", "ASK_QUOTE", "Initial outreach email sent to ask for interest and rate.")

    elif status == "negotiating":
        quote = analysis.get("quote_price")
        budget = _safe_get(payload, "brand.budget_max")
        if analysis.get("decline_intent"):
            set_decision("end", "DECLINE", "Creator declined collaboration.")
        elif analysis.get("accept_intent") or (quote is not None and budget is not None and float(quote) <= float(budget)):
            state["parsed"] = {**state.get("parsed", {}), **({"quote_price": quote} if quote is not None else {})}
            set_decision("sample_requesting", "NEGOTIATION_ACCEPT", "Offer accepted. Move to sample requesting; backend to fetch TAP link.")
        elif quote is not None and budget is not None and float(quote) > float(budget):
            state["parsed"] = {**state.get("parsed", {}), **{"quote_price": quote}}
            decision["counter_offer"] = budget
            set_decision("negotiating", "COUNTER_OFFER", f"Creator quoted {quote}; proposing {budget} as counter per backend rule.")
        elif quote is not None:
            state["parsed"] = {**state.get("parsed", {}), **{"quote_price": quote}}
            set_decision("negotiating", "PARSE", "Extracted quote price from creator reply.")
        else:
            set_decision("negotiating", "CLARIFY", "Requesting clarification on pricing.")

    elif status == "sample_requesting":
        creator_state = _safe_get(payload, "creator.state")
        tap_link = _safe_get(payload, "tap.link")
        if creator_state and creator_state.lower() in {"us", "u.s.", "u.s", "united states", "u.s.a.", "usa"}:
            if not tap_link:
                state["error"] = {"ticket_id": state.get("request", {}).get("ticket_id"), "code": "TAB_FAILED", "message": "Missing TAP link. Cannot send sample invitation."}
                return state
            set_decision("sample_requesting", "SAMPLE_INVITE", "Sent TAP link to creator for sample request.")
        else:
            set_decision("sample_requesting", "CONTACT_REQUEST", "requested non-us.creator shipping address.")

    elif status == "shipment_awaiting":
        tap_status = _safe_get(payload, "tap.tap_status")
        if str(tap_status).lower() == "approved":
            set_decision("shipment_awaiting", "BRAND_PING", "TAP application approved, notified brand Feishu group to prepare shipment.")
        else:
            set_decision("shipment_awaiting", "CONTACT_REQUEST", "requested non-us.creator shipping address.")

    elif status == "sample_shipped":
        substep = _safe_get(state, "delivery.substep")
        if substep == "tracking.parse":
            if state.get("parsed", {}).get("tracking_no") or _safe_get(payload, "logistics.tracking_no"):
                set_decision("sample_shipped", "PARSE", "Extracted tracking number from merchant reply.")
            else:
                state["error"] = {"ticket_id": state.get("request", {}).get("ticket_id"), "code": "SHIPPING_STATUS_FAILED", "message": "Failed to parse tracking number from merchant reply."}
                return state
        elif substep == "brief.remind":
            set_decision("sample_shipped", "BRAND_PING", "Reminded brand in Feishu group to validate Brief.")
        elif substep == "notify_creator":
            set_decision("sample_shipped", "SHIPMENT_NOTIFY_CREATOR", "Notified creator about shipment and ETA.")
        else:
            # Default shipment update to creator
            set_decision("sample_shipped", "SHIPMENT_UPDATE", "Informed creator of shipment and ETA.")

    elif status == "sample_delivered":
        substep = _safe_get(state, "delivery.substep")
        if substep in {"reminder.d1", "reminder.d3", "reminder.d7"}:
            mapping = {"reminder.d1": "DRAFT_REMINDER_D1", "reminder.d3": "DRAFT_REMINDER_D3", "reminder.d7": "DRAFT_REMINDER_D7"}
            set_decision("sample_delivered", mapping[substep], f"{substep.split('.')[-1].upper()} reminder to submit draft.")
        else:
            # Ask if received or parse draft link
            if analysis.get("draft_link"):
                state["parsed"] = {**state.get("parsed", {}), **{"draft_link": analysis["draft_link"]}}
                set_decision("draft_submitted", "PARSE", "Extracted draft link from creator reply.")
            else:
                set_decision("sample_delivered", "DELIVERY_CONFIRM_CHECK", "Confirm if creator received the sample.")

    elif status == "draft_submitted":
        substep = _safe_get(state, "delivery.substep")
        if substep == "creator_message":
            if analysis.get("draft_link"):
                state["parsed"] = {**state.get("parsed", {}), **{"draft_link": analysis["draft_link"], "caption": analysis.get("caption")}}
                set_decision("draft_submitted", "DRAFT_RECEIVED", "Creator submitted draft with link.")
            else:
                set_decision("draft_submitted", "CLARIFY", "Ask creator to provide draft link.")
        elif substep == "merchant_message":
            # Very simple rule: contains 'approve'
            text = (payload.get("text") or "").lower()
            if "approve" in text or "approved" in text:
                set_decision("draft_approved", "MERCHANT_REVIEW_APPROVED", "Merchant approved the draft, notifying creator to proceed to posting.")
            else:
                fb = text or "Please shorten the video and add #NewArrival."
                decision["merchant_feedback"] = fb
                set_decision("draft_submitted", "MERCHANT_FEEDBACK_REVISION", "Merchant requested changes, notifying creator.")
        else:
            set_decision("draft_submitted", "CLARIFY", "Awaiting draft review updates.")

    elif status == "post_pending":
        substep = _safe_get(state, "delivery.substep")
        if substep == "post.remind_brand":
            set_decision("post_pending", "BRAND_PING", "Reminded brand to fill in caption/hashtag before creator can post.")
        elif substep in {"post.notify_creator", "post.notify_creato"}:
            set_decision("post_pending", "POST_READY", "Notified creator with posting deadline and required caption/hashtags.")
        else:
            set_decision("post_pending", "CLARIFY", "Awaiting posting details.")

    elif status == "posted":
        text = (payload.get("text") or "")
        if analysis.get("video_link") or analysis.get("ads_code"):
            # Capture publish information
            state["parsed"] = {**state.get("parsed", {}), **{k: v for k, v in analysis.items() if k in {"video_link", "ads_code"}}}
            set_decision("posted", "PUBLISH_CAPTURE", "Extracted video link and Ads Code from creator reply.")
        else:
            substep = _safe_get(state, "delivery.substep")
            if substep == "merchant_notify":
                set_decision("posted", "MERCHANT_NOTIFY_PUBLISHED", "Notified merchant that the creator has published the campaign content.")
            else:
                set_decision("post_pending", "POST_INFO_REMINDER", "Reminded creator to upload ads code and video link.")

    elif status == "end":
        set_decision("end", "CLOSE_THANKS", "Closing with thanks.")

    else:
        state["error"] = {"ticket_id": state.get("request", {}).get("ticket_id"), "code": "UNSUPPORTED_STATUS", "message": f"Unsupported status: {status}"}
        return state

    state["decision"] = decision
    # Status transition
    if decision.get("status"):
        state["status"] = decision["status"]
    # Carry parsed fields forward
    state["parsed"] = state.get("parsed", {})
    return state


def node_template_selector(state: ReplyState) -> ReplyState:
    """Node 6: TemplateSelector.

    Map decision.dispatch.reason_code to a static template when applicable.
    """
    decision = state.get("decision", {})
    rc = _safe_get(state, "decision.dispatch.reason_code")
    if rc:
        templ = _template_for(rc, state)
        if templ:
            state["message"] = templ
    return state


def node_message_generator(state: ReplyState) -> ReplyState:
    """Node 7: MessageGenerator.

    If OpenAI is configured, generate via JSON Schema; otherwise, use templates.
    Ensures channel/provider defaults and chat_id for Feishu.
    """
    decision = state.get("decision", {})
    rc = _safe_get(state, "decision.dispatch.reason_code")
    # If already templated, optionally enhance with LLM. Otherwise attempt LLM first.
    msg = state.get("message")
    llm_msg = _llm_generate_message(rc, state) if rc else None
    final_msg = llm_msg or msg
    if final_msg:
        # Ensure channel/provider defaults
        channel = final_msg.get("channel") or _default_provider_for_channel("email")
        provider = final_msg.get("provider") or _default_provider_for_channel(channel)
        final_msg["channel"] = channel
        final_msg["provider"] = provider
        # Fill chat_id when needed
        if channel == "feishu" and not final_msg.get("chat_id"):
            chat_id = _safe_get(state, "delivery.chat_id")
            if chat_id:
                final_msg["chat_id"] = chat_id
        state["message"] = final_msg
    return state


def node_output(state: ReplyState) -> ReplyState:
    """Node 8: Output.

    Build success envelope with optional parsed/message and model_meta.
    """
    req = state.get("request", {})
    data: Dict[str, Any] = {
        "ticket_id": req.get("ticket_id"),
        "campaignkey": req.get("campaignkey"),
        "creator_id": req.get("creator_id"),
        "status": state.get("status"),
        "dispatch": _safe_get(state, "decision.dispatch"),
        "model_meta": {"ver": f"langgraph:v0.3+{'llm' if (_OPENAI_AVAILABLE and os.getenv('OPENAI_API_KEY')) else 'rule'}", "ts": _now_iso()},
    }
    if state.get("parsed"):
        data["parsed"] = state.get("parsed")
    if state.get("message"):
        data["message"] = state.get("message")
    state["__result__"] = {"ok": True, "data": data}
    return state


def node_error(state: ReplyState) -> ReplyState:
    """Node 9: Error.

    Build unified error envelope with ticket_id, code, message.
    """
    req = state.get("request", {})
    err = state.get("error") or {}
    if "ticket_id" not in err:
        err["ticket_id"] = req.get("ticket_id")
    state["__result__"] = {"ok": False, "error": err}
    return state


# -----------------------------
# Graph assembly
# -----------------------------

def _build_graph():
    if not _LANGGRAPH_AVAILABLE:
        raise RuntimeError("langgraph is required to run the AI pipeline")
    graph = StateGraph(ReplyState)
    graph.add_node("validate", node_input_validation)
    graph.add_node("enrich", node_context_enrichment)
    graph.add_node("analyze", node_content_analysis)
    graph.add_node("decide", node_decision)
    graph.add_node("template", node_template_selector)
    graph.add_node("generate", node_message_generator)
    graph.add_node("output", node_output)
    graph.add_node("error", node_error)

    graph.set_entry_point("validate")

    def _route_after_validate(state: ReplyState) -> str:
        return "error" if state.get("error") else "enrich"

    def _route_after_analyze(state: ReplyState) -> str:
        return "error" if state.get("error") else "decide"

    def _route_after_decide(state: ReplyState) -> str:
        return "error" if state.get("error") else "template"

    graph.add_conditional_edges("validate", _route_after_validate, {"enrich": "enrich", "error": "error"})
    graph.add_edge("enrich", "analyze")
    graph.add_conditional_edges("analyze", _route_after_analyze, {"decide": "decide", "error": "error"})
    graph.add_conditional_edges("decide", _route_after_decide, {"template": "template", "error": "error"})
    graph.add_edge("template", "generate")
    graph.add_edge("generate", "output")
    graph.add_edge("error", END)
    graph.add_edge("output", END)

    return graph.compile()


_APP = None


def ai_reply(request: Dict[str, Any]) -> Dict[str, Any]:
    """AI-only entrypoint. Implements nodes 1-9 from AIapi.txt using LangGraph.

    Parameters
    ----------
    request : dict
        The request body per AIapi.txt (ticket_id, campaignkey, creator_id, status, delivery, payload, ...)

    Returns
    -------
    dict
        Response envelope: { ok: true, data: {...} } or { ok: false, error: {...} }
    """
    global _APP
    if _APP is None:
        _APP = _build_graph()

    init_state: ReplyState = {"request": request}
    try:
        final_state: ReplyState = _APP.invoke(init_state)  # type: ignore
    except Exception as e:
        return {"ok": False, "error": {"ticket_id": request.get("ticket_id"), "code": "INTERNAL_ERROR", "message": str(e)}}

    result = final_state.get("__result__")
    if isinstance(result, dict):
        return result
    return {"ok": False, "error": {"ticket_id": request.get("ticket_id"), "code": "INTERNAL_ERROR", "message": "Unknown pipeline result"}}


if __name__ == "__main__":
    # Simple local smoke test
    sample_req = {
        "ticket_id": "t_555",
        "campaignkey": "c_123",
        "creator_id": "cr_001",
        "status": "negotiating",
        "delivery": {"channel": "email"},
        "payload": {
            "text": "My rate is 350 USD for one TikTok video.",
            "brand": {"brand_id": "b_1", "budget_max": 300},
            "history": [{"content": "h1"}],
        },
    }
    print(json.dumps(ai_reply(sample_req), ensure_ascii=False, indent=2))


