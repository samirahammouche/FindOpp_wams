from django.shortcuts import render


def overview(request):
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': 'Organizer Overview · FindOpp',
            'section_title': 'Organizer Space',
            'section_description': 'Organizer overview will be migrated in a later phase.',
        },
    )


def publications(request):
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': 'My Publications · FindOpp',
            'section_title': 'My Publications',
            'section_description': 'Organizer publications list will be migrated in a later phase.',
        },
    )


def publication_create(request):
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': 'Create Publication · FindOpp',
            'section_title': 'Create Publication',
            'section_description': 'Publication form will be migrated in a later phase.',
        },
    )


def publication_edit(request, publication_id):
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': f'Edit Publication #{publication_id} · FindOpp',
            'section_title': f'Edit Publication #{publication_id}',
            'section_description': 'Publication edit form will be migrated in a later phase.',
        },
    )


def profile(request):
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': 'Organizer Profile · FindOpp',
            'section_title': 'Organization Profile',
            'section_description': 'Organizer profile will be migrated in a later phase.',
        },
    )


def profile_edit(request):
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': 'Edit Profile · FindOpp',
            'section_title': 'Edit Organization Profile',
            'section_description': 'Profile edit form will be migrated in a later phase.',
        },
    )
