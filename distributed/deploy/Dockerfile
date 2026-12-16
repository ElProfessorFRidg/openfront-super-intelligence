# Coordinateur OpenFront SI : bibliotheque standard Python + git (publication GitHub). Image ~60 Mo, ~30-60 Mo de RAM.
FROM python:3.13-slim
# WITH_GIT=0 : image sans git (pas de publication GitHub) - utile seulement si le miroir Debian est inaccessible au build.
ARG WITH_GIT=1
RUN if [ "$WITH_GIT" = "1" ]; then apt-get update && apt-get install -y --no-install-recommends git ca-certificates curl && rm -rf /var/lib/apt/lists/*; fi \
 && useradd --uid 10001 --create-home ofsi && mkdir -p /data && chown ofsi /data
WORKDIR /app
COPY distributed /app/distributed
USER ofsi
ENV OFSI_COORD_DATA=/data OFSI_COORD_HOST=0.0.0.0 OFSI_COORD_PORT=8787 PYTHONUNBUFFERED=1
EXPOSE 8787
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD curl -fsS http://127.0.0.1:8787/healthz || exit 1
CMD ["python", "-m", "distributed.coordinator.server"]
