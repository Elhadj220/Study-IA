from django.db import migrations,models
import django.db.models.deletion
class Migration(migrations.Migration):
    initial=True
    dependencies=[("auth","0012_alter_user_first_name_max_length")]
    operations=[
        migrations.CreateModel(name="Course",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("title",models.CharField(max_length=180)),("file",models.FileField(blank=True,null=True,upload_to="courses/")),
            ("extracted_text",models.TextField(blank=True)),("created_at",models.DateTimeField(auto_now_add=True)),
            ("progress",models.PositiveIntegerField(default=0)),
            ("owner",models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.CASCADE,to="auth.user"))]),
        migrations.CreateModel(name="QuizAttempt",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("score",models.PositiveIntegerField(default=0)),("total",models.PositiveIntegerField(default=10)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("course",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="attempts",to="coach.course")),
            ("owner",models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.CASCADE,to="auth.user"))])
    ]
