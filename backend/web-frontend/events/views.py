
import requests

from datetime import date, datetime
from django.conf import settings
from django.shortcuts import render


def get_event(event_id):
    """Retrieve one event from the event microservice."""
    url = f"{settings.EVENT_SERVICE_URL}/api/events/{event_id}/"

    response = requests.get(url, timeout=10)

    if response.status_code == 404:
        return None

    response.raise_for_status()
    return response.json()


def get_events():
    """Retrieve the published events from the event microservice."""
    url = f"{settings.EVENT_SERVICE_URL}/api/events/"

    response = requests.get(url, timeout=10)
    response.raise_for_status()

    data = response.json()

    # Support both paginated and non-paginated API responses.
    if isinstance(data, dict):
        return data.get("results", [])

    return data if isinstance(data, list) else []


def get_suggestions():
    """Retrieve suggested events."""
    url = f"{settings.EVENT_SERVICE_URL}/api/events/suggestions/"

    response = requests.get(url, timeout=10)
    response.raise_for_status()

    data = response.json()

    if isinstance(data, dict):
        return data.get("results", [])

    return data if isinstance(data, list) else []


def parse_date(value):
    if not value:
        return None

    if isinstance(value, date):
        return value

    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def format_date(value, long=False):
    parsed = parse_date(value)

    if not parsed:
        return ""

    if long:
        return (
            f"{parsed.strftime('%A, %B')} "
            f"{parsed.day}, {parsed.year}"
        )

    return f"{parsed.strftime('%b')} {parsed.day}, {parsed.year}"


def format_date_range(start, end):
    start_date = parse_date(start)
    end_date = parse_date(end)

    if start_date and end_date:
        return (
            f"{start_date.strftime('%b')} {start_date.day} – "
            f"{end_date.strftime('%b')} {end_date.day}, "
            f"{end_date.year}"
        )

    return format_date(start or end)


def format_money(amount, currency):
    if amount is None or amount == "":
        return ""

    try:
        numeric_amount = float(amount)

        if numeric_amount == 0:
            return ""

        formatted = f"{numeric_amount:,.0f}"

    except (ValueError, TypeError):
        formatted = str(amount).strip()

        if not formatted:
            return ""

    return f"{formatted} {currency or ''}".strip()


def event_list(request):
    """Display the opportunities list."""
    try:
        events = get_events()

        return render(
            request,
            "events/list.html",
            {
                "events": events,
                "page_title": "Opportunities · FindOpp",
                "status": "ok",
            },
        )

    except requests.RequestException:
        return render(
            request,
            "events/list.html",
            {
                "events": [],
                "page_title": "Opportunities · FindOpp",
                "status": "error",
            },
        )


def event_detail(request, event_id):
    """Display one event and its similar opportunities."""

    try:
        event = get_event(event_id)

    except requests.RequestException:
        return render(
            request,
            "events/detail.html",
            {
                "status": "error",
                "page_title": "Opportunity Details · FindOpp",
            },
        )

    if not event:
        return render(
            request,
            "events/detail.html",
            {
                "status": "missing",
                "page_title": "Opportunity Not Found · FindOpp",
            },
        )

    # Suggestions should not prevent the detail page from loading.
    try:
        suggestions = get_suggestions()
        similar = [
            item for item in suggestions
            if str(item.get("id")) != str(event.get("id"))
        ][:3]
    except requests.RequestException:
        similar = []

    deadline = parse_date(event.get("dateLimite"))
    today = date.today()

    closed = (
        deadline is not None
        and deadline < today
    )

    days_label = ""

    if deadline:
        remaining = (deadline - today).days

        if remaining < 0:
            days_label = "Deadline passed"
        elif remaining == 0:
            days_label = "Last day to apply"
        elif remaining == 1:
            days_label = "1 day left"
        else:
            days_label = f"{remaining} days left"

    apply_url = event.get("lienCandidature") or ""

    if not apply_url.startswith(("https://", "http://")):
        apply_url = ""

    prize = format_money(
        event.get("montant"),
        event.get("devise"),
    )

    event_dates = format_date_range(
        event.get("dateDebut"),
        event.get("dateFin"),
    )

    key_dates = []

    date_fields = [
        ("Published", event.get("dateCreation")),
        ("Event starts", event.get("dateDebut")),
        ("Event ends", event.get("dateFin")),
        ("Application deadline", event.get("dateLimite")),
    ]

    for label, value in date_fields:
        formatted = format_date(value)

        if formatted:
            key_dates.append({
                "label": label,
                "value": formatted,
            })

    context = {
        "status": "ok",
        "event": event,
        "similar": similar,
        "closed": closed,
        "days_label": days_label,
        "apply_url": apply_url,
        "prize": prize,
        "event_dates": event_dates,
        "date_limite_display": format_date(
            event.get("dateLimite")
        ),
        "date_limite_long": format_date(
            event.get("dateLimite"),
            long=True,
        ),
        "key_dates": key_dates,
        "page_title": f"{event.get('titre', 'Opportunity')} · FindOpp",
    }

    return render(
        request,
        "events/detail.html",
        context,
    )
