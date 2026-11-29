from django.contrib import admin

from .models import Announcement, ContactMessage, Course, CourseMaterial, Enrollment, Instructor, Lesson, MediaAsset, SiteSettings, StudentEnrollment, StudentProfile


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ('academy_name',)


class LessonInline(admin.TabularInline):
    model = Lesson
    extra = 1


class CourseMaterialInline(admin.TabularInline):
    model = CourseMaterial
    extra = 1


@admin.register(Instructor)
class InstructorAdmin(admin.ModelAdmin):
    list_display = ('name', 'role')
    search_fields = ('name', 'role')


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'level', 'price', 'featured', 'published')
    list_filter = ('category', 'level', 'featured', 'published')
    search_fields = ('title', 'short_description')
    prepopulated_fields = {'slug': ('title',)}
    inlines = [LessonInline, CourseMaterialInline]


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone')
    search_fields = ('user__username', 'user__email', 'phone')


@admin.register(StudentEnrollment)
class StudentEnrollmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'course', 'status', 'progress', 'enrolled_at')
    list_filter = ('status', 'course')
    search_fields = ('student__username', 'student__email', 'course__title')


@admin.register(MediaAsset)
class MediaAssetAdmin(admin.ModelAdmin):
    list_display = ('title', 'kind', 'published', 'created_at')
    list_filter = ('kind', 'published')
    search_fields = ('title', 'alt_text')


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ('title', 'course', 'published_at')
    list_filter = ('course',)


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'course', 'created_at')
    list_filter = ('course',)
    search_fields = ('name', 'email', 'phone')
    readonly_fields = ('created_at',)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('subject', 'name', 'email', 'notification_accepted', 'created_at')
    list_filter = ('notification_accepted', 'created_at')
    search_fields = ('subject', 'name', 'email', 'message')
    readonly_fields = ('name', 'email', 'subject', 'message', 'created_at', 'notification_accepted')
