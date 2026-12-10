# PulseLink — Emergency Blood Donor Finder System

A full-stack VTU mini-project demonstration built with Flask, SQLite, HTML, CSS and Jinja2.

## Features
- Responsive landing page, registration and login
- Password hashing and session-based authentication
- User dashboard, blood group, donation availability and profile management
- Donor directory with city and blood-group filters
- Optional red-cell compatibility filter (informational only)
- Create, view, filter and close blood requests
- Volunteer for requests and share donor contact with request owner
- SQLite auto-creation; no external API key required
- CSRF checks for all POST forms

## Run in VS Code

1. Install Python 3.9+ and open this folder in VS Code.
2. Create virtual environment: `python -m venv .venv`
3. Activate: Windows `.venv\Scripts\activate` / macOS/Linux `source .venv/bin/activate`
4. Install dependencies: `pip install -r requirements.txt`
5. Run: `python app.py`
6. Open `http://127.0.0.1:5000`

The database is created automatically. Register a donor account and a recipient account to test the complete workflow.

## Important safety / privacy limitations
This is an educational prototype, **not** a verified emergency response service. In real emergencies contact emergency services and hospitals directly. Blood compatibility shown is a simplified red-cell reference only; hospitals must confirm eligibility, testing and crossmatching. Request contact numbers are shown to signed-in users; only use information you have permission to publish. There is no real identity verification, donor medical screening, OTP, SMS dispatch, or hospital integration. For public deployment add HTTPS, rate limiting, email/phone verification, privacy consent and data deletion, audit logs, operational monitoring, production session secrets and database migrations.
