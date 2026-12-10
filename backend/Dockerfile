# Speech AI Benchmark Lab - backend (Linux). Status: NOT VERIFIED (Docker was not run during development).
# GPU: requires NVIDIA Container Toolkit; CPU-only works without it.
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    HF_HOME=/cache/hf DATA_DIR=/data MODELS_DIR=/models
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libsndfile1 build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# 1) PyTorch from the CUDA 12.6 index FIRST (PyPI would pull a CPU-only, newer torch via nemo)
RUN pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126
# 2) NeMo ASR + app deps (versions verified together on 2026-12-09)
COPY pyproject.toml ./
RUN pip install "nemo_toolkit[asr]==2.6.*" "fastapi>=0.115,<1" "uvicorn[standard]>=0.30" "pydantic>=2.7,<3" \
    "pydantic-settings>=2.3" python-multipart psutil "jiwer>=3,<4" soundfile nvidia-ml-py huggingface-hub \
    google-genai boto3 "amazon-transcribe>=0.6.2"
COPY app ./app
COPY configs ./configs
COPY scripts ./scripts

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
