from django.contrib import admin
from django.urls import include, path

# Les fichiers importés (MEDIA_ROOT) ne sont volontairement servis par aucune route :
# ils appartiennent à leur propriétaire et seul le texte extrait est affiché.
urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("coach.urls")),
]
