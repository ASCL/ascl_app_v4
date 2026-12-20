# ASCL.net Rebuild Project

## Project Overview

This project recreates the **ascl.net** (Astrophysics Source Code Library) website with a modern stack, replacing the legacy PHP/CodeIgniter front end. **WordPress remains the active CMS** — it is no longer used to render pages, but it is still where About/Submissions/Resources/Explain and news/blog content is authored. Data flows through **Flask + SQLAlchemy** against the v4 normalized MySQL schema (`ascl_db_v4`), with **Typesense** for full-text search (MySQL fulltext fallback).

### Current State
- **Legacy Front End**: cPanel + PHP/CodeIgniter on MySQL 8.0.42 (now served at `/v3/`)
- **Active CMS**: WordPress — content authored there; Flask reads its DB read-only to render About/Submissions/Resources/Explain/News pages
- **Production DB**: `ascl_db_v4` (v4 normalized schema); WordPress DB (`ascl_wordpress`) is the live CMS store, read-only from Flask
- **Deployment Targets** (both supported):
  - **VPS**: Nginx + Uvicorn + systemd (uses `bin/ascl` with `restart_method = "systemd"`)
  - **cPanel**: Phusion Passenger (production host for ascl.net and dev.ascl.net)
- **Search**: Typesense (optional; falls back to MySQL fulltext when unavailable)
- **Status**: 39 of 54 v3 PHP endpoints ported, plus 28 v4-only additions. See `ENDPOINT_MAPPING.md`.

**Refreshing the dev.ascl.net database from production** (only when asked): follow `AI/dev_db_refresh.md`. It runs on the cPanel host over a reverse SSH tunnel that the user opens per session; if the tunnel is down, give the user the directions in that file.

---

## Project Structure

The repository contains two main Python projects under `source/`:

### 1. `ascl_core/` - Core Framework Module
**Location**: `source/ascl_core/`

A reusable Python module providing core functionality for database connections and ORM models. This module is designed to be imported by:
- The Flask web application
- Future CLI tools
- Any other applications that need to interact with the ASCL database

**Key Components**:

#### Database Connection (`database/DatabaseConnection.py`)
- **Class**: `DatabaseConnection` - Implements singleton pattern for database connections
- **Features**:
  - SQLAlchemy-based connection management
  - Metadata caching system to improve startup performance
  - PostgreSQL-specific optimizations (search_path handling)
  - Support for custom data type adapters (NumPy arrays, PostgreSQL geometric types)
  - Context manager for transactional scopes via `session_scope(db)`

- **Metadata Caching**:
  - `MetadataCache` class stores SQLAlchemy metadata in pickle files at `~/.sqlalchemy_cache/`
  - Automatically detects stale cache by checking `metadata.schema_metadata` table
  - Significantly reduces startup time for applications with many tables

- **Database Adapters**:
  - NumPy adapters for PostgreSQL and SQLite
  - PostgreSQL geometric types (Point, Polygon)

#### Database Models (`database/ascldb/ASCLModelClasses.py`)
SQLAlchemy ORM models for the ASCL database schema `ascldb`:

**Core Tables**:
- `ASCLCode` - Main codes/software entries table
- `ASCLCodesAlias` - Alternative names for codes
- `Keyword` - Keywords/tags for codes
- `ASCLCodeToKeyword` - Many-to-many relationship table
- `User` - User accounts
- `Citation` / `CitationNew` - Citation information
- `ADSEntry` / `ADSEntryNew` - ADS (Astrophysics Data System) entries
- `Link` / `LinkNew` - External links
- `CitefileMetadata` - CITATION.cff metadata
- `Change` - Change tracking/history
- `ClassicCitation` - Legacy citation data
- `CISession` - CodeIgniter session data (from WordPress)
- Various backup and matching tables

**Relationships**:
- `ASCLCode.codeAliases` → `ASCLCodesAlias` (one-to-many)
- `ASCLCode.keywords` → `Keyword` (many-to-many through `ASCLCodeToKeyword`)

