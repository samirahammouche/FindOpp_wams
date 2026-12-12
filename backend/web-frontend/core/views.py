import logging
import unicodedata
from datetime import date
from decimal import Decimal, InvalidOperation
from math import ceil

import requests
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render

logger = logging.getLogger(__name__)

HOME_CATEGORIES = [
    {'key': 'all', 'label': 'All', 'icon': 'bolt'},
    {'key': 'hackathon', 'label': 'Hackathons', 'icon': 'code'},
    {'key': 'scholarship', 'label': 'Scholarships', 'icon': 'cap'},
    {'key': 'event', 'label': 'Events', 'icon': 'flask'},
    {'key': 'club', 'label': 'Clubs', 'icon': 'users'},
]

OFFERS = [
    {
        'image': 'images/Vector (3).svg',
        'title': 'Hackathons',
        'category': 'hackathon',
        'link': 'Explore Events',
        'text': 'Build projects in 48-hour sprints, collaborate with multidisciplinary peers, and win grand cash prizes.',
    },
    {
        'image': 'images/Background+Border.svg',
        'title': 'Student Clubs',
        'category': 'club',
        'link': 'Explore Clubs',
        'text': 'Find executive boards, special interest societies, and student associations across campus chapters.',
        'club_badge': True,
    },
    {
        'image': 'images/Vector (1).svg',
        'title': 'Scholarships & Grants',
        'category': 'scholarship',
        'link': 'Explore Grants',
        'text': 'Access merit and need-based financial aid, academic stipends, and foundational corporate grants.',
    },
    {
        'image': 'images/Vector.svg',
        'title': 'Events & Conferences',
        'category': 'event',
        'link': 'Explore Internships',
        'text': 'Gain practical industry work experience, research fellowships, and mentorship from lead scientists.',
    },
]

FEATURES = [
    {
        'icon': 'shield',
        'tone': 'mint',
        'title': 'Direct Access to Verified Portals',
        'text': 'Skip out-of-date job boards. Every listing is verified directly by universities and partnering companies.',
    },
    {
        'icon': 'bell',
        'tone': 'periwinkle',
        'title': 'Personalized Tracking & Alerts',
        'text': 'Receive reminders for upcoming application deadlines, scholarship rounds, and club recruitments.',
    },
    {
        'icon': 'bolt',
        'tone': 'amber',
        'title': 'One-Click Applications',
        'text': 'Apply seamlessly with pre-filled profiles crafted for students and emerging professionals.',
    },
]

FOOTER_COLUMNS = [
    ('Explore', ['All Opportunities', 'Featured', 'Student Events', 'Upcoming Events']),
    ('Categories', ['Hackathons', 'Scholarships', 'Events', 'Student Clubs']),
    ('Company', ['About Us', 'Partner With Us', 'Careers', 'Press']),
    ('Legal', ['Privacy Policy', 'Terms of Service', 'Security']),
]


def _category_key(name):
    normalized = ''.join(
        character
        for character in unicodedata.normalize('NFD', name or '')
        if not unicodedata.combining(character)
    ).lower()
    if 'hack' in normalized:
        return 'hackathon'
    if any(term in normalized for term in ('scholar', 'bourse', 'grant')):
        return 'scholarship'
    if any(term in normalized for term in ('club', 'association')):
        return 'club'
    if any(term in normalized for term in ('event', 'conference', 'salon', 'stage')):
        return 'event'
    return None


def _format_event(event):
    category = event.get('categorie') or {}
    deadline = date.fromisoformat(event['dateLimite'])
    amount = event.get('montant')
    reward = ''
    if amount not in (None, ''):
        value = Decimal(str(amount))
        reward = (
            f'{value:,.0f}'
            if value == value.to_integral()
            else f'{value.normalize():,}'
        )
        if event.get('devise'):
            reward = f'{reward} {event["devise"]}'

    return {
        **event,
        'category_key': _category_key(category.get('nom') or '') or 'event',
        'category_label': category.get('nom') or 'Opportunity',
        'place': event.get('lieu') or 'Location not specified',
        'reward': reward,
        'deadline_display': deadline.strftime('%b %d, %Y').replace(' 0', ' '),
        'applications_open': deadline >= date.today(),
    }


def home(request):
    selected_category = request.GET.get('category', 'all')
    if selected_category not in {category['key'] for category in HOME_CATEGORIES}:
        selected_category = 'all'
    search = request.GET.get('search', '').strip()
    try:
        page = max(1, int(request.GET.get('page', '1')))
    except (TypeError, ValueError):
        page = 1

    category_ids = {}
    events = []
    total = 0
    events_error = ''

    try:
        categories_response = requests.get(
            f'{settings.EVENT_SERVICE_URL}/api/events/categories/',
            timeout=5,
        )
        categories_response.raise_for_status()
        category_data = categories_response.json()
        if not isinstance(category_data, list):
            raise ValueError('The event service returned an invalid category list.')
        category_ids = {
            key: item['id']
            for item in category_data
            if isinstance(item, dict)
            and (key := _category_key(item.get('nom', '')))
            and 'id' in item
        }

        if selected_category == 'all' or selected_category in category_ids:
            params = {'page': page}
            if search:
                params['search'] = search
            if selected_category != 'all':
                params['categorie'] = category_ids[selected_category]

            events_response = requests.get(
                f'{settings.EVENT_SERVICE_URL}/api/events/',
                params=params,
                timeout=5,
            )
            events_response.raise_for_status()
            events_data = events_response.json()
            if (
                not isinstance(events_data, dict)
                or not isinstance(events_data.get('results'), list)
                or not isinstance(events_data.get('count'), int)
            ):
                raise ValueError('The event service returned an invalid opportunity list.')
            events = [_format_event(event) for event in events_data['results']]
            total = events_data['count']
    except (requests.RequestException, ValueError, KeyError, TypeError, InvalidOperation):
        logger.exception('Could not load opportunities for the home page.')
        events = []
        total = 0
        events_error = 'The opportunities service is unavailable. Please try again.'

    page_size = 10
    total_pages = max(1, ceil(total / page_size))
    first_page = max(1, min(page - 1, total_pages - 2))
    page_numbers = range(first_page, min(total_pages, first_page + 2) + 1)

    return render(
        request,
        'core/home.html',
        {
            'page_title': 'FindOpp · Discover Your Next Opportunity',
            'categories': HOME_CATEGORIES,
            'offers': OFFERS,
            'features': FEATURES,
            'footer_columns': FOOTER_COLUMNS,
            'selected_category': selected_category,
            'search': search,
            'events': events,
            'events_error': events_error,
            'total': total,
            'page': page,
            'total_pages': total_pages,
            'page_numbers': page_numbers,
            'first_result': (page - 1) * page_size + 1 if total else 0,
            'last_result': min(page * page_size, total),
        },
    )


def health(request):
    return JsonResponse({'status': 'ok', 'service': 'web-frontend'})
