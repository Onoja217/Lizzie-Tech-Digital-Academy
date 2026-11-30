import hashlib
import logging
import os

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.urls import reverse
from django_ratelimit.decorators import ratelimit

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.core.mail import EmailMessage
from django.http import Http404, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Q
from urllib.parse import urlsplit
from django.views.decorators.http import require_POST

from .forms import ContactForm, EnrollmentForm, ProfileForm, RegistrationForm, VerificationResendForm
from .models import Announcement, ContactMessage, Course, CourseMaterial, Instructor, StudentEnrollment, StudentProfile

logger = logging.getLogger(__name__)


def home(request):
    featured_courses = Course.objects.filter(published=True, featured=True)[:3]
    if not featured_courses:
        featured_courses = Course.objects.filter(published=True)[:3]
    return render(request, 'core/home.html', {
        'featured_courses': featured_courses,
        'instructors': Instructor.objects.all()[:4],
    })


def course_list(request):
    courses = Course.objects.filter(published=True)
    category = request.GET.get('category', '').strip()
    level = request.GET.get('level', '').strip()
    if category:
        courses = courses.filter(category__iexact=category)
    if level:
        courses = courses.filter(level=level)
    categories = Course.objects.filter(published=True).values_list('category', flat=True).distinct()
    return render(request, 'core/course_list.html', {
        'courses': courses, 'categories': categories,
        'selected_category': category, 'selected_level': level,
        'levels': Course.Level.choices,
    })


@ratelimit(key='ip', rate='5/h', method='POST', block=True)
def course_detail(request, slug):
    course = get_object_or_404(Course, slug=slug, published=True)
    if request.method == 'POST':
        form = EnrollmentForm(request.POST)
        if form.is_valid():
            enrollment = form.save(commit=False)
            enrollment.course = course
            enrollment.save()
            messages.success(request, 'You’re on the list. We’ll be in touch with the next steps.')
            return redirect(course.get_absolute_url())
    else:
        form = EnrollmentForm()
    return render(request, 'core/course_detail.html', {'course': course, 'form': form})


@ratelimit(key='ip', rate='5/h', method='POST', block=True)
def register(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            selected_course = form.cleaned_data.get('course')
            if selected_course:
                StudentEnrollment.objects.get_or_create(student=user, course=selected_course)
            token = signing.dumps(
                {'user_id': user.pk, 'email_hash': hashlib.sha256(user.email.lower().encode()).hexdigest()},
                salt='core.email-verification',
            )
            verification_url = request.build_absolute_uri(
                reverse('verify_email', kwargs={'token': token})
            )
            try:
                send_mail(
                    "Verify your Lizzie's Tech Digital Academy account",
                    f"Hello {user.first_name},\n\nVerify your email within 24 hours by opening this link:\n{verification_url}\n\nIf you did not create this account, you can ignore this message.",
                    settings.DEFAULT_FROM_EMAIL,
                    [user.email],
                    fail_silently=False,
                )
            except Exception:
                logger.exception('Verification email could not be sent for user %s.', user.pk)
                messages.error(request, 'Your account was created but the verification email could not be sent. Please request a new link.')
                return redirect('resend_verification')
            messages.success(request, 'Account created. Check your email for a verification link before signing in.')
            return redirect('verification_sent')
    else:
        form = RegistrationForm()
    return render(request, 'core/register.html', {'form': form})


def verification_sent(request):
    return render(request, 'core/verification_sent.html')


@ratelimit(key='ip', rate='3/h', method='POST', block=True)
def resend_verification(request):
    if request.method == 'POST':
        form = VerificationResendForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            user = User.objects.filter(email__iexact=email, is_active=False).first()
            if user:
                token = signing.dumps(
                    {'user_id': user.pk, 'email_hash': hashlib.sha256(user.email.lower().encode()).hexdigest()},
                    salt='core.email-verification',
                )
                verification_url = request.build_absolute_uri(
                    reverse('verify_email', kwargs={'token': token})
                )
                try:
                    send_mail(
                        "Verify your Lizzie's Tech Digital Academy account",
                        f"Open this link within 24 hours to verify your account:\n{verification_url}",
                        settings.DEFAULT_FROM_EMAIL,
                        [user.email],
                        fail_silently=False,
                    )
                except Exception:
                    logger.exception('Verification resend failed for user %s.', user.pk)
            messages.success(request, 'If an unverified account matches that address, a new verification email has been sent.')
            return redirect('resend_verification')
    else:
        form = VerificationResendForm()
    return render(request, 'core/resend_verification.html', {'form': form})


def verify_email(request, token):
    try:
        payload = signing.loads(token, salt='core.email-verification', max_age=86400)
        user = User.objects.get(pk=payload['user_id'])
        expected_email_hash = hashlib.sha256(user.email.lower().encode()).hexdigest()
        if payload.get('email_hash') != expected_email_hash:
            raise signing.BadSignature('Verification address changed.')
    except (signing.BadSignature, signing.SignatureExpired, User.DoesNotExist, KeyError, TypeError):
        messages.error(request, 'That verification link is invalid or has expired. Request a new link to continue.')
        return redirect('resend_verification')

    if user.is_active:
        messages.info(request, 'This email address has already been verified. Please sign in.')
        return redirect('login')

    user.is_active = True
    user.save(update_fields=['is_active'])
    login(request, user, backend='django.contrib.auth.backends.ModelBackend')
    messages.success(request, "Your email is verified. Welcome to Lizzie's Tech Digital Academy.")
    return redirect('dashboard')


@login_required
@login_required
def dashboard(request):
    profile, _ = StudentProfile.objects.get_or_create(user=request.user)
    enrollments = StudentEnrollment.objects.filter(student=request.user).select_related('course')
    announcements = Announcement.objects.filter(course__isnull=True)[:5]
    return render(request, 'core/dashboard.html', {
        'profile': profile, 'enrollments': enrollments, 'announcements': announcements,
    })


@login_required
def profile(request):
    student_profile, _ = StudentProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=student_profile)
        if form.is_valid():
            form.save()
            full_name = form.cleaned_data['full_name'].strip().split(maxsplit=1)
            request.user.first_name = full_name[0]
            request.user.last_name = full_name[1] if len(full_name) > 1 else ''
            request.user.save(update_fields=['first_name', 'last_name'])
            messages.success(request, 'Your profile has been updated.')
            return redirect('profile')
    else:
        form = ProfileForm(instance=student_profile)
    return render(request, 'core/profile.html', {'form': form})


