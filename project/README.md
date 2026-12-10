# InternTrack

Tanish Gurung · tanishg@bu.edu · CS412 Final Project

InternTrack helps students find internships and keep track of their applications,
interviews, and assessments.

## Features

- Registration, login, and student profiles
- Internship search with location, category, and source filters
- Application tracker with statuses, dates, and notes
- Interview and assessment scheduling
- Plotly charts showing application progress
- Simplify listing import command
- Optional Gmail connection for recruiting updates

## Run locally

From the repository root:

```sh
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

Open http://127.0.0.1:8000/project/ and create an account. If needed, create the
virtual environment first with `python3 -m venv .venv`.

Save an internship from Discover to add it to your tracker. After applying on the
company's website, update its status and application date. Add interviews or
assessments from the application page. Each student can access only their own
applications and events. Event times use Eastern time.

## Import listings

```sh
.venv/bin/python manage.py import_simplify --file /tmp/interntrack-summer2027-active.json --dry-run
.venv/bin/python manage.py import_simplify --file /tmp/interntrack-summer2027-active.json
```

The importer reads Simplify's public JSON and updates existing listings without
creating duplicates. It can also read a downloaded snapshot using `--file`.
Manual imports accept all seasons, so prefilter the source first. The local database
now contains 2,353 real listings tagged Summer 2027 and marked active and visible
in the December 10 source snapshot. Existing records and demo data were preserved.
Downloaded JSON stays under `/tmp`; it is not part of Git or the release archive.
Redistribution permission remains unresolved: production uses synthetic demo data
and must not receive the local database or source dataset.

For periodic updates, `import_simplify --sync` fetches the complete source and
maintains only open Summer 2027 roles. Closed/removed importer-owned listings become
inactive; applications, manual entries, and demo records are retained. Use
`--sync --dry-run` to preview. Partial `--file`/`--limit` syncs are rejected.
See the report for the **disabled** six-hour cron plan; do not enable it on BU
until redistribution permission is resolved.

## Demonstration data

```sh
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py changepassword demo_interntrack
```

The local database includes these examples now. Set your own password at the hidden
prompt, then log in as `demo_interntrack`. The command preserves existing records
and passwords when repeated. It creates 12 fictional listings, applications across
all statuses, and upcoming/completed events. In Discover, choose **Demo examples**
under Availability. Synthetic listings are labeled and have no application links.
Repeating the command preserves edits and existing event dates.

## Tests

```sh
.venv/bin/python manage.py check
.venv/bin/python manage.py test project
```

All 37 tests passed on Django 6.1 and Django 4.2. Desktop and mobile browser checks
also passed, including forms and Plotly charts.

## Gmail and deployment

Gmail is optional. A real OAuth connection and controlled email status update were
verified locally by the student. BU deployment remains pending.

