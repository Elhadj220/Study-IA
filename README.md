# AI Study Coach - avec inscription utilisateur

L'utilisateur peut maintenant créer son compte directement depuis `/inscription/`.
Après inscription, il est automatiquement connecté et redirigé vers le dashboard.

Commandes :
python -m venv venv
venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

URL :
http://127.0.0.1:8000/
