"""
Test runner for Supabase.

Supabase's connection pooler (Supavisor) keeps an idle server connection to the temporary
`test_postgres` database after Django disconnects. Django's normal `DROP DATABASE` then fails
with "database is being accessed by other users", both at the end of a run and when the next
run tries to recreate the database. This runner drops the test database WITH (FORCE)
(PostgreSQL 13+) before and after the run, so `python manage.py test` works every time.
Other databases (e.g. SQLite) are left to Django's default behaviour.
"""
from django.db import connections
from django.test.runner import DiscoverRunner


def _force_drop(connection, name):
    with connection._nodb_cursor() as cursor:
        cursor.execute(f"DROP DATABASE IF EXISTS {connection.ops.quote_name(name)} WITH (FORCE)")


class SupabaseTestRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        # Remove a test database left over from an earlier interrupted run.
        for alias in connections:
            connection = connections[alias]
            if connection.vendor == "postgresql":
                _force_drop(connection, connection.creation._get_test_db_name())
        return super().setup_databases(**kwargs)

    def teardown_databases(self, old_config, **kwargs):
        if self.keepdb:
            return super().teardown_databases(old_config, **kwargs)
        leftovers = []
        for connection, old_name, destroy in old_config:
            if destroy and connection.vendor == "postgresql":
                leftovers.append((connection, old_name, connection.settings_dict["NAME"]))
        try:
            super().teardown_databases(old_config, **kwargs)
        except Exception:
            pass  # the forced drop below handles "being accessed by other users"
        for connection, old_name, test_name in leftovers:
            connection.close()
            connection.settings_dict["NAME"] = old_name
            _force_drop(connection, test_name)
