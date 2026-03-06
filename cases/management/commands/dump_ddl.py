"""
Management command: dump_ddl
Dumps DDL (CREATE TABLE, indexes, constraints) for one or both Django databases.

Usage:
    python manage.py dump_ddl                  # both databases
    python manage.py dump_ddl --db app         # only 'app' (schema public)
    python manage.py dump_ddl --db default     # only 'default' (schema django)
    python manage.py dump_ddl --out schema.sql # write to file
"""

import os
import subprocess
import sys
from django.core.management.base import BaseCommand, CommandError
from django.conf import settings


def _db_to_pg_dump_args(db_alias):
    """Return (env, pg_dump_argv) for the given Django DB alias."""
    cfg = settings.DATABASES[db_alias]

    host = cfg.get('HOST', 'localhost')
    port = str(cfg.get('PORT') or 5432)
    name = cfg.get('NAME', '')
    user = cfg.get('USER', '')
    password = cfg.get('PASSWORD', '')

    # Determine schema from OPTIONS (search_path first value)
    schema = None
    options = cfg.get('OPTIONS', {}).get('options', '')
    for part in options.replace('-c', '').split():
        if part.startswith('search_path='):
            schema = part.split('=', 1)[1].split(',')[0].strip()
            break

    env = os.environ.copy()
    if password:
        env['PGPASSWORD'] = password

    argv = [
        'pg_dump',
        '--schema-only',
        '--no-owner',
        '--no-acl',
        '-h', host,
        '-p', port,
        '-U', user,
    ]
    if schema:
        argv += ['--schema', schema]
    argv.append(name)

    return env, argv, schema


class Command(BaseCommand):
    help = 'Dump DDL (schema only) from PostgreSQL databases configured in Django settings.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--db',
            choices=list(settings.DATABASES.keys()),
            default=None,
            help='Which Django database alias to dump (default: all).',
        )
        parser.add_argument(
            '--out',
            default=None,
            help='Output file path. Defaults to stdout.',
        )

    def handle(self, *args, **options):
        db_aliases = [options['db']] if options['db'] else list(settings.DATABASES.keys())
        out_path = options['out']

        chunks = []
        for alias in db_aliases:
            self.stderr.write(self.style.MIGRATE_HEADING(f'\n── Database: {alias} ──'))
            try:
                env, argv, schema = _db_to_pg_dump_args(alias)
            except KeyError as e:
                raise CommandError(f'Missing DB setting for alias "{alias}": {e}')

            self.stderr.write(f'Schema: {schema or "(all)"}')
            self.stderr.write(f'Running: {" ".join(argv[:8])} ...')

            try:
                result = subprocess.run(
                    argv,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
            except FileNotFoundError:
                raise CommandError(
                    'pg_dump not found. Install postgresql-client or add it to PATH.'
                )
            except subprocess.TimeoutExpired:
                raise CommandError('pg_dump timed out after 60 seconds.')

            if result.returncode != 0:
                raise CommandError(
                    f'pg_dump failed (exit {result.returncode}):\n{result.stderr}'
                )

            header = f'\n-- ============================================================\n'
            header += f'-- Django DB alias: {alias}  |  schema: {schema or "all"}\n'
            header += f'-- ============================================================\n'
            chunks.append(header + result.stdout)

        output = '\n'.join(chunks)

        if out_path:
            with open(out_path, 'w') as f:
                f.write(output)
            self.stdout.write(self.style.SUCCESS(f'DDL written to {out_path}'))
        else:
            self.stdout.write(output)