@login_required
@require_POST
def enroll(request, slug):
    course = get_object_or_404(Course, slug=slug, published=True)
    enrollment, created = StudentEnrollment.objects.get_or_create(student=request.user, course=course)
    if created:
        messages.success(request, f'{course.title} has been added to your dashboard.')
    else:
        messages.info(request, f'You are already enrolled in {course.title}.')
    return redirect('dashboard')

def _has_course_material_access(user, course):
    if user.is_staff or user.is_superuser:
        return True
    return StudentEnrollment.objects.filter(
        student=user,
        course=course,
        status__in=[StudentEnrollment.Status.ACTIVE, StudentEnrollment.Status.COMPLETED],
    ).exists()


@login_required
def course_materials(request, slug):
    course = get_object_or_404(Course, slug=slug, published=True)
    if not _has_course_material_access(request.user, course):
        raise Http404
    materials = CourseMaterial.objects.filter(course=course).filter(
        Q(file__gt='') | Q(external_url__startswith='https://')
    ).order_by('order', 'title')
    return render(request, 'core/course_materials.html', {
        'course': course,
        'materials': materials,
    })


@login_required
def course_material_download(request, material_id):
    material = get_object_or_404(
        CourseMaterial.objects.select_related('course'),
        pk=material_id,
    )
    if not _has_course_material_access(request.user, material.course):
        raise Http404
    if material.file:
        # Private R2 storage returns a short-lived signed URL.
        return HttpResponseRedirect(material.file.url)
    parsed_url = urlsplit(material.external_url)
    if parsed_url.scheme == 'https' and parsed_url.netloc:
        return HttpResponseRedirect(material.external_url)
    raise Http404


def robots(request):
    sitemap_url = os.getenv('SITE_BASE_URL', 'https://lizziestechdigitalacademy.pages.dev').rstrip('/') + '/sitemap.xml'
    return HttpResponse(
        'User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /dashboard/\nDisallow: /profile/\n\n'
        f'Sitemap: {sitemap_url}\n',
        content_type='text/plain',
    )


def opportunities(request):
    return render(request, 'core/opportunities.html')


def faq(request):
    faqs = (
        ('How do I register?', 'Create an account, choose a course, and submit your registration. The team will share onboarding details.'),
        ('Are courses fully online?', 'Course delivery varies by programme. Available format details are shown on each course page.'),
        ('Can I enrol before choosing?', 'Yes. Create an account and browse the courses later, or submit a general course enquiry.'),
        ("Does Lizzie's Tech guarantee income?", 'No. The academy teaches digital skills and legitimate opportunities, but income depends on many personal and market factors.'),
    )
    return render(request, 'core/faq.html', {'faqs': faqs})


def about(request):
    return render(request, 'core/about.html', {'instructors': Instructor.objects.all()})


@ratelimit(key='ip', rate='5/h', method='POST', block=True)
def contact(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            enquiry = ContactMessage.objects.create(
                name=data['name'],
                email=data['email'],
                subject=data['subject'],
                message=data['message'],
            )
            try:
                sent = EmailMessage(
                    f"Website enquiry: {data['subject']}",
                    f"Name: {data['name']}\nEmail: {data['email']}\n\n{data['message']}",
                    to=[os.getenv('ACADEMY_CONTACT_EMAIL', 'hello@lizziestechacademy.com')],
                    reply_to=[data['email']],
                ).send(fail_silently=False)
                if sent:
                    enquiry.notification_accepted = True
                    enquiry.save(update_fields=['notification_accepted'])
                else:
                    logger.error('Contact enquiry %s was saved but email backend reported no delivery.', enquiry.pk)
            except Exception:
                logger.exception('Contact enquiry %s was saved but email notification failed.', enquiry.pk)
            messages.success(request, 'Your enquiry has been received. Our team will follow up soon.')
            return redirect('contact')
    else:
        form = ContactForm()
    return render(request, 'core/contact.html', {'form': form})