**Technical Details**:
- Uses SQLAlchemy 2.0 style with `@mapper_registry.mapped` decorator
- Autoloads table structure from database
- Includes automatic validation with `configure_mappers()`

---

### 2. `ascl_net_app_project_home/` - Flask Web Application
**Location**: `source/ascl_net_app_project_home/`

The main web application that will serve the ASCL.net website.

#### Application Structure

**Entry Point**: `run_ascl_net_app.py`
- Command-line script to launch the Flask app
- Options:
  - `-d/--debug`: Launch in debug mode
  - `-p/--port`: Specify port (default: 5000)
  - `--host`: Host to bind (default: 127.0.0.1)
  - `-r/--rules`: List all registered URL routes

**Flask App Factory**: `ascl_net_app/__init__.py`
- `create_app(debug=False)` - Application factory pattern
- **Configuration System**:
  - Loads `default.cfg` first
  - Overlays host-specific or deployment configs
  - Loads secrets from `/etc/ascl/secrets.cfg` (override with `ASCL_SECRETS_FILE` env var)
  - Validates required secrets (`SECRET_KEY`, `ADS_API_TOKEN`, `TYPESENSE_API_KEY`) in production
- **Features**:
  - Automatic blueprint registration
  - Database connection setup (PostgreSQL via SQLAlchemy)
  - Sentry error tracking support (optional)
  - Custom Jinja filters
  - Session cleanup on app teardown

**Configuration** (`ascl_net_app/configuration_files/default.cfg`):
```ini
# Database configuration - ENABLED (as of 2025-12-28)
USING_SQLALCHEMY = True
DB_TYPE = 'mysql'  # or 'postgresql' for future migration

# Database connection parameters
DB_DATABASE = 'ascl_db_v4'
DB_HOST = '127.0.0.1'
DB_USER = 'ascl_user'
DB_PASSWORD = ''  # Leave empty to use ~/.my.cnf [client_ascl]
DB_PORT = '3307'  # Dev Docker MySQL: 3307; standard MySQL: 3306

# Production features
USING_SENTRY = False
USING_UVICORN = True  # Modern ASGI server
```

**✅ Status**: Database functionality is **enabled** and fully operational with MySQL 8.0.42.

#### Application Components

**Controllers** (`ascl_net_app/controllers/`)
- `index.py` - Main index page
  - Routes: `/`, `/favicon.ico`, `/robots.txt`
- `about.py` - About page
  - Route: `/about`
- `browse.py` - Browse codes (matches production `/code/*` routes)
  - Route: `/code/all` — paginated code listing (filter: `published=1`)
  - Route: `/code/all_by_id` — codes grouped by ASCL ID (filter: `published=1`)
  - Route: `/code/keywords` — keyword cloud with counts (filter: `published=1`, `archived=0`)
  - Route: `/code/keywords/<keyword>` — codes for a keyword (filter: `published=1`, `archived=0`)
  - Route: `/code/alias_list` — code alias listing (filter: `published=1`, `archived=0`)
  - Route: `/code/random` — redirect to random code (filter: `published=1`, `ascl_id != '0000.000'`)
- `search.py` - Search functionality
  - Route: `/search`
- `code_detail.py` - Individual code detail pages
  - Route: `/code/<ascl_id>`
- `news.py` - News listing and detail pages
  - Routes: `/news`, `/news/<post_id>`
- `dashboard.py` - **NEW (2025-12-28)** Public statistics dashboard
  - Route: `/dashboard`
  - Features: Comprehensive statistics, charts, top codes/keywords
- `admin.py` - Admin interface with authentication
  - Routes: `/admin`, `/admin/login`, `/admin/logout`, `/admin/unpublished`, `/admin/archived`
  - Features: Secure bcrypt authentication, session management, login attempt tracking

