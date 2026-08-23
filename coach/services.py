import json
import os
import random
import re

SYSTEM_PROMPT = """Tu es AI Study Coach, un professeur spécialisé dans la préparation aux examens.
Tu dois créer du contenu pédagogique clair, varié et directement basé sur le cours fourni.
Ne répète jamais la même formulation."""

STOPWORDS = {
    "dans", "avec", "pour", "cette", "sont", "être", "avoir", "plus", "moins",
    "comme", "entre", "leur", "leurs", "dont", "mais", "donc", "ainsi",
    "elle", "elles", "nous", "vous", "cela", "ceci", "une", "des", "les",
    "aux", "sur", "sous", "par", "est", "qui", "que", "quoi", "quel",
    "quelle", "quels", "quelles", "de", "du", "un", "et", "en", "au", "ou",
    "se", "son", "ses", "sa", "il", "ils", "on", "a", "à",
}

QUESTION_TYPES = ["definition", "role", "objectif", "consequence", "application"]


def extract_text(upload):
    name = upload.name.lower()

    if name.endswith(".txt"):
        return upload.read().decode("utf-8", errors="ignore")

    if name.endswith(".pdf"):
        from PyPDF2 import PdfReader
        reader = PdfReader(upload)
        return "\n".join((page.extract_text() or "") for page in reader.pages)

    if name.endswith(".docx"):
        from docx import Document
        document = Document(upload)
        return "\n".join(paragraph.text for paragraph in document.paragraphs)

    return ""


def split_chunks(text, size=1200, overlap=150):
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []

    step = max(1, size - overlap)
    return [clean[i:i + size] for i in range(0, len(clean), step)]


def retrieve(text, query, k=4):
    chunks = split_chunks(text)
    if not chunks:
        return []

    terms = set(re.findall(r"\w+", (query or "").lower()))
    scored = sorted(
        ((len(terms & set(re.findall(r"\w+", chunk.lower()))), chunk) for chunk in chunks),
        key=lambda item: item[0],
        reverse=True,
    )
    selected = [chunk for score, chunk in scored[:k] if score > 0]
    return selected or chunks[:k]


def call_llm(instruction, context):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=0.7,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"{instruction}\n\nCONTEXTE DU COURS:\n{context[:16000]}"},
            ],
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return None


def local_summary(text):
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text or "") if len(s.strip()) > 45]
    selected = sentences[:10]

    if not selected:
        return "Aucun contenu exploitable n'a été extrait de ce support."

    return "• " + "\n• ".join(selected)


def _important_words(sentence):
    words = re.findall(r"\b[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ-]{4,}\b", sentence)
    words = [w for w in words if w.lower() not in STOPWORDS]
    return list(dict.fromkeys(words))


def _question_text(qtype, answer):
    if qtype == "definition":
        return "Selon le cours, quelle notion est principalement décrite dans cet extrait ?"
    if qtype == "role":
        return f"Quel rôle joue principalement « {answer} » dans le contexte présenté ?"
    if qtype == "objectif":
        return "Quel est l'objectif principal mis en évidence dans cet extrait ?"
    if qtype == "consequence":
        return "Quelle conséquence ou implication peut être associée à cette notion d'après le cours ?"
    return f"Dans quelle situation « {answer} » serait-il pertinent selon le cours ?"


def _distractors_for(answer, all_words):
    generic_fallbacks = [
        "Une notion secondaire du cours",
        "Un élément non mentionné",
        "Une conclusion contraire",
        "Une information extérieure au cours",
    ]

    candidates = [w for w in all_words if w.lower() != answer.lower()]
    random.shuffle(candidates)

    distractors = []
    for candidate in candidates:
        if candidate.lower() not in (d.lower() for d in distractors):
            distractors.append(candidate)
        if len(distractors) == 3:
            break

    for candidate in generic_fallbacks:
        if len(distractors) == 3:
            break
        if candidate not in distractors:
            distractors.append(candidate)

    return distractors


def _local_quiz(text, count):
    sentences = []
    for sentence in re.split(r"(?<=[.!?])\s+", text or ""):
        sentence = re.sub(r"\s+", " ", sentence).strip()
        if len(sentence) >= 70:
            sentences.append(sentence)

    if not sentences:
        return []

    # On mélange pour ne pas toujours piocher les premières phrases du document.
    random.shuffle(sentences)
    selected = sentences[:count]

    all_words = list(dict.fromkeys(w for s in sentences for w in _important_words(s)))
    question_types = QUESTION_TYPES[:]
    random.shuffle(question_types)

    questions = []
    for index, sentence in enumerate(selected):
        words = _important_words(sentence)
        if not words:
            continue

        answer = random.choice(words)
        qtype = question_types[index % len(question_types)]
        distractors = _distractors_for(answer, all_words)

        options = [answer] + distractors
        random.shuffle(options)

        questions.append({
            "question": _question_text(qtype, answer),
            "options": options,
            "answer": answer,
            "explanation": sentence,
        })

    return questions


def _openai_quiz(sentences, count):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    course_text = "\n\n".join(sentences)
    prompt = f"""Crée exactement {count} questions QCM différentes à partir exclusivement du cours ci-dessous.

IMPORTANT :
1. Les questions doivent être réellement différentes.
2. Ne répète pas la formulation "Quel élément important est présenté...".
3. Varie les types : définition, compréhension, comparaison, objectif, cause, conséquence, application, exemple.
4. Chaque question possède exactement 4 réponses, une seule est correcte.
5. La position de la bonne réponse doit varier d'une question à l'autre autant que possible.
6. Les mauvaises réponses doivent être plausibles.
7. Ne crée aucune information absente du cours, et ne pose pas deux fois la même notion.
8. Niveau examen universitaire. Les questions doivent être en français.

Retourne uniquement ce JSON :
[{{"question": "...", "options": ["...", "...", "...", "..."], "answer": "...", "explanation": "..."}}]

COURS :
{course_text}"""

    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=0.8,
            messages=[
                {"role": "system", "content": "Tu es un générateur de QCM universitaires de très haute qualité."},
                {"role": "user", "content": prompt},
            ],
        )
        content = response.choices[0].message.content.strip()
        content = content.replace("```json", "").replace("```", "").strip()
        generated = json.loads(content)
    except Exception:
        return None

    required_keys = {"question", "options", "answer", "explanation"}
    valid = [
        q for q in generated
        if isinstance(q, dict)
        and required_keys.issubset(q)
        and len(q["options"]) == 4
        and q["answer"] in q["options"]
    ]

    if len(valid) >= min(count, 3):
        return valid[:count]

    return None


def generate_quiz(text, count=5):
    local_questions = _local_quiz(text, count)
    if not local_questions:
        return []

    context_sentences = [q["explanation"] for q in local_questions]
    return _openai_quiz(context_sentences, count) or local_questions[:count]


def answer_question(text, question):
    sources = retrieve(text, question, k=4)
    if not sources:
        return "Je ne trouve pas cette information dans vos supports de cours.", []

    context = "\n\n---\n\n".join(sources)
    instruction = (
        "Réponds à la question de l'étudiant. Explique simplement. "
        "Structure la réponse si nécessaire. Utilise uniquement les informations "
        "présentes dans les extraits du cours."
    )

    answer = call_llm(instruction, context)
    if answer:
        return answer, sources

    fallback = "Voici les passages de votre cours qui semblent les plus pertinents :\n\n" + "\n\n".join(sources[:2])
    return fallback, sources
