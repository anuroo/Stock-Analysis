# FastAPI Auth + Dashboard App

This project includes a secure FastAPI backend (JWT + bcrypt) and a simple HTML/CSS/JS frontend with signup, login, and a protected dashboard.

## Project Structure
- `backend/` - FastAPI server, auth helpers, and SQLite models
- `frontend/` - HTML/CSS/JS pages
- `devops/` - Azure DevOps pipeline schedule
- `update_data.py` - weekly data refresh script
- `metadata.json` - updated by `update_data.py`

## Local Run
1. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install fastapi uvicorn sqlalchemy passlib[bcrypt] python-jose email-validator pandas openpyxl
   ```
2. Create a `.env` from `.env.example` and set `JWT_SECRET`.
3. Start the server:
   ```bash
   uvicorn backend.server:app --host 0.0.0.0 --port 8000
   ```
4. Visit:
   - `http://localhost:8000/signup.html`
   - `http://localhost:8000/login.html`
   - `http://localhost:8000/dashboard.html`

## API Endpoints
- `POST /api/signup`
- `POST /api/login`
- `GET /api/dashboard` (JWT required)
- `GET /api/metadata`

## Azure DevOps Scheduled Pipeline
The schedule runs every Friday at 9:00 PM IST (15:30 UTC) and calls:
```
python update_data.py
```
Pipeline definition: `devops/azure-pipelines.yml`

## Deploy to Azure App Service (F1)
1. Create an App Service (Python, Linux, Free F1 tier).
2. Set the startup command:
   ```
   uvicorn backend.server:app --host 0.0.0.0 --port 8000
   ```
3. Configure App Settings (Environment Variables):
   - `JWT_SECRET` = strong random value
   - `JWT_ALGORITHM` = `HS256`
   - `JWT_EXPIRE_MINUTES` = `60`
   - `DB_PATH` = `/home/site/wwwroot/app.db`
   - `CORS_ORIGINS` = `https://<your-app-name>.azurewebsites.net`
   - `WEBSITES_PORT` = `8000`
4. Deploy code via GitHub Actions, Azure DevOps, or zip deploy.
5. Verify the app at:
   - `https://<your-app-name>.azurewebsites.net/login.html`

## Security Notes
- Passwords are hashed with bcrypt (via passlib).
- JWTs expire after 60 minutes by default.
- CORS should be restricted to your frontend origin in production.
