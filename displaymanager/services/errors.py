"""Exceptions carrying messages that are safe to show to end users."""


class DisplayError(Exception):
    """A display operation failed. str(error) is a user-readable message."""
