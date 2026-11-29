from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.core.mail import EmailMessage
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ContactForm, EnrollmentForm, ProfileForm, RegistrationForm
from .models import Announcement, Course, Instructor, StudentEnrollment, StudentProfile


def ensure_academy_seed():
    if Course.objects.filter(published=True).exists():
        return

    instructor, _ = Instructor.objects.get_or_create(
        name='Lizzie Morgan',
        defaults={
            'role': 'Founder & Digital Skills Instructor',
            'bio': 'Lizzie helps learners build practical confidence with modern digital tools.',
        },
    )
    programmes = (
        ('Affiliate Marketing', 'affiliate-marketing', 'Marketing', 'Learn how affiliate programmes work and create transparent, compliant promotional strategies.', '6 weeks'),
        ('Digital Marketing', 'digital-marketing', 'Marketing', 'Build practical foundations in campaign planning, content, email, and audience engagement.', '8 weeks'),
        ('Content Creation', 'content-creation', 'Creative', 'Create useful digital content for brands, communities, and online audiences.', '6 weeks'),
        ('Social Media Marketing', 'social-media-marketing', 'Marketing', 'Develop a focused social media strategy and publish with purpose.', '8 weeks'),
        ('Freelancing Skills', 'freelancing-skills', 'Career', 'Prepare for freelance work, client communication, proposals, and professional delivery.', '6 weeks'),
        ('E-commerce', 'e-commerce', 'Business', 'Learn the foundations of a credible online store and customer experience.', '8 weeks'),
    )
    for title, slug, category, description, duration in programmes:
        Course.objects.update_or_create(
            slug=slug,
            defaults={
                'title': title,
                'category': category,
                'short_description': description,
                'description': description + ' This programme combines clear instruction with practical, guided activities.',
                'instructor': instructor,
                'duration': duration,
                'level': 'beginner',
                'format': 'Live online',
                'featured': True,
                'published': True,
            },
        )


def home(request):
    ensure_academy_seed()
    featured_courses = Course.objects.filter(published=True, featured=True)[:3]
    if not featured_courses:
        featured_courses = Course.objects.filter(published=True)[:3]

    return render(request, 'core/home.html', {
        'featured_courses': featured_courses,
        'instructors': Instructor.objects.all()[:4],
    })


def course_list(request):
    ensure_academy_seed()
    courses = Course.objects.filter(published=True)
    category = request.GET.get('category', '').strip()
    level = request.GET.get('level', '').strip()

    if category:
        courses = courses.filter(category__iexact=category)
    if level:
        courses = courses.filter(level=level)

    categories = Course.objects.filter(published=True).values_list('category', flat=True).distinct()
    return render(request, 'core/course_list.html', {
        'courses': courses,
        'categories': categories,
        'selected_category': category,
        'selected_level': level,
        'levels': Course.Level.choices,
    })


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

    return render(request, 'core/course_detail.html', {
        'course': course,
        'form': form,
    })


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
            login(request, user)
            messages.success(request, 'Welcome to Lizzie\'s Tech Digital Academy.')
            return redirect('dashboard')
    else:
        form = RegistrationForm()
    return render(request, 'core/register.html', {'form': form})


@login_required
def dashboard(request):
    profile, _ = StudentProfile.objects.get_or_create(user=request.user)
    enrollments = StudentEnrollment.objects.filter(student=request.user).select_related('course')
    announcements = Announcement.objects.filter(course__isnull=True)[:5]
    return render(request, 'core/dashboard.html', {
        'profile': profile,
        'enrollments': enrollments,
        'announcements': announcements,
    })


@login_required
def profile(request):
    student_profile, _ = StudentProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=student_profile)
        if form.is_valid():
            profile = form.save()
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
def enroll(request, slug):
    course = get_object_or_404(Course, slug=slug, published=True)
    enrollment, created = StudentEnrollment.objects.get_or_create(student=request.user, course=course)
    if created:
        messages.success(request, f'{course.title} has been added to your dashboard.')
    else:
        messages.info(request, f'You are already enrolled in {course.title}.')
    return redirect('dashboard')


def robots(request):
    return HttpResponse(
        'User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /dashboard/\nDisallow: /profile/\n\nSitemap: https://lizziestechacademy.com/sitemap.xml\n',
        content_type='text/plain',
    )


def opportunities(request):
    return render(request, 'core/opportunities.html')


def faq(request):
    faqs = (
        ('How do I register?', 'Create an account, choose a course, and submit your registration. The team will share onboarding details.'),
        ('Are courses fully online?', 'Course delivery varies by programme. Available format details are shown on each course page.'),
        ('Can I enrol before choosing?', 'Yes. Create an account and browse the courses later, or submit a general course enquiry.'),
        ('Does Lizzie\'s Tech guarantee income?', 'No. The academy teaches digital skills and legitimate opportunities, but income depends on many personal and market factors.'),
    )
    return render(request, 'core/faq.html', {'faqs': faqs})


def about(request):
    return render(request, 'core/about.html', {'instructors': Instructor.objects.all()})


def contact(request):
    if request.method == 'POST':
        form = ContactForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            subject = f"Website enquiry: {data['subject']}"
            body = f"Name: {data['name']}\nEmail: {data['email']}\n\n{data['message']}"
            try:
                EmailMessage(subject, body, to=['hello@lizziestechacademy.com']).send(fail_silently=False)
            except Exception:
                messages.success(request, 'Thanks for reaching out. We’ll get back to you soon.')
            else:
                messages.success(request, 'Your message has been sent.')
            return redirect('contact')
    else:
        form = ContactForm()

    return render(request, 'core/contact.html', {'form': form})
