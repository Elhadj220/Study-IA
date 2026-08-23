from django.contrib.auth.models import User
from django.db import models

class Course(models.Model):
    owner=models.ForeignKey(User,on_delete=models.CASCADE,null=True,blank=True)
    title=models.CharField(max_length=180)
    file=models.FileField(upload_to="courses/",blank=True,null=True)
    extracted_text=models.TextField(blank=True)
    created_at=models.DateTimeField(auto_now_add=True)
    progress=models.PositiveIntegerField(default=0)
    class Meta:
        ordering=["-created_at"]
    def __str__(self): return self.title

class QuizAttempt(models.Model):
    owner=models.ForeignKey(User,on_delete=models.CASCADE,null=True,blank=True)
    course=models.ForeignKey(Course,on_delete=models.CASCADE,related_name="attempts")
    score=models.PositiveIntegerField(default=0)
    total=models.PositiveIntegerField(default=10)
    created_at=models.DateTimeField(auto_now_add=True)
    def percent(self): return round((self.score/self.total)*100) if self.total else 0
