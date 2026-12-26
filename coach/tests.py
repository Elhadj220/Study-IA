import io
import json
import random
from types import SimpleNamespace
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from docx import Document

from . import services
from .models import Course, QuizAttempt

COURSE = " ".join([
    "La photosynthèse transforme l'énergie lumineuse en énergie chimique dans les cellules végétales.",
    "Les chloroplastes contiennent la chlorophylle, un pigment qui absorbe la lumière rouge et bleue.",
    "Le cycle de Calvin utilise le dioxyde de carbone afin de fabriquer des molécules de glucose.",
    "Les mitochondries produisent ensuite une molécule énergétique grâce à la respiration cellulaire.",
    "La membrane plasmique contrôle les échanges entre le milieu intérieur et le milieu extérieur.",
    "Les ribosomes assemblent les acides aminés pour synthétiser les protéines nécessaires au vivant.",
])


def without_llm(target):
    return mock.patch.dict("os.environ", {"OPENAI_API_KEY": ""})(target)


@without_llm
class AccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.alice = User.objects.create_user("alice", password="x")
        cls.bob = User.objects.create_user("bob", password="x")
        cls.course = Course.objects.create(owner=cls.alice, title="Biologie", extracted_text=COURSE)

    def course_urls(self):
        base = f"/cours/{self.course.id}/"
        return [base, f"{base}resume/", f"{base}quiz/", f"{base}chat/"]

    def test_anonymous_is_sent_to_login(self):
        for url in ["/dashboard/", "/cours/", "/cours/importer/", *self.course_urls()]:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"/connexion/?next={url}")

    def test_other_user_gets_404(self):
        self.client.force_login(self.bob)
        for url in self.course_urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
        self.assertNotContains(self.client.get("/cours/"), "Biologie")

    def test_owner_can_open_every_page(self):
        self.client.force_login(self.alice)
        for url in ["/", "/dashboard/", "/cours/", "/cours/importer/", *self.course_urls()]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_logout_requires_post(self):
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get("/deconnexion/").status_code, 405)
        self.assertRedirects(self.client.post("/deconnexion/"), "/")


@without_llm
class QuizTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", password="x")
        self.course = Course.objects.create(owner=self.user, title="Biologie", extracted_text=COURSE)
        self.url = f"/cours/{self.course.id}/quiz/"
        self.client.force_login(self.user)

    def test_correct_answers_always_get_full_marks(self):
        """Régression : les questions étaient régénérées à l'envoi, donc mal corrigées."""
        for _ in range(10):
            questions = self.client.get(self.url).context["questions"]
            answers = {f"q{i}": q["answer"] for i, q in enumerate(questions)}
            attempt = self.client.post(self.url, answers).context["attempt"]
            self.assertEqual((attempt.score, attempt.total), (len(questions), 5))

    def test_wrong_and_missing_answers(self):
        questions = self.client.get(self.url).context["questions"]
        response = self.client.post(self.url, {"q0": questions[0]["answer"], "q1": "faux"})
        self.assertEqual(response.context["attempt"].score, 1)
        self.assertContains(response, questions[1]["answer"])

    def test_same_quiz_cannot_be_submitted_twice(self):
        self.client.get(self.url)
        self.client.post(self.url, {})
        self.assertRedirects(self.client.post(self.url, {}), self.url)
        self.assertEqual(QuizAttempt.objects.count(), 1)

    def test_empty_course_shows_a_message(self):
        Course.objects.filter(pk=self.course.pk).update(extracted_text="")
        self.assertContains(self.client.get(self.url), "pas assez de texte")

    def test_dashboard_counts_all_courses(self):
        Course.objects.bulk_create(Course(owner=self.user, title=f"C{i}") for i in range(8))
        self.assertEqual(self.client.get("/dashboard/").context["course_count"], 9)


@without_llm
class UploadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", password="x")
        self.client.force_login(self.user)

    def upload(self, name, content, title=""):
        return self.client.post(
            "/cours/importer/", {"title": title, "file": SimpleUploadedFile(name, content)}, follow=True
        )

    def test_text_file(self):
        self.upload("biologie.txt", COURSE.encode())
        course = Course.objects.get()
        self.assertEqual((course.title, course.owner, course.extracted_text), ("biologie", self.user, COURSE))

    def test_windows_encoded_text(self):
        self.upload("notes.txt", "Énergie à étudier".encode("cp1252"))
        self.assertEqual(Course.objects.get().extracted_text, "Énergie à étudier")

    def test_docx(self):
        document, buffer = Document(), io.BytesIO()
        document.add_paragraph("Contenu Word")
        document.save(buffer)
        self.upload("cours.docx", buffer.getvalue(), title="Mon cours")
        course = Course.objects.get()
        self.assertEqual((course.title, course.extracted_text), ("Mon cours", "Contenu Word"))

    def test_rejected_files(self):
        cases = [("virus.exe", b"x", "Formats acceptés"), ("casse.pdf", b"pas un pdf", "illisible"),
                 ("casse.docx", b"pas un docx", "illisible")]
        for name, content, message in cases:
            with self.subTest(name=name):
                self.assertContains(self.upload(name, content), message)
        with override_settings(MAX_COURSE_FILE_SIZE=10):
            self.assertContains(self.upload("gros.txt", b"x" * 11), "taille maximale")
        self.assertFalse(Course.objects.exists())