**Templates** (`ascl_net_app/templates/`)
- Public pages: `index.html`, `about.html`, `code_all.html`, `code_all_by_id.html`, `code_keywords.html`, `code_alias_list.html`, `search.html`, `code_detail.html`
- News: `news_list.html`, `news_detail.html`
- Dashboard: `dashboard.html` - **NEW (2025-12-28)** Statistics dashboard
- Admin: `admin/home.html`, `admin/codes_list.html`
- Common: `base.html`, `header.html`, `footer.html`

**Models** (`ascl_net_app/model/`)
- `database.py` - Flask-specific database integration
  - `Database` class (singleton) connects Flask app to `ascl_core.DatabaseConnection`
  - Reads connection params from Flask config
  - Provides SQLAlchemy session management
  - Integrates with Flask's `g` context for request-scoped sessions
- `DatabaseConnection.py` - Local copy (may be redundant with `ascl_core`)
- `databasePostgreSQL.py` - PostgreSQL-specific setup
- `NumpyAdaptors.py` - NumPy data type handling

**Utilities** (`ascl_net_app/utilities/`)
- `color_print.py` - Terminal color output helpers

**Static Files** (`ascl_net_app/static/`)
- CSS, JavaScript, images, etc.

**Configuration Files**:
- `ascl_net_app/configuration_files/` - Flask config files (.cfg)
- `deployments/` - Host-specific deployment artifacts (see `deployments/README.md`):
  - `passenger/passenger_wsgi.py` - cPanel + Phusion Passenger entry point
  - `systemd/ascl_net_app.service` - systemd unit for VPS (Uvicorn)
  - `nginx/nginx_ascl_net_app.cfg`, `nginx_production.cfg` - Nginx reverse-proxy configs
  - `uwsgi/uwsgi_configuration.ini` - uWSGI config (legacy / alternative to systemd)
  - `my.cnf.template` - `~/.my.cnf` template for DB credentials

---

## Technology Stack

### Current Implementation
- **Python 3.x** (compatible with Python 2 legacy code)
- **Flask 3.0+** - Web framework with async support
- **SQLAlchemy 2.0** - ORM and database abstraction
- **MySQL 8.0** - Current database (maintaining compatibility)
- **PostgreSQL** - Supported for future migration

### Deployment
Two targets are supported, both managed through `bin/ascl` (see main README):

- **VPS**: Nginx → Uvicorn (4 workers, systemd-managed). Artifacts in `deployments/{systemd,nginx}/`.
- **cPanel**: Phusion Passenger, one Python app per domain. Artifacts in `deployments/passenger/`.

Typesense is optional for both targets; set `typesense_url` in `~/.config/ascl/config.toml`
to enable indexing via `ascl typesense {reset,index,status}`. When Typesense is unreachable
the search controllers fall back to MySQL fulltext.

### Database Strategy
- **Current**: MySQL 8.0 (`ascl_db_v4`, normalized v4 schema). Dev runs in Docker on port 3307.
- **Connection**: Via `~/.my.cnf` `[client_ascl]` / `[client_ascl_root]` sections (no passwords in configs).
- **PostgreSQL**: Support scaffolded in `ascl_core` but not currently used.

### Key Dependencies
- `flask>=3.0.0` - Web framework
- `sqlalchemy>=2.0.0` - ORM
- `uvicorn[standard]` - ASGI server (VPS target)
- `mysqlclient` / `pymysql` - MySQL adapters (cPanel uses `pymysql` — pure Python, no compilation)
- `typesense` - Search index client (optional)
- `httpx` - Async HTTP (link checker)
- `bcrypt` - Password hashing
- `nameparser`, `phpserialize` - Data migration helpers

---

## Getting Started

### Prerequisites
1. Python 3.x environment
2. MySQL 8.0+ database server (or PostgreSQL for future migration)
3. Database backup: `ascl_db_2025.09.30_bkup.sql.gz` (MySQL format)

### Quick Setup

**See [README.md](README.md) for complete setup instructions.**
**See [MYSQL_SETUP.md](MYSQL_SETUP.md) for detailed MySQL configuration.**

