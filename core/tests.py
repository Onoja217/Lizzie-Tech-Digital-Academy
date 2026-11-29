from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import ContactMessage, Course, Enrollment, Instructor, StudentEnrollment


class AcademyPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.instructor = Instructor.objects.create(
            name='Lizzie Morgan',
            role='Founder & Instructor',
            bio='Digital skills educator.',
        )
        cls.course = Course.objects.create(
            title='Web Development Foundations',
            slug='web-development-foundations',
            category='Development',
            short_description='Build responsive websites.',
            description='Learn HTML, CSS, and JavaScript.',
            instructor=cls.instructor,
            level=Course.Level.BEGINNER,
            duration='8 weeks',
            format='Live online',
            featured=True,
        )

    def test_home_page_lists_featured_course(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.course.title)

    def test_course_list_filter(self):
        response = self.client.get(reverse('course_list'), {'category': 'Development'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.course.title)

    def test_course_detail_page(self):
        response = self.client.get(self.course.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Enquire about this course')

    def test_unpublished_course_returns_404(self):
        self.course.published = False
        self.course.save()
        response = self.client.get(self.course.get_absolute_url())
        self.assertEqual(response.status_code, 404)

    def test_enquiry_creates_record(self):
        response = self.client.post(self.course.get_absolute_url(), {
            'name': 'Ada Student',
            'email': 'ada@example.com',
            'phone': '555-0100',
            'message': 'I would like to join.',
        })
        self.assertRedirects(response, self.course.get_absolute_url())
        self.assertTrue(Enrollment.objects.filter(
            course=self.course,
            email='ada@example.com',
        ).exists())

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)

    def test_registration_creates_student_and_profile(self):
        response = self.client.post(reverse('register'), {
            'full_name': 'Ada Lovelace',
            'email': 'ada.student@example.com',
            'phone': '555-0101',
            'course': self.course.pk,
            'password1': 'StrongStudentPass!2026',
            'password2': 'StrongStudentPass!2026',
        })
        self.assertRedirects(response, reverse('dashboard'))
        user = User.objects.get(email='ada.student@example.com')
        self.assertTrue(hasattr(user, 'academy_profile'))
        self.assertTrue(StudentEnrollment.objects.filter(student=user, course=self.course).exists())

    def test_authenticated_user_can_enrol(self):
        user = User.objects.create_user(username='student', email='student@example.com', password='StrongPass!2026')
        self.client.login(username='student', password='StrongPass!2026')
        response = self.client.post(reverse('course_enroll', args=[self.course.slug]))
        self.assertRedirects(response, reverse('dashboard'))
        self.assertTrue(StudentEnrollment.objects.filter(student=user, course=self.course).exists())

    def test_opportunities_faq_and_seo_endpoints(self):
        self.assertEqual(self.client.get(reverse('opportunities')).status_code, 200)
        self.assertEqual(self.client.get(reverse('faq')).status_code, 200)
        self.assertEqual(self.client.get(reverse('robots')).status_code, 200)
        self.assertEqual(self.client.get(reverse('django.contrib.sitemaps.views.sitemap')).status_code, 200)

    def test_contact_page_persists_valid_submission(self):
        response = self.client.post(reverse('contact'), {
            'name': 'Grace Student',
            'email': 'grace@example.com',
            'subject': 'Course information',
            'message': 'Please send programme details.',
        })
        self.assertRedirects(response, reverse('contact'))
        enquiry = ContactMessage.objects.get(email='grace@example.com')
        self.assertEqual(enquiry.subject, 'Course information')
        self.assertTrue(enquiry.notification_accepted)

    @patch('core.views.EmailMessage.send', side_effect=OSError('SMTP unavailable'))
    def test_contact_submission_is_saved_when_email_fails(self, mocked_send):
        response = self.client.post(reverse('contact'), {
            'name': 'Grace Student',
            'email': 'grace@example.com',
            'subject': 'Course information',
            'message': 'Please send programme details.',
        })
        self.assertRedirects(response, reverse('contact'))
        enquiry = ContactMessage.objects.get(email='grace@example.com')
        self.assertFalse(enquiry.notification_accepted)
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_dashboard_only_shows_current_students_enrolments(self):
        another_student = User.objects.create_user(username='another', password='StrongPass!2026')
        StudentEnrollment.objects.create(student=another_student, course=self.course)
        own_course = Course.objects.create(
            title='Python Basics',
            slug='python-basics',
            category='Development',
            short_description='Learn Python basics.',
            description='Python course.',
            duration='4 weeks',
        )
        current_student = User.objects.create_user(username='current', password='StrongPass!2026')
        StudentEnrollment.objects.create(student=current_student, course=own_course)
        self.client.login(username='current', password='StrongPass!2026')
        response = self.client.get(reverse('dashboard'))
        self.assertContains(response, 'Python Basics')
        self.assertNotContains(response, self.course.title)

    def test_course_enrolment_rejects_get_without_creating_record(self):
        user = User.objects.create_user(username='get-student', password='StrongPass!2026')
        self.client.login(username='get-student', password='StrongPass!2026')
        response = self.client.get(reverse('course_enroll', args=[self.course.slug]))
        self.assertEqual(response.status_code, 405)
        self.assertFalse(StudentEnrollment.objects.filter(student=user, course=self.course).exists())

    def test_course_enrolment_accepts_post(self):
        user = User.objects.create_user(username='post-student', password='StrongPass!2026')
        self.client.login(username='post-student', password='StrongPass!2026')
        response = self.client.post(reverse('course_enroll', args=[self.course.slug]))
        self.assertRedirects(response, reverse('dashboard'))
        self.assertTrue(StudentEnrollment.objects.filter(student=user, course=self.course).exists())