class AccountTests(TestCase):
    data = {"first_name": "Awa", "username": "awa", "email": "awa@example.com",
            "password1": "Baobab-Teranga-42", "password2": "Baobab-Teranga-42"}

    def test_registration_logs_in(self):
        self.assertRedirects(self.client.post("/inscription/", self.data), "/dashboard/")
        self.assertEqual(User.objects.get().first_name, "Awa")

    def test_registration_errors(self):
        User.objects.create_user("existe", email="existe@example.com")
        for change in ({"username": "EXISTE"}, {"email": "Existe@example.com"}, {"password2": "autre"},
                       {"password1": "12345678", "password2": "12345678"}, {"email": "invalide"}):
            with self.subTest(change=change):
                response = self.client.post("/inscription/", {**self.data, **change})
                self.assertContains(response, 'role="alert"')
        self.assertEqual(User.objects.count(), 1)

    def test_login_returns_to_requested_page_but_not_elsewhere(self):
        User.objects.create_user("awa", password="secret")
        credentials = {"username": "awa", "password": "secret"}
        response = self.client.post("/connexion/", {**credentials, "next": "https://pirate.example"})
        self.assertRedirects(response, "/dashboard/")
        self.client.logout()
        self.assertRedirects(self.client.post("/connexion/", {**credentials, "next": "/cours/"}), "/cours/")

    def test_login_error(self):
        self.assertContains(self.client.post("/connexion/", {"username": "a", "password": "b"}), "incorrect")


class RetrievalTests(SimpleTestCase):
    def test_finds_the_relevant_passage(self):
        filler = "Ce chapitre présente des généralités sur le cours et la matière. " * 60
        text = f"{filler} Les mitochondries produisent de l'énergie. {filler}"
        best = services.retrieve(text, "À quoi servent les MITOCHONDRIE ?", k=1)
        self.assertIn("mitochondries", best[0])

    def test_nothing_relevant(self):
        self.assertEqual(services.retrieve(COURSE, "Qui a gagné la bataille ?"), [])
        self.assertEqual(services.retrieve("", "photosynthèse"), [])


class LocalGenerationTests(SimpleTestCase):
    def test_quiz_questions_are_answerable(self):
        for seed in range(30):
            random.seed(seed)
            for question in services.local_quiz(COURSE, 5):
                self.assertEqual(len(set(question["options"])), 4)
                self.assertIn(question["answer"], question["options"])
                self.assertIn(services.BLANK, question["question"])
                # Un seul choix doit convenir : aucun leurre ne vient de la phrase elle-même.
                in_sentence = [o for o in question["options"] if o.lower() in question["explanation"].lower()]
                self.assertEqual(in_sentence, [question["answer"]])

    def test_summary_keeps_course_order(self):
        lines = services.local_summary(COURSE, count=3).splitlines()
        positions = [COURSE.index(line[2:]) for line in lines]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("Aucun contenu", services.local_summary(""))


class LanguageModelTests(TestCase):
    """Le client OpenAI est simulé : aucun appel réseau, aucun coût."""

    def setUp(self):
        self.create = mock.Mock()
        client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=self.create)))
        for patch in (mock.patch.dict("os.environ", {"OPENAI_API_KEY": "cle-de-test"}),
                      mock.patch("openai.OpenAI", return_value=client)):
            patch.start()
            self.addCleanup(patch.stop)

    def reply(self, content):
        message = SimpleNamespace(message=SimpleNamespace(content=content))
        self.create.return_value = SimpleNamespace(choices=[message])

    def test_question_is_sent_to_the_model(self):
        """Régression : seule la consigne partait, jamais la question."""
        self.reply("Réponse")
        answer, sources = services.answer_question(COURSE, "Que fait la chlorophylle ?")
        prompt = self.create.call_args.kwargs["messages"][1]["content"]
        self.assertIn("Que fait la chlorophylle ?", prompt)
        self.assertEqual(answer, "Réponse")
        self.assertTrue(sources)

    def test_invalid_questions_are_dropped(self):
        good = [{"question": f"Q{i}", "options": ["a", "b", "c", "d"], "answer": "a", "explanation": "e"}
                for i in range(3)]
        bad = [{"question": "Q", "options": ["a", "a", "b", "c"], "answer": "a", "explanation": "e"},
               {"question": "Q", "options": ["a", "b", "c", "d"], "answer": "z", "explanation": "e"},
               {"question": "Q", "options": None, "answer": "a", "explanation": "e"}, "texte"]
        self.reply("```json\n" + json.dumps(good + bad) + "\n```")
        self.assertEqual([q["question"] for q in services.generate_quiz(COURSE, 5)], ["Q0", "Q1", "Q2"])

    def test_failures_fall_back_to_local_quiz(self):
        self.reply("[ceci n'est pas du JSON]")
        self.assertIn(services.BLANK, services.generate_quiz(COURSE, 5)[0]["question"])
        self.create.side_effect = RuntimeError("panne")
        with self.assertLogs("coach.services", "ERROR"):
            self.assertIn(services.BLANK, services.generate_quiz(COURSE, 5)[0]["question"])

    def test_summary_is_generated_only_once(self):
        user = User.objects.create_user("alice", password="x")
        course = Course.objects.create(owner=user, title="Biologie", extracted_text=COURSE)
        self.client.force_login(user)
        self.reply("Résumé rédigé")
        for _ in range(3):
            self.assertContains(self.client.get(f"/cours/{course.id}/resume/"), "Résumé rédigé")
        self.assertEqual(self.create.call_count, 1)