### Configuration Steps

1. **Enable Database Connection**:
   Edit `source/ascl_net_app_project_home/ascl_net_app/configuration_files/default.cfg`:
   ```ini
   USING_SQLALCHEMY = True
   DB_TYPE = 'mysql'  # or 'postgresql' for future migration

   DB_DATABASE = 'ascl_db_v4'
   DB_HOST = '127.0.0.1'
   DB_USER = 'ascl_user'
   DB_PASSWORD = ''  # Leave empty to use ~/.my.cnf
   DB_PORT = '3307'  # Dev Docker MySQL: 3307; standard MySQL: 3306
   ```

2. **Set up MySQL credentials** (password-less auth):
   Create `~/.my.cnf` file:
   ```ini
   [client_ascl]
   user=ascl_user
   password=your_password
   host=127.0.0.1
   port=3307
   ```
   Set permissions: `chmod 600 ~/.my.cnf`

3. **Restore MySQL Database**:
   ```bash
   # Create database
   sudo mysql
   mysql> CREATE DATABASE ascl_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   mysql> CREATE USER 'ascl_user'@'localhost' IDENTIFIED BY 'password';
   mysql> GRANT ALL PRIVILEGES ON ascl_db.* TO 'ascl_user'@'localhost';
   mysql> FLUSH PRIVILEGES;
   mysql> EXIT;

   # Restore backup
   gunzip < ascl_db_2025.09.30_bkup.sql.gz | mysql -u ascl_user -p ascl_db
   ```

### Running the Application

See the comprehensive [README.md](source/ascl_net_app_project_home/README.md) for detailed setup and deployment instructions.

**Quick Start - Development Mode**:
```bash
cd source/ascl_net_app_project_home/
pip install -r requirements.txt
python run_ascl_net_app.py --debug --port 5000
```

**Quick Start - Production Mode** (via Uvicorn):
```bash
cd source/ascl_net_app_project_home/
export FLASK_CONFIG=production.cfg
uvicorn asgi:application --host 127.0.0.1 --port 8000 --workers 4
```

---

## Database Schema Overview

The `ascldb` schema contains the core ASCL data:

### Primary Tables
- **`codes`** - Software/code entries (main content)
- **`keywords`** - Taxonomy of scientific keywords
- **`code_keywords`** - Links codes to keywords (M2M)
- **`codes_aliases`** - Alternative names for codes

### Integration Tables
- **`ads_entries`** - ADS bibliographic data
- **`citations`** - Citation information
- **`links`** - External URLs (code repos, documentation, etc.)
- **`citefile_metadata`** - CITATION.cff file data

### Administrative Tables
- **`users`** - User accounts
- **`change`** - Audit trail for modifications
- **`ci_sessions`** - Legacy session data

### Migration Tables
- Tables suffixed with `_new` appear to be migration staging tables
- `*_zenodo_matching*` tables - Integration with Zenodo
- `*_backup*` tables - Historical snapshots

---

## Development Notes

### Design Patterns
- **Singleton Pattern**: Used for database connections and configuration
- **Application Factory**: Flask app created via `create_app()` function
- **Blueprint Pattern**: URL routes organized as Flask blueprints
- **Context Managers**: Database sessions via `session_scope(db)`

### Code Organization
- **Separation of Concerns**: Core database logic separated from Flask app
- **Configuration Management**: Multi-environment config system
- **Reusability**: `ascl_core` module can be imported by other tools

### Current Status (Updated 2025-12-28)

**✅ Completed**:
1. Database functionality enabled and operational (MySQL 8.0.42)
2. Core pages implemented: index, about, browse, search, code detail, news
3. Admin authentication with secure bcrypt password hashing
4. Public statistics dashboard with comprehensive metrics
5. Templates styled and functional across all pages
6. Admin interface for managing unpublished/archived codes
7. Data export endpoints: `/code/json`, `/code/xml`, `/code/dci`, `/code/ole/<date>`, `/code/ads/<date>`
8. CodeMeta/CFF endpoints: `/<ascl_id>/codemeta.json`, `/<ascl_id>/CITATION.cff`
9. User correction/update submission system (`/<ascl_id>/suggest-edit`) with admin review queue (`/admin/corrections`)

