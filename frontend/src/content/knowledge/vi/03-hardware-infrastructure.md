---
title: Phần cứng và hạ tầng AI
description: CPU, GPU, RAM, VRAM, PCIe và CUDA phối hợp thế nào khi chạy một mô hình nhận diện giọng nói, áp dụng cụ thể cho Ryzen 7 5800H và RTX 3050 Ti Laptop 4 GB.
---

## Tổng quan {#overview}

Một mô hình AI chỉ là một tệp chứa hàng trăm triệu con số (trọng số). Để biến tệp đó thành transcript, máy tính phải đọc tệp từ ổ SSD, đưa các con số vào bộ nhớ, rồi để CPU hoặc GPU thực hiện hàng tỷ phép nhân – cộng trên dữ liệu âm thanh. Chương này giải thích từng thành phần phần cứng tham gia vào quá trình đó, vì sao chúng quyết định tốc độ và giới hạn của hệ thống, và cách Speech AI Benchmark Lab đang sử dụng chúng.

Mọi ví dụ trong chương được áp dụng vào máy phát triển thật của dự án:

| Thành phần | Giá trị trên máy phát triển |
|---|---|
| CPU | AMD Ryzen 7 5800H, 8 nhân / 16 luồng |
| RAM | 27,9 GB hiển thị cho hệ điều hành (2 thanh DDR4-3200 16 GB theo thông tin phần cứng Windows) |
| GPU | NVIDIA GeForce RTX 3050 Ti Laptop GPU, 4 GB VRAM, driver 546.30, chế độ WDDM |
| Hệ điều hành | Windows 11 (chạy trực tiếp, không WSL) |
| Runtime | Python 3.11.17, torch 2.8.0+cu126, nemo_toolkit 2.6.2 |
| Mô hình chính | NVIDIA Parakeet CTC 0.6B Vietnamese, tệp `.nemo` 2,44 GB |

Chương trả lời bảy câu hỏi thường gặp: CPU/GPU tính toán thế nào; RAM/VRAM chứa gì; vì sao mô hình AI cần nhiều bộ nhớ; vì sao mô hình 2,44 GB lại chiếm nhiều RAM hơn 2,44 GB; vì sao GPU thường nhanh hơn CPU; vì sao GPU nhiều VRAM chưa chắc nhanh hơn; và vì sao nhiều người dùng không đồng nghĩa với việc phải nạp nhiều bản sao mô hình.

## Công nghệ giải quyết vấn đề gì? {#problem}

Bài toán của hạ tầng AI không phải là "có chạy được không" mà là chạy **đủ nhanh, đủ ổn định và đủ rẻ** cho khối lượng công việc thật. Với nhận diện giọng nói, ba câu hỏi thực tế là:

1. **Tốc độ**: xử lý 30 phút audio mất bao lâu? Một đoạn 10 giây trong chế độ trực tiếp có trả kết quả kịp trước khi đoạn tiếp theo tới không?
2. **Sức chứa**: một máy phục vụ được bao nhiêu bản ghi hoặc bao nhiêu phiên ghi âm cùng lúc trước khi hàng đợi dài ra?
3. **Độ ổn định**: hệ thống có bị tràn bộ nhớ (out-of-memory), chậm bất thường hoặc treo khi nạp thêm mô hình không?

Hiểu phần cứng giúp trả lời đúng những câu hỏi này bằng số đo thay vì cảm tính, và giúp đọc đúng các chỉ số CPU, RAM, GPU, VRAM trong mục **Chi tiết kỹ thuật** của các màn hình [Nhận diện file ghi âm](/file) và [So sánh hiệu năng](/benchmark).

## Giải thích đơn giản {#simple}

::: basic
Hãy hình dung máy tính như một **nhà bếp nhà hàng**:

- **SSD** (ổ lưu trữ thể rắn) là **kho chứa**: rất rộng, giữ đồ lâu dài, nhưng lấy đồ ra mất thời gian. Tệp mô hình 2,44 GB nằm ở đây khi chưa dùng.
- **RAM** (bộ nhớ hệ thống) là **bàn bếp chung**: nhỏ hơn kho nhưng lấy đồ nhanh hơn rất nhiều. Muốn nấu, nguyên liệu phải được bày ra bàn.
- **CPU** (bộ xử lý trung tâm) là **vài đầu bếp giỏi**: mỗi người làm được mọi món, rất linh hoạt, nhưng chỉ có 8 người.
- **GPU** (bộ xử lý đồ họa) là **một đội rất đông phụ bếp**: mỗi người chỉ làm được việc đơn giản như thái rau, nhưng hàng nghìn người thái cùng lúc thì nhanh hơn hẳn.
- **VRAM** (bộ nhớ riêng của GPU) là **bàn làm việc riêng của đội phụ bếp**. Đội này chỉ làm nhanh khi nguyên liệu nằm trên bàn của họ. Bàn này nhỏ: trên máy dự án chỉ có 4 GB.
- **PCIe** là **lối đi** giữa bàn bếp chung và bàn của đội GPU. Lối đi hẹp hơn nhiều so với tốc độ làm việc trên bàn, nên chạy qua lại liên tục sẽ rất chậm.

Mô hình nhận diện giọng nói giống một **công thức khổng lồ** gồm khoảng 600 triệu con số. Phần lớn công việc là nhân các bảng số lớn với nhau — đúng kiểu việc "thái rau hàng loạt" mà GPU làm giỏi. Vì vậy trên máy dự án, GPU xử lý cùng một bộ câu nhanh hơn CPU khoảng 4,4 lần.

Nhưng bàn VRAM chỉ 4 GB. Nếu đặt quá nhiều thứ lên đó (ví dụ ba mô hình cùng lúc), đồ sẽ tràn xuống bàn chung qua lối đi hẹp và mọi thứ chậm hẳn. Đây là lý do ứng dụng chỉ giữ **một mô hình local trên GPU tại một thời điểm**.
:::

::: technical
Về mặt kỹ thuật, inference (suy luận) của một mô hình như Parakeet là một chuỗi phép biến đổi tensor: tiền xử lý âm thanh thành mel spectrogram, lan truyền xuôi qua encoder FastConformer (24 lớp theo cấu hình của checkpoint), rồi giải mã CTC. Phần nặng nhất là phép nhân ma trận (GEMM) và tích chập, có tính song song dữ liệu rất cao. Hiệu năng do ba yếu tố chi phối: **thông lượng tính toán** (FLOP/s), **băng thông bộ nhớ** (byte/s giữa bộ nhớ và đơn vị tính), và **dung lượng bộ nhớ** (mô hình, activation và workspace có vừa không). Ngoài ra còn chi phí cố định: import thư viện, nạp checkpoint, khởi tạo CUDA context, và đồng bộ CPU–GPU.
:::

## Kiến trúc {#architecture}

Sơ đồ dưới đây là đường đi của mô hình và dữ liệu từ lúc nằm trên ổ đĩa đến khi thành kết quả:

