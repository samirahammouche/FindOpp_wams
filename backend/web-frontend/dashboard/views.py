"""Administration dashboard (front-end).

Le dashboard lit les VRAIES donnees des services (auth, event, admin) avec le
token JWT stocke en session par login_view, et envoie les actions de moderation
(approve / reject) a l'admin-service.

Settings requis : AUTH_SERVICE_URL, EVENT_SERVICE_URL, ADMIN_SERVICE_URL.
"""
import logging
import os
import unicodedata
from datetime import date
from urllib.parse import urlencode
from functools import wraps

import requests
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------- constantes UI

NAV_ITEMS = [
    {"id": "overview", "label": "Overview", "icon": "grid", "blob": "yellow"},
    {"id": "verify-organizers", "label": "Organizers to verify", "icon": "cap", "blob": "purple"},
    {"id": "review-publications", "label": "Publications to review", "icon": "book", "blob": "blue"},
    {"id": "all-publications", "label": "All publications", "icon": "book", "blob": "pink"},
    {"id": "organizer-accounts", "label": "Organizer accounts", "icon": "globe", "blob": "purple"},
    {"id": "reports", "label": "Reports", "icon": "bell", "blob": "blue"},
    {"id": "categories", "label": "Categories", "icon": "puzzle", "blob": "mint"},
    {"id": "settings", "label": "Settings", "icon": "sliders", "blob": "pink"},
]

CATEGORIES = [
    {"id": "hackathon", "name": "Hackathon", "color": "var(--royal)", "icon": "code", "blob": "blue", "tone": "royal"},
    {"id": "scholarship", "name": "Scholarship", "color": "var(--green)", "icon": "medal", "blob": "mint", "tone": "green"},
    {"id": "event", "name": "Event", "color": "var(--amber)", "icon": "calendar", "blob": "yellow", "tone": "amber"},
    {"id": "club", "name": "Club", "color": "var(--rose)", "icon": "puzzle", "blob": "pink", "tone": "rose"},
]

# cle interne -> (label du graphique, couleur)
BUCKETS = {
    "hackathon": ("Hackathons", "var(--royal)"),
    "scholarship": ("Scholarships", "var(--green)"),
    "event": ("Events", "var(--amber)"),
    "club": ("Clubs", "var(--rose)"),
}
CATEGORY_NAME_TO_KEY = {c["name"]: c["id"] for c in CATEGORIES}

ORG_TYPE_STYLE = {  # type -> (icone, couleur)
    "UNIVERSITY": ("cap", "purple"),
    "COMPANY": ("globe", "pink"),
    "NGO": ("medal", "mint"),
    "CLUB": ("puzzle", "pink"),
}
ORG_STATUS = {"PENDING": "pending", "APPROVED": "approved", "REJECTED": "rejected"}
EVENT_STATUS = {  # statut event-service -> (review_status, label)
    "EN_ATTENTE": ("pending", "Pending"),
    "APPROUVEE": ("approved", "Approved"),
    "REJETEE": ("rejected", "Rejected"),
}

# Pas encore de donnees reelles pour ces blocs : on garde la demo.
REVIEW_TABS = ["All", "Hackathons", "Scholarships", "Events", "Clubs"]
REVIEW_TIME_OPTIONS = ["24 h", "48 h", "72 h"]
REPORTS = [
    {"id": "rep-1", "title": "Application link unavailable", "organizer": "GreenLab ONG", "icon": "bell", "blob": "blue"},
    {"id": "rep-2", "title": "Deadline to confirm", "organizer": "Algeria Startup Hub", "icon": "bell", "blob": "blue"},
]
SETTINGS = {"manual_approval": True, "review_time": "48 h", "rejection_reason": True}
ACTIVITY = [
    {"id": "act-1", "icon": "book", "blob": "blue", "text": 'Club Robotique USTHB submitted "AI Hackathon 2026".', "time": "12 min ago"},
    {"id": "act-2", "icon": "medal", "blob": "mint", "text": "Fondation Atlas uploaded a supporting document.", "time": "35 min ago"},
]
WEEKLY_VALUES = [14, 18, 21, 25, 28]


# ---------------------------------------------------------------- appels reseau

class SessionExpired(Exception):
    """Token absent/expire/refuse : il faut se reconnecter."""


def _refresh_token(request):
    refresh = request.session.get("refresh_token")
    if not refresh:
        return False
    try:
        response = requests.post(
            f"{settings.AUTH_SERVICE_URL}/api/auth/refresh/",
            json={"refresh": refresh},
            timeout=5,
        )
    except requests.RequestException:
        return False
    if not response.ok:
        return False
    data = response.json()
    request.session["access_token"] = data["access"]
    if data.get("refresh"):
        request.session["refresh_token"] = data["refresh"]
    return True


