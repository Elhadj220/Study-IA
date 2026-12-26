from django.urls import path
from . import views
urlpatterns=[
path("",views.home,name="home"),
path("dashboard/",views.dashboard,name="dashboard"),
path("cours/",views.courses,name="courses"),
path("cours/importer/",views.upload_course,name="upload_course"),
path("cours/<int:course_id>/",views.course_detail,name="course_detail"),
path("cours/<int:course_id>/resume/",views.summary,name="summary"),
path("cours/<int:course_id>/quiz/",views.quiz,name="quiz"),
path("cours/<int:course_id>/chat/",views.chat,name="chat"),
path("inscription/",views.register_view,name="register"),
path("connexion/",views.SignInView.as_view(),name="login"),
path("deconnexion/",views.logout_view,name="logout"),
]