```mermaid
flowchart LR
  SSD["SSD: tệp .nemo 2,44 GB"] -->|"đọc tệp, giải nén"| RAM["RAM hệ thống: tiến trình Python, NeMo, PyTorch, audio"]
  RAM -->|"CPU inference"| CPU["CPU Ryzen 7 5800H: 8 nhân, 16 luồng"]
  RAM -->|"PCIe: chép trọng số và audio"| VRAM["VRAM 4 GB: trọng số, activation, workspace"]
  VRAM --> GPU["GPU RTX 3050 Ti: CUDA core, Tensor core"]
  CPU --> OUT["Kết quả: transcript, timestamp"]
  GPU -->|"PCIe: chép kết quả nhỏ về RAM"| OUT
```

| Tầng | Chứa gì | Đặc điểm |
|---|---|---|
| SSD | Tệp checkpoint (`backend/models/...`), audio gốc, kết quả trong `data/` | Lưu lâu dài; chậm hơn RAM nhiều bậc |
| RAM | Mã Python, thư viện PyTorch/NeMo/CUDA, trọng số (nếu chạy CPU), audio đã giải mã, kết quả trung gian | Dung lượng lớn (27,9 GB), băng thông vừa phải |
| VRAM | Trọng số (khi chạy GPU), activation, workspace của các kernel, bộ nhớ đệm của PyTorch | Dung lượng nhỏ (4 GB), băng thông rất cao |
| CPU | Điều phối, tiền xử lý, giải mã CTC, I/O, và toàn bộ tính toán khi chạy CPU | Ít nhân, mỗi nhân mạnh và linh hoạt |
| GPU | Phép nhân ma trận, tích chập, attention khi chạy GPU | Rất nhiều đơn vị tính đơn giản chạy song song |

