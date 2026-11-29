import os

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import Course, Instructor


class Command(BaseCommand):
    help = 'Seed academy courses and configure the primary administrator.'

    def handle(self, *args, **options):
        instructor, _ = Instructor.objects.get_or_create(
            name='Lizzie Morgan',
            defaults={
                'role': 'Founder & Digital Skills Instructor',
                'bio': 'Lizzie helps learners build practical confidence with modern digital tools.',
            },
        )

        programmes = (
            ('Affiliate Marketing', 'affiliate-marketing', 'Marketing', 'Learn how affiliate programmes work and create transparent, compliant promotional strategies.', 'Understand affiliate programmes, build an audience, and plan ethical promotions.', '6 weeks'),
            ('Digital Marketing', 'digital-marketing', 'Marketing', 'Build practical foundations in campaign planning, content, email, and audience engagement.', 'Plan campaigns, segment audiences, measure results, and improve digital communication.', '8 weeks'),
            ('Content Creation', 'content-creation', 'Creative', 'Create useful digital content for brands, communities, and online audiences.', 'Plan content, write effectively, develop visual ideas, and publish consistently.', '6 weeks'),
            ('Social Media Marketing', 'social-media-marketing', 'Marketing', 'Develop a focused social media strategy and publish with purpose.', 'Choose channels, create calendars, engage communities, and evaluate performance.', '8 weeks'),
            ('Freelancing Skills', 'freelancing-skills', 'Career', 'Prepare for freelance work, client communication, proposals, and professional delivery.', 'Package services, communicate with clients, set scope, and manage projects.', '6 weeks'),
            ('E-commerce', 'e-commerce', 'Business', 'Learn the foundations of a credible online store and customer experience.', 'Choose products, structure a storefront, manage fulfilment, and build customer trust.', '8 weeks'),
        )

        for title, slug, category, short_description, outcomes, duration in programmes:
            Course.objects.update_or_create(
                slug=slug,
                defaults={
                    'title': title,
                    'category': category,
                    'short_description': short_description,
                    'description': short_description + ' This programme combines clear instruction with practical, guided activities.',
                    'learning_outcomes': outcomes,
                    'instructor': instructor,
                    'duration': duration,
                    'level': 'beginner',
                    'format': 'Live online',
                    'featured': True,
                    'published': True,
                },
            )

        admin_email = os.getenv('ADMIN_EMAIL', 'lizziestechdigitalacademy@gmail.com')
        admin_password = os.getenv('ADMIN_PASSWORD')
        if admin_password:
            user, _ = User.objects.update_or_create(
                username=admin_email,
                defaults={'email': admin_email, 'is_staff': True, 'is_superuser': True, 'is_active': True},
            )
            user.set_password(admin_password)
            user.save()

        self.stdout.write(self.style.SUCCESS('Academy data seeded successfully.'))
