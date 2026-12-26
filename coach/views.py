from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CourseUploadForm, RegistrationForm
from .models import Course, QuizAttempt
from .services import answer_question, generate_quiz, llm_summary, local_summary

QUIZ_LENGTH = 5


def _get_course(request, course_id):
    """Un cours n'est accessible qu'à son propriétaire ; 404 sinon, pour ne pas révéler son existence."""
    return get_object_or_404(Course, id=course_id, owner=request.user)


def _show_errors(request, form):
    for errors in form.errors.values():
        for error in errors:
            messages.error(request, error)


def home(request):
    return render(request, "home.html")


@login_required
def dashboard(request):
    courses = Course.objects.filter(owner=request.user).defer("extracted_text", "summary")
    attempts = list(QuizAttempt.objects.filter(owner=request.user)[:8])
    average = round(sum(a.percent() for a in attempts) / len(attempts)) if attempts else 0
    return render(request, "dashboard.html", {
        "courses": courses[:6],
        "course_count": courses.count(),
        "attempts": attempts,
        "avg": average,
    })


@login_required
def courses(request):
    owned = Course.objects.filter(owner=request.user).defer("extracted_text", "summary")
    return render(request, "courses.html", {"courses": owned})


@login_required
def upload_course(request):
    if request.method == "POST":
        form = CourseUploadForm(request.POST, request.FILES)
        if not form.is_valid():
            _show_errors(request, form)
            return redirect("upload_course")
        text = form.cleaned_data["text"]
        course = Course.objects.create(
            owner=request.user,
            title=form.cleaned_data["title"],
            file=form.cleaned_data["file"],
            extracted_text=text,
            progress=20 if text else 5,
        )
        if text:
            messages.success(request, "Votre cours a été analysé avec succès.")
        else:
            messages.warning(request, "Aucun texte trouvé dans ce document (il est peut-être numérisé).")
        return redirect("course_detail", course_id=course.id)
    return render(request, "upload.html")


@login_required
def course_detail(request, course_id):
    return render(request, "course_detail.html", {"course": _get_course(request, course_id)})


@login_required
def summary(request, course_id):
    course = _get_course(request, course_id)
    if not course.summary:
        generated = llm_summary(course.extracted_text)
        if generated:
            course.summary = generated
            course.save(update_fields=["summary"])
    course.advance_to(40)
    return render(request, "summary.html", {
        "course": course,
        "result": course.summary or local_summary(course.extracted_text),
        "generated": bool(course.summary),
    })


@login_required
def quiz(request, course_id):
    course = _get_course(request, course_id)
    session_key = f"quiz_{course.id}"

    if request.method == "POST":
        # On corrige les questions réellement posées : les régénérer en donnerait d'autres.
        questions = request.session.pop(session_key, None)
        if not questions:
            messages.error(request, "Ce quiz a déjà été corrigé ou a expiré. En voici un nouveau.")
            return redirect("quiz", course_id=course.id)
        review = []
        for index, question in enumerate(questions):
            chosen = request.POST.get(f"q{index}")
            review.append({**question, "chosen": chosen, "correct": chosen == question["answer"]})
        attempt = QuizAttempt.objects.create(
            owner=request.user, course=course,
            score=sum(item["correct"] for item in review), total=len(review),
        )
        course.advance_to(75)
        return render(request, "quiz_result.html", {
            "course": course, "attempt": attempt, "review": review,
        })

    questions = generate_quiz(course.extracted_text, QUIZ_LENGTH)
    request.session[session_key] = questions
    return render(request, "quiz.html", {"course": course, "questions": questions})


@login_required
def chat(request, course_id):
    course = _get_course(request, course_id)
    question, answer, sources = "", None, []
    if request.method == "POST":
        question = request.POST.get("question", "").strip()[:500]
        if question:
            answer, sources = answer_question(course.extracted_text, question)
            course.advance_to(55)
    return render(request, "chat.html", {
        "course": course, "question": question, "answer": answer, "sources": sources,
    })


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            name = user.first_name or user.username
            messages.success(request, f"Bienvenue {name} ! Votre compte est prêt.")
            return redirect("dashboard")
        _show_errors(request, form)
    return render(request, "register.html")


class SignInView(LoginView):
    template_name = "login.html"
    redirect_authenticated_user = True


@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")
