# Toppel Career Fair — $0/month shared team edition

A Streamlit dashboard with a Supabase PostgreSQL shared database. Keeps the Notion × Rhode cream/sage/orange design, staff roles, task assignments, executive overview, progress, audit history, and Google Calendar `.ics` export.

## What is and is not free
- **Streamlit Community Cloud:** free public-facing URL with **app-level password login** (not a network-private website). Apps may sleep.
- **Supabase Free:** shared hosted PostgreSQL database with quotas, possible pausing after inactivity, and retention/backup limitations. Check current free plan limits.
- **GitHub private repo:** free. Streamlit must be granted access to it.
- **Google Calendar import:** free, but `.ics` import is not a live sync.
- **Optional reminders:** GitHub Actions scheduled workflow + SMTP credentials. Scheduling may be delayed, disabled on inactive repos, or subject to quotas. SMTP service may have limits or fees. Reminders are NOT enabled automatically.

## 1. Create your free database
1. Sign up at https://supabase.com and create a project on the Free plan. Save its database password.
2. In **Connect**, choose **Transaction pooler** (IPv4-compatible) and copy the full **Postgres URI**; use the actual project region, pooler host, port, username and password. Use `?sslmode=require`. If the URI contains placeholder password brackets, replace them with the actual URL-encoded password.
3. Do **not** paste the database URI in code, GitHub files, or email.

## 2. Upload and deploy free
1. Create a **private GitHub repository** and upload this folder's files, including `.github/workflows/reminders.yml`, `.streamlit/config.toml`, `app.py`, `tasks.json`, `notify.py`, and `requirements.txt`. Do NOT upload `.streamlit/secrets.toml` or database credentials.
2. Go to https://share.streamlit.io, select **Create app**, authorize access to the private repository, choose branch `main`, file `app.py`.
3. In **Advanced settings → Secrets**, enter:

```toml
DATABASE_URL = "YOUR_FULL_SUPABASE_POSTGRES_POOLER_URI"
SETUP_CODE = "A_LONG_RANDOM_SECRET_ONLY_YOU_KNOW"
```

4. Deploy. Streamlit gives you a URL such as `https://your-app.streamlit.app`. This is a real shareable URL once deployed.
5. Visit it and create your admin account using the setup code. Add your boss as Manager and head boss as Viewer. Test each role in separate private browser windows.

**Important:** The URL itself is not private. Anybody with the link can reach the sign-in page, but accounts protect the checklist. This is not enterprise SSO, MFA, or an officially university-approved app. Avoid confidential student or employer data unless approved. Password reset is managed by an admin.

## 3. Share by email or calendar
Send the deployed Streamlit link to your bosses and give each a unique account/password separately. In the dashboard, use **Export deadlines for Google Calendar (.ics)**, then Google Calendar → Settings → Import & export → Import into a dedicated shared calendar. Import is a snapshot, not automatic synchronization.

## 4. Optional daily email reminders
The repository includes `.github/workflows/reminders.yml`, which runs `notify.py` on a daily GitHub Actions schedule, provided the repository and Actions settings allow it. Set these **GitHub Actions repository secrets**: `DATABASE_URL`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `APP_URL`. SMTP needs an authorized email account/service; never use your ordinary account password. The script only emails staff assigned incomplete tasks due in 7 days, 1 day, or today, and records sends to avoid duplicates. **Until SMTP secrets are set and the workflow is enabled and tested, emails will not send.**

## 5. Test locally in Anaconda

```cmd
cd "PATH_TO_EXTRACTED_FOLDER"
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Create `.streamlit/secrets.toml` locally based on `.streamlit/secrets.toml.example` and fill in the real values (never commit it).

## Limitations
- Free services can change quotas, pause, or suspend inactive projects. They are not guaranteed always-on.
- Shared database storage is external; do not use SQLite or copy `planner.db` to the hosted app.
- The previous local SQLite `planner.db` is **not automatically migrated**. Existing task progress must be exported/migrated separately; do not upload database files publicly.
- All task edits are shared through PostgreSQL. There is no automatic two-way Google Calendar sync.
- Use a strong setup code and unique passwords. Keep Streamlit/GitHub/Supabase credentials private.
