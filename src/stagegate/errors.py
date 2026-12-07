"""Exception types. Each maps to one HTTP status in server.py."""


class StageGateError(Exception):
    status = 500


class Unauthenticated(StageGateError):
    status = 401


class Forbidden(StageGateError):
    status = 403


class ValidationError(StageGateError):
    status = 400


class NotFound(StageGateError):
    status = 404


class Conflict(StageGateError):
    """Illegal state transition (for example completing a stage twice)."""
    status = 409


class RulesUnavailable(Exception):
    """Rules Table could not be loaded or failed validation. Triggers the fail-safe path."""
