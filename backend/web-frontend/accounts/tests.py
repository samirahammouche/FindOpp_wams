from unittest.mock import Mock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse


class AccountTemplateTests(TestCase):
    def test_login_posts_credentials_to_auth_service_and_starts_session(self):
        login_response = Mock()
        login_response.ok = True
        login_response.json.return_value = {'access': 'access-token', 'refresh': 'refresh-token'}
        user_response = Mock()
        user_response.ok = True
        user_response.json.return_value = {'email': 'organizer@example.com', 'role': 'ORGANIZER'}

        with patch('accounts.views.requests.post', return_value=login_response) as post, patch(
            'accounts.views.requests.get',
            return_value=user_response,
        ):
            response = self.client.post(reverse('accounts:login'), {
                'email': 'organizer@example.com',
                'password': 'correct-password',
                'remember': 'on',
            })

        self.assertRedirects(response, reverse('organizer:overview'))
        self.assertEqual(post.call_args.kwargs['json'], {
            'email': 'organizer@example.com',
            'password': 'correct-password',
        })
        self.assertEqual(self.client.session['access_token'], 'access-token')
        self.assertEqual(self.client.session['user']['role'], 'organizer')

    @patch('accounts.views.requests.post')
    def test_registration_forwards_document_and_confirms_success(self, post):
        response_from_service = Mock()
        response_from_service.ok = True
        post.return_value = response_from_service

        response = self.client.post(reverse('accounts:register'), {
            'organization_name': 'FindOpp University',
            'organization_type': 'UNIVERSITY',
            'city': 'Algiers',
            'website': 'example.edu',
            'email': 'admin@example.edu',
            'password': 'strongpass1',
            'official_document': SimpleUploadedFile(
                'proof.pdf',
                b'proof',
                content_type='application/pdf',
            ),
        })

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['registered'])
        self.assertEqual(post.call_args.kwargs['data']['website'], 'https://example.edu')
        self.assertContains(response, 'Your account is created.')

    def test_registration_requires_official_document(self):
        response = self.client.post(reverse('accounts:register'), {
            'organization_name': 'FindOpp University',
            'organization_type': 'UNIVERSITY',
            'city': 'Algiers',
            'website': 'https://example.edu',
            'email': 'admin@example.edu',
            'password': 'strongpass1',
        })

        self.assertContains(response, 'Upload an official supporting document.')

    def test_logout_clears_the_django_session(self):
        session = self.client.session
        session['access_token'] = 'access-token'
        session.save()

        response = self.client.get(reverse('accounts:logout'))

        self.assertEqual(response.status_code, 200)
        self.assertNotIn('access_token', self.client.session)
