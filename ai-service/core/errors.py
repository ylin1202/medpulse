class DatabaseUnavailableError(Exception):
    """PostgreSQL could not be queried. Must not be reported as 'nothing found'."""
