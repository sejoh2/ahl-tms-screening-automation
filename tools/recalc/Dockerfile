# Headless LibreOffice used only to recalculate the populated workbook and render it to PDF for review.
FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-calc-nogui python3-uno fonts-crosextra-carlito fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*
COPY recalc.py /opt/recalc.py
WORKDIR /work
ENTRYPOINT ["python3", "/opt/recalc.py"]
