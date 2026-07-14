# Windows PowerShell Setup

## Option A — Docker Desktop

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Open `http://localhost:8000/docs`.

Seed the demo accounts:

```powershell
docker compose exec api python -m scripts.seed
```

## Option B — Python only with SQLite

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit these lines inside `.env`:

```env
DATABASE_URL=sqlite:///./food_delivery.db
AUTO_CREATE_TABLES=true
```

Run:

```powershell
python -m scripts.seed
uvicorn app.main:app --reload
```

Swagger UI: `http://127.0.0.1:8000/docs`

## Swagger authentication

Call `POST /api/v1/auth/login`, or click **Authorize**. Enter the email in Swagger's `username` field and the account password in `password`.
