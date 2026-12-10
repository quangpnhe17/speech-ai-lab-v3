---
title: Khắc phục sự cố
description: Triệu chứng, nguyên nhân và cách xử lý cho các lỗi thường gặp, kèm lệnh khởi động backend và frontend.
---

## Cách dùng trang này {#how-to-use}

Mỗi mục dưới đây theo thứ tự **triệu chứng → nguyên nhân → cách xử lý**. Một số cách xử lý cần quyền truy cập máy chạy backend (mở terminal, sửa file `backend/.env`); nếu bạn không có quyền đó, hãy gửi đường dẫn của mục này cho người quản trị.

Khi báo lỗi cho người khác, hãy chép kèm **thông báo lỗi** hiển thị trên màn hình; nhiều thông báo có mã lỗi (ví dụ `ffmpeg_missing`) giúp xác định nguyên nhân nhanh hơn.

## Lệnh khởi động backend và frontend {#start-commands}

Ứng dụng gồm hai phần phải cùng chạy: **backend** (xử lý AI, cổng 8000) và **frontend** (giao diện web, cổng 5173). Mở hai cửa sổ PowerShell riêng [ref:readme].

Cửa sổ 1 — backend:

```powershell
cd backend
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Cửa sổ 2 — frontend:

```powershell
cd frontend
npm run dev
```

Sau đó mở `http://localhost:5173` trong trình duyệt. Lần đầu cài đặt cần chạy `npm install` trong thư mục `frontend` trước `npm run dev`.

Kiểm tra backend đang sống: mở `http://127.0.0.1:8000/api/health`. Nếu thấy nội dung có `"status": "ok"`, backend đang chạy. Trường `ffmpeg` cho biết FFmpeg có được tìm thấy không.

Trên Linux hoặc WSL2, thay `.venv/Scripts/python.exe` bằng `.venv/bin/python` [ref:readme].

## Backend không hoạt động {#backend-offline}

| | |
|---|---|
| **Triệu chứng** | Thanh tiêu đề báo backend mất kết nối; nút "Bắt đầu ghi âm" bị mờ; danh sách mô hình trống; thông báo lỗi mạng khi bấm bất kỳ thao tác nào |
| **Nguyên nhân** | Cửa sổ backend đã bị đóng hoặc báo lỗi khi khởi động; cổng 8000 bị chương trình khác chiếm; địa chỉ backend trong Cài đặt bị đặt sai |
| **Cách xử lý** | Xem các bước bên dưới |