def _call(request, method, url, **kwargs):
    """Appelle un service avec le Bearer token ; refresh automatique sur 401."""
    for attempt in (1, 2):
        headers = {"Authorization": f"Bearer {request.session.get('access_token', '')}"}
        response = requests.request(method, url, headers=headers, timeout=8, **kwargs)
        if response.status_code == 401 and attempt == 1 and _refresh_token(request):
            continue
        break
    if response.status_code in (401, 403):
        raise SessionExpired()
    return response


def _get_all(request, url, params=None, max_pages=20):
    """Lit toutes les pages d'une liste DRF (paginee ou non)."""
    items = []
    for page in range(1, max_pages + 1):
        response = _call(request, "GET", url, params={**(params or {}), "page": page})
        if response.status_code == 404 and page > 1:
            break
        response.raise_for_status()
        data = response.json()
        if isinstance(data, list):
            return data
        items.extend(data.get("results", []))
        if not data.get("next"):
            break
    return items


def _count(request, url, params=None):
    response = _call(request, "GET", url, params=params)
    response.raise_for_status()
    data = response.json()
    return data["count"] if isinstance(data, dict) else len(data)


def _error_text(response):
    try:
        payload = response.json()
        return str(payload.get("error") or payload.get("detail") or payload.get("message") or response.status_code)
    except ValueError:
        return f"Service error ({response.status_code})"


# ---------------------------------------------------------------- transformations

def _category_key(name):
    normalized = "".join(
        c for c in unicodedata.normalize("NFD", name or "") if not unicodedata.combining(c)
    ).lower()
    if "hack" in normalized:
        return "hackathon"
    if any(t in normalized for t in ("scholar", "bourse", "grant")):
        return "scholarship"
    if any(t in normalized for t in ("club", "association")):
        return "club"
    if any(t in normalized for t in ("event", "conference", "salon", "stage")):
        return "event"
    return None


def _parse_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _day(value):
    d = _parse_date(value)
    return (f"{d.day} {d:%b}", str(d.year)) if d else ("-", "")


def _organizer(item):
    org_type = (item.get("organization_type") or "").upper()
    icon, blob = ORG_TYPE_STYLE.get(org_type, ("globe", "blue"))
    joined = _parse_date(item.get("date_joined"))
    return {
        "id": item["id"],
        "name": item.get("organization_name") or item.get("email", ""),
        "type": org_type.title(),
        "city": item.get("city") or "",
        "email": item.get("email", ""),
        "submitted_on": f"{joined.day} {joined:%b %Y}" if joined else "-",
        "document_url": item.get("official_document") or "#",
        "icon": icon,
        "blob": blob,
        "decision": ORG_STATUS.get(item.get("verification_status"), "pending"),
    }


def _publication(item, organizer_names):
    category = (item.get("categorie") or {}).get("nom") or ""
    key = _category_key(category) or "event"
    review_status, label = EVENT_STATUS.get(item.get("statut"), ("pending", "Pending"))
    deadline_day, deadline_year = _day(item.get("dateLimite"))
    submitted_day, submitted_year = _day(item.get("dateCreation"))
    title = item.get("titre", "")
    return {
        "id": item["id"],
        "title": title,
        "organizer": organizer_names.get(item.get("organisateurId"), f"Organizer #{item.get('organisateurId')}"),
        "category": category,
        "location": item.get("lieu") or "-",
        "deadline_day": deadline_day,
        "deadline_year": deadline_year,
        "submitted_day": submitted_day,
        "submitted_year": submitted_year,
        "photo": "".join(w[0] for w in title.split()[:2]).upper() or "?",
        "review_status": review_status,
        "status": label,
        "show_in_all": review_status != "pending",
        "badge_variant": key,
    }


# ---------------------------------------------------------------- MODE DEMO
# Lancer avec  DASHBOARD_DEMO=1  : aucune DB, aucun service, aucun login.
# Les donnees sont fictives et gardees en memoire (reset au redemarrage).
DEMO = os.environ.get("DASHBOARD_DEMO") == "1"

_DEMO_ORGS = [
    {"id": 1, "organization_name": "Algeria Startup Hub", "organization_type": "COMPANY", "city": "Alger", "email": "contact@algeriastartup.example", "date_joined": "2026-11-10", "verification_status": "PENDING"},
    {"id": 2, "organization_name": "Fondation Atlas", "organization_type": "NGO", "city": "Oran", "email": "contact@fondationatlas.example", "date_joined": "2026-11-10", "verification_status": "PENDING"},
    {"id": 3, "organization_name": "GreenLab ONG", "organization_type": "NGO", "city": "Bejaia", "email": "contact@greenlab.example", "date_joined": "2026-11-10", "verification_status": "PENDING"},
    {"id": 4, "organization_name": "Club Robotique USTHB", "organization_type": "CLUB", "city": "Alger", "email": "contact@robotique-usthb.example", "date_joined": "2026-10-01", "verification_status": "APPROVED"},
    {"id": 5, "organization_name": "Collectif Crea", "organization_type": "CLUB", "city": "Constantine", "email": "contact@collectif-crea.example", "date_joined": "2026-09-14", "verification_status": "APPROVED"},
]


