"""Client of the other microservices for the organizer space.

The organizer pages are rendered by Django (MVT). The views never talk to the
services directly: they call the functions of this module, which send the access
token stored in the Django session to the event, organizer and auth services and
turn their JSON into the values the templates display.
"""
import logging
import math
import time
from datetime import date, datetime

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

PAGE_SIZE = 10
TIMEOUT = 10

CATEGORIES = [
    {'value': 'hackathon', 'label': 'Hackathon'},
    {'value': 'scholarship', 'label': 'Scholarship'},
    {'value': 'event', 'label': 'Event'},
    {'value': 'club', 'label': 'Club'},
]
STATUS_FILTER = [
    {'value': '', 'label': 'Status: all'},
    {'value': 'draft', 'label': 'Draft'},
    {'value': 'pending', 'label': 'Pending'},
    {'value': 'approved', 'label': 'Approved'},
    {'value': 'rejected', 'label': 'Rejected'},
    {'value': 'expired', 'label': 'Expired'},
]
TABS = [
    {'value': '', 'label': 'All'},
    {'value': 'approved', 'label': 'Approved'},
    {'value': 'pending', 'label': 'Pending'},
    {'value': 'draft', 'label': 'Drafts'},
    {'value': 'expired', 'label': 'Expired'},
    {'value': 'rejected', 'label': 'Rejected'},
]
ORDERINGS = [
    {'value': 'newest', 'label': 'Date: newest'},
    {'value': 'oldest', 'label': 'Date: oldest'},
    {'value': 'deadline', 'label': 'Deadline: soonest'},
]
CURRENCIES = ['DZD', 'EUR', 'USD']
ORG_TYPES = [
    {'value': 'university', 'label': 'University'},
    {'value': 'company', 'label': 'Company'},
    {'value': 'ngo', 'label': 'NGO'},
    {'value': 'club', 'label': 'Student club'},
]

STATUS = {
    'BROUILLON': ('draft', 'Draft'),
    'EN_ATTENTE': ('pending', 'Pending'),
    'APPROUVEE': ('approved', 'Approved'),
    'REJETEE': ('rejected', 'Rejected'),
}

# event-service field -> form field (to show the API errors under the right input)
FIELD_MAP = {
    'titre': 'title', 'description': 'full_description', 'image': 'image_url',
    'dateLimite': 'application_deadline', 'categorie': 'category', 'lieu': 'location',
    'montant': 'amount', 'devise': 'currency', 'dateDebut': 'start_date',
    'dateFin': 'end_date', 'lienCandidature': 'application_link',
}

EMPTY_PUBLICATION = {
    'category': 'hackathon',
    'title': '',
    'image_url': '',
    'full_description': '',
    'location': '',
    'application_link': '',
    'amount': '',
    'currency': 'DZD',
    'start_date': '',
    'end_date': '',
    'application_deadline': '',
}


# ---------------------------------------------------------------- errors

class Unauthorized(Exception):
    """Missing, invalid or expired token (401) or not an organizer (403)."""


class ProfileMissing(Exception):
    """Valid token, but the organizer profile does not exist yet."""


class ServiceUnavailable(Exception):
    """A service cannot be reached or answered with a server error."""


class ApiError(Exception):
    """The service refused the request (400 validation, 404 not found...)."""

    def __init__(self, status, data):
        super().__init__(f'API error {status}')
        self.status = status
        self.data = data

    @property
    def errors(self):
        """Errors as {field: message}; anything without a field goes to "general"."""
        data = self.data
        if isinstance(data, dict):
            if list(data) == ['detail']:
                return {'general': str(data['detail'])}
            result = {}
            for key, value in data.items():
                text = ' '.join(str(v) for v in value) if isinstance(value, list) else str(value)
                result[key] = text
            return result
        return {'general': str(data)}


# ---------------------------------------------------------------- HTTP

def _headers(request):
    return {'Accept': 'application/json', 'Authorization': f"Bearer {request.session.get('access_token', '')}"}


def _refresh_token(request):
    """Ask the auth service for a new access token. True when it worked."""
    refresh = request.session.get('refresh_token')
    if not refresh:
        return False
    try:
        response = requests.post(
            f'{settings.AUTH_SERVICE_URL}/api/auth/refresh/', json={'refresh': refresh}, timeout=TIMEOUT)
    except requests.RequestException:
        return False
    if not response.ok:
        return False
    tokens = response.json()
    if not tokens.get('access'):
        return False
    request.session['access_token'] = tokens['access']
    if tokens.get('refresh'):
        request.session['refresh_token'] = tokens['refresh']
    return True


