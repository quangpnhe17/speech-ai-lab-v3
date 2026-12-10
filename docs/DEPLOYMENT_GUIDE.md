# Deployment Guide

> Phạm vi: lab nội bộ / demo, **không** phải hệ thống production cho Trí Đức. Không expose ra Internet khi chưa thêm xác thực.

## 1. Chạy trực tiếp (đã kiểm chứng trên Windows 11)
Xem README mục *Cài đặt*. Tóm tắt:
```powershell
cd backend;  .venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
cd frontend; npm run build; npx vite preview --port 5173      # hoặc npm run dev
```
Khi phục vụ `frontend/dist` bằng web server khác, cần proxy `/api`, `/ws` (WebSocket upgrade), `/docs`, `/openapi.json` sang backend
(xem `frontend/nginx.conf`).

## 2. Docker Compose — trạng thái **NOT VERIFIED**
Docker Desktop trên máy phát triển đang tắt và image backend kéo ~5 GB (PyTorch CUDA + NeMo), nên chưa build thử.

```bash
cp backend/.env.example backend/.env     # chỉnh sửa
docker compose up --build                # frontend: http://localhost:8080, backend: http://localhost:8000
```
- Volumes: `./data` (kết quả), `./backend/models` (checkpoint, tải một lần), `hf-cache`, `~/.aws` (read-only, tuỳ chọn).
- GPU: cần NVIDIA Container Toolkit; khối `deploy.resources.reservations.devices` trong compose. Máy chỉ có CPU: xoá khối đó.
- WSL2 + Docker Desktop: bật "Use the WSL 2 based engine", GPU passthrough cần driver NVIDIA Windows hỗ trợ WSL.
- Model: đặt sẵn `parakeet-ctc-0.6b-vi.nemo` vào `backend/models/nvidia__parakeet-ctc-0.6b-Vietnamese/` để chạy offline.

Rủi ro chưa kiểm chứng: build `nemo_toolkit` trên `python:3.11-slim` có thể cần thêm gói hệ thống (đã thêm `build-essential`, `libsndfile1`, `ffmpeg`).

## 3. Định cỡ tài nguyên (từ số đo thực)
| Cấu hình | Ghi chú |
|---|---|
| CPU-only (8 nhân/16 luồng Ryzen 7 5800H) | Parakeet RTF ≈ 0.13 (file ngắn), dùng ~7–8 core trung bình; RSS backend ~4.5 GB |
| GPU 4 GB (RTX 3050 Ti Laptop) | Parakeet RTF ≈ 0.03, fp32 batch 1 vừa VRAM |
| Live | 1 worker inference xử lý tuần tự; số phiên live đồng thời lý thuyết ≈ 1/RTF (chưa load test nhiều phiên) |

## 4. Cấu hình môi trường quan trọng
`DATA_DIR`, `MODELS_DIR`, `HF_HOME`, `MAX_UPLOAD_MB`, `MAX_AUDIO_MINUTES`, `STORAGE_LIMIT_GB`, `MAX_INFERENCE_WORKERS` (giữ 1 cho benchmark sạch),
`LIVE_CHUNK_SECONDS`, `LIVE_QUEUE_MAX`, `ALLOW_CLOUD` (false = chặn mọi provider cloud), `CORS_ORIGINS`.

## 5. Bảo mật khi triển khai chung
- API chưa có xác thực → chỉ bind `127.0.0.1` hoặc đặt sau reverse proxy có auth.
- Secrets qua env/secret manager; IAM tối thiểu (xem README); bucket S3 riêng cho lab với lifecycle rule xoá object cũ.
- Dữ liệu ghi âm là dữ liệu cá nhân: đặt `storage_retention_days` và chạy cleanup định kỳ.
