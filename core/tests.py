import hashlib
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import signing
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import ContactMessage, Course, CourseMaterial, Enrollment, Instructor, StudentEnrollment


@override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
class AcademyPageTests(TestCase):
    def setUp(self):
        cache.clear()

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

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_registration_creates_inactive_student_and_sends_verification(self):
        response = self.client.post(reverse('register'), {
            'full_name': 'Ada Lovelace',
            'email': 'ada.student@example.com',
            'phone': '555-0101',
            'course': self.course.pk,
            'password1': 'StrongStudentPass!2026',
            'password2': 'StrongStudentPass!2026',
        })
        self.assertRedirects(response, reverse('verification_sent'))
        user = User.objects.get(email='ada.student@example.com')
        self.assertFalse(user.is_active)
        self.assertTrue(hasattr(user, 'academy_profile'))
        self.assertTrue(StudentEnrollment.objects.filter(student=user, course=self.course).exists())
        from django.core import mail
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/verify-email/', mail.outbox[0].body)

    def test_email_verification_activates_account_and_link_cannot_be_reused(self):
        user = User.objects.create_user(
            username='verify@example.com',
            email='verify@example.com',
            password='StrongStudentPass!2026',
            is_active=False,
        )
        token = signing.dumps(
            {'user_id': user.pk, 'email_hash': hashlib.sha256(user.email.lower().encode()).hexdigest()},
            salt='core.email-verification',
        )
        response = self.client.get(reverse('verify_email', kwargs={'token': token}))
        self.assertRedirects(response, reverse('dashboard'))
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertEqual(self.client.get(reverse('dashboard')).status_code, 200)

        repeated = self.client.get(reverse('verify_email', kwargs={'token': token}))
        self.assertRedirects(repeated, reverse('login'))

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_resend_verification_is_generic_and_sends_signed_link(self):
        user = User.objects.create_user(
            username='resend@example.com',
            email='resend@example.com',
            password='StrongStudentPass!2026',
            is_active=False,
        )
        response = self.client.post(reverse('resend_verification'), {'email': user.email})
        self.assertRedirects(response, reverse('resend_verification'))
        from django.core import mail
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/verify-email/', mail.outbox[0].body)
        user.refresh_from_db()
        self.assertFalse(user.is_active)

        response_unknown = self.client.post(
            reverse('resend_verification'),
            {'email': 'unknown-resend@example.com'},
        )
        self.assertRedirects(response_unknown, reverse('resend_verification'))
        self.assertContains(self.client.get(reverse('resend_verification')), 'Resend verification email')
        self.assertEqual(len(mail.outbox), 1)

    def test_invalid_email_verification_token_does_not_activate_account(self):
        user = User.objects.create_user(
            username='invalid-verify@example.com',
            email='invalid-verify@example.com',
            password='StrongStudentPass!2026',
            is_active=False,
        )
        response = self.client.get(reverse('verify_email', kwargs={'token': 'tampered-token'}))
        self.assertRedirects(response, reverse('resend_verification'))
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    @override_settings(CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_registration_is_rate_limited_per_ip(self):
        for index in range(6):
            response = self.client.post(reverse('register'), {
                'full_name': 'Rate Limited Student',
                'email': f'rate-limit-{index}@example.com',
                'password1': 'StrongStudentPass!2026',
                'password2': 'StrongStudentPass!2026',
            })
        self.assertEqual(response.status_code, 403)

    def test_authenticated_user_can_enrol(self):
        user = User.objects.create_user(username='student', email='student@example.com', password='StrongPass!2026')
        self.client.force_login(user, backend='django.contrib.auth.backends.ModelBackend')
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
        self.client.force_login(current_student, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(reverse('dashboard'))
        self.assertContains(response, 'Python Basics')
        self.assertNotContains(response, self.course.title)

    def test_course_enrolment_rejects_get_without_creating_record(self):
        user = User.objects.create_user(username='get-student', password='StrongPass!2026')
        self.client.force_login(user, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(reverse('course_enroll', args=[self.course.slug]))
        self.assertEqual(response.status_code, 405)
        self.assertFalse(StudentEnrollment.objects.filter(student=user, course=self.course).exists())

    def test_course_enrolment_accepts_post(self):
        user = User.objects.create_user(username='post-student', password='StrongPass!2026')
        self.client.force_login(user, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.post(reverse('course_enroll', args=[self.course.slug]))
        self.assertRedirects(response, reverse('dashboard'))
        self.assertTrue(StudentEnrollment.objects.filter(student=user, course=self.course).exists())

    def test_course_materials_require_active_or_completed_enrolment(self):
        student = User.objects.create_user(username='materials-student', password='StrongPass!2026')
        material = CourseMaterial.objects.create(
            course=self.course,
            title='Week One Notes',
            external_url='https://learning.example.org/week-one',
        )
        self.client.force_login(student, backend='django.contrib.auth.backends.ModelBackend')
        materials_url = reverse('course_materials', args=[self.course.slug])
        self.assertEqual(self.client.get(materials_url).status_code, 404)

        StudentEnrollment.objects.create(
            student=student,
            course=self.course,
            status=StudentEnrollment.Status.PENDING,
        )
        self.assertEqual(self.client.get(materials_url).status_code, 404)

        enrollment = StudentEnrollment.objects.get(student=student, course=self.course)
        enrollment.status = StudentEnrollment.Status.ACTIVE
        enrollment.save(update_fields=['status'])
        response = self.client.get(materials_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, material.title)

    def test_course_material_download_requires_enrolment_and_redirects_to_https_resource(self):
        student = User.objects.create_user(username='resource-student', password='StrongPass!2026')
        material = CourseMaterial.objects.create(
            course=self.course,
            title='Week One Notes',
            external_url='https://learning.example.org/week-one',
        )
        download_url = reverse('course_material_download', args=[material.pk])
        self.client.force_login(student, backend='django.contrib.auth.backends.ModelBackend')
        self.assertEqual(self.client.get(download_url).status_code, 404)

        StudentEnrollment.objects.create(
            student=student,
            course=self.course,
            status=StudentEnrollment.Status.ACTIVE,
        )
        response = self.client.get(download_url)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], material.external_url)

    def test_completed_students_can_access_course_materials(self):
        student = User.objects.create_user(username='completed-student', password='StrongPass!2026')
        CourseMaterial.objects.create(
            course=self.course,
            title='Revision Guide',
            external_url='https://learning.example.org/revision',
        )
        StudentEnrollment.objects.create(
            student=student,
            course=self.course,
            status=StudentEnrollment.Status.COMPLETED,
        )
        self.client.force_login(student, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(reverse('course_materials', args=[self.course.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Revision Guide')

    def test_course_materials_redirect_anonymous_visitors_to_login(self):
        response = self.client.get(reverse('course_materials', args=[self.course.slug]))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)

    def test_http_external_course_material_is_not_redirected(self):
        student = User.objects.create_user(username='http-resource-student', password='StrongPass!2026')
        material = CourseMaterial.objects.create(
            course=self.course,
            title='Unsafe Resource',
            external_url='http://learning.example.org/resource',
        )
        StudentEnrollment.objects.create(
            student=student,
            course=self.course,
            status=StudentEnrollment.Status.ACTIVE,
        )
        self.client.force_login(student, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(reverse('course_material_download', args=[material.pk]))
        self.assertEqual(response.status_code, 404)

    def test_file_download_redirects_through_authorized_view(self):
        student = User.objects.create_user(username='file-resource-student', password='StrongPass!2026')
        material = CourseMaterial.objects.create(
            course=self.course,
            title='Private PDF',
            file='course-materials/private-guide.pdf',
        )
        StudentEnrollment.objects.create(
            student=student,
            course=self.course,
            status=StudentEnrollment.Status.ACTIVE,
        )
        self.client.force_login(student, backend='django.contrib.auth.backends.ModelBackend')
        response = self.client.get(reverse('course_material_download', args=[material.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], '/media/course-materials/private-guide.pdf')


    def test_student_cannot_access_materials_for_another_course(self):
        other_course = Course.objects.create(
            title='Graphic Design',
            slug='graphic-design',
            category='Creative',
            short_description='Design fundamentals.',
            description='Learn design.',
            duration='5 weeks',
        )
        material = CourseMaterial.objects.create(
            course=other_course,
            title='Design Workbook',
            external_url='https://learning.example.org/design-workbook',
        )
        student = User.objects.create_user(username='cross-course-student', password='StrongPass!2026')
        StudentEnrollment.objects.create(
            student=student,
            course=self.course,
            status=StudentEnrollment.Status.ACTIVE,
        )
        self.client.force_login(student, backend='django.contrib.auth.backends.ModelBackend')

        self.assertEqual(
            self.client.get(reverse('course_materials', args=[other_course.slug])).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse('course_material_download', args=[material.pk])).status_code,
            404,
        )

    def test_staff_can_access_course_materials_without_student_enrolment(self):
        material = CourseMaterial.objects.create(
            course=self.course,
            title='Instructor Notes',
            external_url='https://learning.example.org/instructor-notes',
        )
        staff = User.objects.create_user(
            username='academy-staff',
            password='StrongPass!2026',
            is_staff=True,
        )
        self.client.force_login(staff, backend='django.contrib.auth.backends.ModelBackend')

        response = self.client.get(reverse('course_materials', args=[self.course.slug]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, material.title)
        download = self.client.get(reverse('course_material_download', args=[material.pk]))
        self.assertEqual(download.status_code, 302)
        self.assertEqual(download['Location'], material.external_url)


    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_password_reset_sends_email_for_existing_account(self):
        user = User.objects.create_user(
            username='reset-student@example.com',
            email='reset-student@example.com',
            password='OldStrongPass!2026',
        )
        response = self.client.post(reverse('password_reset'), {
            'email': user.email,
        })
        self.assertRedirects(response, reverse('password_reset_done'))
        from django.core import mail
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/reset/', mail.outbox[0].body)
        self.assertIn('one hour', mail.outbox[0].body.lower())

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_password_reset_response_does_not_reveal_unknown_email(self):
        response = self.client.post(reverse('password_reset'), {
            'email': 'not-registered@example.com',
        })
        self.assertRedirects(response, reverse('password_reset_done'))
        from django.core import mail
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(AXES_FAILURE_LIMIT=2, AXES_COOLOFF_TIME=0.5)
    def test_repeated_failed_logins_are_rate_limited(self):
        for _ in range(3):
            response = self.client.post(reverse('login'), {
                'username': 'unknown-account@example.com',
                'password': 'IncorrectPassword!2026',
            })
        self.assertEqual(response.status_code, 429)