def _ev(i, titre, cat, statut, org, lieu, limite, cree):
    return {"id": i, "titre": titre, "categorie": {"id": 1, "nom": cat}, "statut": statut, "organisateurId": org,
            "lieu": lieu, "dateLimite": limite, "dateCreation": cree}


_DEMO_EVENTS = [
    _ev(1, "AI Hackathon 2026", "Hackathon", "EN_ATTENTE", 4, "Algerie - Hybrid", "2026-11-24", "2026-11-10"),
    _ev(2, "Atlas Scholarship 2027", "Scholarship", "EN_ATTENTE", 2, "Algerie - Hybrid", "2026-12-18", "2026-11-09"),
    _ev(3, "Climate & Data Summit", "Event", "EN_ATTENTE", 3, "Algerie - Hybrid", "2026-12-02", "2026-11-09"),
    _ev(4, "Entrepreneurship Forum", "Event", "EN_ATTENTE", 1, "Algerie - Hybrid", "2026-11-28", "2026-11-08"),
    _ev(5, "Design for Social Good Summit", "Event", "EN_ATTENTE", 5, "Algerie - Hybrid", "2026-12-10", "2026-11-08"),
    _ev(6, "Robotics Workshop 2026", "Hackathon", "APPROUVEE", 4, "Alger - In person", "2026-12-15", "2026-10-02"),
]
_DEMO_BASE_COUNTS = {"Hackathons": 32, "Scholarships": 26, "Events": 54, "Clubs": 16}
_DEMO_STATE = {"orgs": {}, "events": {}}  # id -> nouveau statut API


def _demo_data():
    organizers = []
    for item in _DEMO_ORGS:
        item = {**item, "verification_status": _DEMO_STATE["orgs"].get(item["id"], item["verification_status"])}
        organizers.append(_organizer(item))
    names = {o["id"]: o["name"] for o in organizers}
    publications = []
    counts = dict(_DEMO_BASE_COUNTS)
    for item in _DEMO_EVENTS:
        statut = _DEMO_STATE["events"].get(item["id"], item["statut"])
        publications.append(_publication({**item, "statut": statut}, names))
        if statut == "APPROUVEE" and item["statut"] != "APPROUVEE":
            counts[BUCKETS[_category_key(item["categorie"]["nom"])][0]] += 1
    return organizers, publications, sum(counts.values()), counts


def _demo_moderate(path):
    """path = 'organizers/2/validate/' ou 'events/3/reject/'."""
    kind, ident, action = path.strip("/").split("/")
    ident = int(ident)
    if kind == "organizers":
        _DEMO_STATE["orgs"][ident] = "APPROVED" if action == "validate" else "REJECTED"
    else:
        _DEMO_STATE["events"][ident] = "APPROUVEE" if action == "approve" else "REJETEE"


# ---------------------------------------------------------------- chargement

def load_data(request):
    if DEMO:
        return _demo_data()
    auth = settings.AUTH_SERVICE_URL
    events = f"{settings.EVENT_SERVICE_URL}/api/events"

    organizers = [_organizer(o) for o in _get_all(request, f"{auth}/api/auth/organizers/")]
    names = {o["id"]: o["name"] for o in organizers}

    publications = []
    for statut in EVENT_STATUS:
        for item in _get_all(request, f"{events}/moderation/", {"statut": statut}):
            publications.append(_publication(item, names))

    # Chiffres "live" = evenements approuves ET non expires (comme la page publique)
    live = _count(request, f"{events}/")
    categories = _call(request, "GET", f"{events}/categories/")
    categories.raise_for_status()
    ids_by_key = {}
    for cat in categories.json():
        key = _category_key(cat.get("nom"))
        if key:
            ids_by_key.setdefault(key, []).append(cat["id"])
    counts = {
        BUCKETS[key][0]: sum(_count(request, f"{events}/", {"categorie": cid}) for cid in ids_by_key.get(key, []))
        for key in BUCKETS
    }
    return organizers, publications, live, counts