1. Kiểm tra cửa sổ chạy backend còn mở không. Nếu đã đóng, chạy lại [lệnh khởi động backend](#start-commands).
2. Nếu cửa sổ báo lỗi, đọc dòng lỗi cuối cùng. Lỗi "address already in use" nghĩa là cổng 8000 đang bị dùng: tắt chương trình đó hoặc tắt phiên backend cũ.
3. Mở `http://127.0.0.1:8000/api/health` để kiểm tra.
4. Trong [Cài đặt](/settings), nhóm Chung, để **trống** địa chỉ backend nếu bạn dùng cách cài đặt chuẩn (frontend tự chuyển tiếp tới backend).
5. Tải lại trang.

Khi khởi động, backend in một số cảnh báo của thư viện NeMo như "Megatron/Apex not found"; các cảnh báo này vô hại cho nhận diện giọng nói [ref:readme].

## Thiếu FFmpeg {#ffmpeg-missing}

| | |
|---|---|
| **Triệu chứng** | Tải file lên thất bại với thông báo "FFmpeg not found" hoặc "ffprobe not found" (mã `ffmpeg_missing`) |
| **Nguyên nhân** | FFmpeg — công cụ đọc và chuyển đổi audio — chưa được cài, hoặc backend không tìm thấy |
| **Cách xử lý** | Cài FFmpeg rồi khởi động lại backend |

1. Cài FFmpeg trên Windows:

```powershell
winget install --id Gyan.FFmpeg -e
```

2. Nếu FFmpeg đã cài ở vị trí khác, đặt đường dẫn trong `backend/.env` qua `FFMPEG_PATH` và `FFPROBE_PATH`. Backend tìm theo thứ tự: hai biến này → `PATH` → thư mục cài đặt của WinGet [ref:readme].
3. Khởi động lại backend và kiểm tra `http://127.0.0.1:8000/api/health` có `"ffmpeg": true`.

## File tải lên bị từ chối {#upload-rejected}

| Thông báo / mã lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Unsupported file type (`unsupported_format`) | Định dạng không thuộc MP3, WAV, M4A, FLAC, OGG, WEBM, OPUS | Chuyển file sang MP3 hoặc WAV bằng phần mềm chuyển đổi audio rồi tải lại |
| File larger than MAX_UPLOAD_MB (`file_too_large`) | File lớn hơn 500 MB (mặc định) | Cắt file thành nhiều phần, hoặc nén sang MP3. Người quản trị có thể tăng `MAX_UPLOAD_MB` [ref:config] |
| Audio longer than MAX_AUDIO_MINUTES (`audio_too_long`) | Audio dài hơn 120 phút (mặc định) | Cắt thành nhiều file ngắn hơn. Người quản trị có thể tăng `MAX_AUDIO_MINUTES` |
| Empty file, Cannot read audio file, File contains no audio stream (`invalid_audio`) | File rỗng, hỏng, đổi đuôi sai, hoặc là video không có tiếng | Mở file bằng trình phát nhạc để kiểm tra; xuất lại file từ phần mềm ghi âm |
| Storage limit reached (`storage_limit`) | Dữ liệu của ứng dụng đã chạm giới hạn (mặc định 20 GB) | Xóa bớt dữ liệu cũ: [Lưu trữ và dọn dẹp](/guide/models-settings#storage-cleanup) |

## Nạp mô hình thất bại {#model-load-failed}

| | |
|---|---|
| **Triệu chứng** | Trạng thái mô hình là "Không khả dụng"; thông báo có mã `model_load_failed` hoặc `download_failed`; nhận diện dừng ở "Đang tải mô hình" rồi báo lỗi |
| **Nguyên nhân thường gặp** | Không tải được file mô hình (mất mạng, Hugging Face từ chối); ổ đĩa đầy; không đủ RAM; file mô hình bị hỏng; thiếu thư viện |
| **Cách xử lý** | Xem các bước bên dưới |

1. Mở [Quản lý mô hình AI](/models), bấm mũi tên ở dòng mô hình và đọc dòng **lỗi**.
2. Nếu lỗi liên quan tới tải về: kiểm tra Internet, rồi bấm **Tải mô hình** lại. File Parakeet khoảng 2,44 GB nên cần đủ chỗ trống trên ổ đĩa [ref:bench-report].
3. Nếu lỗi liên quan tới bộ nhớ: đóng bớt ứng dụng, bấm **Giải phóng** các mô hình khác, thử nạp trên CPU. Backend chạy Parakeet trên CPU dùng khoảng 4,4 GB RAM trong đo đạc của dự án [ref:bench-report].
4. Bấm **Nạp lại**.
5. Nếu vẫn lỗi, gửi thông báo lỗi và nội dung cửa sổ backend cho người quản trị. Hướng dẫn cài đặt mô hình: [Cấu hình NVIDIA Parakeet](/guide/setup-parakeet).

## GPU hết bộ nhớ {#gpu-out-of-memory}

| | |
|---|---|
| **Triệu chứng** | Lỗi có chữ "CUDA out of memory"; hoặc chạy trên GPU chậm bất thường, thậm chí chậm hơn CPU |
| **Nguyên nhân** | Bộ nhớ GPU (VRAM) không đủ: GPU nhỏ, ứng dụng khác đang dùng GPU, kích thước lô lớn. Trên Windows, khi VRAM đầy, dữ liệu có thể tràn sang RAM dùng chung làm GPU chậm hẳn thay vì báo lỗi [ref:bench-report] |
| **Cách xử lý** | Xem các bước bên dưới |

1. Đóng các ứng dụng khác dùng GPU (game, phần mềm đồ họa, video).
2. Trong [Quản lý mô hình AI](/models), bấm **Giải phóng** các mô hình không dùng. Ứng dụng đã chỉ giữ một mô hình local trên GPU, nhưng mô hình phân đoạn người nói hoặc một chương trình ngoài vẫn có thể chiếm chỗ.
3. Đặt **kích thước lô** về 1 trong Cài đặt nâng cao.
4. Nạp lại mô hình (**Nạp lại**) để giải phóng bộ nhớ bị phân mảnh.
5. Nếu vẫn không đủ, chuyển **Thiết bị xử lý** sang CPU.

## Tùy chọn GPU bị vô hiệu {#gpu-disabled}

| | |
|---|---|
| **Triệu chứng** | Lựa chọn GPU bị mờ; benchmark báo "GPU not available/supported" (mã `device_unavailable`) |
| **Nguyên nhân** | Máy không có GPU NVIDIA; driver NVIDIA quá cũ; PyTorch được cài bản chỉ hỗ trợ CPU; hoặc công nghệ đã chọn không hỗ trợ GPU (công nghệ cloud không có lựa chọn thiết bị) |
| **Cách xử lý** | Xem các bước bên dưới |

1. Kiểm tra PyTorch có thấy GPU không, trong thư mục `backend`:

```powershell
.venv/Scripts/python.exe -c "import torch;print(torch.__version__, torch.cuda.is_available())"
```

2. Nếu kết quả là `False` sau khi cài NeMo: NeMo đã kéo về bản PyTorch chỉ có CPU. Cài lại PyTorch bản CUDA theo README [ref:readme]:

```powershell
py -m uv pip install --python .venv/Scripts/python.exe torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126
```

3. Cập nhật driver NVIDIA nếu cần (README ghi yêu cầu driver từ 528 trở lên cho CUDA 12.x).
4. Khởi động lại backend và tải lại trang.

## Dịch vụ chưa được cấu hình {#provider-not-configured}

| | |
|---|---|
| **Triệu chứng** | Công nghệ hiện "Chưa cấu hình dịch vụ" và không chọn được; thông báo có mã `provider_not_configured` |
| **Nguyên nhân** | Thiếu `GEMINI_API_KEY` cho Gemini; thiếu thông tin đăng nhập AWS hoặc `AWS_S3_BUCKET` cho Amazon Transcribe dạng file [ref:readme] |
| **Cách xử lý** | Người quản trị cấu hình theo [Cấu hình Gemini](/guide/setup-gemini) hoặc [Cấu hình AWS](/guide/setup-aws), rồi khởi động lại backend. Dùng nút **Kiểm tra** trong [Quản lý mô hình AI](/models) để xác nhận (bước kiểm tra không chạy nhận diện có tính phí) |

Trong lúc chờ cấu hình, bạn vẫn dùng được toàn bộ chức năng với công nghệ local.

## Hộp thoại xác nhận cloud {#cloud-confirmation}

| | |
|---|---|
| **Triệu chứng** | Hộp thoại cảnh báo xuất hiện khi bắt đầu; hoặc thông báo có mã `cloud_confirmation_required` hay `cloud_disabled` |
| **Nguyên nhân** | Bạn đã chọn công nghệ cloud. Ứng dụng luôn yêu cầu xác nhận trước khi gửi dữ liệu ra ngoài. `cloud_disabled` nghĩa là người quản trị đã tắt cloud bằng `ALLOW_CLOUD=false` [ref:config] |
| **Cách xử lý** | Đọc kỹ hộp thoại. Bấm đồng ý nếu bạn được phép gửi dữ liệu này ra ngoài và chấp nhận chi phí; nếu không, bấm hủy và chọn công nghệ local. Với `cloud_disabled`, liên hệ người quản trị |

Đây là cơ chế bảo vệ, không phải lỗi. Mã `cloud_confirmation_required` thường chỉ gặp khi gọi API trực tiếp mà không gửi xác nhận; trên giao diện, ứng dụng tự hỏi bạn.

## Transcript trực tiếp chậm {#slow-live-transcript}

| | |
|---|---|
| **Triệu chứng** | Chữ xuất hiện chậm vài giây sau khi nói; hoặc độ trễ ngày càng tăng |
| **Nguyên nhân** | Nhận diện theo đoạn (mặc định 10 giây) nên độ trễ khoảng độ dài đoạn + khoảng 1 giây là bình thường. Độ trễ tăng dần nghĩa là máy xử lý không kịp và audio đang xếp hàng |
| **Cách xử lý** | Giảm độ dài đoạn nếu cần chữ sớm hơn (đánh đổi bằng nhiều lỗi hơn ở ranh giới đoạn); chuyển sang GPU; không chạy benchmark hoặc nhận diện file nặng cùng lúc |

Chi tiết: [Transcript cập nhật chậm](/guide/live-transcription#slow-transcript).

## WebSocket đang kết nối lại {#websocket-reconnecting}

| | |
|---|---|
| **Triệu chứng** | Trạng thái kết nối báo đang kết nối lại; nhật ký sự kiện ghi "WebSocket closed, reconnecting"; hoặc cảnh báo "Server unreachable for a long time" |
| **Nguyên nhân** | Kết nối giữa trình duyệt và backend bị ngắt: mạng chập chờn, backend bị tắt hoặc quá tải |
| **Cách xử lý** | Thường không cần làm gì: ứng dụng tự kết nối lại và gửi lại audio chưa được xác nhận, tối đa 120 giây audio [ref:recorder]. Nếu thấy cảnh báo mất kết nối lâu, kiểm tra [backend còn chạy không](#backend-offline). Backend tự kết thúc và lưu bản ghi nếu trình duyệt không kết nối lại trong khoảng 60 giây |

## Benchmark thất bại hoặc bị hủy {#benchmark-failed}

| Trạng thái | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| **Thất bại** | Một công nghệ lỗi (chưa cấu hình, nạp mô hình lỗi, hết bộ nhớ GPU, lỗi dịch vụ cloud); audio gốc đã bị xóa; bản ghi chưa kết thúc | Mở lần chạy trong [Lịch sử thử nghiệm](/history) và đọc thông báo lỗi ở từng công nghệ. Khắc phục theo mục tương ứng trên trang này, rồi **Chạy lại** |
| **Đã hủy** | Bạn (hoặc người khác) đã bấm Hủy | Phần kết quả đã có vẫn được lưu. Chạy lại nếu cần kết quả đầy đủ |
| **Bị gián đoạn** | Backend bị tắt hoặc khởi động lại trong lúc chạy | Khởi động backend rồi **Chạy lại** |

Lưu ý thêm:

- Chế độ **song song** khiến các công nghệ tranh tài nguyên; trang kết quả có thể hiện cảnh báo tranh chấp và số đo tốc độ không so sánh được. Dùng chế độ **tuần tự** cho số đo sạch.
- Không xóa được lần chạy đang chạy; hãy hủy trước.
- Nếu benchmark dùng bản ghi trực tiếp, hãy chắc chắn bản ghi đã "Hoàn thành" (thông báo `Recording not finalized` nghĩa là bản ghi chưa kết thúc).

## Báo cáo chưa sẵn sàng {#report-not-ready}

| | |
|---|---|
| **Triệu chứng** | Bấm xuất JSON/CSV/MD/TXT nhận thông báo "Report not ready" (mã `not_ready`); nút xuất bị mờ |
| **Nguyên nhân** | Lần chạy chưa kết thúc nên báo cáo chưa được tạo; hoặc lần chạy thất bại trước khi kịp ghi báo cáo |
| **Cách xử lý** | Chờ lần chạy hoàn thành (trang kết quả tự cập nhật tiến độ) rồi xuất lại. Nếu lần chạy đã thất bại hoặc bị gián đoạn, hãy **Chạy lại** |

Thông báo `not_ready` cũng có thể xuất hiện khi tóm tắt một bản ghi chưa có transcript hoặc khi lấy kết quả nhận diện chưa xong; cách xử lý giống nhau: chờ tác vụ trước kết thúc.

## Micro và quyền trình duyệt {#microphone}

Các vấn đề về micro, quyền bị từ chối và lỗi "không có API micro" được hướng dẫn chi tiết trong [Nhận diện trực tiếp — Xử lý sự cố](/guide/live-transcription#troubleshooting). Tóm tắt: trang phải mở qua `localhost` hoặc HTTPS, và quyền micro cho `localhost:5173` phải được cho phép [ref:mdn-gum].

## Vẫn chưa giải quyết được? {#still-stuck}

1. Ghi lại thời điểm lỗi, màn hình đang dùng, công nghệ và thiết bị đã chọn.
2. Chép thông báo lỗi trên màn hình và các dòng cuối trong cửa sổ backend.
3. Gửi cho người quản trị cùng với đường dẫn tới mục liên quan trong trang này.

Xem thêm [Câu hỏi thường gặp](/guide/faq).
