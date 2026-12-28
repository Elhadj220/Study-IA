# AI Study Coach

Application web qui transforme un cours (PDF, Word ou texte) en résumé, en quiz corrigé et en réponses aux questions de l'étudiant.

![CI](https://github.com/Elhadj220/Study-IA/actions/workflows/ci.yml/badge.svg)

## Fonctionnalités

- **Import** de cours PDF, DOCX et TXT (10 Mo maximum), avec extraction du texte.
- **Résumé** du cours, conservé pour ne pas rappeler le modèle à chaque visite.
- **Quiz** de cinq questions, avec note et correction expliquée.
- **Questions au cours** : l'application retrouve les passages pertinents et répond à partir d'eux, en les affichant.
- **Espace personnel** : chaque étudiant n'accède qu'à ses cours et suit sa progression.

## Fonctionnement

Les réponses suivent le principe du RAG : le cours est découpé en passages, classés par pertinence avec BM25 (recherche par mots, sans base vectorielle), et seuls les meilleurs sont transmis au modèle.

Sans clé OpenAI, l'application reste utilisable : résumé par extraction de phrases clés, quiz à trous et affichage du passage pertinent. Les mêmes méthodes prennent le relais si l'API est en panne.

## Installation

Prérequis : Python 3.13.

```bash
git clone https://github.com/Elhadj220/Study-IA.git
cd Study-IA
python -m venv venv
source venv/bin/activate          # Windows : venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows : copy .env.example .env
python manage.py migrate
python manage.py runserver        # http://127.0.0.1:8000/
```

Sous Windows, `start_windows.bat` enchaîne ces étapes. Le CSS est déjà compilé ; pour le modifier : `npm install && npm run watch:css`.

## Tests

```bash
python manage.py test coach
```

Le client OpenAI est simulé : les tests ne font aucun appel réseau.

## Configuration

| Variable | Rôle | Défaut |
|---|---|---|
| `OPENAI_API_KEY` | Active le modèle de langage | vide (méthodes locales) |
| `OPENAI_MODEL` | Modèle utilisé | `gpt-4o-mini` |
| `DJANGO_SECRET_KEY` | Obligatoire si `DJANGO_DEBUG=False` | clé de développement |
| `DJANGO_DEBUG` | Mode debug | `True` en local, `False` sur Render |
| `DJANGO_ALLOWED_HOSTS` | Domaines autorisés | `127.0.0.1,localhost` |
| `DATABASE_URL` | PostgreSQL | SQLite local |

Avec une clé, le texte du cours est envoyé à OpenAI.

## Structure

```
coach/services.py   Extraction, recherche BM25, résumé, quiz
coach/views.py      Pages et contrôle d'accès
coach/forms.py      Validation des fichiers et des comptes
templates/          Pages HTML
static/             CSS (Tailwind)
```

## Déploiement

[`render.yaml`](render.yaml) décrit le service pour Render (*New > Blueprint*). `DATABASE_URL` doit pointer vers une base PostgreSQL externe, par exemple [Neon](https://neon.com), car les bases gratuites de Render expirent après 30 jours. Sur l'offre gratuite, les fichiers importés sont perdus au redéploiement ; le texte extrait, lui, est en base.

## Limites

Les documents numérisés sans couche de texte ne sont pas lus (pas d'OCR), et la recherche par mots ne reconnaît pas les synonymes.

## Licence

[MIT](LICENSE)
