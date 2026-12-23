# The studio: the server and the built interface in one image.
#
#   docker build -t llgambits-studio .
#   docker run --rm -p 8765:8765 -v "$PWD/projects:/projects" llgambits-studio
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
RUN pip install --no-cache-dir uv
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
EXPOSE 8765
VOLUME /projects
CMD ["uv", "run", "python", "-m", "src.studio", "--host", "0.0.0.0", "--no-browser", "--projects-dir", "/projects"]
