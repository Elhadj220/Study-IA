from django.contrib.auth.models import User
from django.db import models


class Course(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    title = models.CharField(max_length=180)
    file = models.FileField(upload_to="courses/", blank=True, null=True)
    extracted_text = models.TextField(blank=True)
    # Résumé produit par le modèle de langage, conservé pour ne pas le refacturer à chaque visite.
    summary = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    progress = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def advance_to(self, value):
        """Fait avancer la progression, sans jamais la faire reculer."""
        if value > self.progress:
            self.progress = value
            self.save(update_fields=["progress"])


class QuizAttempt(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="attempts")
    score = models.PositiveIntegerField(default=0)
    total = models.PositiveIntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.course} : {self.score}/{self.total}"

    def percent(self):
        return round(self.score / self.total * 100) if self.total else 0
