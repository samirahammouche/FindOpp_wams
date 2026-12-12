from django.shortcuts import render


def event_list(request):
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': 'Opportunities · FindOpp',
            'section_title': 'Opportunities',
            'section_description': 'Public event listing will be migrated in the events phase.',
        },
    )


def event_detail(request, event_id):
    return render(
        request,
        'core/placeholder.html',
        {
            'page_title': f'Event #{event_id} · FindOpp',
            'section_title': f'Opportunity #{event_id}',
            'section_description': 'Event details template will be migrated in the next phase.',
        },
    )