def _assemble(request, organizers, publications, live, counts):
    pending_organizers = [o for o in organizers if o["decision"] == "pending"]
    approved_organizers = [o for o in organizers if o["decision"] == "approved"]
    pending_publications = [p for p in publications if p["review_status"] == "pending"]
    all_publications = [p for p in publications if p["show_in_all"]]

    biggest = max(counts.values(), default=0) or 1
    heights = {label: round(value / biggest * 150) for label, value in counts.items()}
    bars = [
        {"label": label, "value": counts[label], "height": heights[label], "color": color}
        for label, color in BUCKETS.values()
    ]

    weekly_values = WEEKLY_VALUES[:-1] + [max(WEEKLY_VALUES[-1], 1)]
    weekly_points = " ".join(
        f"{i * 442 / (len(weekly_values) - 1):g},{141 - (v / 30) * 141:g}" for i, v in enumerate(weekly_values)
    )
    metrics = {
        "live_publications": live,
        "pending_publications": len(pending_publications),
        "verified_organizers": len(approved_organizers),
        "pending_organizers": len(pending_organizers),
        "category_counts": counts,
        "bar_heights": heights,
        "weekly_values": weekly_values,
        "weekly_points": weekly_points,
        "weekly_last": weekly_values[-1],
        "activity": ACTIVITY,
    }
    categories = [
        {**c, "count": counts.get(BUCKETS[CATEGORY_NAME_TO_KEY[c["name"]]][0], 0)} for c in CATEGORIES
    ]
    email = "admin" if DEMO else (request.session.get("user") or {}).get("email", "admin")
    name = email.split("@")[0] or "Admin"
    return {
        "page_title": "Administration - FindOpp",
        "user_name": name,
        "user_initial": name[0].upper(),
        "nav_items": [{**item, "top": 142 + i * 57} for i, item in enumerate(NAV_ITEMS)],
        "metrics": metrics,
        "review_tabs": REVIEW_TABS,
        "review_time_options": REVIEW_TIME_OPTIONS,
        "kpis": [
            {"label": "Live publications", "value": live, "note": "Approved and open", "tone": "green", "icon": "book", "blob": "blue"},
            {"label": "Pending publications", "value": len(pending_publications), "note": "Waiting for review", "tone": "amber", "icon": "calendar", "blob": "yellow"},
            {"label": "Verified organizers", "value": len(approved_organizers), "note": "Approved accounts", "tone": "green", "icon": "medal", "blob": "mint"},
            {"label": "Pending organizers", "value": len(pending_organizers), "note": "Applications to review", "tone": "amber", "icon": "cap", "blob": "purple"},
        ],
        "bars": bars,
        "pending_organizers": pending_organizers,
        "pending_publications": pending_publications,
        "all_publications": all_publications,
        "organizers": organizers,
        "reports": [dict(r) for r in REPORTS],
        "categories": categories,
        "settings": dict(SETTINGS),
        "activity": ACTIVITY,
    }


# ---------------------------------------------------------------- vues

def _to_login(request):
    return redirect(f"{reverse('accounts:login')}?{urlencode({'next': request.get_full_path()})}")


def admin_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if DEMO:
            return view(request, *args, **kwargs)
        user = request.session.get("user") or {}
        if user.get("role") != "admin" or not request.session.get("access_token"):
            return _to_login(request)
        try:
            return view(request, *args, **kwargs)
        except SessionExpired:
            request.session.flush()
            return _to_login(request)

    return wrapper


@admin_required
def dashboard(request):
    try:
        data = load_data(request)
    except (requests.RequestException, ValueError, KeyError, TypeError):
        logger.exception("Could not load the admin dashboard data.")
        messages.error(request, "Some services are unavailable. The data shown may be incomplete.")
        data = ([], [], 0, {label: 0 for label, _ in BUCKETS.values()})
    return render(request, "admin/dashboard.html", _assemble(request, *data))


def _moderate(request, path, success, payload=None):
    """POST vers l'admin-service puis retour au dashboard."""
    if DEMO:
        _demo_moderate(path)
        messages.success(request, f"{success} (demo)")
        return redirect("dashboard:index")
    try:
        response = _call(request, "POST", f"{settings.ADMIN_SERVICE_URL}/api/admin/moderation/{path}", json=payload or {})
    except requests.RequestException:
        logger.exception("Moderation call failed: %s", path)
        messages.error(request, "The moderation service is unavailable. Please try again.")
    else:
        if response.ok:
            messages.success(request, success)
        else:
            messages.error(request, _error_text(response))
    return redirect("dashboard:index")


@admin_required
@require_POST
def approve_organizer(request, organizer_id):
    return _moderate(request, f"organizers/{organizer_id}/validate/", "Organizer verified.")


@admin_required
@require_POST
def reject_organizer(request, organizer_id):
    reason = request.POST.get("reason", "").strip()
    return _moderate(request, f"organizers/{organizer_id}/reject/", "Organizer rejected.", {"reason": reason})


@admin_required
@require_POST
def approve_event(request, event_id):
    return _moderate(request, f"events/{event_id}/approve/", "Publication approved.")


@admin_required
@require_POST
def reject_event(request, event_id):
    reason = request.POST.get("reason", "").strip()
    return _moderate(request, f"events/{event_id}/reject/", "Publication rejected.", {"reason": reason})