# Bima Sahayak, the live site, as a Hugging Face Docker Space.
#
# Built from dist/hf_space/ (scripts/build_hf_space.py), which already holds
# the BUILT frontend (web/dist, checked against web/src by its build stamp),
# so this image needs no Node. Secrets (ANTHROPIC_API_KEY, optionally
# HF_LEDGER_TOKEN and SARVAM_API_KEY) are Space secrets, read from the
# environment at run time; none is baked into the image.
FROM python:3.11-slim

# LightGBM's wheel needs the OpenMP runtime.
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

# Spaces run the container as uid 1000.
RUN useradd -m -u 1000 user
ENV HOME=/home/user \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /home/user/app
RUN chown user:user /home/user/app

COPY --chown=user requirements-site.txt .
RUN pip install --no-cache-dir -r requirements-site.txt

COPY --chown=user . .
USER user

# ---- site settings (Space variables of the same name override these) -------
# Online: the AI agent uses the model when ANTHROPIC_API_KEY is set; without
# it the site still works and says it is using templates.
ENV PORT=7860 \
    BIMA_MODE=online \
    BIMA_SITE_MODEL=claude-opus-5-5 \
    BIMA_SITE_TASK=demo_site \
    BIMA_SITE_TODAY=2026-12-03 \
    BIMA_LEDGER_DIR=/tmp/bima \
    BIMA_SITE_BOOT_CAP_USD=5 \
    BIMA_LEDGER_SYNC_S=60 \
    BIMA_RATE_LIMIT_PER_MIN=10 \
    BIMA_RATE_LIMIT_PER_DAY=100 \
    BIMA_MAX_MESSAGE_CHARS=2000 \
    BIMA_MAX_TURNS=30 \
    BIMA_TRUST_FORWARDED_FOR=1

EXPOSE 7860
CMD ["python", "deploy/serve.py"]
