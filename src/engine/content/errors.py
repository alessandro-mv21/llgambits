"""Errors found while loading contents: each says file, field and reason."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ContentError:
    """A problem in one content file.

    Attributes:
        path: File the problem is in.
        field: Path of the field inside the file, such as
            `effects[0].effect.power`; empty when the problem is about the
            file as a whole.
        reason: What is wrong, in a sentence.
    """

    path: str
    field: str
    reason: str

    def __str__(self) -> str:
        """Formats the error as `path: field: reason`, without `field` if empty."""
        if self.field:
            return f"{self.path}: {self.field}: {self.reason}"
        return f"{self.path}: {self.reason}"


class ContentErrors(Exception):
    """Every problem found in a set of contents, all together.

    Attributes:
        errors: The problems: files that cannot be parsed first, then the rest
            in the order of the documents.
    """

    def __init__(self, errors: tuple[ContentError, ...]) -> None:
        """Keeps the errors and shows them one for each line.

        Args:
            errors: The problems found.
        """
        super().__init__("\n".join(str(error) for error in errors))
        self.errors = errors


def field_path(loc: tuple[str | int, ...]) -> str:
    """Writes the location of a validation error as the path of a field.

    Names are joined by dots and indices go in brackets, so
    `("effects", 0, "effect", "power")` becomes `effects[0].effect.power`. The
    parts that start with `@` are the tags that pydantic adds to choose the
    member of a union, which are not fields of the file: they are left out.

    Args:
        loc: Location as given by pydantic, in `ValidationError.errors()`.

    Returns:
        The path, empty if the location has no field.
    """
    path = ""
    for part in loc:
        if isinstance(part, int):
            path += f"[{part}]"
        elif not part.startswith("@"):
            path += f".{part}" if path else part
    return path
