"""
Database router.

- App models (authentication, cases) → 'app' database  (public schema)
- Django built-ins (admin, sessions, contenttypes, …) → 'default' database (django schema)
"""

APP_LABELS = {'authentication', 'cases', 'django_celery_results'}


class AppDatabaseRouter:
    def db_for_read(self, model, **hints):
        if model._meta.app_label in APP_LABELS:
            return 'app'
        return 'default'

    def db_for_write(self, model, **hints):
        if model._meta.app_label in APP_LABELS:
            return 'app'
        return 'default'

    def allow_relation(self, obj1, obj2, **hints):
        # Allow relations across databases (both schemas are on the same PG instance)
        return True

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if app_label in APP_LABELS:
            return db == 'app'
        return db == 'default'
