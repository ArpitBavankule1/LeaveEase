"""
core/tests.py
=============
Automated test suite for LeaveEase public website pages, branding, and contact forms.
"""

from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from core.models import ContactMessage

User = get_user_model()


class PublicWebsiteTests(TestCase):
    """
    Test public-facing views: Home, About Us, Contact Us, Privacy, and Terms.
    """

    def setUp(self):
        self.client = Client()

    def test_home_page_renders_successfully(self):
        """Test home page responds with HTTP 200 and required branding & content."""
        response = self.client.get(reverse('core:home'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/home.html')
        self.assertTemplateUsed(response, 'public/base_public.html')

        # Check key sections and branding text
        self.assertContains(response, 'Simplifying College')
        self.assertContains(response, 'Leave Management')
        self.assertContains(response, 'Apply for Leave')
        self.assertContains(response, 'How It Works')
        self.assertContains(response, 'Student Applies')
        self.assertContains(response, 'Mentor Reviews')
        self.assertContains(response, 'Class Teacher Reviews')
        self.assertContains(response, 'HOD Final Approval')
        self.assertContains(response, 'ASM Institution')
        self.assertContains(response, 'Audyogik Shikshan Mandal')
        self.assertContains(response, 'asm-logo.png')
        self.assertContains(response, 'leaveease-logo.svg')

    def test_about_page_renders_successfully(self):
        """Test About Us page displays mission, vision, objectives, and approval process."""
        response = self.client.get(reverse('core:about'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/about.html')

        self.assertContains(response, 'About LeaveEase')
        self.assertContains(response, 'Who We Are')
        self.assertContains(response, 'Our Vision')
        self.assertContains(response, 'Our Mission')
        self.assertContains(response, 'Our Objectives')
        self.assertContains(response, 'Our Approval Process')
        self.assertContains(response, 'HOD &ndash; Final Decision')

    def test_contact_page_get(self):
        """Test Contact Us page renders contact information and form."""
        response = self.client.get(reverse('core:contact'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'public/contact.html')

        self.assertContains(response, 'Connect With Support')
        self.assertContains(response, 'support@leaveease.in')
        self.assertContains(response, '+91 98765 43210')
        self.assertContains(response, 'Send Us a Message')
        self.assertContains(response, 'id_full_name')
        self.assertContains(response, 'id_email')
        self.assertContains(response, 'id_subject')
        self.assertContains(response, 'id_message')

    def test_contact_form_submission_success(self):
        """Test submitting valid contact form creates record and shows success message."""
        payload = {
            'full_name': 'Rahul Sharma',
            'email': 'rahul.sharma@example.com',
            'subject': 'LEAVE_POLICY',
            'message': 'Hello, I have a question regarding medical leave document requirements.',
        }
        response = self.client.post(reverse('core:contact'), data=payload, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Thank you, Rahul Sharma!')

        # Verify database record
        msg = ContactMessage.objects.filter(email='rahul.sharma@example.com').first()
        self.assertIsNotNone(msg)
        self.assertEqual(msg.full_name, 'Rahul Sharma')
        self.assertEqual(msg.subject, 'LEAVE_POLICY')
        self.assertEqual(msg.is_resolved, False)
        self.assertIn('Rahul Sharma', str(msg))

    def test_contact_form_submission_invalid(self):
        """Test submitting invalid contact form (short message) renders validation error."""
        payload = {
            'full_name': 'R',
            'email': 'not-an-email',
            'subject': 'GENERAL',
            'message': 'short',
        }
        response = self.client.post(reverse('core:contact'), data=payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Please enter a valid full name')
        self.assertContains(response, 'Enter a valid email address')
        self.assertContains(response, 'Message is too short')

        # Verify no database record was created
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_apply_for_leave_button_context(self):
        """Test hero apply button routes unauthenticated users to login and students to apply."""
        # Unauthenticated
        response = self.client.get(reverse('core:home'))
        self.assertEqual(response.context['apply_url'], '/accounts/login/?next=/students/apply/')

        # Student user
        student_user = User.objects.create_user(
            username='std_test',
            email='std_test@example.com',
            password='Password123!',
            role=User.Role.STUDENT,
        )
        self.client.force_login(student_user)
        response_auth = self.client.get(reverse('core:home'))
        self.assertEqual(response_auth.context['apply_url'], '/students/apply/')

    def test_privacy_and_terms_pages(self):
        """Test Privacy Policy and Terms and Conditions pages render with 200 OK."""
        res_priv = self.client.get(reverse('core:privacy'))
        self.assertEqual(res_priv.status_code, 200)
        self.assertContains(res_priv, 'Privacy Policy')

        res_terms = self.client.get(reverse('core:terms'))
        self.assertEqual(res_terms.status_code, 200)
        self.assertContains(res_terms, 'Terms and Conditions')

    def test_auth_pages_contain_home_page_notation(self):
        """Test Login, Student Registration, and Staff Registration pages contain footer Home navigation."""
        home_url = reverse('core:home')
        auth_urls = [
            reverse('accounts:login'),
            reverse('accounts:register_student'),
            reverse('accounts:register_staff'),
        ]
        for url in auth_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'Return to Home Page')
            self.assertContains(response, f'href="{home_url}"')
            self.assertNotContains(response, 'auth-home-nav')

    def test_vercel_proxy_and_favicon_configuration(self):
        """Test Vercel forwarded HTTPS host renders 200 and /favicon.ico does not 404."""
        home_resp = self.client.get(
            '/',
            HTTP_HOST='leave-ease-pi.vercel.app',
            HTTP_X_FORWARDED_PROTO='https',
        )
        self.assertEqual(home_resp.status_code, 200)
        fav_resp = self.client.get('/favicon.ico')
        self.assertEqual(fav_resp.status_code, 302)
        self.assertIn('/static/images/asm_logo.png', fav_resp['Location'])
