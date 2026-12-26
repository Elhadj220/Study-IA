from django.contrib import admin

from .models import Course, QuizAttempt


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ["title", "owner", "progress", "created_at"]
    search_fields = ["title", "owner__username"]


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ["course", "owner", "score", "total", "created_at"]
