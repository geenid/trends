# Plesk VPS Deployment

## Recommended Setup

For a Strato Debian 12 VPS with Plesk, use:

- Plesk subdomain for DNS, TLS, and front-end web server management
- `systemd` for the Python app process
- local `.venv` inside the deployed app directory
- `uvicorn` bound to `127.0.0.1:8000`
- Plesk reverse proxy from the subdomain to the local app port
- PostgreSQL for application data
- Redis only when background jobs are added

This is a better MVP fit than forcing the app into a more opaque Plesk-only Python flow. It keeps deployment debuggable and matches the architecture already defined in the repo.

## Why This Setup

- Plesk is still useful for the subdomain, certificate management, and web server layer.
- `systemd` gives a predictable long-running service with restart behavior and logs.
- Binding only to `127.0.0.1` keeps the app off the public internet.
- Reverse proxy through Plesk keeps HTTPS termination and domain routing in one place.

## Suggested Host Layout

Current live paths:

- app code: `/var/www/vhosts/codeandcranks.com/trends.codeandcranks.com`
- venv: `/var/www/vhosts/codeandcranks.com/trends.codeandcranks.com/.venv`
- env file: `/var/www/vhosts/codeandcranks.com/trends.codeandcranks.com/.env`
- systemd unit: `/etc/systemd/system/mitm.service`
- service user: `codeandcranks.com_685axeiccss`

## First-Time Server Packages

Install at minimum:

- `python3`
- `python3-venv`
- `python3-pip`
- `postgresql`
- `git`

Later, when background jobs exist:

- `redis-server`

## App Setup

```bash
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
cp .env.production.example .env
./deploy/bootstrap.sh
./.venv/bin/alembic upgrade head
```

## Example systemd Unit

Use the template in `deploy/systemd/mitm.service` and replace:

- `CHANGE_ME_USER`
- `CHANGE_ME_APP_DIR`

Current live values:

- `CHANGE_ME_USER` -> `codeandcranks.com_685axeiccss`
- `CHANGE_ME_APP_DIR` -> `/var/www/vhosts/codeandcranks.com/trends.codeandcranks.com`

Then:

```bash
sudo ./deploy/install_service.sh
sudo systemctl enable --now mitm.service
sudo systemctl status mitm.service --no-pager
```

## Plesk Subdomain

Current live subdomain:

- `trends.codeandcranks.com`

Use Plesk for:

- DNS
- Let's Encrypt certificate
- Nginx/Apache front-end handling

Then configure the subdomain to reach the app on:

- `http://127.0.0.1:8000`

Current practical note:

- the working setup uses Plesk's default nginx -> Apache chain and the app is served behind that stack
- avoid custom `location /` nginx directives in Plesk for this subdomain unless you intentionally replace the generated config model

## Required Environment Values

Use `.env.production.example` as the starting point.

Set at minimum:

- `APP_ENV=prod`
- `PUBLIC_BASE_URL=https://<your-subdomain>`
- `DATABASE_URL=postgresql+psycopg://...`
- `SERPAPI_API_KEY=...`

Set these when those integrations are used:

- `REDIS_URL`
- `LLM_API_KEY`
- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REDIRECT_URI`

## Deployment Notes

- Keep the app behind localhost only.
- Do not commit `.env`.
- Prefer PostgreSQL from the start; do not build the real pipeline on SQLite.
- Add Redis only when queue workers are introduced.
- Start with one app service before splitting workers into separate services.
- Use `./deploy/validate_env.py` or `./deploy/bootstrap.sh` to fail early on missing required env values.
- If files are created as `root`, fix ownership on the app directory so Plesk and the domain user can work with it:

```bash
sudo chown -R codeandcranks.com_685axeiccss:psacln /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
```

## Included Deployment Artifacts

- `deploy/bootstrap.sh`: create venv, install dependencies, validate env
- `deploy/install_service.sh`: install the `systemd` unit
- `deploy/restart.sh`: reload and restart the service
- `deploy/systemd/mitm.service`: service template
- `deploy/validate_env.py`: env validation for production bootstrap