**⚠️ Remaining Limitations**:
1. MySQL → PostgreSQL migration not completed (MySQL support fully functional)
2. REST API not yet implemented
3. CSRF protection not yet added to admin forms
4. Role-based permissions not yet implemented

---

## Security Features

### Secrets Management (Added 2026-02-20)
Production secrets (`SECRET_KEY`, `ADS_API_TOKEN`, `TYPESENSE_API_KEY`) are externalized to `/etc/ascl/secrets.cfg`, which is **not committed to the repository**. The app loads this file after the main config and validates that all required secrets are present before starting in production mode. See `secrets.cfg.example` for the template.

### Password Hashing Upgrade (Added 2025-12-28)
The application now uses **bcrypt** for secure password hashing, replacing the deprecated SHA-1 algorithm:

- **Algorithm**: Bcrypt with work factor 12 (adaptive hashing)
- **Migration**: Automatic upgrade on login (no user password reset required)
- **Backward Compatibility**: Dual-hash system supports both SHA-1 (legacy) and bcrypt
- **Database**: Password field expanded from 40 to 60 characters
- **Documentation**: See `PASSWORD_HASHING_UPGRADE.md` for full details
- **Testing**: Comprehensive test suite in `test_password_hashing.py`

**Security Impact**:
- **Before**: SHA-1 vulnerable to brute-force (~8 billion hashes/sec on modern GPUs)
- **After**: Bcrypt resistant to brute-force (~3 hashes/sec with work factor 12)

---

## Next Steps / TODO

### High Priority
1. **Verify `/code/ads/{date}` Export**: The ADS plain-text export endpoint is implemented
   but needs verification against the production v3 output to ensure format compatibility.

2. **REST API** (as a Flask blueprint within this app):
   - `/api/search` — programmatic search with authentication
   - See `ENDPOINT_MAPPING.md` for full v3→v4 endpoint status

3. **Security Improvements**:
   - Add CSRF protection to admin forms
   - Implement role-based access control (admin, curator, user)
   - Implement rate limiting for login attempts

4. **Remaining Admin Utilities** (see `ENDPOINT_MAPPING.md`):
   - Several v3 utility pages not yet ported

### Architectural Decisions

**Single App / No Separate API Service (2026-03-09)**:
The REST API and data export endpoints will be implemented as Flask blueprints
within this application, not as a separate service. Rationale:
- Production runs on **shared cPanel hosting** with Phusion Passenger, which
  supports one Python app per domain/subdomain
- Uvicorn/Nginx/systemd deployment is not available on shared cPanel
- Data exports are lightweight — just alternative serializations of the same queries
- A separate `api.ascl.net` subdomain remains an option if needed later,
  since both apps share `ascl_core`

### Future Enhancements
- **ADS Integration**: Automatic citation data synchronization
- **Zenodo Integration**: Software preservation and DOI minting
- **Citation Export**: BibTeX, RIS, EndNote formats
- **Advanced Search**: Faceted search with filters
- **Link Checking**: Automated validation of external URLs
- **Activity Log**: Track changes to code entries

---

## File Reference

### Key Files by Functionality

**Database Core**:
- `source/ascl_core/database/DatabaseConnection.py` - Connection management
- `source/ascl_core/database/ascldb/ASCLModelClasses.py` - ORM models

**Flask App**:
- `source/ascl_net_app_project_home/run_ascl_net_app.py` - Development server entry point
- `source/ascl_net_app_project_home/asgi.py` - ASGI entry point for Uvicorn
- `source/ascl_net_app_project_home/ascl_net_app/__init__.py` - App factory
- `source/ascl_net_app_project_home/ascl_net_app/model/database.py` - Flask-DB bridge

