# Name: Tanish Gurung
# BU Email: tanishg@bu.edu
# Description: Import structured public Simplify internship data without scraping HTML.

import json
from http.client import IncompleteRead
from datetime import datetime, date, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import URLValidator
from django.db import transaction
from project.models import Company, Internship

SOURCE_URL = 'https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json'
MAX_BYTES = 30 * 1024 * 1024


def clean_text(value, limit):
    """Normalize whitespace in string value, rejecting missing or oversized text at limit."""
    if not isinstance(value, str):
        raise ValueError('Expected text')
    value = ' '.join(value.split())
    if not value or len(value) > limit:
        raise ValueError('Missing or oversized field')
    return value


def normalize_listing(record):
    """Convert one upstream record into validated Internship field values."""
    if not isinstance(record, dict):
        raise ValueError('Expected an object')
    name = clean_text(record.get('company_name'), 150)
    title = clean_text(record.get('title'), 200)
    url = clean_text(record.get('url'), 1000)
    URLValidator(schemes=['http', 'https'])(url)
    locations = record.get('locations')
    if not isinstance(locations, list) or not locations:
        raise ValueError('Missing locations')
    unique_locations = []
    for item in locations:
        location = clean_text(item, 200)
        if location not in unique_locations:
            unique_locations.append(location)
    location = ', '.join(unique_locations)
    if len(location) > 200:
        location = location[:180].rsplit(',', 1)[0] + ' (multiple locations)'
    active = record.get('active', True)
    visible = record.get('is_visible', True)
    if not isinstance(active, bool) or not isinstance(visible, bool):
        raise ValueError('Invalid availability flag')
    identifier = record.get('id')
    external_id = 'simplify:' + clean_text(identifier, 140) if identifier else None
    text = (str(record.get('category', '')) + ' ' + title).lower()
    category = 'other'
    for words, code in [(('machine learning', 'ai/', 'ai &', 'artificial intelligence'), 'ml'),
                        (('data science', 'data analyst', 'data engineer'), 'ds'),
                        (('hardware', 'embedded', 'electrical'), 'ce'),
                        (('cyber', 'security'), 'cyber'),
                        (('software', 'swe'), 'swe')]:
        if any(word in text for word in words):
            category = code
            break
    posted = record.get('date_posted')
    try:
        if isinstance(posted, (int, float)) and not isinstance(posted, bool):
            posted = datetime.fromtimestamp(posted, tz=timezone.utc).date()
        elif isinstance(posted, str):
            posted = date.fromisoformat(posted[:10])
        else:
            posted = None
    except (ValueError, OverflowError, OSError):
        posted = None
    return name, external_id, dict(title=title, location=location, application_url=url,
                                  category=category, source='simplify', date_posted=posted,
                                  is_active=active and visible)


def prepare_sync(records):
    """Validate the full snapshot before selecting open Summer 2027 records."""
    if not records:
        raise CommandError('Empty snapshot: synchronization canceled; no listings changed.')
    source_ids = set()
    source_urls = set()
    selected = []
    for record in records:
        try:
            if not isinstance(record, dict):
                raise ValueError('Expected a listing object')
            terms = record.get('terms')
            if not isinstance(terms, list) or not all(isinstance(term, str) for term in terms):
                raise ValueError('Missing or invalid terms')
            if 'active' not in record or 'is_visible' not in record:
                raise ValueError('Missing availability flags')
            name, external_id, fields = normalize_listing(record)
            if not external_id:
                raise ValueError('Missing source ID')
            if external_id in source_ids or fields['application_url'] in source_urls:
                raise ValueError('Repeated source ID or application URL')
        except (ValueError, TypeError, ValidationError) as error:
            raise CommandError(f'Invalid synchronization snapshot: {error}. No listings changed.') from error
        source_ids.add(external_id)
        source_urls.add(fields['application_url'])
        if 'Summer 2027' in terms and fields['is_active']:
            selected.append((name, external_id, fields))
    return selected


