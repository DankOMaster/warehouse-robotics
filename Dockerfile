# Fleet API, WMS Dashboard (/wms), Control Room (/), and VDA 5050 tooling image.
# Uses the pinned Python runtime and exact dependency pins from requirements.txt.
FROM python:3.15-slim@sha256:b70a7fb3e60ceaf202ec9643be7d05cfddd334840ec58c54cda64242d743e41d

LABEL org.opencontainers.image.title="Valtoryn Warehouse Robotics Fleet API" \
      org.opencontainers.image.description="Fleet coordination API, WMS order builder, 2D control room, and VDA 5050 bridge tooling (simulation/dev surface, not safety-certified)." \
      org.opencontainers.image.source="https://github.com/valtoryn/warehouse-robotics" \
      org.opencontainers.image.licenses="AGPL-3.0-only"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt pyproject.toml README.md LICENSE NOTICE COPYRIGHT.md RELICENSING.md ./
COPY src/valtoryn_facility ./src/valtoryn_facility
COPY src/valtoryn_drive ./src/valtoryn_drive
COPY src/valtoryn_lifecycle ./src/valtoryn_lifecycle
COPY src/valtoryn_safety ./src/valtoryn_safety
COPY tools ./tools
COPY facilities ./facilities
COPY schemas ./schemas
COPY config ./config

RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir --no-deps \
        -e ./src/valtoryn_facility \
        -e ./src/valtoryn_drive \
        -e ./src/valtoryn_lifecycle \
        -e ./src/valtoryn_safety \
        -e . \
    && addgroup --system valtoryn \
    && adduser --system --ingroup valtoryn --home /app valtoryn \
    && chown -R valtoryn:valtoryn /app

USER valtoryn

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/v1/health', timeout=3)"

ENTRYPOINT ["python", "tools/serve_fleet_api.py"]
CMD ["--host", "0.0.0.0", "--port", "8080", "--sim"]
