"""
AI Hotel Concierge Service for AVP PALACE HOTEL MANAGEMENT SYSTEM.
Powered by the Gemini Interactions API (google-genai) with live MySQL tool calling
for real-time room availability, room tiers, dining menu, and hotel information.
"""

from datetime import date, datetime, timedelta
import json
import logging
import os

from config import Config
from database.db import get_db_connection
from services.booking_service import calculate_stay_nights, get_available_rooms

try:
    from google import genai
except ImportError:  # pragma: no cover - handled gracefully when SDK isn't installed
    genai = None

logger = logging.getLogger("avp_palace")

MAX_TOOL_ROUNDS = 5

CONCIERGE_TOOLS = [
    {
        "type": "function",
        "name": "search_available_rooms",
        "description": (
            "Searches AVP Palace's live inventory for rooms available between check_in_date "
            "and check_out_date for the given guest count and optional room category."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "check_in_date": {
                    "type": "string",
                    "description": "Arrival date in YYYY-MM-DD format.",
                },
                "check_out_date": {
                    "type": "string",
                    "description": "Departure date in YYYY-MM-DD format (must be after check_in_date).",
                },
                "guests_count": {
                    "type": "integer",
                    "description": "Minimum guest capacity required (defaults to 1).",
                },
                "room_type": {
                    "type": "string",
                    "description": (
                        "Optional room category filter such as Standard, Deluxe, "
                        "Super Deluxe, Suite, or Family Room."
                    ),
                },
            },
            "required": ["check_in_date", "check_out_date"],
        },
    },
    {
        "type": "function",
        "name": "get_room_categories",
        "description": (
            "Lists all room categories at AVP Palace with base nightly rates in INR, "
            "maximum guest capacity, and descriptions."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "type": "function",
        "name": "get_dining_menu",
        "description": (
            "Fetches currently available dishes and beverages from AVP Palace's dining "
            "and 24/7 room service menu, optionally filtered by category name."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "description": "Optional menu category filter (e.g., Starters, Main Course, Beverages).",
                },
            },
        },
    },
    {
        "type": "function",
        "name": "get_hotel_info",
        "description": (
            "Returns AVP Palace hotel address, contact details, currency, timezone, "
            "and standard hospitality policies."
        ),
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
]


def _get_api_key():
    """Returns the configured Gemini API key from Config or environment."""
    return (Config.GEMINI_API_KEY or os.getenv("GEMINI_API_KEY", "")).strip()


def is_concierge_configured():
    """Returns True when the google-genai SDK and GEMINI_API_KEY are both available."""
    return genai is not None and bool(_get_api_key())


def _build_system_instruction():
    """Builds a grounded, date-aware system instruction for the hotel concierge."""
    today = date.today()
    tomorrow = today + timedelta(days=1)
    return (
        f"You are the warm, refined AI Concierge for {Config.HOTEL_NAME} "
        f"({Config.HOTEL_SUBTITLE}) located at {Config.HOTEL_ADDRESS}. "
        f"Today's date is {today.isoformat()} (tomorrow is {tomorrow.isoformat()}). "
        f"All prices are in {Config.HOTEL_CURRENCY} (INR).\n\n"
        "Guidelines:\n"
        "1. Always use the provided tools to check live room availability, room categories, "
        "dining menu items, and hotel details before stating prices or availability.\n"
        "2. Never invent room numbers, prices, availability, or menu items.\n"
        "3. When a guest asks about staying without giving exact dates, either ask for "
        "dates or explain you can check availability once they share check-in/check-out dates "
        "(and offer room categories/base rates via get_room_categories in the meantime).\n"
        "4. Keep responses concise, courteous, and easy to scan with bullet points."
    )


def _resolve_room_type_id(room_type_name):
    """Looks up a room_type_id by case-insensitive name match; returns None if not found."""
    if not room_type_name:
        return None
    conn = get_db_connection()
    if not conn:
        return None
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, name FROM room_types WHERE LOWER(name) LIKE %s ORDER BY id ASC LIMIT 1",
            (f"%{room_type_name.strip().lower()}%",),
        )
        row = cursor.fetchone()
        return row["id"] if row else None
    finally:
        cursor.close()
        conn.close()


