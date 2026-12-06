# Alerto - Campus Safety Incident Reporting

Alerto is a campus safety project. The system implements account management and SOS reporting with staff review using Django templates, Django authentication, and PostgreSQL.

| Role | How to create it | Dashboard |
| --- | --- | --- |
| Student | Register through the site | Contact details and profile shortcuts |
| Administrator | Run Django's `createsuperuser` command | Registered student count and administrator profile shortcuts |

Students and administrators receive HTTP 403 if they try to open the other role's dashboard. Profile links always use the signed-in account. Sign in with your username and password.

## Run locally on Windows

1. Install Python 3.10 or newer and PostgreSQL. In pgAdmin, create a database named `alerto`.
2. Open Command Prompt in this project folder and run:

   ```bat
   py -m venv venv
   venv\Scripts\activate.bat
   python -m pip install -r requirements.txt
   copy .env.example .env
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

3. Open `.env`, paste the generated key into `DJANGO_SECRET_KEY`, and fill in your PostgreSQL password. If using Supabase, enter the PostgreSQL connection details from its **Connect** panel. Use a direct or session-pooler connection and set `POSTGRES_SSLMODE=require`. Quote values if they contain spaces or special characters.
4. Apply migrations, create the administrator, and start Django:

   ```bat
   python manage.py migrate
   python manage.py createsuperuser
   python manage.py runserver
   ```

5. Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Register a student account with a different username and email from the administrator.

On macOS or Linux, use `python3 -m venv venv`, `source venv/bin/activate`, and `cp .env.example .env` for the corresponding setup commands.

## Verify the account flows

Run `python manage.py test` against a local PostgreSQL account with permission to create a test database. For a manual demo, register a student, sign in, edit the profile, and sign out. Sign in as administrator and check the student count. While signed in under each role, try opening the other role's dashboard URL from the table below.

| Page | URL |
| --- | --- |
| Student dashboard | `/dashboard/student/` |
| Administrator dashboard | `/dashboard/admin/` |
| My profile | `/profile/` |
| Edit profile | `/profile/edit/` |

## Branching and submission

Create each feature branch from `develop` and open a pull request back into `develop`.
Release the tested increment through a pull request from `develop` into `main`.
Keep the merged feature branches for review. The [PD2 report](docs/Alerto-Holganza-Jhames-G2-PD2.pdf) includes the pull request links.

Verify the public repository and the report in an incognito window, then submit the
repository URL through the [PD2 submission form](https://forms.gle/5EjRcvs4yFKRRt1e6).

## PD2 Core feature

Alerto lets students report campus incidents and lets authorized staff manually review each report. The Student dashboard links to **Submit an SOS report** and **My SOS reports**. Students can create, view, edit, and delete their own unverified reports. The Administrator dashboard links to **Review reports**, where staff can confirm or dismiss an unverified report once. A confirmed report creates one notification record for future delivery. Reviewed reports are read-only.

Each SOS report belongs to a student, and each review belongs to a reviewer and one report. PostgreSQL stores submissions, paired GPS coordinates when available, and final decisions. GPS is optional and approximate. If permission is declined or unavailable, enter a campus location manually. This increment covers reporting and review. Device push and the incident map are planned for a later increment.

### Upgrade an existing Alerto setup on Windows

In the VS Code PowerShell terminal, from the repository folder:

```powershell
git switch main
git pull --ff-only origin main
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001
```

Keep your existing local `.env`. For Supabase, copy the Session pooler connection details into the corresponding `POSTGRES_*` settings and use `POSTGRES_SSLMODE=require`. Open [Alerto](http://127.0.0.1:8001/) and sign in.

### Demo accounts

To create the report's demo accounts, use an isolated disposable PostgreSQL database with `DJANGO_DEBUG=True`, apply migrations, then run:

```powershell
.\venv\Scripts\python.exe manage.py seed_pd2_demo --confirm-demo-database
```

| Dashboard | Username |
| --- | --- |
| Student | `pd2_student` |
| Administrator | `pd2_reviewer` |

The command prints a newly generated password for each new account in your own terminal. Save them privately if you need to reuse them.

For a private setup, register a student through the form and create an administrator with `createsuperuser`. Use fresh passwords on a shared or deployed database. To demonstrate validation, submit with a blank campus location or input only one GPS coordinate. Run the regression suite with `python manage.py test` against PostgreSQL with permission to create a test database.

## PD3 hardening and automated tests

PD3 retains the incident reporting and staff review workflow. GPS remains optional; if
permission is unavailable, choose **Use manual location (clear GPS)** and enter a
building or landmark. A unique per-form submission key prevents duplicate SOS reports
when a POST is retried. Reviewed incidents are immutable; updates and deletion are
POST-only, with a confirmation page for deletion.

Use an isolated local PostgreSQL database (not the production/Supabase database).
Ensure the database user can create databases, install the pinned dependencies and
configure .env as described above. Leave DJANGO_DEBUG=False to see the custom error pages.

```sh
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py test
```

The full suite includes account registration, sign-in/out, role dashboards and profile
regression checks, plus SOS validation, authorization, CSRF, GET safety, replay protection,
database constraints and rollback on failure. Run the core suite separately with
`python manage.py test incidents`. No real emergency reports or user data are required.

For a disposable local demo, set DJANGO_DEBUG=True temporarily, run
`python manage.py seed_pd2_demo --confirm-demo-database`, and use the generated
credentials printed in the terminal. Reset DJANGO_DEBUG=False to verify the custom
404 and 500 pages. For local review with styles while DEBUG=False, run
`python manage.py runserver --insecure` (local development only).

For a fresh isolated PD3 report demo, use the registration form for a test student
and `python manage.py createsuperuser` for a test administrator. Use the report's
sample usernames, emails and test passwords only in that disposable database.
Never use public sample passwords on a shared or deployed system.

### PD3 submission

The completed [PD3 hardening report](docs/Alerto-Holganza-Jhames-G2-PD3.pdf)
records the checklist, automated tests, evidence, remaining tasks and review links.
Verify the public repository and its report before submitting the repository URL via
the [PD3 submission form](https://forms.gle/gWaTzyixjsApoS2LA).


## PD4: deployment

**Deployment link:** https://alerto-holganza-g2-production.up.railway.app

**Final SRS:** [Alerto-Holganza-Jhames-G2-SRS.pdf](docs/Alerto-Holganza-Jhames-G2-SRS.pdf)

The deployment uses the existing Supabase project with a dedicated assessment schema and restricted database login, connected through the Session pooler.
Never connect the public demonstration to real student or incident data. The reviewer
account is staff only, not a Django superuser. The public test passwords below are
only for this assessment environment.

| Role | Username | Test password |
| --- | --- | --- |
| Student | `demo_student` | `AlertoStudent2026!Demo` |
| Administrator / reviewer | `demo_reviewer` | `AlertoReviewer2026!Demo` |

### Railway deployment procedure

1. Resume the existing Supabase PostgreSQL project. Create an isolated assessment
   schema and restricted login so the demo cannot read the existing account data.
   Obtain the Session pooler PostgreSQL URI for the dedicated login (SSL required).
2. Connect the Alerto repository to Railway and create a service from branch `main`.
   Use the assigned public HTTPS domain.
3. Configure the service environment variables: `DJANGO_PRODUCTION=True`,
   `DJANGO_DEBUG=False`, a generated `DJANGO_SECRET_KEY`, the hosted
   `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS` with the service domain, and
   `DJANGO_CSRF_TRUSTED_ORIGINS` with its HTTPS URL. Set `DEMO_SEED=True`
   and both demo password variables to the test-only values above.
   Do not commit the database credentials or secret key.
4. Use Railpack to install the pinned dependencies and set the build command:

   ```sh
   python manage.py collectstatic --noinput
   ```

5. Set the start command to migrate and seed the isolated demo before serving
   Django with Gunicorn:

   ```sh
   python manage.py migrate --noinput && python manage.py seed_deployment_demo && exec gunicorn alerto.wsgi:application --bind 0.0.0.0:$PORT
   ```

6. Enable serverless sleeping to conserve hosting credits. Deploy from `main`
   and check the deployment logs, HTTPS page, role logins, synthetic SOS workflow
   and custom 404 page. Wake the site before evaluation.
7. Keep the Supabase project and Railway service available until final grades.
   Monitor the free hosting credit allowance and expiry; continued availability
   depends on the provider's plan and limits.

The seed command is idempotent and creates only fictional classroom records.
Never use the assessment credentials for a real system. For a non-demo deployment,
remove the seed command from startup and use separate private staff credentials.
