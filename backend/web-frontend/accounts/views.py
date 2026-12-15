import logging
import re
from pathlib import Path

import requests
from django.conf import settings
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

logger = logging.getLogger(__name__)
ORGANIZATION_TYPES = [
    ('UNIVERSITY', 'University'),
    ('COMPANY', 'Company'),
    ('NGO', 'NGO'),
    ('CLUB', 'Club'),
]
MAX_DOCUMENT_SIZE = 10 * 1024 * 1024
ALLOWED_DOCUMENT_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg'}


def _service_error(response, fallback):
    try:
        payload = response.json()
    except ValueError:
        return fallback

    if not isinstance(payload, dict):
        return fallback
    for key in ('detail', 'error', 'message'):
        message = payload.get(key)
        if message:
            if isinstance(message, (list, tuple)):
                return ' '.join(str(item) for item in message)
            return str(message)
    for field, messages in payload.items():
        message = messages[0] if isinstance(messages, list) and messages else messages
        if message:
            label = field.replace('_', ' ').capitalize()
            return str(message) if field == 'non_field_errors' else f'{label}: {message}'
    return fallback


def login_view(request):
    error = ''
    next_url = request.POST.get('next', request.GET.get('next', ''))

    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        if not email or not password:
            error = 'Enter your email address and password.'
        else:
            try:
                response = requests.post(
                    f'{settings.AUTH_SERVICE_URL}/api/auth/login/',
                    json={'email': email, 'password': password},
                    timeout=5,
                )
                if not response.ok:
                    error = _service_error(
                        response,
                        'We could not sign you in. Check your details and try again.',
                    )
                else:
                    tokens = response.json()
                    access_token = tokens.get('access')
                    refresh_token = tokens.get('refresh')
                    if not access_token:
                        raise ValueError('The authentication service did not return an access token.')

                    user_response = requests.get(
                        f'{settings.AUTH_SERVICE_URL}/api/auth/me/',
                        headers={'Authorization': f'Bearer {access_token}'},
                        timeout=5,
                    )
                    if not user_response.ok:
                        error = _service_error(
                            user_response,
                            'Your session could not be established. Please try again.',
                        )
                    else:
                        user = user_response.json()
                        if not isinstance(user, dict) or not user.get('role'):
                            raise ValueError('The authentication service returned an invalid user profile.')

                        request.session.cycle_key()
                        request.session['access_token'] = access_token
                        request.session['refresh_token'] = refresh_token or ''
                        request.session['user'] = {
                            'email': user.get('email', email),
                            'role': str(user['role']).lower(),
                        }
                        request.session.set_expiry(
                            60 * 60 * 24 * 14 if request.POST.get('remember') else 0
                        )

                        if next_url and url_has_allowed_host_and_scheme(
                            next_url,
                            allowed_hosts={request.get_host()},
                            require_https=request.is_secure(),
                        ):
                            return redirect(next_url)
                        if str(user['role']).upper() == 'ORGANIZER':
                            return redirect('organizer:overview')
                        if str(user['role']).upper() == 'ADMIN':
                            return redirect('dashboard:index')
                        return redirect('core:home')
            except requests.RequestException:
                logger.exception('Could not reach the authentication service during sign in.')
                error = 'The sign-in service is unavailable. Please try again.'
            except (ValueError, AttributeError):
                logger.exception('The authentication service returned an invalid sign-in response.')
                error = 'We could not complete sign in. Please try again.'

    return render(request, 'accounts/login.html', {
        'page_title': 'Sign In · FindOpp',
        'error': error,
        'next': next_url,
        'email': request.POST.get('email', ''),
    })


def register_view(request):
    error = ''
    registered = False

    if request.method == 'POST':
        organization_name = request.POST.get('organization_name', '').strip()
        organization_type = request.POST.get('organization_type', '')
        city = request.POST.get('city', '').strip()
        website = request.POST.get('website', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        document = request.FILES.get('official_document')

        if not all((organization_name, city, website, email)):
            error = 'Fill in the organization name, city, website and email address.'
        elif organization_type not in {value for value, _ in ORGANIZATION_TYPES}:
            error = 'Choose a valid organization type.'
        elif len(password) < 8 or not re.search(r'\d', password):
            error = 'Your password needs at least 8 characters, including a number.'
        elif document is None:
            error = 'Upload an official supporting document.'
        elif Path(document.name).suffix.lower() not in ALLOWED_DOCUMENT_EXTENSIONS:
            error = 'The document must be a PDF, PNG or JPG file.'
        elif document.size > MAX_DOCUMENT_SIZE:
            error = 'The document is larger than 10 MB.'
        else:
            if not re.match(r'^https?://', website, re.IGNORECASE):
                website = f'https://{website}'
            document.seek(0)
            try:
                response = requests.post(
                    f'{settings.AUTH_SERVICE_URL}/api/auth/register/',
                    data={
                        'organization_name': organization_name,
                        'organization_type': organization_type,
                        'city': city,
                        'website': website,
                        'email': email,
                        'password': password,
                    },
                    files={
                        'official_document': (
                            document.name,
                            document,
                            document.content_type or 'application/octet-stream',
                        ),
                    },
                    timeout=10,
                )
                if response.ok:
                    registered = True
                else:
                    error = _service_error(
                        response,
                        'We could not create your account. Please check your details and try again.',
                    )
            except requests.RequestException:
                logger.exception('Could not reach the authentication service during registration.')
                error = 'The sign-up service is unavailable. Please try again.'

    return render(request, 'accounts/register.html', {
        'page_title': 'Organizer Sign Up · FindOpp',
        'organization_types': ORGANIZATION_TYPES,
        'form_data': request.POST,
        'error': error,
        'registered': registered,
    })


def logout_view(request):
    request.session.flush()
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': 'Sign Out · FindOpp',
            'section_title': 'Signed Out',
            'section_description': 'You have been signed out of FindOpp.',
        },
    )
