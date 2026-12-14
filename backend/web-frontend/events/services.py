
import requests
from django.conf import settings


def get_event(event_id):
    """Retrieve one public event from the Event microservice."""
    url = f"{settings.EVENT_SERVICE_URL}/api/events/{event_id}/"

    response = requests.get(url, timeout=10)

    if response.status_code == 404:
        return None

    response.raise_for_status()
    return response.json()


def get_suggestions():
    """Retrieve the nearest-deadline public events."""
    url = f"{settings.EVENT_SERVICE_URL}/api/events/suggestions/"

    response = requests.get(url, timeout=10)
    response.raise_for_status()

    data = response.json()

    # The React API documents this endpoint as a plain array.
    return data if isinstance(data, list) else []
