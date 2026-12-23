# The studio: the server and the built interface in one image.
#
#   docker build -t llgambits-studio .
#   docker run --rm -p 127.0.0.1:8765:8765 --user "$(id -u):$(id -g)" \
#     -v "$PWD/projects:/projects" llgambits-studio
#
# The studio has no login: `127.0.0.1:` keeps it on this computer. To open it
# to a network you trust, publish with `-p 8765:8765` instead.
#
# `--user` makes the files the studio writes into the mounted folder belong to
# you instead of root; the image needs no home folder or write access for it.
# Create the folder first, or Docker creates it owned by root.
#
# The server answers to localhost and to the address it listens on; to reach it
# under another name pass `--allow-host NAME` after the image name.

FROM node:22-slim AS interface
WORKDIR /studio
COPY studio/package.json studio/package-lock.json ./
RUN npm ci
COPY studio/ ./
RUN npm run build

FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.16 /uv /usr/local/bin/uv
ENV UV_NO_DEV=1 \
    UV_FROZEN=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync
COPY src/ src/
COPY examples/ examples/
COPY --from=interface /studio/dist studio/dist
ENV PATH=/app/.venv/bin:$PATH
EXPOSE 8765
VOLUME /projects
CMD ["python", "-m", "src.studio", "--host", "0.0.0.0", "--no-browser", "--projects-dir", "/projects"]