def _send(request, method, url, params=None, json=None, files=None, data=None, retry=True):
    try:
        response = requests.request(
            method, url, headers=_headers(request), params=params, json=json,
            files=files, data=data, timeout=TIMEOUT)
    except requests.RequestException as error:
        logger.warning('Service unreachable: %s %s (%s)', method, url, error)
        raise ServiceUnavailable('A service of FindOpp cannot be reached right now.') from error

    if response.status_code == 401 and retry and _refresh_token(request):
        return _send(request, method, url, params, json, files, data, retry=False)
    if response.status_code in (401, 403):
        raise Unauthorized()

    try:
        payload = response.json() if response.content else None
    except ValueError:
        payload = None

    if response.status_code == 404 and isinstance(payload, dict) \
            and str(payload.get('detail', '')).startswith('No organizer profile'):
        raise ProfileMissing()
    if response.status_code >= 500:
        raise ServiceUnavailable('A service of FindOpp had a problem.')
    if response.status_code >= 400:
        raise ApiError(response.status_code, payload)
    return payload


def _organizer(request, method, path, **kwargs):
    return _send(request, method, f'{settings.ORGANIZER_SERVICE_URL}/api/organizer/{path}', **kwargs)


def _events(request, method, path, json=None, params=None):
    """Call event-service; its errors are renamed to the names of the form fields."""
    try:
        return _send(request, method, f'{settings.EVENT_SERVICE_URL}/api/events{path}', json=json, params=params)
    except ApiError as error:
        data = error.data
        if error.status == 409:
            raise ApiError(400, {'detail': (data or {}).get('detail', 'This action is not allowed in the current status.')})
        if isinstance(data, dict):
            raise ApiError(error.status, {FIELD_MAP.get(key, key): value for key, value in data.items()})
        raise


# ---------------------------------------------------------------- categories and publications

_categories_cache = {'at': 0, 'items': []}


def _slug(name):
    return str(name or '').strip().lower()


def categories(request):
    if time.time() - _categories_cache['at'] > 60 or not _categories_cache['items']:
        data = _send(request, 'GET', f'{settings.EVENT_SERVICE_URL}/api/events/categories/')
        _categories_cache['items'] = data if isinstance(data, list) else (data or {}).get('results', [])
        _categories_cache['at'] = time.time()
    return _categories_cache['items']


def _parse_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def short_date(value):
    day = _parse_date(value) if value else None
    return f'{day.day} {day.strftime("%b")} {day.year}' if day else '—'


def to_publication(event, cats):
    """Event of event-service -> the "publication" the templates display."""
    category = event.get('categorie')
    nested = isinstance(category, dict)
    cat_id = category.get('id') if nested else category
    cat_name = (category.get('nom') if nested else None) or event.get('categorie_nom') \
        or next((c['nom'] for c in cats if c['id'] == cat_id), '')
    status, label = STATUS.get(event.get('statut'), ('draft', 'Draft'))
    deadline = event.get('dateLimite')
    if status == 'approved' and deadline and deadline < date.today().isoformat():
        status, label = 'expired', 'Expired'
    return {
        'id': event['id'],
        'title': event.get('titre', ''),
        'status': status,
        'status_label': label,
        'category': _slug(cat_name),
        'category_label': cat_name or '',
        'full_description': event.get('description') or '',
        'image_url': event.get('image') or '',
        'location': event.get('lieu') or '',
        'application_link': event.get('lienCandidature') or '',
        'amount': event.get('montant') if event.get('montant') is not None else '',
        'currency': event.get('devise') or 'DZD',
        'start_date': event.get('dateDebut') or '',
        'end_date': event.get('dateFin') or '',
        'application_deadline': deadline or '',
        'deadline_display': short_date(deadline),
        'created_at': event.get('dateCreation') or '',
    }


def _to_write(values, cats):
    cat = next((c for c in cats if _slug(c['nom']) == values['category']), None)
    if cat is None:
        raise ApiError(400, {'detail': f'The category “{values["category"]}” does not exist yet.'})
    amount = values.get('amount')
    return {
        'titre': values['title'].strip(),
        'description': values['full_description'],
        'image': values.get('image_url') or '',
        'dateLimite': values['application_deadline'],
        'categorie': cat['id'],
        'lieu': values.get('location') or '',
        'montant': None if amount in ('', None) else amount,
        'devise': values.get('currency') or '',
        'dateDebut': values.get('start_date') or None,
        'dateFin': values.get('end_date') or None,
        'lienCandidature': values.get('application_link') or '',
    }


