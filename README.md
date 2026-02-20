# Transport ELD – Backend

Django REST API for trip planning, routing, and ELD daily logs (70hr/8day HOS).

## Language & runtime

- **Python:** 3.10+ (3.11 or 3.12 recommended)
- **Package manager:** pip

## Setup

1. **Create and activate a virtual environment**

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Run migrations**

   ```bash
   python manage.py migrate
   ```

4. **Start the server**

   ```bash
   python manage.py runserver
   ```

   API base: `http://127.0.0.1:8000/`

## Main dependencies (versions)

| Package              | Version  |
|----------------------|----------|
| Django                | ≥ 5.0    |
| djangorestframework   | ≥ 3.14   |
| django-cors-headers   | ≥ 4.3    |
| requests              | ≥ 2.31   |

## API endpoints

| Method | Endpoint            | Auth   | Description                    |
|--------|---------------------|--------|--------------------------------|
| POST   | `/api/auth/register/` | No   | Register; returns token       |
| POST   | `/api/auth/login/`    | No   | Login; returns token          |
| GET    | `/api/auth/me/`       | Token | Current user                   |
| POST   | `/api/auth/logout/`   | Token | Invalidate token              |
| POST   | `/api/plan/`          | Token | Plan trip; returns route + logs |
| GET    | `/api/trips/`         | Token | List current user’s trips     |

## Environment (optional)

- `DJANGO_SECRET_KEY` – override default secret (required in production)
- `DEBUG` – set to `False` in production

## Database

- Default: **SQLite** (`db.sqlite3` in project root).
- To use PostgreSQL or another DB, change `DATABASES` in `config/settings.py` and run migrations.
