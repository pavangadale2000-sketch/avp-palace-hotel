from flask import Blueprint, jsonify, request, session, url_for

from config import Config
from services.concierge_service import chat_with_concierge, is_concierge_configured

concierge_bp = Blueprint("concierge", __name__, url_prefix="/guest/concierge")

MAX_MESSAGE_LENGTH = 1000


def _build_room_booking_url(room):
    """Builds the guest portal reservation URL (or login redirect if unauthenticated)."""
    book_url = url_for(
        "guest_portal.book_room",
        room_id=room["room_id"],
        check_in=room["check_in"],
        check_out=room["check_out"],
        guests_count=room["guests_count"],
    )
    if session.get("guest_customer_id"):
        return book_url
    return url_for("guest_portal.login", next=book_url)


@concierge_bp.route("/status", methods=["GET"])
def status():
    return jsonify(
        {
            "configured": is_concierge_configured(),
            "model": Config.GEMINI_MODEL,
        }
    )


@concierge_bp.route("/chat", methods=["POST"])
def chat():
    payload = request.get_json(silent=True) or {}
    message = (payload.get("message") or "").strip()

    if not message:
        return jsonify({"ok": False, "error": "Please enter a message."}), 400

    if len(message) > MAX_MESSAGE_LENGTH:
        return (
            jsonify(
                {
                    "ok": False,
                    "error": f"Message is too long (maximum {MAX_MESSAGE_LENGTH} characters).",
                }
            ),
            400,
        )

    previous_id = session.get("concierge_interaction_id")
    result = chat_with_concierge(message, previous_interaction_id=previous_id)

    if result.get("ok") and result.get("interaction_id"):
        session["concierge_interaction_id"] = result["interaction_id"]

    rooms_with_urls = []
    for room in result.get("rooms") or []:
        room_copy = dict(room)
        room_copy["booking_url"] = _build_room_booking_url(room_copy)
        rooms_with_urls.append(room_copy)

    response_body = {
        "ok": result["ok"],
        "configured": result["configured"],
        "reply": result["reply"],
        "rooms": rooms_with_urls,
        "error": result.get("error"),
    }

    if result["ok"]:
        return jsonify(response_body), 200
    if not result["configured"]:
        return jsonify(response_body), 503
    return jsonify(response_body), 502


@concierge_bp.route("/reset", methods=["POST"])
def reset():
    session.pop("concierge_interaction_id", None)
    return jsonify({"status": "ok"}), 200