class Command(BaseCommand):
    """Import saved JSON or synchronize a complete network snapshot."""

    help = 'Import Simplify JSON; use --sync to maintain open Summer 2027 listings without deleting applications.'

    def add_arguments(self, parser):
        """Add manual import, synchronization, and dry-run options to parser."""
        parser.add_argument('--file', help='Read a downloaded JSON snapshot instead of the network.')
        parser.add_argument('--limit', type=int, help='Process the first N records (including closed listings).')
        parser.add_argument('--dry-run', action='store_true', help='Validate and report changes, then roll them back.')
        parser.add_argument('--sync', action='store_true', help='Sync open Summer 2027 roles and inactivate closed/removed importer-owned listings.')

    def handle(self, *args, **options):
        """Import or synchronize listings and report changes, including inactivation."""
        if options['limit'] is not None and options['limit'] < 1:
            raise CommandError('--limit must be positive.')
        if options['sync'] and (options['file'] or options['limit'] is not None):
            raise CommandError('--sync requires the complete network snapshot; do not use --file or --limit.')
        try:
            if options['file']:
                path = Path(options['file'])
                if path.stat().st_size > MAX_BYTES:
                    raise CommandError('JSON file exceeds the 30 MB safety limit.')
                records = json.loads(path.read_text(encoding='utf-8'))
            else:
                request = Request(SOURCE_URL, headers={'User-Agent': 'InternTrack-CS412/1.0', 'Accept': 'application/json'})
                with urlopen(request, timeout=30) as response:
                    data = response.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    raise CommandError('Source exceeds the 30 MB safety limit.')
                records = json.loads(data)
        except (OSError, ValueError, IncompleteRead) as error:
            raise CommandError(f'Cannot read Simplify JSON: {error}') from error
        if not isinstance(records, list):
            raise CommandError('Source must be a JSON list; no data was imported.')
        if options['limit']:
            records = records[:options['limit']]
        counts = dict(created=0, updated=0, unchanged=0, skipped=0, deactivated=0)
        if options['sync']:
            prepared = prepare_sync(records)
        else:
            prepared = []
            for record in records:
                try:
                    prepared.append(normalize_listing(record))
                except (ValueError, TypeError, ValidationError):
                    counts['skipped'] += 1

        with transaction.atomic():
            for name, external_id, fields in prepared:
                listing = Internship.objects.filter(external_id=external_id).first() if external_id else None
                if listing is None:
                    matches = Internship.objects.filter(application_url=fields['application_url'])
                    if matches.count() > 1:
                        counts['skipped'] += 1
                        continue
                    listing = matches.first()
                if options['sync'] and listing is not None:
                    # Sync must not adopt or rewrite manual/demo records sharing an application URL.
                    if (listing.source != 'simplify' or not listing.external_id
                            or not listing.external_id.startswith('simplify:')):
                        counts['skipped'] += 1
                        continue
                company = Company.objects.filter(name__iexact=name).first()
                if company is None:
                    company = Company.objects.create(name=name)
                fields['company'] = company
                if listing is None:
                    Internship.objects.create(external_id=external_id, **fields)
                    counts['created'] += 1
                else:
                    changed = False
                    for field, value in fields.items():
                        if getattr(listing, field) != value:
                            setattr(listing, field, value)
                            changed = True
                    if external_id and listing.external_id != external_id:
                        listing.external_id = external_id
                        changed = True
                    if changed:
                        listing.save()
                        counts['updated'] += 1
                    else:
                        counts['unchanged'] += 1
            if options['sync']:
                active_ids = [external_id for name, external_id, fields in prepared]
                managed = Internship.objects.filter(source='simplify', external_id__startswith='simplify:', is_active=True)
                counts['deactivated'] = managed.exclude(external_id__in=active_ids).update(is_active=False)
            if options['dry_run']:
                transaction.set_rollback(True)
        label = 'Preview (rolled back)' if options['dry_run'] else 'Import complete'
        self.stdout.write(self.style.SUCCESS(label + ': ' + ', '.join(f'{key}={value}' for key, value in counts.items())))
        if counts['skipped']:
            self.stdout.write('Skipped malformed records or conflicting existing listings; no applications were deleted.')
