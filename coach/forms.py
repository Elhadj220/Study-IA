from pathlib import Path

from django import forms
from django.conf import settings
from django.contrib.auth.forms import BaseUserCreationForm
from django.contrib.auth.models import User

from .services import SUPPORTED_EXTENSIONS, UnreadableDocument, extract_text


class CourseUploadForm(forms.Form):
    title = forms.CharField(max_length=180, required=False)
    file = forms.FileField(error_messages={"required": "Sélectionnez un fichier."})

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if Path(upload.name).suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise forms.ValidationError("Formats acceptés : PDF, DOCX et TXT.")
        if upload.size > settings.MAX_COURSE_FILE_SIZE:
            limit = settings.MAX_COURSE_FILE_SIZE // (1024 * 1024)
            raise forms.ValidationError(f"Le fichier dépasse la taille maximale de {limit} Mo.")
        return upload

    def clean(self):
        data = super().clean()
        upload = data.get("file")
        if upload:
            try:
                data["text"] = extract_text(upload)
            except UnreadableDocument as exc:
                self.add_error("file", str(exc))
            upload.seek(0)
            data["title"] = data.get("title") or Path(upload.name).stem[:180]
        return data


class RegistrationForm(BaseUserCreationForm):
    email = forms.EmailField()

    class Meta:
        model = User
        fields = ["first_name", "username", "email"]

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ce nom d'utilisateur est déjà utilisé.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Cette adresse e-mail est déjà utilisée.")
        return email
