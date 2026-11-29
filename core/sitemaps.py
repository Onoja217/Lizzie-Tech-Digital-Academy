from django.contrib.sitemaps import Sitemap

from .models import Course


class CourseSitemap(Sitemap):
    changefreq = 'weekly'
    priority = 0.8

    def items(self):
        return Course.objects.filter(published=True)

    def location(self, obj):
        return obj.get_absolute_url()
