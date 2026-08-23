from django.contrib import messages
from django.contrib.auth import authenticate,login,logout
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404,redirect,render
from .models import Course,QuizAttempt
from .services import answer_question,extract_text,generate_quiz,local_summary,call_llm

def home(request): return render(request,"home.html")

def dashboard(request):
    user=request.user if request.user.is_authenticated else None
    courses=Course.objects.filter(owner=user) if user else Course.objects.all()
    attempts=QuizAttempt.objects.filter(owner=user) if user else QuizAttempt.objects.all()
    courses=list(courses.defer("extracted_text")[:6]); attempts=list(attempts[:8])
    avg=round(sum(a.percent() for a in attempts)/len(attempts)) if attempts else 0
    return render(request,"dashboard.html",{"courses":courses,"attempts":attempts,"avg":avg})

def courses(request):
    qs=Course.objects.filter(owner=request.user) if request.user.is_authenticated else Course.objects.all()
    return render(request,"courses.html",{"courses":qs.defer("extracted_text")})

def upload_course(request):
    if request.method=="POST":
        upload=request.FILES.get("file"); title=(request.POST.get("title") or "").strip()
        if not upload:
            messages.error(request,"Sélectionnez un fichier."); return redirect("upload_course")
        if not upload.name.lower().endswith((".pdf",".docx",".txt")):
            messages.error(request,"Formats acceptés : PDF, DOCX et TXT."); return redirect("upload_course")
        text=extract_text(upload)
        if not title:title=upload.name.rsplit(".",1)[0]
        course=Course.objects.create(owner=request.user if request.user.is_authenticated else None,
                                     title=title,file=upload,extracted_text=text,progress=20 if text else 5)
        messages.success(request,"Votre cours a été analysé avec succès.")
        return redirect("course_detail",course_id=course.id)
    return render(request,"upload.html")

def course_detail(request,course_id):
    return render(request,"course_detail.html",{"course":get_object_or_404(Course,id=course_id)})

def summary(request,course_id):
    course=get_object_or_404(Course,id=course_id)
    result=call_llm("Génère un résumé structuré avec résumé général, concepts essentiels, définitions, points d'examen et confusions fréquentes.",course.extracted_text) or local_summary(course.extracted_text)
    course.progress=max(course.progress,40);course.save(update_fields=["progress"])
    return render(request,"summary.html",{"course":course,"result":result})

def quiz(request,course_id):
    course=get_object_or_404(Course,id=course_id); questions=generate_quiz(course.extracted_text,5)
    if request.method=="POST":
        score=sum(request.POST.get(f"q{i}")==q["answer"] for i,q in enumerate(questions))
        attempt=QuizAttempt.objects.create(owner=request.user if request.user.is_authenticated else None,course=course,score=score,total=len(questions))
        course.progress=max(course.progress,75);course.save(update_fields=["progress"])
        return render(request,"quiz_result.html",{"course":course,"attempt":attempt})
    return render(request,"quiz.html",{"course":course,"questions":questions})

def chat(request,course_id):
    course=get_object_or_404(Course,id=course_id);answer=None;sources=[]
    if request.method=="POST":
        question=(request.POST.get("question") or "").strip()
        if question:
            answer,sources=answer_question(course.extracted_text,question)
            course.progress=max(course.progress,55);course.save(update_fields=["progress"])
    return render(request,"chat.html",{"course":course,"answer":answer,"sources":sources})

def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    if request.method=="POST":
        username=request.POST.get("username","").strip()
        email=request.POST.get("email","").strip()
        password=request.POST.get("password","")
        password2=request.POST.get("password2","")
        first_name=request.POST.get("first_name","").strip()
        if not username or not email or not password:
            messages.error(request,"Veuillez remplir tous les champs obligatoires.")
            return render(request,"register.html")
        if password!=password2:
            messages.error(request,"Les deux mots de passe ne correspondent pas.")
            return render(request,"register.html")
        if User.objects.filter(username__iexact=username).exists():
            messages.error(request,"Ce nom d'utilisateur est déjà utilisé.")
            return render(request,"register.html")
        if User.objects.filter(email__iexact=email).exists():
            messages.error(request,"Cette adresse e-mail est déjà utilisée.")
            return render(request,"register.html")
        try:
            validate_password(password)
        except ValidationError as exc:
            messages.error(request," ".join(exc.messages))
            return render(request,"register.html")
        user=User.objects.create_user(username=username,email=email,password=password,first_name=first_name)
        login(request,user)
        messages.success(request,f"Bienvenue {first_name or username} ! Votre compte est prêt.")
        return redirect("dashboard")
    return render(request,"register.html")

def login_view(request):
    if request.user.is_authenticated:return redirect("dashboard")
    if request.method=="POST":
        user=authenticate(request,username=request.POST.get("username",""),password=request.POST.get("password",""))
        if user:
            login(request,user);return redirect("dashboard")
        messages.error(request,"Nom d'utilisateur ou mot de passe incorrect.")
    return render(request,"login.html")

def logout_view(request):
    logout(request);return redirect("home")
