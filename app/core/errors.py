"""Domain errors. Services raise these; app.main maps them to HTTP in one place."""


class DomainError(Exception):
    status_code = 400


class InvalidCredentialsError(DomainError):
    status_code = 401


class ForbiddenError(DomainError):
    status_code = 403


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


class RuleViolationError(DomainError):
    status_code = 422


class TooManyRequestsError(DomainError):
    status_code = 429

    def __init__(self, retry_after: int):
        super().__init__("Too many requests")
        self.retry_after = retry_after
