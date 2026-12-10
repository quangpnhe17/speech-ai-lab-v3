# UI Visual Verification — Speech AI Lab V3 (re-run 10/12/2026)

**Viewport:** 1672×941 (đúng kích thước ảnh mockup gốc).
**Công cụ:** Playwright `frontend/e2e/v3-visual-verify.spec.ts`, chạy trên app thật (frontend :5174 → backend :8010).
**Dữ liệu hiển thị:** dữ liệu THẬT trên máy này (BM-00001, BM-00002, EXP-00001..3). Không có fixture/số liệu giả nào được chèn.
**So sánh:** `compare_mockups.py` tạo ảnh đặt cạnh nhau trong `compare/*_side_by_side.png` và điểm sai khác bố cục trong `compare/scores.json`.

> Lần nghiệm thu trước (00:21) không hợp lệ: chụp ở 1440×820, dashboard chỉ có trạng thái rỗng, và backend khi đó chưa phục vụ `/api/v3` (đang chạy mã cũ). Lần này đã chụp lại toàn bộ.

## Kết quả

Cột "Sai khác bố cục" là độ lệch xám trung bình sau khi làm mờ (0% = giống hệt). Đây là tín hiệu thô về bố cục/khối màu, KHÔNG phải chứng nhận pixel-perfect: số liệu, số model và độ dài văn bản khác mockup một cách hợp lệ vì là dữ liệu thật.

| # | Mockup (`design/`) | Screenshot | Sai khác bố cục | Đánh giá |
|---|---|---|---|---|
| 1 | Bảng điều khiển nghiên cứu Speech AI Lab.png | 01_dashboard_overview.png | 6.9% | Đạt bố cục: 5 KPI, Giải pháp nổi bật, Pareto, So sánh giải pháp, Theo loại dữ liệu |
| 2 | Ảnh ChatGPT 22_58_15 9 thg 12, 2026.png | 02_dashboard_models.png | 8.3% | Đạt bố cục; có lọc Cấu hình + Chỉ số như mockup |
| 3 | Bảng điều khiển nghiên cứu nhận diện giọng nói.png | 03_dashboard_techniques.png | 7.1% | Đạt bố cục; chỉ có kỹ thuật A, B được đo thật |
| 4 | Bảng điều khiển Speech AI Lab Việt Nam.png | 04_dashboard_combinations.png | 8.0% | Đạt bố cục; heatmap dùng thang tương đối theo dữ liệu |
| 5 | Bảng điều khiển nghiên cứu Speech AI Lab (1).png | 05_dashboard_optimizer.png | 7.3% | Đạt bố cục; lọc Mục tiêu / Giới hạn thời gian / Hạ tầng |
| 6 | a29f0e14-….png | 06_experiments_live.png | 6.3% | Đạt: diff đỏ gạch + từ đúng xanh phía trên, từ thiếu/thừa khung nét đứt |
| 7 | 158c048c-….png | 07_datasets_list.png | 8.3% | Đạt bố cục |
| 8 | 849fc69a-….png | 08_dataset_detail.png | 7.8% | Đạt bố cục (không có banner ảnh trang trí) |
| 9 | 60689564-….png | 09_benchmark_step2.png | 6.0% | Đạt bố cục |
| 10 | 0e6ff189-….png | 10_benchmark_step3.png | 6.4% | Đạt: kiểm tra kết quả đã có = 5/50 thật, 135 lượt mới |
| 11 | 59614514-….png | 11_models_tech.png | 5.2% | Đạt bố cục |

## Đã sửa trong vòng này
- Top bar: thêm chuông thông báo (dữ liệu thật: phiên Benchmark gần đây, badge = số phiên đang chạy) và avatar (chứa chuyển ngôn ngữ), bỏ nút "VI" không có trong mockup.
- Dashboard: thêm lọc Hình thức, Phiên bản (Tổng hợp), Cấu hình + Chỉ số (So sánh Model), Model (Hiệu quả kỹ thuật, Cấu hình kết hợp), Mục tiêu (Tối ưu); ẩn các lọc mà mockup của tab không có.
- Bộ lọc "Chỉ số" trước đây không có tác dụng: nay đổi giá trị biểu đồ cột và ma trận (WER / CER / thời gian).
- Heatmap dùng ngưỡng cố định lấy từ số liệu mockup (≤5,5…): nay dùng thang tương đối theo min/max dữ liệu thật.
- Tiêu đề trục Y của biểu đồ Pareto bị cắt: nay xoay dọc như mockup.
- Thử nghiệm: thẻ transcript giới hạn chiều cao (cuộn); nút "Mô hình (n)" đồng bộ với phiên đang mở.

## Sai lệch còn tồn tại (chưa pixel-perfect)
1. **Header**: 11 mockup không thống nhất với nhau (dashboard: tiêu đề ở hàng đầu, không breadcrumb; các màn khác: breadcrumb + trạng thái + chuông + avatar). Ứng dụng dùng một header chung (breadcrumb + trạng thái + chuông + avatar) cho mọi màn, nên tiêu đề trang ở dashboard thấp hơn mockup khoảng 45px.
2. **Cỡ chữ/icon**: KPI và tiêu đề trong mockup lớn hơn (số KPI ~28px, icon KPI trong ô vuông nền xanh nhạt); ứng dụng dùng cỡ nhỏ hơn và icon không có nền. Chưa tinh chỉnh.
3. **Mật độ dữ liệu**: mockup có 5 model; dữ liệu thật hiện có 3 model đã đo (Parakeet, Gemini, PhoWhisper). Azure/AWS chưa có credential nên không có số liệu.
4. Chưa chụp trạng thái "đang ghi âm" của SCR-02.1 cho visual (luồng này được kiểm bằng E2E `e2e/v3-live.spec.ts`).

**Kết luận:** bố cục 11 màn khớp mockup ở mức cấu trúc; chưa đạt pixel-perfect 100% vì các điểm 1–2 ở trên.
