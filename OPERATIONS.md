# OPERATIONS.md

## Scope

This file is the short operational runbook for the live deployment.

Current live deployment values:

- hostname: `trends.codeandcranks.com`
- app path: `/var/www/vhosts/codeandcranks.com/trends.codeandcranks.com`
- service name: `mitm.service`
- service user: `codeandcranks.com_685axeiccss`

## Health Checks

Local on the VPS:

```bash
curl http://127.0.0.1:8000/health
```

Public:

```bash
curl https://trends.codeandcranks.com/health
```

Important:

- `/` currently returns `404` by design
- in `prod`, `/docs` is disabled
- use `/health` for smoke tests

## Service Status

```bash
sudo systemctl status mitm.service --no-pager
sudo journalctl -u mitm.service -n 100 --no-pager
```

Follow logs live:

```bash
sudo journalctl -u mitm.service -f
```

## Restart

From the app directory:

```bash
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
./deploy/restart.sh
```

Or directly:

```bash
sudo systemctl restart mitm.service
sudo systemctl status mitm.service --no-pager
```

## Update Deployment

```bash
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
git pull
./.venv/bin/pip install -e .
./.venv/bin/alembic upgrade head
./deploy/restart.sh
curl http://127.0.0.1:8000/health
```

If dependencies changed significantly:

```bash
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
./deploy/bootstrap.sh
./.venv/bin/alembic upgrade head
./deploy/restart.sh
curl http://127.0.0.1:8000/health
```

## Database

Apply migrations:

```bash
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
./.venv/bin/alembic upgrade head
```

Check current migration state:

```bash
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
./.venv/bin/alembic current
```

## Environment Validation

```bash
cd /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
./.venv/bin/python deploy/validate_env.py
```

## Common Failure Checks

If the app works locally on `127.0.0.1:8000` but not on the public hostname:

1. check Plesk subdomain settings
2. check nginx and Apache config validity
3. check the Plesk logs for the subdomain

Commands:

```bash
sudo nginx -t
sudo apache2ctl configtest
sudo tail -n 50 /var/www/vhosts/system/trends.codeandcranks.com/logs/proxy_error_log
sudo tail -n 50 /var/www/vhosts/system/trends.codeandcranks.com/logs/error_log
```

If there are file ownership issues:

```bash
sudo chown -R codeandcranks.com_685axeiccss:psacln /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
```

If directory traversal permissions cause `403 Forbidden`:

```bash
sudo chmod 711 /var/www/vhosts/codeandcranks.com
sudo chmod 755 /var/www/vhosts/codeandcranks.com/trends.codeandcranks.com
```

## Notes

- Keep custom Plesk nginx directives empty unless there is a clear reason to override the generated config model.
- Keep the app bound to `127.0.0.1:8000`.
- Do not commit `.env`.
