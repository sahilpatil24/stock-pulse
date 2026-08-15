# StockPulse — Inventory Management System

An industry-grade **Django 5 + Bootstrap 5** inventory, stock-audit, and order-issuance management platform rebuilt from an early internship prototype with strict role-based access control, atomic stock reservations, live analytics, Excel exports, and production container deployment.

---

## Key Features

- **Role-Based Access Control (RBAC):**
  - **Admin (`is_superuser`):** Full product catalog CRUD with soft-archiving (`is_active=False` when historical orders exist), stock adjustment ledger, staff directory & issuer permission delegation, analytics dashboard, order queue, announcements, and `.xlsx` exports.
  - **Issuer (`can_issue_orders=True`):** Submit personal stock requests, manage the organization-wide Order Issuance Queue (`Pending` -> `Issued` / `Cancelled`), publish system announcements, and export all orders.
  - **Staff (`can_issue_orders=False`):** Submit product requests with live AJAX stock & model-number lookup, cancel own `Pending` orders (automatically restoring stock), filter personal order history, export own orders, and manage profile/avatar.
- **Atomic Inventory Integrity:**
  - Transactional order placement and status transitions (`transaction.atomic()` + `select_for_update()`).
  - Server-side authoritative `model_no_snapshot` on every `Order`.
  - Immutable `StockMovement` audit trail (`initial`, `restock`, `adjustment`, `order_reserved`, `order_released`).
- **Live Operations Dashboard:**
  - KPI cards (`Active Staff`, `Active Products`, `Pending Orders`, `Low / Out of Stock`).
  - Interactive **Chart.js 4** visualizations (Stock vs. Ordered bar chart, Orders by Status doughnut chart).
  - Low-stock alert table with one-click restock actions and recent stock movement feed.
- **Safe `.xlsx` Exports:**
  - Role-scoped `openpyxl` workbooks (`/inventory/products/export/`, `/orders/export/all/`, `/orders/export/mine/`) with styled headers, frozen top row, and spreadsheet formula-injection sanitization.
- **Production Security & Hosting Ready:**
  - Split environment settings (`config.settings.{base,dev,prod,test}`), WhiteNoise static serving, `/healthz/` DB readiness probe, Pillow-verified 2 MB avatar uploads, POST-only logout, `Dockerfile`, `docker-compose.yml`, `Procfile`, and GitHub Actions CI.

---

## Architecture Overview

```text
rebuild/
├── config/
│   ├── settings/           # base.py, dev.py, prod.py, test.py
│   ├── urls.py
│   └── views.py            # /healthz/, role-aware /dashboard/, 403/404/500 handlers
├── apps/
│   ├── accounts/           # Custom User(AbstractUser), auth, RBAC decorators, staff directory
│   ├── inventory/          # Product catalog, StockMovement audit trail, seed_demo_data, JSON API
│   ├── orders/             # Order model, atomic services.py, issuance queue, XLSX exports
│   └── announcements/      # Notice board model, editor, and active_announcement context processor
├── templates/              # Semantic Bootstrap 5.3 templates & partials
├── static/                 # Custom CSS, progressive JS (<dialog> confirm, double-submit guard), SVG avatar
├── tests/                  # pytest-django test suite
├── Dockerfile
├── docker-compose.yml
├── entrypoint.sh
└── Procfile
```

---

## Local Development Setup

### Prerequisites
- Python **3.12+**

### Quick Start
```bash
git clone <YOUR_REPO_URL>
cd rebuild

python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env

python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

### Seeded Demo Accounts (`seed_demo_data`)
All seeded demo accounts use password `DemoPass123!` (change with `--password` if desired):

| Username | Role | Access Summary |
|---|---|---|
| `admin_demo` | Admin | Operations dashboard, catalog CRUD, stock audit log, staff permissions, order queue |
| `issuer_demo` | Issuer | Personal requests + organization Order Issuance Queue + announcements |
| `staff_demo` | Staff | Place/cancel personal requests, view/export own orders |
| `staff_alice` | Staff | Place/cancel personal requests, view/export own orders |

---

## Quality Checks & Testing

```bash
# Run full test suite with coverage
coverage run -m pytest
coverage report --skip-empty

# Lint with Ruff
ruff check .

# Verify Django system checks and migration consistency
python manage.py makemigrations --check --dry-run
python manage.py check
```

---

## Production Deployment

### Docker Compose (PostgreSQL + Gunicorn + WhiteNoise)
```bash
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')"
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
curl -fsS http://127.0.0.1:8000/healthz/
```

### Required Production Environment Variables (`config.settings.prod`)
- `DJANGO_SETTINGS_MODULE=config.settings.prod`
- `SECRET_KEY` (50+ random characters)
- `ALLOWED_HOSTS` (comma-separated domains)
- `CSRF_TRUSTED_ORIGINS` (comma-separated `https://` origins)
- `DATABASE_URL` (`postgres://user:password@host:5432/dbname`)

See `Procfile` for PaaS (`release` + `web`) deployments and `.github/workflows/ci.yml` for CI automation.

---

## License

Licensed under the [MIT License](LICENSE).
