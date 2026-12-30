# SkyCast

A Flask weather dashboard with real-time forecasts, air quality, location search, account registration and saved favorite cities.

## Run locally

Use Python 3.12.

1. Install dependencies: `python -m pip install -r requirements.txt`.
2. Copy `.env.example` to `.env`.
3. Generate a secret with `python -c "import secrets; print(secrets.token_hex(32))"` and put the result in `SECRET_KEY` in your local `.env`. Do not commit the secret.
4. For local SQLite, set `USE_SQLITE=True`.
5. Start the server: `python run.py`.
6. Open http://127.0.0.1:5000.

## Deploy to Vercel

Import this repository as a Flask project (root directory: repository root). The entrypoint in `pyproject.toml` is `run:app`. Keep the default build settings; do not run the Flask development server in the build command. Static assets are under `public/static/` for Vercel CDN serving, preserving existing `/static/...` URLs. Python 3.12 is selected by `.python-version`.

The public dashboard and guest favorites do not need a database. To enable persistent registration, login and account favorites, create a hosted MySQL or MariaDB database and configure these **server-side** environment variables in Vercel:

| Variable | Value |
| --- | --- |
| SECRET_KEY | A unique random secret (generate as above; never reuse the old example) |
| USE_SQLITE | False |
| MYSQL_HOST | Your database host |
| MYSQL_PORT | Your provider's port (often 3306) |
| MYSQL_USER | Dedicated database user |
| MYSQL_PASSWORD | Database password |
| MYSQL_DATABASE | Name of the existing database |
| MYSQL_SSL | True (configure TLS with your provider; use trusted certificates) |

The database must already exist and be reachable from Vercel. The configured user must be able to create tables and read/write them. The app initializes tables on the first DB-backed request without requesting server-level database-creation permissions. SQLite files on serverless instances are not durable and cannot safely store identities. The server will not silently fall back to temporary SQLite on Vercel.

Without a database, the weather dashboard and locally saved guest favorites work, but account endpoints return HTTP 503 when storage is required. Without a secret, hosted account creation/sign-in is also unavailable. Add configuration and redeploy to enable accounts. Rotating a previously used JWT secret will require users to sign in again.

Check `/api/health` for application liveness and try registering a test account, logging in and saving a favorite to check the database. Health alone does not confirm database or external API connectivity.

For a traditional Python host, use the Procfile/Gunicorn startup command. SQLite needs a persistent volume if you use it for production accounts; set `SQLITE_DB_PATH` to a file on that volume and always configure a shared secret.

## Tests

`python -m unittest discover -s tests -v` runs offline deployment and account smoke tests without requiring the weather provider or a live MySQL instance. For live weather API checks, start the server then run `python test_backend_api.py`.

## Deploy the frontend to Netlify

SkyCast has a Flask/Python API, which remains on a Python-capable host such as Vercel. Netlify serves the existing HTML, CSS and JavaScript, and proxies same-origin `/api/*` requests to that backend.

1. Link the SkyCast GitHub repository in Netlify.
2. Set `SKYCAST_API_ORIGIN` to the exact HTTPS production URL of the working Flask app (without a path).
3. Keep the configuration in `netlify.toml` and deploy. Its build uses `python scripts/build_netlify.py` and publishes only `netlify-dist`.
4. Visit the deployed site and check `/api/health`, weather and guest favorites. If you configured persistent accounts on the backend, verify registration/login and saved favorites.

MySQL credentials and JWT secrets belong on Vercel, not in the Netlify build or frontend. The public backend origin is not a secret.
