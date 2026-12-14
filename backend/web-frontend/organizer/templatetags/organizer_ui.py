"""Small display helpers of the organizer templates: icons, "doodles", logo and date/number filters."""
import os
from datetime import date

from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()

# 24x24 line icons (paths) and the colours of the hand-drawn "doodles".
ICONS = {
    'overview': 'M3 5h18v11H3z M8 20h8 M12 16v4 M7 12.5l3-3 3 2 4-4',
    'book': 'M3 5.5c3-1.2 6-1.2 9 .8 3-2 6-2 9-.8V19c-3-1.2-6-1.2-9 .8-3-2-6-2-9-.8z M12 6.3v13.5 M5.5 9h4 M5.5 12h4 M14.5 9h4 M14.5 12h4',
    'code': 'M8 7l-5 5 5 5 M16 7l5 5-5 5 M14 4l-4 16',
    'cap': 'M2 9l10-5 10 5-10 5z M6 11v5c3 2.5 9 2.5 12 0v-5 M22 9v5',
    'puzzle': 'M10 3h4v2.2a1.8 1.8 0 1 0 3.6 0V3H21v5.5h-2.2a1.8 1.8 0 1 0 0 3.6H21V21h-5.5v-2.2a1.8 1.8 0 1 0-3.6 0V21H3v-5.5h2.2a1.8 1.8 0 1 0 0-3.6H3V3h7',
    'globe': 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M3 12h18 M12 3c2.5 2.7 3.8 5.7 3.8 9s-1.3 6.3-3.8 9c-2.5-2.7-3.8-5.7-3.8-9S9.5 5.7 12 3z',
    'medal': 'M12 3a6 6 0 1 0 0 12 6 6 0 0 0 0-12z M9.5 9l2 2 3.5-3.5 M8.5 14l-1.5 7 5-2.5 5 2.5-1.5-7',
    'calendar': 'M4 6h16v14H4z M4 10h16 M8 3v4 M16 3v4 M7.5 13.5h2 M11 13.5h2 M7.5 16.5h2 M17 14.5a3 3 0 1 0 0 6 3 3 0 0 0 0-6z M17 16v1.5l1 .8',
    'bell': 'M6 16v-5a6 6 0 0 1 12 0v5l1.5 2h-15z M10 21h4',
    'search': 'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14z M20 20l-4-4',
    'image': 'M3 5h18v14H3z M3 16l5-5 4 4 3-3 6 6 M15.5 8.5h.01',
    'plus': 'M12 5v14 M5 12h14',
    'arrow': 'M5 12h14 M13 6l6 6-6 6',
}

# blob colour, line colour
COLORS = {
    'blue': ('#A9C6F0', '#1E4E8C'),
    'mint': ('#A8E3D2', '#1D6B4C'),
    'yellow': ('#F6D58A', '#7A5200'),
    'pink': ('#F4A7B9', '#9C3550'),
    'lavender': ('#CFC6F2', '#4B3E75'),
}

BLOB = 'M12 1.6c5.2 0 10.4 2.7 10.4 8.6 0 6.9-4.8 12.4-10.8 12.4C5.4 22.6 1.6 18 1.6 12.2 1.6 6.1 6.5 1.6 12 1.6z'

CATEGORY_STYLE = {
    'hackathon': ('code', 'blue'),
    'scholarship': ('medal', 'mint'),
    'event': ('calendar', 'yellow'),
    'club': ('puzzle', 'pink'),
}


@register.simple_tag
def doodle(name, color='blue', size=44):
    """Hand-drawn style icon on a coloured blob."""
    fill, stroke = COLORS.get(color, COLORS['blue'])
    return format_html(
        '<svg class="doodle" width="{size}" height="{size}" viewBox="0 0 24 24" aria-hidden="true">'
        '<path d="{blob}" fill="{fill}" transform="translate(-1 1)"/>'
        '<path d="{path}" fill="none" stroke="{stroke}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg>',
        size=size, blob=BLOB, fill=fill, path=ICONS.get(name, ''), stroke=stroke)


@register.simple_tag
def category_doodle(category, size=44):
    name, color = CATEGORY_STYLE.get(category, ('book', 'blue'))
    return doodle(name, color, size)


@register.simple_tag
def icon(name, size=18):
    """Simple line icon."""
    return format_html(
        '<svg class="icon" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{path}"/></svg>',
        size=size, path=ICONS.get(name, ''))


@register.simple_tag
def logo(variant='dark', size=40):
    """FindOpp logo: magnifier + pin + sparkle. "light" = white version for dark backgrounds."""
    return format_html(
        '<span class="logo logo--{variant}">'
        '<svg width="{size}" height="{size}" viewBox="0 0 100 100" fill="none" stroke="currentColor" aria-hidden="true">'
        '<path d="M72.5 42.7A30 30 0 1 1 58.1 25.5" stroke-width="9"/>'
        '<path d="M66 74 84 92" stroke-width="10" stroke-linecap="round"/>'
        '<path d="M47 43 66 23" stroke-width="7" stroke-linecap="round"/>'
        '<path fill="currentColor" stroke="none" fill-rule="evenodd" '
        'd="M40 76C33.5 67.5 27 61.5 27 51a13 13 0 0 1 26 0c0 10.5-6.5 16.5-13 25zm0-20a5 5 0 1 0 0-10 5 5 0 0 0 0 10z"/>'
        '<path fill="currentColor" stroke="none" '
        'd="M79 1c1.7 8.7 4.3 11.3 13 13-8.7 1.7-11.3 4.3-13 13-1.7-8.7-4.3-11.3-13-13 8.7-1.7 11.3-4.3 13-13z"/>'
        '</svg><span class="logo__text">FindOpp</span></span>',
        variant=variant, size=size)


@register.filter
def spaced(value):
    """24860 -> "24 860" (French style thousands, like the design)."""
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return value
    return f'{number:,}'.replace(',', ' ')


@register.filter
def plural(count):
    return '' if count == 1 else 's'


@register.filter
def long_date(iso):
    """'2027-01-15' -> '15 January 2027'."""
    try:
        day = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return ''
    return f'{day.day} {day.strftime("%B")} {day.year}'


@register.filter
def get_item(mapping, key):
    """{{ counts|get_item:"draft" }}"""
    try:
        return mapping.get(key, 0)
    except AttributeError:
        return 0


@register.filter
def stagger(index):
    """Entrance animation: blocks appear one after the other (--i is read by the CSS)."""
    try:
        return mark_safe(f'--i:{min(int(index), 14)}')
    except (TypeError, ValueError):
        return mark_safe('--i:0')


@register.filter
def media(path):
    """Uploaded files come as "/organizer-media/x.png". Behind Traefik that address works as it is;
    when the pages are served on their own, set ORGANIZER_MEDIA_BASE (for example http://127.0.0.1:8004)."""
    if not path:
        return ''
    return path if str(path).startswith('http') else f"{os.environ.get('ORGANIZER_MEDIA_BASE', '').rstrip('/')}{path}"