**Configuration**:
- `source/ascl_net_app_project_home/ascl_net_app/configuration_files/default.cfg` - Default config
- `source/ascl_net_app_project_home/ascl_net_app/configuration_files/production.cfg` - Production config (MySQL, no secrets)
- `source/ascl_net_app_project_home/ascl_net_app/configuration_files/secrets.cfg.example` - Template for `/etc/ascl/secrets.cfg`
- `source/ascl_net_app_project_home/ascl_net_app/configuration_files/mysql_example.cfg` - MySQL template
- `source/ascl_net_app_project_home/ascl_net_app/configuration_files/postgresql_example.cfg` - PostgreSQL template
- `source/ascl_net_app_project_home/requirements.txt` - Python dependencies
- `source/ascl_net_app_project_home/deployments/nginx/` - Nginx reverse-proxy configs
- `source/ascl_net_app_project_home/deployments/systemd/ascl_net_app.service` - systemd service file
- `source/ascl_net_app_project_home/deployments/passenger/passenger_wsgi.py` - cPanel entry point
- `bin/ascl` - Management CLI (restart, redeploy, status, test, dumpdb, typesense, linkcheck)
- `bin/ascl_link_checker.py` - Async link checker (writes to `link_check` table)
- `bin/ascl_typesense.py` - Typesense collection management

**Controllers**:
- `source/ascl_net_app_project_home/ascl_net_app/controllers/index.py` - Index page
- `source/ascl_net_app_project_home/ascl_net_app/controllers/about.py` - About page
- `source/ascl_net_app_project_home/ascl_net_app/controllers/browse.py` - Browse codes (`/code/all`, `/code/all_by_id`, `/code/keywords`, `/code/alias_list`, `/code/random`)
- `source/ascl_net_app_project_home/ascl_net_app/controllers/search.py` - Search functionality
- `source/ascl_net_app_project_home/ascl_net_app/controllers/code_detail.py` - Code detail pages
- `source/ascl_net_app_project_home/ascl_net_app/controllers/news.py` - News pages
- `source/ascl_net_app_project_home/ascl_net_app/controllers/dashboard.py` - **NEW** Statistics dashboard
- `source/ascl_net_app_project_home/ascl_net_app/controllers/admin.py` - Admin interface
- `source/ascl_net_app_project_home/ascl_net_app/controllers/exports.py` - Data exports (JSON, XML, DCI, OLE, ADS)
- `source/ascl_net_app_project_home/ascl_net_app/controllers/codemeta.py` - CodeMeta 2.0 and CITATION.cff exports
- `source/ascl_net_app_project_home/ascl_net_app/controllers/suggest_edit.py` - Public correction/update submission form

**Templates**:
- `source/ascl_net_app_project_home/ascl_net_app/templates/base.html` - Base template
- `source/ascl_net_app_project_home/ascl_net_app/templates/index.html` - Home page
- `source/ascl_net_app_project_home/ascl_net_app/templates/about.html` - About page
- `source/ascl_net_app_project_home/ascl_net_app/templates/code_all.html` - Browse all codes
- `source/ascl_net_app_project_home/ascl_net_app/templates/code_all_by_id.html` - Codes by ASCL ID
- `source/ascl_net_app_project_home/ascl_net_app/templates/code_keywords.html` - Keyword cloud + codes
- `source/ascl_net_app_project_home/ascl_net_app/templates/code_alias_list.html` - Code aliases
- `source/ascl_net_app_project_home/ascl_net_app/templates/search.html` - Search results
- `source/ascl_net_app_project_home/ascl_net_app/templates/code_detail.html` - Code detail
- `source/ascl_net_app_project_home/ascl_net_app/templates/news_list.html` - News listing
- `source/ascl_net_app_project_home/ascl_net_app/templates/news_detail.html` - News detail
- `source/ascl_net_app_project_home/ascl_net_app/templates/dashboard.html` - **NEW** Statistics dashboard
- `source/ascl_net_app_project_home/ascl_net_app/templates/admin/home.html` - Admin home
- `source/ascl_net_app_project_home/ascl_net_app/templates/admin/codes_list.html` - Admin code lists