def tool_search_available_rooms(
    check_in_date,
    check_out_date,
    guests_count=1,
    room_type=None,
):
    """Validates dates and queries live available rooms via booking_service."""
    try:
        c_in = datetime.strptime(str(check_in_date).strip(), "%Y-%m-%d").date()
        c_out = datetime.strptime(str(check_out_date).strip(), "%Y-%m-%d").date()
    except ValueError:
        return {"error": "Invalid date format. Please use YYYY-MM-DD."}

    if c_in < date.today():
        return {"error": "Check-in date cannot be in the past."}
    if c_out <= c_in:
        return {"error": "Check-out date must be after check-in date."}

    try:
        guests = max(1, int(guests_count or 1))
    except (TypeError, ValueError):
        guests = 1

    room_type_id = _resolve_room_type_id(room_type) if room_type else None
    if room_type and room_type_id is None:
        return {
            "rooms": [],
            "message": f"No room category matching '{room_type}' was found.",
        }

    nights = calculate_stay_nights(c_in, c_out)
    available = get_available_rooms(
        c_in.isoformat(),
        c_out.isoformat(),
        room_type_id=room_type_id,
        min_capacity=guests,
    )

    rooms_payload = []
    for r in available:
        nightly_rate = float(r.get("price_per_night", 0) or 0)
        rooms_payload.append(
            {
                "room_id": r["id"],
                "room_number": r["room_number"],
                "room_type": r["room_type_name"],
                "floor": r["floor"],
                "capacity": r["capacity"],
                "price_per_night": nightly_rate,
                "num_nights": nights,
                "estimated_total": round(nightly_rate * nights, 2),
                "amenities": r.get("amenities") or "Free Wi-Fi, AC, Smart TV",
                "description": r.get("description") or "",
                "check_in": c_in.isoformat(),
                "check_out": c_out.isoformat(),
                "guests_count": guests,
            }
        )

    return {
        "check_in_date": c_in.isoformat(),
        "check_out_date": c_out.isoformat(),
        "num_nights": nights,
        "guests_count": guests,
        "count": len(rooms_payload),
        "rooms": rooms_payload,
    }


def tool_get_room_categories():
    """Returns all room categories and their rack rates from MySQL."""
    conn = get_db_connection()
    if not conn:
        return {"error": "Database connection unavailable."}
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT name, base_price, capacity, description FROM room_types ORDER BY base_price ASC"
        )
        rows = cursor.fetchall()
        categories = [
            {
                "name": row["name"],
                "base_price_inr": float(row["base_price"]),
                "max_guests": row["capacity"],
                "description": row["description"] or "",
            }
            for row in rows
        ]
        return {"currency": Config.HOTEL_CURRENCY, "categories": categories}
    finally:
        cursor.close()
        conn.close()


def tool_get_dining_menu(category=None):
    """Returns currently available restaurant and room service menu items."""
    conn = get_db_connection()
    if not conn:
        return {"error": "Database connection unavailable."}
    cursor = conn.cursor(dictionary=True)
    try:
        sql = """
            SELECT m.item_name, m.price, m.description, c.name AS category_name
            FROM menu_items m
            JOIN menu_categories c ON m.category_id = c.id
            WHERE m.is_available = TRUE
        """
        params = []
        if category:
            sql += " AND LOWER(c.name) LIKE %s"
            params.append(f"%{category.strip().lower()}%")
        sql += " ORDER BY c.name ASC, m.item_name ASC"

        cursor.execute(sql, tuple(params))
        rows = cursor.fetchall()
        items = [
            {
                "category": row["category_name"],
                "item_name": row["item_name"],
                "price_inr": float(row["price"]),
                "description": row["description"] or "",
            }
            for row in rows
        ]
        return {"currency": Config.HOTEL_CURRENCY, "count": len(items), "items": items}
    finally:
        cursor.close()
        conn.close()


def tool_get_hotel_info():
    """Returns static hotel contact details and standard check-in/out guidance."""
    return {
        "hotel_name": Config.HOTEL_NAME,
        "address": Config.HOTEL_ADDRESS,
        "phone": Config.HOTEL_PHONE,
        "email": Config.HOTEL_EMAIL,
        "currency": Config.HOTEL_CURRENCY,
        "timezone": Config.HOTEL_TIMEZONE,
        "services": [
            "Online room reservations via Guest Portal",
            "In-room dining & Kitchen Order Ticket (KOT) service",
            "Dedicated housekeeping & room readiness management",
            "Cash, Card, UPI, and Bank Transfer settlement",
        ],
    }


