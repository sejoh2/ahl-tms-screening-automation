# Headless LibreOffice: recalculates the populated workbook (recalc.py) and converts docs to PDF (entrypoint soffice).
FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends libreoffice-calc-nogui libreoffice-writer-nogui python3-uno fonts-crosextra-carlito fonts-dejavu-core \
 && rm -rf /var/lib/apt/lists/*
COPY recalc.py /opt/recalc.py
WORKDIR /work
ENTRYPOINT ["python3", "/opt/recalc.py"]