**Security & Migrations**:
- `source/ascl_net_app_project_home/migrations/001_upgrade_password_hashing.sql` - **NEW** Password field migration
- `source/ascl_net_app_project_home/test_password_hashing.py` - **NEW** Password hashing test suite
- `source/ascl_net_app_project_home/PASSWORD_HASHING_UPGRADE.md` - **NEW** Security documentation

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────┐
│                     Browser/Client                          │
└────────────────────┬────────────────────────────────────────┘
                     │ HTTP
                     ▼
┌─────────────────────────────────────────────────────────────┐
│             Nginx (Reverse Proxy & Static Files)           │
└────────────────────┬────────────────────────────────────────┘
                     │ HTTP Proxy
                     ▼
┌─────────────────────────────────────────────────────────────┐
│          Uvicorn ASGI Server (4 workers)                    │
└────────────────────┬────────────────────────────────────────┘
                     │ ASGI Protocol
                     ▼
┌─────────────────────────────────────────────────────────────┐
│               Flask App (ascl_net_app)                      │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Controllers (Blueprints)                           │   │
│  │    - index.py                                        │   │
│  │    - [future: search, detail, admin, etc.]          │   │
│  └─────────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Templates (Jinja2)                                 │   │
│  │    - index.html, header.html, footer.html           │   │
│  └─────────────────────────────────────────────────────┘   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Model (database.py)                                │   │
│  │    - Flask-specific DB integration                  │   │
│  └─────────────────┬───────────────────────────────────┘   │
└────────────────────┼───────────────────────────────────────┘
                     │ imports
                     ▼
┌─────────────────────────────────────────────────────────────┐
│              ascl_core Module (Shared)                      │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  DatabaseConnection (Singleton)                     │   │
│  │    - SQLAlchemy engine & session management         │   │
│  │    - Metadata caching                               │   │
│  └─────────────────┬───────────────────────────────────┘   │
│  ┌─────────────────┴───────────────────────────────────┐   │
│  │  ASCLModelClasses (ORM Models)                      │   │
│  │    - ASCLCode, Keyword, User, Citation, etc.        │   │
│  └─────────────────┬───────────────────────────────────┘   │
└────────────────────┼───────────────────────────────────────┘
                     │ SQLAlchemy
                     ▼
┌─────────────────────────────────────────────────────────────┐
│              PostgreSQL Database (ascldb)                   │
│    Tables: codes, keywords, citations, links, users, ...   │
└─────────────────────────────────────────────────────────────┘
```

---

## Contact & Resources

- Original site: https://ascl.net
- Database backup: `ascl_db_2025.09.30_bkup.sql.gz` (root directory)
- Framework inspiration: Trillian project (mentioned in comments)

---

*Last Updated: 2026-02-20*

## Changelog

### 2026-02-20
- ✅ Externalized secrets from repository (`SECRET_KEY`, `ADS_API_TOKEN`, `TYPESENSE_API_KEY`)
- ✅ Added `/etc/ascl/secrets.cfg` loading with startup validation
- ✅ Removed hardcoded secrets from `production.cfg`
- ✅ Added `secrets.cfg.example` template
- ✅ Redeploy script checks for secrets file before deploying
- 📝 Updated SECURITY.md, DEPLOYMENT.md, PRODUCTION_DEPLOYMENT.md

### 2025-12-28
- ✅ Implemented public statistics dashboard at `/dashboard`
- ✅ Upgraded password hashing from SHA-1 to bcrypt
- ✅ Added dual-hash authentication system with automatic migration
- ✅ Database functionality fully operational with MySQL 8.0.42
- ✅ All core pages implemented and styled
- ✅ Admin interface with secure authentication
- 📝 Updated documentation (CLAUDE.md, TODO_MASTER.md, PASSWORD_HASHING_UPGRADE.md)