AVAILABLE_TOOLS = {
    "search_available_rooms": tool_search_available_rooms,
    "get_room_categories": tool_get_room_categories,
    "get_dining_menu": tool_get_dining_menu,
    "get_hotel_info": tool_get_hotel_info,
}


def _create_genai_client():
    """Creates a google-genai Client configured with Config.GEMINI_API_KEY."""
    return genai.Client(api_key=_get_api_key())


def chat_with_concierge(user_message, previous_interaction_id=None, client=None):
    """
    Runs a stateful Gemini Interactions API turn with live hotel tool calling.

    Returns a dict:
        {
            "ok": bool,
            "configured": bool,
            "reply": str,
            "interaction_id": str | None,
            "rooms": list[dict],
            "error": str | None,
        }
    """
    if not client and genai is None:
        return {
            "ok": False,
            "configured": False,
            "reply": (
                "The google-genai Python SDK is not installed yet. "
                "Run 'pip install -r requirements.txt' to enable the AI Concierge."
            ),
            "interaction_id": previous_interaction_id,
            "rooms": [],
            "error": "google-genai SDK not installed",
        }

    if not client and not _get_api_key():
        return {
            "ok": False,
            "configured": False,
            "reply": (
                "Gemini AI Concierge is not configured yet. Set GEMINI_API_KEY in your .env file "
                "and restart the server to activate live concierge assistance."
            ),
            "interaction_id": previous_interaction_id,
            "rooms": [],
            "error": "GEMINI_API_KEY not configured",
        }

    active_client = client or _create_genai_client()
    system_instruction = _build_system_instruction()
    current_input = user_message
    prev_id = previous_interaction_id
    recommended_rooms = []

    try:
        interaction = None
        for _ in range(MAX_TOOL_ROUNDS):
            create_kwargs = {
                "model": Config.GEMINI_MODEL,
                "input": current_input,
                "system_instruction": system_instruction,
                "tools": CONCIERGE_TOOLS,
            }
            if prev_id:
                create_kwargs["previous_interaction_id"] = prev_id

            interaction = active_client.interactions.create(**create_kwargs)

            function_results = []
            for step in getattr(interaction, "steps", None) or []:
                if getattr(step, "type", None) != "function_call":
                    continue

                fn_name = getattr(step, "name", "")
                fn_args = getattr(step, "arguments", None) or {}
                handler = AVAILABLE_TOOLS.get(fn_name)
                if handler is None:
                    result = {"error": f"Unknown tool '{fn_name}'."}
                else:
                    try:
                        result = handler(**fn_args)
                    except Exception as tool_err:
                        logger.warning(f"Concierge tool '{fn_name}' failed: {tool_err}")
                        result = {"error": f"Tool execution error: {tool_err}"}

                if fn_name == "search_available_rooms" and isinstance(result, dict):
                    rooms = result.get("rooms") or []
                    if rooms:
                        recommended_rooms = rooms[:6]

                function_results.append(
                    {
                        "type": "function_result",
                        "name": fn_name,
                        "call_id": step.id,
                        "result": [{"type": "text", "text": json.dumps(result)}],
                    }
                )

            if not function_results:
                break

            current_input = function_results
            prev_id = interaction.id

        reply_text = (getattr(interaction, "output_text", None) or "").strip()
        if not reply_text:
            reply_text = (
                "I checked our live hotel records, but I couldn't compose a full reply. "
                "Could you rephrase your request?"
            )

        return {
            "ok": True,
            "configured": True,
            "reply": reply_text,
            "interaction_id": getattr(interaction, "id", prev_id),
            "rooms": recommended_rooms,
            "error": None,
        }
    except Exception as exc:
        logger.error(f"Gemini Concierge error: {exc}")
        return {
            "ok": False,
            "configured": True,
            "reply": "Our AI Concierge is temporarily unavailable. Please try again in a moment.",
            "interaction_id": previous_interaction_id,
            "rooms": [],
            "error": str(exc),
        }
