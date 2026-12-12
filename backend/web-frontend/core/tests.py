from unittest.mock import Mock, patch

import requests
from django.contrib.staticfiles import finders
from django.test import TestCase
from django.urls import reverse


class Phase1SmokeTests(TestCase):
    def test_routes_render_with_their_page_layouts(self):
        route_names = [
            ("core:home", {}),
            ("accounts:login", {}),
            ("accounts:register", {}),
            ("accounts:logout", {}),
            ("events:list", {}),
            ("events:detail", {"event_id": 1}),
            ("organizer:overview", {}),
            ("organizer:publications", {}),
            ("organizer:publication_create", {}),
            ("organizer:publication_edit", {"publication_id": 1}),
            ("organizer:profile", {}),
            ("organizer:profile_edit", {}),
        ]
        categories_response = Mock()
        categories_response.json.return_value = []
        events_response = Mock()
        events_response.json.return_value = {'count': 0, 'results': []}

        with patch(
            'core.views.requests.get',
            side_effect=[categories_response, events_response],
        ):
            for name, kwargs in route_names:
                response = self.client.get(reverse(name, kwargs=kwargs))
                self.assertEqual(response.status_code, 200, msg=f"Failed route {name}")
                self.assertContains(response, "/static/css/site.css")
                self.assertContains(response, "/static/js/site.js")
                if name == 'core:home':
                    self.assertContains(response, 'class="hm-nav"')
                    self.assertContains(response, "/static/css/home.css")
                elif name in ('accounts:login', 'accounts:register'):
                    self.assertContains(response, 'class="si-hero"')
                    self.assertContains(response, "/static/css/signin.css")
                else:
                    self.assertContains(response, 'class="site-header"')
                    self.assertContains(response, 'class="site-footer"')

    @patch('core.views.requests.get')
    def test_home_filters_and_renders_service_opportunities(self, mock_get):
        categories_response = Mock()
        categories_response.json.return_value = [{'id': 4, 'nom': 'Scholarships'}]
        events_response = Mock()
        events_response.json.return_value = {
            'count': 1,
            'results': [{
                'id': 23,
                'titre': 'Research Grant',
                'dateLimite': '2027-01-05',
                'montant': '1000.00',
                'devise': 'USD',
                'organisateurId': 7,
                'categorie': {'nom': 'Scholarships'},
                'lieu': 'Algiers',
            }],
        }
        mock_get.side_effect = [categories_response, events_response]

        response = self.client.get(
            reverse('core:home'),
            {'category': 'scholarship', 'search': 'research', 'page': '2'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Research Grant')
        self.assertContains(response, '1,000 USD')
        self.assertEqual(mock_get.call_args.kwargs['params'], {
            'page': 2,
            'search': 'research',
            'categorie': 4,
        })

    @patch('core.views.requests.get', side_effect=requests.ConnectionError('network failure'))
    def test_home_surfaces_opportunity_service_failure(self, _mock_get):
        response = self.client.get(reverse('core:home'))
        self.assertContains(response, 'The opportunities service is unavailable.')

    def test_health_endpoint(self):
        response = self.client.get(reverse("core:health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "web-frontend"})

    def test_static_assets_discovered(self):
        required_assets = [
            "css/base.css",
            "css/site.css",
            "css/home.css",
            "css/event_details.css",
            "css/signin.css",
            "css/signup.css",
            "css/organizer.css",
            "css/admin/AdminLayout.css",
            "js/site.js",
            "images/logo.svg",
            "images/favicon.svg",
            "images/signin-hero.jpg",
        ]
        for asset in required_assets:
            self.assertIsNotNone(finders.find(asset), msg=f"Missing static asset: {asset}")