def load_my_publications(request):
    """All the events of the logged-in organizer (a few per organizer: filtering is done here)."""
    cats = categories(request)
    items, page = [], 1
    while True:
        data = _events(request, 'GET', '/mine/', params={'page': page})
        items += data if isinstance(data, list) else data.get('results', [])
        if isinstance(data, list) or not data.get('next'):
            break
        page += 1
    return [to_publication(event, cats) for event in items]


def list_publications(request, status='', search='', category='', ordering='newest', page=1):
    """One page of publications + the number of publications of each status (for the tabs)."""
    items = load_my_publications(request)
    counts = {'all': len(items), 'draft': 0, 'pending': 0, 'approved': 0, 'rejected': 0, 'expired': 0}
    for item in items:
        counts[item['status']] += 1

    if status:
        items = [p for p in items if p['status'] == status]
    if category:
        items = [p for p in items if p['category'] == category]
    if search:
        items = [p for p in items if search.lower() in p['title'].lower()]

    newest = sorted(items, key=lambda p: (p['created_at'], p['id']), reverse=True)
    if ordering == 'oldest':
        items = newest[::-1]
    elif ordering == 'deadline':
        items = sorted(items, key=lambda p: p['application_deadline'])
    else:
        items = newest

    count = len(items)
    last = max(math.ceil(count / PAGE_SIZE), 1)
    page = min(max(page, 1), last)
    return {
        'results': items[(page - 1) * PAGE_SIZE: page * PAGE_SIZE],
        'count': count,
        'page': page,
        'last': last,
        'counts': counts,
    }


def get_publication(request, publication_id):
    return to_publication(_events(request, 'GET', f'/mine/{publication_id}/'), categories(request))


def create_publication(request, values):
    cats = categories(request)
    created = _events(request, 'POST', '/mine/', json=_to_write(values, cats))
    return get_publication(request, created['id'])


def update_publication(request, publication_id, values):
    _events(request, 'PATCH', f'/mine/{publication_id}/', json=_to_write(values, categories(request)))
    return get_publication(request, publication_id)


def submit_publication(request, publication_id):
    return to_publication(_events(request, 'POST', f'/mine/{publication_id}/submit/'), categories(request))


def delete_publication(request, publication_id):
    _events(request, 'DELETE', f'/mine/{publication_id}/')


def duplicate_publication(request, publication_id):
    source = _events(request, 'GET', f'/mine/{publication_id}/')
    category = source.get('categorie')
    copy = _events(request, 'POST', '/mine/', json={
        'titre': f'Copy of {source["titre"]}'[:200],
        'description': source.get('description', ''),
        'image': source.get('image') or '',
        'dateLimite': source['dateLimite'],
        'categorie': category['id'] if isinstance(category, dict) else category,
        'lieu': source.get('lieu') or '',
        'montant': source.get('montant'),
        'devise': source.get('devise') or '',
        'dateDebut': source.get('dateDebut'),
        'dateFin': source.get('dateFin'),
        'lienCandidature': source.get('lienCandidature') or '',
    })
    return get_publication(request, copy['id'])


# ---------------------------------------------------------------- publication form

def values_from_request(post):
    """Values typed in the publication form."""
    values = {key: post.get(key, default).strip() if isinstance(post.get(key, default), str) else default
              for key, default in EMPTY_PUBLICATION.items()}
    if values['category'] not in {c['value'] for c in CATEGORIES}:
        values['category'] = 'hackathon'
    return values


def values_from_publication(publication):
    values = {key: publication.get(key, default) for key, default in EMPTY_PUBLICATION.items()}
    values = {key: ('' if value is None else value) for key, value in values.items()}
    if values['amount'] != '':
        values['amount'] = str(values['amount']).replace('.00', '')   # "150000.00" -> "150000"
    return values


def validate(values):
    """Quick checks before sending (the services check everything again). Returns {field: message}."""
    errors = {}
    title = values['title'].strip()
    if not title:
        errors['title'] = 'This field is required.'
    elif len(title) > 200:
        errors['title'] = 'Ensure this field has no more than 200 characters.'
    if not values['full_description'].strip():
        errors['full_description'] = 'This field is required.'
    if not values['application_deadline']:
        errors['application_deadline'] = 'This field is required.'
    link = values['application_link']
    if link and not (link.lower().startswith(('http://', 'https://')) and '.' in link):
        errors['application_link'] = 'Enter a valid URL.'
    if values['amount'] != '':
        try:
            if float(values['amount']) < 0:
                errors['amount'] = 'Ensure this value is greater than or equal to 0.'
        except ValueError:
            errors['amount'] = 'Enter a number.'
    start, end, deadline = values['start_date'], values['end_date'], values['application_deadline']
    if start and end and end < start:
        errors['end_date'] = 'The end date must be after the start date.'
    if deadline and start and deadline > start:
        errors['application_deadline'] = 'The deadline must be before the start date.'
    return errors


