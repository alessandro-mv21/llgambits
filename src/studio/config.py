"""Settings of the studio server."""

from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _default_projects_dir() -> Path:
    return Path.home() / "llgambits-projects"


@dataclass(frozen=True)
class Settings:
    """How the server runs and where it finds its files.

    Attributes:
        host: Address the server listens on.
        port: TCP port the server listens on.
        projects_dir: Folder that holds the projects the studio manages. The
            command line creates it when missing.
        frontend_dir: Folder with the built interface (`index.html` and its
            assets). It may be missing: the server still starts, and the root
            page explains how to build the interface.
        open_browser: Whether the command line opens the browser once the
            server is up.
        example_dir: Folder of the example project that "copy the example"
            duplicates into the projects directory.
        allowed_hosts: Names, besides the local ones and `host`, that the
            server answers to (`Host` header without port); see `src.studio.hosts`.
    """

    host: str = "127.0.0.1"
    port: int = 8765
    projects_dir: Path = field(default_factory=_default_projects_dir)
    frontend_dir: Path = REPO_ROOT / "studio" / "dist"
    open_browser: bool = True
    example_dir: Path = REPO_ROOT / "examples" / "sampler"
    allowed_hosts: tuple[str, ...] = ()
