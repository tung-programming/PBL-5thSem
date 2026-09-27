# Backend Foundation

The API source lives in `backend/app`. The project root README has the complete local setup, test commands, API overview, and implementation progress. The backend is a modular monolith built with FastAPI, SQLAlchemy, Pydantic Settings, PyMongo, PyJWT, and Argon2.

Run from the repository root:

```powershell
python -m pip install -r backend/requirements.txt
$env:APP_ENV = "development"
$env:DEBUG = "false"
python -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

Swagger is available at `http://localhost:8000/docs` in development. Database schema changes remain in the numbered SQL migration directory; this backend does not create or migrate production tables with `Base.metadata.create_all()`.