# ---------------------------------------------------------------- dashboard

_WIDTH, _HEIGHT = 1000, 260


def _nice_step(value):
    """Round step for 3 grid intervals: 233 -> 250, 410 -> 500, 7 -> 10."""
    if value <= 0:
        return 10
    power = 10 ** math.floor(math.log10(value))
    for factor in (1, 2, 2.5, 5, 10):
        if value <= factor * power:
            return math.floor(factor * power) or 1
    return math.floor(10 * power)


def build_views_chart(chart):
    """30-day series of the API -> coordinates of an SVG line chart (no chart library)."""
    points = (chart or {}).get('points') or []
    if not points:
        return None
    days = [_parse_date(p['date']) for p in points]
    values = [p['views'] for p in points]

    step = _nice_step(max(values) / 3)
    top = step * 3
    step_x = _WIDTH / max(len(values) - 1, 1)
    coords = [(round(i * step_x, 1), round(_HEIGHT - (v * _HEIGHT) / top, 1)) for i, v in enumerate(values)]
    line = ' '.join(f'{x},{y}' for x, y in coords)

    ticks = [{'value': step * i, 'y': round(_HEIGHT - (_HEIGHT * i) / 3, 1)} for i in range(4)]
    last = len(days) - 1
    indexes = sorted({0, len(days) // 3, (2 * len(days)) // 3, last})
    labels = [{'text': f'{days[i].day} {days[i].strftime("%b")}', 'x': coords[i][0]} for i in indexes]
    start, end = days[0], days[last]
    return {
        'width': _WIDTH,
        'height': _HEIGHT,
        'view_box': f'-60 -20 {_WIDTH + 80} {_HEIGHT + 60}',
        'label_y': _HEIGHT + 32,
        'line': line,
        'area': f'0,{_HEIGHT} {line} {_WIDTH},{_HEIGHT}',
        'ticks': ticks,
        'labels': labels,
        'period': f'{start.day} {start.strftime("%B")} – {end.day} {end.strftime("%B")} {end.year}',
        'total': sum(values),
    }


def get_dashboard(request, days=30):
    """Overview: KPIs + views chart. Live/pending counts come from the events of the organizer."""
    base = _organizer(request, 'GET', 'dashboard/', params={'days': days})
    items = load_my_publications(request)
    base['kpis'] = {
        **base['kpis'],
        'live_publications': sum(1 for p in items if p['status'] == 'approved'),
        'pending_publications': sum(1 for p in items if p['status'] == 'pending'),
    }
    base['chart'] = build_views_chart(base.get('views_chart'))
    change = base['kpis'].get('views_change_percent')
    base['views_note'] = ('No data for the previous period' if change is None
                          else f'{"+" if change >= 0 else ""}{change}% over the period')
    base['views_tone'] = '' if change is None else ('good' if change >= 0 else 'bad')
    return base


# ---------------------------------------------------------------- profile, settings, password

def get_profile(request):
    return _organizer(request, 'GET', 'profile/')


def update_profile(request, data, logo=None, cover=None):
    profile = _organizer(request, 'PATCH', 'profile/', json=data)
    files = {}
    if logo:
        files['logo'] = (logo.name, logo, logo.content_type or 'application/octet-stream')
    if cover:
        files['cover_image'] = (cover.name, cover, cover.content_type or 'application/octet-stream')
    if files:
        profile = _organizer(request, 'PATCH', 'profile/', files=files)
    return profile


def get_settings(request):
    return _organizer(request, 'GET', 'settings/')


def update_settings(request, data):
    return _organizer(request, 'PATCH', 'settings/', json=data)


def change_password(request, old_password, new_password):
    """The password belongs to the auth service. Raises ApiError with its messages."""
    _send(request, 'POST', f'{settings.AUTH_SERVICE_URL}/api/auth/password/change/',
          json={'old_password': old_password, 'new_password': new_password})


def get_organization(request, refresh=False):
    """Name and logo for the sidebar, kept in the session so it is fetched once."""
    if refresh or 'organizer_org' not in request.session:
        profile = get_profile(request)
        request.session['organizer_org'] = {
            'name': profile.get('name', ''),
            'logo_url': profile.get('logo_url', ''),
            'is_verified': bool(profile.get('is_verified')),
        }
    return request.session['organizer_org']


def clean_text(value):
    """Plain text of a description (the preview shows it without tags)."""
    return str(value or '').replace('<', ' ').replace('>', ' ').strip()


def now_year():
    return datetime.now().year