Lưu ý: ngay cả khi chọn **Thiết bị xử lý = GPU**, CPU vẫn làm việc (điều phối Python, chuẩn bị dữ liệu, giải mã, ghi kết quả). Số đo của dự án cho thấy điều này rõ ràng ở phần [Phân tích chuyên sâu](#why-gpu-faster).

## Cơ chế hoạt động {#how-it-works}

### CPU, nhân (core) và luồng (thread) {#cpu-cores-threads}

::: basic
**CPU** là bộ não đa năng của máy. Một **nhân (core)** là một bộ xử lý độc lập bên trong CPU. **Luồng (thread)** là một dòng công việc mà hệ điều hành giao cho nhân. Ryzen 7 5800H có 8 nhân, mỗi nhân chạy được 2 luồng nhờ công nghệ SMT, nên Windows thấy 16 "bộ xử lý logic". Hai luồng trên cùng một nhân **dùng chung** bộ tính toán của nhân đó, nên 16 luồng không mạnh gấp đôi 8 nhân.
:::

:::: technical
Thông số của Ryzen 7 5800H (kiến trúc Zen 3, mã Cezanne-H, 7 nm): 8 nhân / 16 luồng, xung cơ bản 3,2 GHz, tối đa 4,4 GHz, L2 4 MB, L3 16 MB, TDP mặc định 45 W và nhà sản xuất laptop được cấu hình trong khoảng 35–54 W, hỗ trợ DDR4-3200 hai kênh, PCIe thế hệ 3 [ref:notebookcheck-5800h]. Số nhân, số luồng và dung lượng L2/L3 khớp với thông tin `Win32_Processor` đọc trên máy phát triển ngày 2026-12-09.

::: unverified
Trang sản phẩm chính thức của AMD không mở được trong lúc kiểm chứng (2026-12-09, máy chủ không phản hồi). Các thông số xung, TDP và PCIe ở trên lấy từ Notebookcheck (nguồn thứ ba), đối chiếu một phần với dữ liệu phần cứng của Windows và `nvidia-smi`, chưa đối chiếu với trang AMD.
:::

Với khối lượng nhân ma trận, SMT thường mang lại ít lợi ích vì hai luồng tranh nhau cùng đơn vị vector (AVX2) và cùng bộ nhớ đệm. PyTorch song song hóa bên trong một phép toán (intra-op) bằng một nhóm luồng; trên máy phát triển, `torch.get_num_threads()` trả về 8 khi không đặt `TORCH_NUM_THREADS` (kiểm tra ngày 2026-12-09 với torch 2.8.0). Biến cấu hình `TORCH_NUM_THREADS` trong `backend/.env` cho phép ghi đè giá trị này khi chạy Parakeet trên CPU [ref:project-config].
::::

### GPU, CUDA core và Tensor core {#gpu-cuda-tensor}

::: basic
**GPU** ban đầu sinh ra để vẽ hình ảnh: tô màu hàng triệu điểm ảnh cùng lúc. Công việc của mạng nơ-ron rất giống vậy — cùng một phép tính lặp lại trên rất nhiều con số — nên GPU trở thành phần cứng chính của AI.

- **CUDA core** là đơn vị tính toán cơ bản của GPU NVIDIA. RTX 3050 Ti Laptop có 2.560 CUDA core.
- **Tensor core** là đơn vị chuyên dụng cho phép nhân ma trận nhỏ, đặc biệt nhanh với số có độ chính xác thấp như FP16 (số thực 16 bit).
:::

:::: technical
Theo hướng dẫn lập trình CUDA, GPU có thể được xem là một tập hợp các **Streaming Multiprocessor (SM)**; mỗi SM có register file, bộ đệm dữ liệu và nhiều đơn vị chức năng. Các luồng được nhóm thành **warp** 32 luồng; mọi luồng của một thread block chạy trên cùng một SM [ref:cuda-guide-model]. CPU được thiết kế để chạy một chuỗi lệnh (một luồng) nhanh nhất có thể, còn GPU được thiết kế để chạy hàng nghìn luồng song song, chấp nhận hiệu năng đơn luồng thấp hơn để đổi lấy thông lượng tổng lớn hơn nhiều; GPU dành nhiều transistor cho xử lý dữ liệu hơn, CPU dành nhiều cho bộ đệm và điều khiển luồng lệnh [ref:cuda-guide-intro].

::: vendor
Theo trang so sánh GeForce RTX 30 Series Laptops của NVIDIA (truy cập 2026-12-09), RTX 3050 Ti Laptop GPU có 2.560 CUDA core, xung boost 1.035–1.695 MHz, 4 GB GDDR6, giao diện bộ nhớ 128-bit, công suất hệ thống GPU 35–80 W, Tensor core thế hệ 3, kiến trúc Ampere [ref:nvidia-rtx30-laptops]. Bảng compute capability của NVIDIA xếp RTX 3050 Ti vào **compute capability 8.6** [ref:nvidia-cuda-gpus]. Trang kiến trúc Ampere của NVIDIA (viết cho dòng GPU trung tâm dữ liệu) nêu Tensor core thế hệ 3 hỗ trợ TF32, FP16, BF16, INT8 và INT4 [ref:nvidia-ampere]; chương này không khẳng định thông lượng của từng định dạng trên chip laptop.
:::

**GPU laptop không có thông số cố định.** Cùng tên "RTX 3050 Ti Laptop" nhưng mỗi hãng laptop đặt mức công suất (TGP) và tản nhiệt khác nhau, nên xung thực tế và hiệu năng khác nhau. NVIDIA chỉ công bố một khoảng (35–80 W) và khuyến nghị hỏi nhà sản xuất về TGP cụ thể của từng máy [ref:nvidia-pro-laptops-tgp]. Trên máy phát triển, `nvidia-smi` (driver 546.30, ngày 2026-12-09) báo *Default Power Limit* 60 W. Vì vậy số đo của dự án chỉ đại diện cho **chiếc laptop này**, không phải mọi RTX 3050 Ti.
::::

### Tính toán song song {#parallel-computing}

::: basic
Một câu nói dài 4 giây được biến thành một bảng khoảng 400 hàng × 80 cột số. Mỗi lớp của mô hình nhân bảng này với các bảng trọng số. Hàng nghìn ô kết quả **không phụ thuộc nhau**, nên có thể tính cùng lúc. CPU tính song song được vài chục phép một lúc; GPU tính được hàng nghìn.
:::

::: technical
Có ba mức song song liên quan đến dự án:

| Mức | Ví dụ trong dự án | Ai thực hiện |
|---|---|---|
| Song song dữ liệu trong một phép toán | GEMM trong encoder, tích chập | Kernel CUDA trên GPU hoặc luồng intra-op + SIMD trên CPU |
| Song song theo lô (batch) | `batch_size` trong Cài đặt nâng cao; audio dài được chia ~30 s và giải mã theo nhóm | Một lần gọi `transcribe` với nhiều đoạn |
| Song song theo yêu cầu (concurrency) | Nhiều request benchmark cùng lúc (chế độ concurrency) | Nhiều luồng ứng dụng, nhưng chỉ **một** inference worker cho mô hình local |

Mức thứ ba thường bị hiểu nhầm: nhiều request đồng thời không tự động làm mô hình chạy song song. Phần [Utilization và concurrency](#utilization-concurrency) giải thích bằng số đo.
:::

### RAM, VRAM và SSD {#ram-vram-ssd}

::: basic
- **SSD** giữ tệp lâu dài, kể cả khi tắt máy. Mô hình nằm trong `backend/models/`.
- **RAM** giữ mọi thứ chương trình đang dùng: mã nguồn đã nạp, thư viện, audio đã giải mã, và trọng số mô hình nếu chạy bằng CPU. Tắt máy là mất.
- **VRAM** là RAM riêng gắn trên GPU. GPU chỉ tính nhanh trên dữ liệu nằm trong VRAM. Khi chọn GPU, trọng số mô hình được chép từ RAM sang VRAM.
:::

::: technical
Hướng dẫn CUDA gọi CPU cùng bộ nhớ gắn với nó là **host / host memory**, GPU cùng bộ nhớ gắn với nó là **device / device memory**; một hàm chạy trên GPU được gọi là **kernel** [ref:cuda-guide-model]. Hai vùng nhớ này tách biệt về vật lý; dữ liệu đi giữa chúng qua PCIe.

Trong VRAM khi Parakeet chạy có bốn loại dữ liệu chính:

1. **Trọng số** (khoảng 600 triệu tham số theo model card [ref:hf-parakeet-vi]).
2. **Activation**: các tensor trung gian của từng lớp, tỉ lệ với độ dài audio và batch size.
3. **Workspace** của thư viện (cuBLAS, cuDNN) cho một số thuật toán kernel.
4. **Bộ nhớ đệm của PyTorch**: khối nhớ đã trả lại nhưng PyTorch vẫn giữ để dùng lại (xem [Cấp phát bộ nhớ](#memory-allocation)).

Ngoài ra driver còn cần bộ nhớ cho **CUDA context**, phần này không nằm trong thống kê của PyTorch.
:::

### Băng thông bộ nhớ và PCIe {#bandwidth-pcie}

::: basic
**Băng thông** là lượng dữ liệu di chuyển được mỗi giây, giống số làn của một con đường. Dung lượng cho biết **chứa được bao nhiêu**, băng thông cho biết **chuyển nhanh đến đâu**. Với AI, băng thông thường quan trọng ngang sức tính: đơn vị tính rất nhanh nhưng phải chờ dữ liệu tới.

**PCIe** là đường nối CPU với GPU (và với SSD NVMe). Nó nhanh với một ổ đĩa nhưng chậm hơn nhiều so với băng thông bên trong GPU.
:::

:::: technical
Bảng dưới so sánh các đường truyền trên máy phát triển. Các con số là **giới hạn lý thuyết**, không phải số đo:

| Đường truyền | Cách tính | Giá trị lý thuyết (một chiều) |
|---|---|---|
| RAM DDR4-3200 hai kênh | 3.200 MT/s × 8 byte × 2 kênh | 51,2 GB/s |
| PCIe 3.0, mỗi lane | 8 GT/s, mã hóa 128b/130b | ≈ 0,985 GB/s [ref:wiki-pcie] |
| PCIe 3.0 x8 | 8 × 0,985 | ≈ 7,9 GB/s |
| PCIe 3.0 x16 | 16 × 0,985 | ≈ 15,75 GB/s [ref:wiki-pcie] |
| VRAM GDDR6 128-bit | tốc độ dữ liệu mỗi chân × 128 / 8 | xem khung dưới |

Trên máy phát triển, `nvidia-smi -q` (2026-12-09) báo: GPU hỗ trợ PCIe thế hệ 4 (*Device Max 4*) nhưng phía host tối đa thế hệ 3 (*Host Max 3*), độ rộng liên kết tối đa 16x và hiện tại 8x tại thời điểm truy vấn. Điều này nhất quán với việc Ryzen 7 5800H chỉ có PCIe 3 [ref:notebookcheck-5800h]. Nghĩa là mọi dữ liệu đi giữa RAM và VRAM chỉ có cỡ 8–16 GB/s.

::: unverified
NVIDIA không công bố băng thông bộ nhớ trên trang so sánh RTX 30 laptop. `nvidia-smi` báo xung bộ nhớ tối đa 6.001 MHz; nếu hiểu GDDR6 truyền 2 bit mỗi chu kỳ báo cáo (≈ 12 Gbps mỗi chân), băng thông lý thuyết là 12 × 128 / 8 = 192 GB/s, khớp với con số các trang đánh giá phần cứng thường dẫn. Cách quy đổi này chưa được xác nhận bằng tài liệu chính thức của NVIDIA.
:::

Từ đó rút ra một tỉ lệ quan trọng: VRAM nhanh hơn đường PCIe 3.0 x8 khoảng 192 / 7,9 ≈ 24 lần (lý thuyết). Bất kỳ dữ liệu nào lẽ ra ở VRAM mà lại phải đọc qua PCIe đều làm GPU chậm đi rất nhiều — đây là gốc rễ của lỗi tràn bộ nhớ WDDM mà dự án đã gặp.
::::

### CUDA và PyTorch {#cuda}

::: basic
**CUDA** là nền tảng phần mềm của NVIDIA cho phép chương trình giao việc tính toán cho GPU. PyTorch dùng CUDA bên dưới, nên dự án chỉ cần chọn thiết bị `cuda` hoặc `cpu`. Bản PyTorch của dự án là `2.8.0+cu126`, nghĩa là được biên dịch cho CUDA 12.6.
:::

::: technical
Hai đặc điểm của CUDA ảnh hưởng trực tiếp tới cách đo:

- **Thực thi bất đồng bộ.** Lệnh GPU mặc định chạy bất đồng bộ; đo thời gian mà không đồng bộ sẽ không chính xác. PyTorch khuyến nghị gọi `torch.cuda.synchronize()` trước khi đo hoặc dùng `torch.cuda.Event` [ref:pytorch-cuda-notes]. Provider Parakeet gọi `torch.cuda.synchronize()` trước khi kết thúc đo `inference_s` [ref:project-parakeet-provider].
- **Khởi tạo lười (lazy).** CUDA context, thư viện cuBLAS/cuDNN và các kernel được khởi tạo ở lần dùng đầu tiên. Vì thế lần inference đầu luôn chậm hơn và cấp phát nhiều hơn; dự án tách phần này thành **warm-up** nằm trong thời gian nạp mô hình, không tính vào RTF.

`nvidia-smi` trên máy báo phiên bản CUDA mà driver hỗ trợ là 12.3, trong khi PyTorch đóng gói runtime CUDA 12.6. Tổ hợp này đang chạy được trên máy phát triển (mọi benchmark GPU đều hoàn thành), nhưng chương này không khẳng định quy tắc tương thích tổng quát giữa phiên bản driver và runtime.
:::

### CPU inference và GPU inference {#cpu-vs-gpu-inference}

::: project
Run `984090bf` (BENCHMARK_REPORT B1, VIVOS-50, 3 lần lặp + 1 warm-up, 150 mẫu mỗi target) [ref:project-benchmark-report]:

| Target | WER | RTF | Latency mean / p95 (s) | Cold load (s) | CPU tiến trình TB | RSS peak | VRAM peak (torch) |
|---|---|---|---|---|---|---|---|
| CPU fp32 | 5,76% | 0,151 | 0,644 / 0,968 | 50,9 | 764% (~7,6 nhân) | 4,4 GB | — |
| GPU fp32 | 5,76% | **0,034** | 0,147 / 0,158 | 11,4 | 771% | 4,9 GB | 2,37 GB |
| GPU fp16 (autocast) | 8,80% | 0,037 | 0,157 / 0,219 | 11,5 | 754% | 5,6 GB | 2,34 GB |

Cold load CPU 50,9 s là lần nạp đầu tiên trong tiến trình, gồm cả import NeMo (~10–30 s); các lần nạp sau 6–9 s. Cold load GPU gồm warm-up CUDA. GPU nhanh hơn CPU khoảng 4,4 lần; **fp16 autocast không nhanh hơn và làm WER tăng**, nên không được khuyến nghị.
:::

Hai thiết bị cho **cùng WER** ở fp32: thiết bị chỉ ảnh hưởng tốc độ, không ảnh hưởng chất lượng, miễn là cùng độ chính xác số học. Khi đổi sang fp16 thì kết quả thay đổi, vì phép tính đã khác.

### Cấp phát bộ nhớ {#memory-allocation}

::: basic
Khi chương trình cần chỗ để chứa một bảng số, nó "xin" bộ nhớ; dùng xong thì "trả". Xin – trả trên GPU khá tốn thời gian, nên PyTorch **giữ lại** phần đã trả để lần sau dùng ngay. Vì vậy công cụ quản lý của Windows hay `nvidia-smi` có thể thấy GPU "đầy" hơn lượng mô hình thực sự cần.
:::

::: technical
PyTorch dùng **caching memory allocator** để tăng tốc cấp phát; bộ nhớ đã giải phóng vẫn nằm trong cache nên `nvidia-smi` vẫn tính là đang dùng [ref:pytorch-cuda-notes]. Các hàm quan sát:

| Hàm | Ý nghĩa theo tài liệu PyTorch |
|---|---|
| `torch.cuda.memory_allocated()` / `max_memory_allocated()` | Bộ nhớ đang bị tensor chiếm / mức cao nhất |
| `torch.cuda.memory_reserved()` / `max_memory_reserved()` | Tổng bộ nhớ do caching allocator quản lý (gồm cả phần đang rảnh trong cache) |
| `torch.cuda.empty_cache()` | Trả phần cache **chưa dùng** lại cho các ứng dụng GPU khác; **không** giải phóng bộ nhớ tensor đang chiếm |

Tham số `PYTORCH_ALLOC_CONF` (bí danh cũ `PYTORCH_CUDA_ALLOC_CONF`) điều chỉnh allocator; tùy chọn thử nghiệm `expandable_segments` giúp giảm phân mảnh khi kích thước cấp phát thay đổi liên tục [ref:pytorch-cuda-notes]. Dự án **không** đặt tham số này.

Cột "VRAM peak (torch)" trong báo cáo là `torch.cuda.max_memory_allocated()`, tức chỉ tính tensor. Trong `results.json` của run `984090bf`, target GPU fp32 có `torch_cuda_peak_allocated_bytes` = 2.541.817.344 byte (≈ 2,37 GiB — báo cáo ghi "2.37 GB" theo đơn vị 1024³), trong khi bộ nhớ GPU đã dùng theo NVML đạt đỉnh 2.857.922.560 byte (≈ 2,66 GiB) [ref:project-run-984090bf]. Phần chênh khoảng 0,3 GiB là CUDA context, cache của allocator và bộ nhớ của các tiến trình khác trên GPU — NVML không phân tách được các thành phần này.

```python
# Ví dụ: đọc các thước đo bộ nhớ sau một lần inference (minh họa, không phải mã của dự án)
import torch

free, total = torch.cuda.mem_get_info()            # theo driver, byte
print("allocated", torch.cuda.memory_allocated() / 2**30, "GiB")
print("reserved ", torch.cuda.memory_reserved() / 2**30, "GiB")
print("peak     ", torch.cuda.max_memory_allocated() / 2**30, "GiB")
print("free/total", free / 2**30, "/", total / 2**30, "GiB")
torch.cuda.reset_peak_memory_stats()               # đặt lại mốc đỉnh trước lần đo tiếp theo
```
:::

### Tràn bộ nhớ GPU (spill) và out-of-memory {#spill-oom}

::: basic
Khi VRAM không đủ, có hai kết cục:

- **Out-of-memory (OOM)**: chương trình báo lỗi "hết bộ nhớ" và dừng tác vụ. Khó chịu nhưng **dễ phát hiện**.
- **Tràn sang bộ nhớ hệ thống (spill)**: trên Windows, hệ điều hành có thể mượn RAM làm "VRAM phụ" (Task Manager gọi là *Shared GPU memory*). Chương trình không báo lỗi nhưng **chậm đi nhiều lần**, vì dữ liệu phải chạy qua đường PCIe hẹp. Đây là trường hợp **nguy hiểm hơn** vì kết quả benchmark sai mà không ai nhận ra.
:::

:::: technical
Trên Windows với driver model **WDDM**, việc quản lý bộ nhớ thiết bị do hệ thống WDDM của Microsoft đảm nhiệm; dữ liệu có thể bị chuyển qua lại giữa device memory và system memory, và đây là hành vi được mong đợi chứ không phải lỗi; chế độ TCC hoặc Linux là các phương án khác [ref:nvidia-forum-wddm]. GPU của dự án đang chạy ở WDDM (driver 546.30).

::: unverified
Các driver NVIDIA mới hơn có tùy chọn "CUDA – Sysmem Fallback Policy" trong NVIDIA Control Panel để ưu tiên báo lỗi thay vì dùng bộ nhớ hệ thống. Bài hỗ trợ chính thức của NVIDIA về tùy chọn này không mở được khi kiểm chứng (2026-12-09); dự án cũng chưa thử thay đổi tùy chọn này.
:::

OOM trên CPU hiếm hơn vì RAM lớn, nhưng Windows có thể dùng tệp hoán đổi (page file) và làm hệ thống chậm tương tự khi RAM gần đầy. Với audio dài, dự án tránh giữ toàn bộ kết quả trung gian trên GPU: provider chia audio thành các đoạn ~30 s cắt tại khoảng lặng (`parakeet_chunk_seconds` = 30) vì encoder dùng full attention, bộ nhớ tăng theo độ dài đầu vào [ref:project-parakeet-provider].
::::

### Model caching và model offloading {#caching-offloading}

::: basic
- **Model caching** (giữ mô hình trong bộ nhớ): nạp mô hình một lần rồi để đó cho các yêu cầu sau. Lần đầu mất vài chục giây, các lần sau gần như tức thì. Trong màn hình [Quản lý mô hình AI](/models), trạng thái **Đã nạp vào bộ nhớ** nghĩa là mô hình đang được giữ.
- **Model offloading** (đưa mô hình ra khỏi GPU): chuyển mô hình từ VRAM về RAM hoặc giải phóng hẳn, để nhường chỗ cho mô hình khác. Nút **Giải phóng** làm việc này.
:::

::: technical
Trong dự án có ba tầng "cache":

| Tầng | Cơ chế | Chi phí khi trượt cache |
|---|---|---|
| Tệp trên SSD | `backend/models/` và Hugging Face cache (`HF_HOME`) | Tải lại qua mạng |
| Mô hình trong tiến trình | Đối tượng mô hình giữ trong provider (`_model`), trạng thái Loaded | Nạp lại: 50,9 s lần đầu (gồm import NeMo), 6–9 s các lần sau (B1) |
| Bộ nhớ đệm GPU | Caching allocator của PyTorch | Gọi lại `cudaMalloc`, chậm hơn nhưng không đổi kết quả |

Offloading trong dự án có hai dạng: (1) `make_room_on_gpu` gỡ mọi mô hình local khác đang ở CUDA trước khi nạp mô hình mới lên GPU (chính sách `LOCAL_GPU_EXCLUSIVE=true`) [ref:project-registry]; (2) khi chuyển một mô hình từ GPU về CPU, provider gọi `torch.cuda.empty_cache()` để trả cache [ref:project-parakeet-provider]. Kỹ thuật offloading từng lớp (giữ một phần lớp trên CPU, chuyển lên GPU khi cần) tồn tại trong một số thư viện nhưng dự án **không** dùng, vì với GPU 4 GB và mô hình 2,4 GB, cách đơn giản và nhanh hơn là giữ trọn mô hình trên GPU và chỉ cho phép một mô hình.
:::

### Resource utilization và concurrency {#utilization-concurrency}

::: basic
**Utilization (mức sử dụng)** là phần trăm thời gian một tài nguyên bận. GPU 30% nghĩa là 70% thời gian nó đang chờ việc — thường là chờ CPU chuẩn bị dữ liệu.

**Concurrency (đồng thời)** là nhiều yêu cầu cùng có mặt trong hệ thống. Nếu chỉ có một "đầu bếp" (một bản mô hình), các yêu cầu sẽ **xếp hàng**: hệ thống không nhanh hơn, chỉ có người chờ lâu hơn.
:::

::: project
B8 — Concurrency, VIVOS-20, CPU, 4 request đồng thời, runs `b5605240` và `92b1074b` [ref:project-benchmark-report]:

| Chỉ số | Run 1 | Run 2 |
|---|---|---|
| Throughput | 8,30 s audio / s | 7,59 s audio / s |
| Requests/s | 2,07 | 1,90 |
| Latency mỗi request mean / p95 | 1,84 / 2,31 s | 2,02 / 2,50 s |
| WER | 10,61% | 10,61% |

80/80 output giống hệt chạy tuần tự. Báo cáo kết luận: một instance mô hình xử lý tuần tự, nên concurrency chủ yếu làm tăng latency (xếp hàng) chứ không tăng throughput (tuần tự ≈ 6,6 s audio/s); muốn tăng throughput cần batching hoặc nhiều instance.
:::

::: technical
Mô hình hàng đợi đơn giản giúp suy luận sức chứa. Với $N$ luồng audio trực tiếp, mỗi luồng sinh một chunk dài $T_{chunk}$ giây, mỗi chunk cần $t_{inf}$ giây inference, và $W$ worker:

$$
\rho = \frac{N \cdot t_{inf}}{W \cdot T_{chunk}}
$$

Hệ thống chỉ ổn định khi $\rho < 1$; khi $\rho \ge 1$ backlog tăng tuyến tính theo thời gian. Sức chứa lý thuyết:

$$
N_{max} = \left\lfloor \frac{W \cdot T_{chunk}}{t_{inf}} \right\rfloor
$$

Gần $\rho = 1$, thời gian chờ trong hàng tăng rất nhanh, nên trong thực tế nên giữ $\rho$ thấp hơn nhiều (ví dụ 0,6–0,7 là mức an toàn thường dùng — đây là quy tắc kinh nghiệm, không phải số đo của dự án).

Dự án đặt `MAX_INFERENCE_WORKERS=1`: một luồng inference local để các mô hình không tranh CPU/GPU; mỗi provider còn có khóa (`RLock`) đảm bảo một lần inference tại một thời điểm cho mỗi mô hình đã nạp [ref:project-config] [ref:project-parakeet-provider]. Chế độ trực tiếp dùng hàng đợi giới hạn `LIVE_QUEUE_MAX=4`; khi đầy, chunk được đưa vào backlog và client nhận sự kiện `backpressure`, audio vẫn được ghi xuống đĩa nên không bị mất.

Utilization GPU cũng cần đọc cẩn thận. Trong run `984090bf`, target GPU fp32 có `gpu_util_avg` 26,9% (đỉnh 52%) trên các câu ngắn; trong run `200595e8` (audio 30 phút), GPU fp32 đạt trung bình 65,5% (đỉnh 80%) [ref:project-run-984090bf] [ref:project-run-200595e8]. Câu ngắn để GPU rảnh nhiều vì chi phí cố định của mỗi lần gọi (tiền xử lý, khởi chạy kernel, giải mã, Python) chiếm tỉ trọng lớn.
:::

## Ví dụ thực tế {#example}

### Ví dụ 1: Mô hình 600 triệu tham số cần bao nhiêu bộ nhớ trọng số? {#example-weights}

Bộ nhớ trọng số tính đơn giản:

$$
M_{weights} = N_{params} \times \frac{bits}{8}
$$

| Độ chính xác | Phép tính | Kết quả |
|---|---|---|
| FP32 (32 bit) | 600 × 10⁶ × 4 byte | 2,4 × 10⁹ byte ≈ 2,24 GiB |
| FP16 / BF16 (16 bit) | 600 × 10⁶ × 2 byte | 1,2 × 10⁹ byte ≈ 1,12 GiB |
| INT8 (8 bit) | 600 × 10⁶ × 1 byte | 0,6 × 10⁹ byte ≈ 0,56 GiB |

Đối chiếu: tệp `parakeet-ctc-0.6b-vi.nemo` dài 2.436.157.440 byte, trong đó tệp trọng số bên trong (`model_weights.ckpt`) chiếm 2.435.852.259 byte — khớp với khoảng 600 triệu tham số FP32. Các dòng FP16 và INT8 trong bảng là phép tính lý thuyết: NVIDIA **không** công bố bản lượng tử hóa của mô hình này, và chế độ fp16 của dự án là `torch.autocast`, **không** đổi kiểu dữ liệu của trọng số (vì thế VRAM peak fp16 2,34 GB gần như bằng fp32 2,37 GB).

Thử với máy tính bên dưới (công cụ chỉ tính trọng số, không tính runtime và activation):

```calculator
model-memory
```

### Ví dụ 2: Một máy phục vụ được bao nhiêu phiên ghi âm trực tiếp? {#example-concurrency}

Chế độ trực tiếp mặc định cắt chunk 10 s. B6 đo latency mỗi chunk trên Parakeet CPU: trung bình 0,95 s (n = 3, chưa đủ mẫu để tính p95) [ref:project-benchmark-report]. Áp dụng công thức với $W = 1$:

$$
N_{max} = \left\lfloor \frac{1 \times 10}{0{,}95} \right\rfloor = 10
$$

::: warning Đây là ước tính, không phải số đo
Con số 10 phiên là giới hạn lý thuyết dựa trên 3 mẫu latency của một phiên duy nhất. Báo cáo ghi rõ "nhiều phiên live song song" là **NOT VERIFIED**. Khi nhiều phiên chạy, CPU còn bận nhận audio, ghi đĩa và giải mã, nên sức chứa thực tế sẽ thấp hơn. Nếu nhắm $\rho \approx 0{,}7$ thì chỉ nên tính khoảng 7 phiên.
:::

Thử thay đổi độ dài chunk, thời gian inference và số worker:

```calculator
concurrency
```

### Ví dụ 3: 30 phút audio trên CPU và GPU {#example-long-audio}

::: project
B4, run `200595e8`, VIVOS-long 1804,9 s (≈ 30 phút) [ref:project-benchmark-report]:

| Target | RTF | Thời gian xử lý | RSS peak | VRAM peak |
|---|---|---|---|---|
| GPU fp32 | 0,0083 | 15,0 s | 6,6 GB | 2,49 GB |
| CPU fp32 | 0,068 | 123,2 s | 8,0 GB | — |

Cùng WER 9,18% trên cả hai thiết bị. Audio 60 phút **chưa đo**.
:::

RTF trên audio dài thấp hơn nhiều so với câu ngắn (0,0083 so với 0,034 trên GPU) vì chi phí cố định mỗi lần gọi được chia cho nhiều giây audio hơn và các đoạn ~30 s được giải mã theo lô.

## Phân tích chuyên sâu {#deep-dive}

### Vì sao mô hình 2,44 GB lại dùng nhiều RAM hơn 2,44 GB? {#why-more-ram}

::: basic
Tệp 2,44 GB chỉ là "công thức". Để nấu, còn cần: phần mềm nấu (Python, PyTorch, NeMo — tự chúng đã chiếm hàng trăm MB đến vài GB), nguyên liệu (audio đã giải mã), và bát đĩa tạm (kết quả trung gian của từng lớp). Vì vậy tiến trình khi chạy CPU đạt khoảng 4,4 GB, và với audio 30 phút lên tới 8,0 GB.
:::

::: technical
RSS (Resident Set Size) của tiến trình backend là tổng của nhiều thành phần. Bảng dưới liệt kê các thành phần; **dự án chưa đo riêng từng phần**, nên đây là phân rã định tính:

| Thành phần | Có trong RSS khi chạy CPU? | Khi chạy GPU? |
|---|---|---|
| Trọng số FP32 (~2,27 GiB) | Có | Không (đã ở VRAM), trừ bản tạm trong lúc nạp nếu còn |
| Thư viện: Python, PyTorch, NeMo, CUDA runtime, cuBLAS/cuDNN | Có | Có, và thư viện CUDA còn lớn hơn |
| Audio đã giải mã (float32: 4 byte × 16.000 mẫu/s) | Có — 30 phút ≈ 115,2 MB | Có |
| Activation và workspace | Có | Phần lớn ở VRAM |
| Allocator của Python/PyTorch giữ lại bộ nhớ đã trả | Có | Có |
| FastAPI, giám sát hệ thống, các mô hình khác đã nạp | Có | Có |

Số đo phản ánh điều đó: RSS peak CPU 4,4 GB (B1) và 8,0 GB với audio 30 phút (B4). Đáng chú ý, **target GPU lại có RSS cao hơn target CPU** (4,9 GB so với 4,4 GB ở B1): dù trọng số đã sang VRAM, tiến trình phải nạp thêm thư viện CUDA và giữ CUDA context ở phía host. Ngoài ra mô hình được nạp lên `map_location=device` rồi `.to(device)`, nên có thể tồn tại bản sao tạm trong RAM trong lúc nạp — đây là giả thuyết, chưa đo.

Do đó, quy tắc định cỡ an toàn cho RAM là: **RAM cần ≥ trọng số + thư viện + audio + activation + dự phòng**, chứ không phải bằng kích thước tệp.
:::

### Vì sao GPU thường nhanh hơn CPU? {#why-gpu-faster}

::: basic
Vì công việc chính của mô hình là "cùng một phép tính lặp lại trên rất nhiều con số", và GPU có hàng nghìn đơn vị tính cho đúng việc đó, kèm bộ nhớ riêng nhanh hơn RAM nhiều lần. Trên máy dự án: CPU cần 0,151 giây cho mỗi giây audio, GPU chỉ cần 0,034 giây.
:::

::: technical
Hai yếu tố chiếm ưu thế:

1. **Thông lượng tính toán.** 2.560 CUDA core và Tensor core so với 8 nhân CPU với SIMD AVX2. Với GEMM lớn, GPU duy trì số phép tính mỗi giây cao hơn nhiều bậc.
2. **Băng thông bộ nhớ.** Mỗi lượt forward phải đọc toàn bộ ~2,4 GB trọng số ít nhất một lần. Ước tính cận dưới lý thuyết chỉ riêng việc đọc trọng số: $2{,}4 / 51{,}2 \approx 47$ ms trên RAM DDR4 hai kênh, so với $2{,}4 / 192 \approx 12{,}5$ ms trên VRAM (dùng con số 192 GB/s chưa được NVIDIA xác nhận). Đây là phép tính minh họa, không phải số đo.

Tuy nhiên GPU **không nhanh hơn với mọi phần**. Số đo B1 cho thấy tiến trình vẫn dùng trung bình 771% CPU (~7,7 nhân) khi chạy GPU — gần bằng khi chạy CPU (764%). Nguyên nhân chính xác chưa được profile; các ứng viên hợp lý là tiền xử lý, giải mã CTC, mã Python của NeMo và việc chờ đồng bộ GPU. Hệ quả thực tế: **máy GPU vẫn cần CPU tốt**, và GPU utilization chỉ 26,9% trên câu ngắn.

Chênh lệch tốc độ phụ thuộc khối lượng: 4,4 lần với câu ngắn (RTF 0,151 / 0,034) và khoảng 8,2 lần với audio 30 phút (RTF 0,068 / 0,0083). Batch lớn hơn giúp GPU được dùng hiệu quả hơn.
:::

### Vì sao GPU nhiều VRAM chưa chắc nhanh hơn? {#why-vram-not-speed}

::: basic
VRAM là **kích thước bàn làm việc**, không phải **số người làm**. Bàn to giúp đặt vừa mô hình lớn hơn hoặc nhiều việc hơn cùng lúc, nhưng nếu mô hình của bạn đã vừa bàn nhỏ thì bàn to không làm tay người làm nhanh hơn. Tốc độ phụ thuộc chủ yếu vào số đơn vị tính, thế hệ kiến trúc, xung nhịp, băng thông bộ nhớ và mức công suất của máy.
:::

::: technical
- **Dung lượng là điều kiện cần, không phải đủ.** Parakeet fp32 cần khoảng 2,37–2,49 GiB đỉnh (B1, B4). Trên GPU 4 GB, mô hình vừa; một GPU 8 GB cùng kiến trúc, cùng số CUDA core sẽ cho tốc độ gần như tương đương với cùng một tác vụ đơn.
- **Băng thông và sức tính mới quyết định tốc độ.** Hai GPU cùng VRAM có thể khác nhau nhiều về bus bộ nhớ, số SM, Tensor core, xung boost.
- **GPU laptop bị giới hạn công suất.** Cùng chip, TGP 35 W và 80 W cho xung rất khác nhau [ref:nvidia-rtx30-laptops].
- **Khi nào VRAM lớn giúp nhanh hơn**: khi cho phép batch lớn hơn, giữ nhiều mô hình mà không phải offload, hoặc tránh tràn bộ nhớ. Trường hợp cuối chính là bài học của dự án: tràn VRAM làm RTF xấu đi khoảng 6,5 lần (0,054 so với 0,0083).
:::

### Vì sao nhiều người dùng không cần nhiều bản sao mô hình? {#why-not-many-copies}

::: basic
Mô hình là "công thức" chỉ đọc. Một đầu bếp có thể lần lượt nấu cho nhiều khách với cùng một cuốn công thức; không cần in thêm một cuốn cho mỗi khách. Điều cần là **hàng đợi** và **xử lý theo lô**. Chỉ khi một đầu bếp không theo kịp thì mới thuê thêm người — và mỗi người mới cần thêm chỗ trên bàn VRAM.
:::

::: technical
Trọng số không thay đổi khi inference, nên mọi request có thể chia sẻ cùng một instance. Trạng thái riêng của mỗi request (audio, activation, kết quả) là nhỏ và tạm thời. Có ba cách tăng throughput, theo thứ tự chi phí bộ nhớ tăng dần:

| Cách | Bộ nhớ thêm | Ghi chú |
|---|---|---|
| Hàng đợi + một instance | Gần như không | Cách dự án đang làm; throughput không tăng, latency tăng khi tải cao (B8) |
| Batching động: gom nhiều đoạn vào một lần forward | Chỉ activation | Tận dụng GPU tốt hơn; dự án đã batch các đoạn ~30 s của một file dài, **chưa** batch giữa nhiều request |
| Nhiều instance | Mỗi instance thêm ~2,4 GB trọng số | Trên GPU 4 GB không khả thi cho Parakeet fp32; trên CPU tốn RAM và tranh nhau 8 nhân |

Với 8 nhân vật lý, hai instance CPU mỗi cái 8 luồng sẽ tranh nhau tài nguyên; muốn chạy nhiều instance trên CPU thì nên chia luồng (`TORCH_NUM_THREADS`) — cấu hình này **chưa được dự án benchmark**.
:::

### Bài học từ lỗi tràn bộ nhớ WDDM của dự án {#wddm-spill-case}

```mermaid
flowchart TD
  A["Nạp Parakeet lên CUDA: trọng số khoảng 2,3 GiB"] --> B["Inference CUDA đầu tiên: cấp phát workspace một lần"]
  B --> C{"Tổng cấp phát vượt 4 GB VRAM?"}
  C -->|"Có: đỉnh torch 4,69 GB"| D["WDDM đặt phần vượt vào bộ nhớ hệ thống dùng chung"]
  D --> E["Caching allocator giữ lại và tái sử dụng các khối đã tràn"]
  E --> F["Mọi lần inference sau đọc dữ liệu qua PCIe: RTF 0,054"]
  C -->|"Sau khi sửa"| G["Warm-up 2 s lúc nạp rồi torch.cuda.empty_cache"]
  G --> H["Các khối lớn được trả lại, lần chạy sau cấp phát lại trong VRAM: RTF 0,0083, VRAM 2,49 GB"]
```

::: project
BENCHMARK_REPORT mục 6 [ref:project-benchmark-report]:

| Vấn đề | Trước khi sửa | Sau khi sửa |
|---|---|---|
| Lần inference CUDA đầu tiên cấp phát ~4,7 GB trên GPU 4 GB → tràn sang RAM chia sẻ (WDDM), allocator tái sử dụng vùng tràn | Long audio GPU RTF 0,054, VRAM peak 4,69 GB | RTF **0,0083**, VRAM 2,49 GB (warm-up + `empty_cache` khi nạp) |
| Nhiều mô hình local cùng nằm trên GPU (Parakeet + PhoWhisper + Sortformer = 3,9/4,0 GB) | PhoWhisper ~40 s/câu | Chính sách 1 mô hình/GPU (tự gỡ mô hình khác) |

Các run bị ảnh hưởng đã bị loại khỏi History (bản sao trong `data/discarded/`).
:::

::: technical
Giải pháp nằm trong `_cuda_warmup()` của provider: chạy một lần `transcribe` trên 2 giây nhiễu rất nhỏ (0,01 × phân phối chuẩn, 32.000 mẫu), `torch.cuda.synchronize()`, rồi `torch.cuda.empty_cache()`. Thời gian warm-up được tính vào thời gian nạp mô hình, không vào RTF [ref:project-parakeet-provider]. Cơ chế giải thích trong mã nguồn — allocator giữ lại các khối đã tràn và tiếp tục dùng chúng — là giải thích của dự án, nhất quán với số đo trước/sau; vị trí vật lý của từng khối do WDDM quyết định và không quan sát trực tiếp được từ PyTorch.

Ba bài học tổng quát:

1. **Đo đỉnh bộ nhớ, không chỉ mức ổn định.** Lần chạy đầu có thể cấp phát gấp đôi.
2. **Trên Windows, "không lỗi" không có nghĩa là "đủ VRAM".** Hãy so `max_memory_allocated()` với dung lượng VRAM và theo dõi *Shared GPU memory* trong Task Manager.
3. **Benchmark phải có warm-up và tách cold start.** Màn hình So sánh hiệu năng có tùy chọn số lần warm-up và đo cold start riêng.
:::

### Định cỡ hạ tầng {#sizing}

::: basic
Định cỡ là trả lời "cần máy thế nào cho khối lượng công việc này". Bắt đầu từ **khối lượng audio** (bao nhiêu giờ mỗi ngày, bao nhiêu phiên trực tiếp cùng lúc), nhân với **tốc độ đo được** (RTF) trên phần cứng ứng viên, rồi cộng **dự phòng**. Đừng bắt đầu từ "GPU nào mạnh nhất".
:::

::: technical
Quy trình định cỡ đề xuất (dựa trên số đo của dự án, áp dụng tương tự cho máy khác):

1. **Bộ nhớ**: VRAM ≥ đỉnh đo được (2,49 GiB với audio 30 phút) + CUDA context + dự phòng; RAM ≥ RSS đỉnh (8,0 GB với audio 30 phút trên CPU) + hệ điều hành + dịch vụ khác.
2. **Thông lượng batch**: thời gian GPU cần = giờ audio × RTF. Ví dụ 100 giờ audio dài mỗi tháng × 0,0083 ≈ 0,83 giờ GPU (dựa trên B4; audio 60 phút và audio hội thoại thật chưa đo).
3. **Trực tiếp**: dùng công thức $\rho$ ở trên với latency mỗi chunk đo được, giữ $\rho$ thấp.
4. **Kiểm chứng bằng benchmark trên đúng loại audio**: VIVOS là giọng đọc sạch; audio lớp học thật có thể cho RTF và WER khác.
5. **Chi phí**: phí API bằng 0 không có nghĩa chi phí vận hành bằng 0 — xem máy tính `cost` trong [Công cụ tính toán](/knowledge/tools).

| Tình huống | Gợi ý dựa trên số đo hiện có |
|---|---|
| Xử lý file theo lô, khối lượng nhỏ | CPU 8 nhân đủ dùng: nhanh hơn thời gian thực khoảng 6–7 lần (RTF 0,151) |
| File dài, cần trả nhanh | GPU 4 GB đủ cho Parakeet fp32 nếu chỉ giữ 1 mô hình |
| Nhiều mô hình local cùng lúc | Cần GPU nhiều VRAM hơn hoặc chấp nhận gỡ/nạp lại (6–9 s mỗi lần) |
| Nhiều phiên trực tiếp | Chưa đo; cần benchmark concurrency với nhiều phiên thật |
:::

## Ưu điểm {#advantages}

- **GPU giảm mạnh thời gian xử lý**: 30 phút audio trong 15,0 s thay vì 123,2 s (B4), cùng WER.
- **CPU vẫn là lựa chọn khả dụng**: Parakeet trên 8 nhân nhanh hơn thời gian thực khoảng 7 lần, không cần GPU.
- **Chạy local không gửi dữ liệu ra ngoài** và không phát sinh phí API (nhưng vẫn có chi phí phần cứng, điện, vận hành).
- **Một instance phục vụ nhiều request** bằng hàng đợi, không nhân bản bộ nhớ.
- **Đo được và kiểm soát được**: dự án ghi RSS, CPU, GPU utilization, VRAM peak cho mỗi run, nên mọi quyết định hạ tầng có số liệu đi kèm.

## Hạn chế {#limitations}

- **4 GB VRAM là giới hạn cứng**: chỉ một mô hình local trên GPU tại một thời điểm; chuyển mô hình tốn thời gian nạp lại.
- **WDDM trên Windows** có thể tràn bộ nhớ âm thầm thay vì báo OOM; kết quả benchmark có thể sai nếu không có warm-up và giám sát VRAM.
- **Số đo chỉ đại diện cho một laptop**: GPU laptop phụ thuộc TGP và tản nhiệt của nhà sản xuất; nhiệt độ và chế độ nguồn có thể làm số đo dao động.
- **Chưa đo**: audio 60 phút, nhiều phiên trực tiếp song song, Docker, WSL2, batching giữa nhiều request.
- **Utilization thấp với câu ngắn**: GPU rảnh phần lớn thời gian; muốn tận dụng phải batch.

## Hiểu nhầm phổ biến {#misconceptions}

| Hiểu nhầm | Thực tế |
|---|---|
| "Mô hình 2,44 GB thì cần 2,44 GB RAM" | Cần thêm thư viện, audio, activation, cache; RSS đo được 4,4–8,0 GB |
| "GPU nhiều VRAM hơn thì nhanh hơn" | VRAM là dung lượng; tốc độ do sức tính, băng thông, công suất quyết định |
| "Chọn GPU thì CPU không quan trọng" | Tiến trình vẫn dùng ~7,7 nhân CPU khi chạy GPU (B1) |
| "Không báo lỗi tức là đủ bộ nhớ" | Trên WDDM có thể tràn âm thầm sang RAM, chậm 6,5 lần (mục 6 báo cáo) |
| "Nhiều user thì phải nạp nhiều bản mô hình" | Một instance + hàng đợi/batching; nhân bản chỉ khi cần thêm throughput và có đủ bộ nhớ |
| "Gửi 4 request cùng lúc thì nhanh gấp 4" | Một instance xử lý tuần tự; concurrency chủ yếu làm tăng latency (B8) |
| "fp16 luôn nhanh hơn và chính xác như fp32" | Với Parakeet trong dự án: fp16 autocast không nhanh hơn và WER tăng từ 5,76% lên 8,80% |
| "`nvidia-smi` cho biết mô hình cần bao nhiêu VRAM" | Nó gồm cả cache của allocator và CUDA context; dùng `max_memory_allocated()` để đo phần tensor |
| "`empty_cache()` giải phóng bộ nhớ mô hình" | Nó chỉ trả phần cache chưa dùng; tensor đang được tham chiếu vẫn nằm nguyên |

## Ứng dụng trong Speech AI Benchmark Lab {#in-this-lab}

- **Chọn thiết bị**: trong **Cài đặt nâng cao** của [Nhận diện file ghi âm](/file), [Nhận diện trực tiếp](/live) và [So sánh hiệu năng](/benchmark), mục **Thiết bị xử lý** cho chọn CPU hoặc GPU; **precision** chỉ có fp16/bf16 khi có CUDA (là autocast, không phải lượng tử hóa trọng số).
- **Xem tài nguyên**: mở **Chi tiết kỹ thuật** để xem CPU tiến trình (100% = 1 nhân logic), RSS, GPU utilization và VRAM peak của mỗi lần chạy.
- **Quản lý bộ nhớ**: màn hình [Quản lý mô hình AI](/models) có **Nạp**, **Nạp lại**, **Giải phóng**. Khi nạp một mô hình local lên GPU, các mô hình local khác đang ở GPU sẽ tự được gỡ (`LOCAL_GPU_EXCLUSIVE=true`).
- **Đo đúng**: trong [So sánh hiệu năng](/benchmark), đặt số lần warm-up và bật đo cold start để tách thời gian nạp khỏi RTF; dùng chế độ sequential khi so CPU với GPU để các target không tranh tài nguyên.
- **Cấu hình backend** (`backend/.env`): `MAX_INFERENCE_WORKERS` (mặc định 1), `LOCAL_GPU_EXCLUSIVE` (true), `TORCH_NUM_THREADS` (để trống = PyTorch tự quyết), `LIVE_CHUNK_SECONDS` (10), `LIVE_QUEUE_MAX` (4).
- **Đọc tiếp**: kiến trúc mô hình ở [NVIDIA Parakeet](/knowledge/nvidia-parakeet), cách đo RTF và latency ở [Benchmark và đánh giá](/knowledge/benchmark-evaluation), hàng đợi và backpressure trong chế độ trực tiếp ở [Nhận diện thời gian thực](/knowledge/realtime-speech).
