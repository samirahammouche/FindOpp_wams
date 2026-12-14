"""Organizer space: every page is rendered by Django (templates/organizer/*.html).

The data comes from the other microservices through organizer/services.py, with the
access token that the sign-in view stored in the session.
"""
import re
from functools import wraps
from urllib.parse import quote, urlencode

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from . import services

ORG_TYPE_VALUES = {t['value'] for t in services.ORG_TYPES}
PROFILE_TEXT_FIELDS = ['name', 'org_type', 'city', 'description', 'website', 'linkedin', 'instagram']
URL_PATTERN = re.compile(r'^https?://\S+\.\S+')
MAX_IMAGE_SIZE = 5 * 1024 * 1024


# ---------------------------------------------------------------- helpers

def _login_redirect(request):
    return redirect(f"{reverse('accounts:login')}?next={quote(request.get_full_path())}")


def organizer_page(view):
    """Only a signed-in organizer enters; errors of the services become a friendly page."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        user = request.session.get('user') or {}
        if not request.session.get('access_token') or user.get('role') != 'organizer':
            return _login_redirect(request)
        try:
            return view(request, *args, **kwargs)
        except services.Unauthorized:
            request.session.flush()
            return _login_redirect(request)
        except services.ProfileMissing:
            return _error(request, 'Profile not found', 'Your organization profile does not exist yet.', 404)
        except services.ServiceUnavailable as error:
            return _error(request, "We'll be right back", str(error), 503)
    return wrapper


def _error(request, title, text, status):
    return render(request, 'organizer/error.html', {
        'page_title': f'{title} · FindOpp', 'error_title': title, 'error_text': text,
    }, status=status)


def _page(request, title, active, **extra):
    """Values every organizer page needs (sidebar, title)."""
    return {
        'page_title': f'{title} · FindOpp',
        'nav_active': active,
        'organization': services.get_organization(request),
        **extra,
    }


def _positive_int(value, default=1):
    try:
        return max(int(value), 1)
    except (TypeError, ValueError):
        return default


def _list_url(params, **changes):
    """Address of "My publications" with some filters changed ("" removes a filter)."""
    query = {k: v for k, v in params.items() if v}
    for key, value in changes.items():
        if value:
            query[key] = value
        else:
            query.pop(key, None)
    base = reverse('organizer:publications')
    return f'{base}?{urlencode(query)}' if query else base


def _safe_next(request, default):
    target = request.POST.get('next', '')
    return target if target.startswith('/organizer/') else default


# ---------------------------------------------------------------- overview and publications

@organizer_page
def overview(request):
    dashboard = services.get_dashboard(request)
    latest = services.list_publications(request, ordering='newest')
    return render(request, 'organizer/overview.html', _page(
        request, 'Organizer Overview', 'overview',
        dashboard=dashboard, kpis=dashboard['kpis'], chart=dashboard['chart'],
        latest=latest, publications=latest['results'], next_url=request.get_full_path(),
    ))


@organizer_page
def publications(request):
    filters = {
        'search': request.GET.get('search', '').strip(),
        'status': request.GET.get('status', ''),
        'category': request.GET.get('category', ''),
        'ordering': request.GET.get('ordering', ''),
    }
    result = services.list_publications(
        request, status=filters['status'], search=filters['search'], category=filters['category'],
        ordering=filters['ordering'] or 'newest', page=_positive_int(request.GET.get('page')))

    tabs = [{
        'label': tab['label'], 'count': result['counts'][tab['value'] or 'all'],
        'href': _list_url(filters, status=tab['value'], page=''), 'active': tab['value'] == filters['status'],
    } for tab in services.TABS]

    page, last = result['page'], result['last']
    pagination = {
        'shown': len(result['results']), 'count': result['count'], 'page': page, 'last': last,
        'previous': _list_url(filters, page=str(page - 1) if page > 2 else '') if page > 1 else '',
        'next': _list_url(filters, page=str(page + 1)) if page < last else '',
        'numbers': [{'number': n, 'href': _list_url(filters, page=str(n) if n > 1 else ''), 'active': n == page}
                    for n in range(1, last + 1)],
    }
    return render(request, 'organizer/publications.html', _page(
        request, 'My Publications', 'publications',
        filters=filters, tabs=tabs, publications=result['results'], pagination=pagination,
        statuses=services.STATUS_FILTER, categories=services.CATEGORIES, orderings=services.ORDERINGS,
        next_url=request.get_full_path(),
    ))


@require_POST
@organizer_page
def publication_submit(request, publication_id):
    try:
        services.submit_publication(request, publication_id)
        messages.success(request, 'Publication submitted for review.')
    except services.ApiError as error:
        if error.status == 404:
            messages.error(request, 'This publication does not exist.')
        elif isinstance(error.data, dict) and 'detail' in error.data:
            messages.error(request, 'Only a draft or a rejected publication can be submitted.')
        else:
            messages.error(request, 'This publication is incomplete. Fill in the missing fields.')
            return redirect('organizer:publication_edit', publication_id=publication_id)
    return redirect(_safe_next(request, reverse('organizer:publications')))


@require_POST
@organizer_page
def publication_duplicate(request, publication_id):
    try:
        copy = services.duplicate_publication(request, publication_id)
        messages.success(request, f'Draft “{copy["title"]}” created.')
    except services.ApiError:
        messages.error(request, 'This publication could not be duplicated.')
    return redirect(_safe_next(request, reverse('organizer:publications')))


@require_POST
@organizer_page
def publication_delete(request, publication_id):
    try:
        services.delete_publication(request, publication_id)
        messages.success(request, 'The publication was deleted.')
    except services.ApiError:
        messages.error(request, 'This publication could not be deleted.')
    return redirect(_safe_next(request, reverse('organizer:publications')))


# ---------------------------------------------------------------- create / edit a publication

def _form_context(request, publication, values, errors):
    status = publication['status'] if publication else 'draft'
    return _page(
        request, 'Edit Publication' if publication else 'Create Publication',
        'publications' if publication else 'create',
        publication=publication, values=values, errors=errors, status=status,
        status_label=publication['status_label'] if publication else 'Draft',
        can_submit=publication is None or status in ('draft', 'rejected'),
        categories=services.CATEGORIES, currencies=services.CURRENCIES,
    )


def _publication_form(request, publication=None):
    if request.method == 'POST':
        values = services.values_from_request(request.POST)
        action = request.POST.get('action', 'draft')
        errors = services.validate(values)
        if errors:
            messages.error(request, 'Please fix the highlighted fields.')
            return render(request, 'organizer/publication_form.html', _form_context(request, publication, values, errors))

        try:
            saved = (services.update_publication(request, publication['id'], values) if publication
                     else services.create_publication(request, values))
        except services.ApiError as error:
            if error.status != 400:
                raise
            messages.error(request, 'Please fix the highlighted fields.')
            fields = {k: v for k, v in error.errors.items() if k in services.EMPTY_PUBLICATION}
            fields['general'] = ' '.join(v for k, v in error.errors.items() if k not in services.EMPTY_PUBLICATION)
            return render(request, 'organizer/publication_form.html',
                          _form_context(request, publication, values, {k: v for k, v in fields.items() if v}))

        if action == 'submit' and saved['status'] in ('draft', 'rejected'):
            try:
                saved = services.submit_publication(request, saved['id'])
                messages.success(request, f'“{saved["title"]}” was submitted for review.')
            except services.ApiError as error:
                if error.status != 400:
                    raise
                messages.warning(request, 'Saved as a draft. Complete the highlighted fields to submit it.')
                request.session['publication_errors'] = {
                    k: v for k, v in error.errors.items() if k in services.EMPTY_PUBLICATION or k == 'general'}
                return redirect('organizer:publication_edit', publication_id=saved['id'])
        else:
            messages.success(request, f'“{saved["title"]}” was saved.')
        return redirect('organizer:publications')

    if publication:
        values = services.values_from_publication(publication)
    else:
        category = request.GET.get('category')
        values = {**services.EMPTY_PUBLICATION,
                  'category': category if category in {c['value'] for c in services.CATEGORIES} else 'hackathon'}
    errors = request.session.pop('publication_errors', {}) if publication else {}
    return render(request, 'organizer/publication_form.html', _form_context(request, publication, values, errors))


@organizer_page
def publication_create(request):
    return _publication_form(request)


@organizer_page
def publication_edit(request, publication_id):
    try:
        publication = services.get_publication(request, publication_id)
    except services.ApiError as error:
        if error.status == 404:
            return not_found(request)
        raise
    if publication['status'] == 'expired':
        messages.error(request, 'An expired publication can no longer be edited.')
        return redirect('organizer:publications')
    return _publication_form(request, publication)


# ---------------------------------------------------------------- profile and settings

@organizer_page
def profile(request):
    data = services.get_profile(request)
    services.get_organization(request, refresh=True)     # keep the sidebar up to date
    return render(request, 'organizer/profile.html', _page(request, 'Organizer Profile', 'profile', profile=data))


def _profile_errors(values, logo, cover):
    errors = {}
    if not values['name']:
        errors['name'] = 'This field is required.'
    if not values['city']:
        errors['city'] = 'This field is required.'
    if values['org_type'] not in ORG_TYPE_VALUES:
        errors['org_type'] = 'Choose a valid type.'
    for field in ('website', 'linkedin', 'instagram'):
        if values[field] and not URL_PATTERN.match(values[field]):
            errors[field] = 'Enter a valid URL.'
    for field, file in (('logo', logo), ('cover_image', cover)):
        if file and file.size > MAX_IMAGE_SIZE:
            errors[field] = 'The image is larger than 5 MB.'
        elif file and not (file.content_type or '').startswith('image/'):
            errors[field] = 'Choose a JPG, PNG or WEBP image.'
    return errors


@organizer_page
def profile_edit(request):
    current = services.get_profile(request)
    errors = {}
    if request.method == 'POST':
        values = {f: request.POST.get(f, '').strip() for f in PROFILE_TEXT_FIELDS}
        logo, cover = request.FILES.get('logo'), request.FILES.get('cover_image')
        errors = _profile_errors(values, logo, cover)
        if not errors:
            try:
                services.update_profile(request, values, logo=logo, cover=cover)
                services.get_organization(request, refresh=True)
                messages.success(request, 'Profile updated.')
                return redirect('organizer:profile')
            except services.ApiError as error:
                if error.status != 400:
                    messages.error(request, 'The profile could not be saved. Please try again.')
                else:
                    errors = error.errors
    else:
        values = {f: current.get(f) or '' for f in PROFILE_TEXT_FIELDS}
    return render(request, 'organizer/profile_edit.html', _page(
        request, 'Edit Profile', 'profile', values=values, errors=errors, org_types=services.ORG_TYPES))


@organizer_page
def settings_view(request):
    current = services.get_settings(request)
    contact = {'contact_email': current.get('contact_email', ''), 'phone': current.get('phone') or ''}
    contact_errors, password_errors = {}, {}

    if request.method == 'POST':
        if request.POST.get('form') == 'password':
            old, new, confirm = (request.POST.get(k, '') for k in ('old_password', 'new_password', 'confirm_password'))
            if not old:
                password_errors['old_password'] = 'This field is required.'
            if len(new) < 8:
                password_errors['new_password'] = 'Ensure this field has at least 8 characters.'
            if new != confirm:
                password_errors['confirm_password'] = 'The two passwords are different.'
            if not password_errors:
                try:
                    services.change_password(request, old, new)
                    messages.success(request, 'Password changed.')
                    return redirect('organizer:settings')
                except services.ApiError as error:
                    password_errors = {k: v for k, v in error.errors.items()
                                       if k in ('old_password', 'new_password', 'general')} or {
                        'general': 'The password could not be changed.'}
        else:
            contact = {'contact_email': request.POST.get('contact_email', '').strip(),
                       'phone': request.POST.get('phone', '').strip()}
            if not re.match(r'^\S+@\S+\.\S+$', contact['contact_email']):
                contact_errors['contact_email'] = 'Enter a valid email address.'
            if not contact_errors:
                try:
                    services.update_settings(request, contact)
                    messages.success(request, 'Contact details saved.')
                    return redirect('organizer:settings')
                except services.ApiError as error:
                    contact_errors = {k: v for k, v in error.errors.items() if k in ('contact_email', 'phone')}

    return render(request, 'organizer/settings.html', _page(
        request, 'Settings', 'settings', contact=contact,
        contact_errors=contact_errors, password_errors=password_errors))


# ---------------------------------------------------------------- not found

@organizer_page
def not_found(request, *args, **kwargs):
    return render(request, 'organizer/not_found.html', _page(request, 'Page not found', ''), status=404)
