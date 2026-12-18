"""Domain errors. Framework-free: the HTTP mapping lives in api/errors.py."""

from uuid import UUID


class DomainError(Exception):
    """Base domain exception."""



class UnregisteredEntityError(DomainError):
    """Raised when one or more (sensor_id, house_id) pairs do not exist in the database."""

    def __init__(self, missing_pairs: list[tuple[UUID, UUID]] | list[dict[str, str]]):
        self.missing_pairs = missing_pairs
        super().__init__(f"Unregistered entity pairs: {missing_pairs}")



class InvalidCursorError(DomainError):
    """Raised when an invalid cursor token is provided."""

    def __init__(self, cursor: str):
        self.cursor = cursor
        super().__init__(f"Invalid pagination cursor: {cursor}")



class InvalidZipFileError(DomainError):
    """Raised when uploaded file is not a valid zip archive."""

    def __init__(self, message: str = "Invalid zip file archive."):
        self.message = message
        super().__init__(message)



class FileCountExceededError(DomainError):
    """Raised when zip file does not contain between 1 and 4 files."""

    def __init__(self, message: str = "Zip file must contain between 1 and 4 files."):
        self.message = message
        super().__init__(message)
