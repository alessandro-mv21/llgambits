"""Routes to list, read and add the project's images (the `assets/` folder).

The image upload is the one write whose body is not JSON. The studio keeps
other sites from writing blindly by accepting only bodies that a page of
another site cannot send without a preflight (see `src.studio.hosts`); an
image type is such a type (only `text/plain`, a form type and `multipart/
form-data` go without one), the server grants no preflight, and the route
refuses any content type but the three image types, so the rule holds here too.
"""

from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel

from src.studio.assets import (
    ASSETS_DIR,
    CONTENT_TYPES,
    MAX_SIZE,
    asset_files,
    asset_path,
    check_bytes,
    check_content_type,
    content_type_of,
)
from src.studio.errors import StudioError
from src.studio.project import Project
from src.studio.routes.deps import CurrentProject
from src.studio.writes import require_open, save_asset

router = APIRouter(tags=["assets"])

_IMAGE = {"schema": {"type": "string", "format": "binary"}}
_IMAGE_TYPES = sorted(set(CONTENT_TYPES.values()))


class AssetInfo(BaseModel):
    """An image of the project.

    Attributes:
        name: File name, such as `knight.png`.
        size: Size in bytes.
    """

    name: str
    size: int


class AssetSaved(AssetInfo):
    """The answer to an image upload.

    Attributes:
        revision: The project's revision after the image was written.
    """

    revision: int


@router.get("/assets")
def list_assets(project: CurrentProject) -> list[AssetInfo]:
    """Lists the project's images, sorted by name."""
    return [
        AssetInfo(name=path.name, size=path.stat().st_size)
        for path in asset_files(project.root)
    ]


@router.get(
    "/assets/{name:path}",
    response_class=Response,
    responses={200: {"content": {kind: _IMAGE for kind in _IMAGE_TYPES}}},
)
def get_asset(name: str, project: CurrentProject) -> Response:
    """Gives an image's bytes with its content type.

    The name is checked before the file system is touched. The answer is
    marked `nosniff` and must be revalidated by the browser, so a replaced
    image shows at once. A name the rule allows with no such image is a 404.
    """
    content_type = content_type_of(name)
    path = asset_path(project.root, name)
    if path is None:
        raise StudioError(
            f"No image named {name}", status=404, path=f"{ASSETS_DIR}/{name}"
        )
    return Response(
        path.read_bytes(),
        media_type=content_type,
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "no-cache"},
    )


@router.put(
    "/assets/{name:path}",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {kind: _IMAGE for kind in _IMAGE_TYPES},
        }
    },
)
async def put_asset(
    name: str,
    request: Request,
    project: CurrentProject,
    target: Annotated[str, Query(alias="project")],
    replace: bool = False,
) -> AssetSaved:
    """Adds an image: the body is the image itself, sent as its own content type.

    Refused with 409 when it is for another project than the open one (checked
    first), or when an image of that name exists and `replace` is false; with
    400 when the name is not one the rule allows (1 to 64 lowercase letters,
    digits, `-` and `_`, then `.png`, `.jpg`, `.jpeg` or `.webp`), the content
    type is not the one the extension means, or the bytes do not start like
    that format; with 413 when the body is over 2 MiB. The size is enforced as
    the body is read, so a larger one is never held in memory. The answer
    carries the new revision.
    """
    require_open(project, target, f"{ASSETS_DIR}/{name}")
    check_content_type(name, request.headers.get("content-type"))
    data = await _read_limited(request, name)
    check_bytes(name, data)
    return await run_in_threadpool(_save, project, name, data, replace)


def _save(project: Project, name: str, data: bytes, replace: bool) -> AssetSaved:
    """Writes the image, reloads the project and gives the new revision."""
    save_asset(project, name, data, replace)
    project.refresh()
    return AssetSaved(name=name, size=len(data), revision=project.state().revision)


async def _read_limited(request: Request, name: str) -> bytes:
    """Reads the body of a request, giving up as soon as it passes the limit.

    Args:
        request: The upload.
        name: The image name, for the error.

    Raises:
        StudioError: If the body has more than `MAX_SIZE` bytes (status 413),
            whether its `Content-Length` says so or the bytes read do.
    """
    too_big = StudioError(
        f"{name} is larger than {MAX_SIZE // (1024 * 1024)} MiB",
        status=413,
        path=f"{ASSETS_DIR}/{name}",
    )
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_SIZE:
        raise too_big
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_SIZE:
            raise too_big
        chunks.append(chunk)
    return b"".join(chunks)
