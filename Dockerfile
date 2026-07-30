FROM python:3.13-slim

ARG TARGETARCH
ARG NUSHELL_VERSION=0.114.1

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl make nodejs \
    && rm -rf /var/lib/apt/lists/*

RUN set -eux; \
    case "${TARGETARCH}" in \
      amd64) target="x86_64-unknown-linux-gnu" ;; \
      arm64) target="aarch64-unknown-linux-gnu" ;; \
      *) echo "unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    name="nu-${NUSHELL_VERSION}-${target}"; \
    base="https://github.com/nushell/nushell/releases/download/${NUSHELL_VERSION}"; \
    curl -fsSL "${base}/${name}.tar.gz" -o "/tmp/${name}.tar.gz"; \
    curl -fsSL "${base}/SHA256SUMS" -o /tmp/SHA256SUMS; \
    grep "  ${name}.tar.gz$" /tmp/SHA256SUMS > /tmp/NU_SHA256; \
    cd /tmp; \
    sha256sum -c NU_SHA256; \
    tar -xzf "${name}.tar.gz"; \
    install -m 0755 "${name}/nu" /usr/local/bin/nu; \
    rm -rf "/tmp/${name}" "/tmp/${name}.tar.gz" /tmp/SHA256SUMS /tmp/NU_SHA256

WORKDIR /app
COPY . .

RUN make check \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin lab \
    && chown -R lab:lab /app

USER 10001
ENV HOST=0.0.0.0 \
    PORT=8080 \
    NU_BIN=/usr/local/bin/nu \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
EXPOSE 8080

HEALTHCHECK --interval=10s --timeout=3s --start-period=5s --retries=3 \
  CMD ["python3", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=2)"]

CMD ["python3", "service/server.py"]
