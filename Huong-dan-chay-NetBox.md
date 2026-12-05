# Chạy thử DCIM AI Assistant bằng Docker Compose

DCIM AI Assistant là nguyên mẫu trợ lý AI hỗ trợ tra cứu quan hệ hạ tầng - dịch vụ và đánh giá phạm vi ảnh hưởng bảo trì. NetBox được sử dụng làm môi trường thử nghiệm trước khi tích hợp vào DCIM. Hướng dẫn này chỉ áp dụng cho bản mẫu cục bộ với dữ liệu giả lập.

Mở PowerShell tại thư mục dự án có `compose.yaml`. Docker Desktop cần chạy ở chế độ Linux containers. Máy chỉ cần Git và Docker Desktop để chạy bản mẫu. Lần đầu cần Internet và vài GB dung lượng để tải mã nguồn, các image và mô hình Qwen3 4B. Cấu hình mặc định dùng CPU, không cần khóa API.

## 1. Chuẩn bị mã nguồn

Nếu đã có thư mục dự án, bỏ qua hai dòng đầu.

```powershell
git clone --recurse-submodules https://github.com/NPNLong/dcim-ai-mvp.git netbox
cd netbox
git submodule update --init --recursive
```

`netbox-core` chứa mã nguồn NetBox Community 4.4.10 được ghim bằng Git submodule. Mã trợ lý nằm ở `plugin/dcim_assistant`. Thư mục `runtime` chứa cấu hình khởi động, còn `experiments` chứa các kịch bản kiểm tra.

Nếu máy có GPU NVIDIA, Docker Desktop hỗ trợ GPU qua WSL2 và Compose từ 2.30, có thể bật tăng tốc trước khi chạy bằng lệnh dưới đây. Bỏ qua nếu dùng CPU. Giữ lại cấu hình riêng nếu đã có tệp ghi đè.

```powershell
Copy-Item compose.gpu.yaml compose.override.yaml
```

## 2. Khởi động và đăng nhập

```powershell
.\netbox.ps1 start
Get-Content .local/demo-password.txt
```

Nếu PowerShell chặn chạy script, dùng trực tiếp `docker compose up -d --build` rồi `docker compose ps -a`. Đợi dịch vụ `web` chuyển sang `healthy`. Trước khi thử AI, kiểm tra `docker compose ps -a` và chờ `model` báo `Exited (0)`. Tác vụ này tự tải mô hình nếu thiếu và nạp trước để giảm thời gian chờ câu hỏi đầu tiên. Mật khẩu được tạo trong lần chạy đầu.

| Thành phần | Địa chỉ hoặc thông tin |
| --- | --- |
| NetBox | [http://127.0.0.1:18080/](http://127.0.0.1:18080/) |
| Trợ lý AI | [Maintenance assistant](http://127.0.0.1:18080/plugins/dcim-assistant/) |
| Tài khoản mẫu | `demo`, mật khẩu trong `.local/demo-password.txt` |
| Danh sách mô hình Ollama | [http://127.0.0.1:11434/api/tags](http://127.0.0.1:11434/api/tags) |

Trong Docker Desktop, mở **Containers → netbox**. Các dịch vụ chạy thường xuyên gồm `web`, `worker`, `db`, `redis` và `ollama`. Hai tác vụ `init` và `model` kết thúc với mã 0 là bình thường. Trang web có thể mở trước khi mô hình tải xong. Bản mẫu dùng dữ liệu giả lập và chỉ mở cổng trên máy cá nhân.

## 3. Thử một tình huống bảo trì

Giao diện và kết quả dùng tiếng Anh. Có thể đặt câu hỏi bằng tiếng Anh hoặc tiếng Việt. Trong cùng cuộc hội thoại, lần lượt hỏi

1. “Nếu dừng H01 thì dịch vụ nào bị ảnh hưởng?”
2. “Nếu dừng cả H02 cùng lúc thì sao?”
3. “Would separate maintenance windows help?”

Đối chiếu sơ đồ và liên kết trong câu trả lời. S01 có bản triển khai trên cả H01 và H02. Nếu bảo trì lần lượt và xác nhận máy trước đã phục hồi, S01 còn một bản trong mỗi đợt. S02 vẫn cần phương án riêng. Dữ liệu NetBox mô tả quan hệ đã ghi nhận. Khi vận hành thực tế cần kiểm tra thêm tải và khả năng chuyển đổi dự phòng.

Chọn **Start over** để hỏi lại từ đầu. Khi mô hình chưa sẵn sàng, vẫn có thể chọn trực tiếp thiết bị để xem tác động. Trợ lý không thực hiện lệnh bảo trì.

## 4. Quản lý và kiểm tra

| PowerShell | Tác dụng |
| --- | --- |
| `.\netbox.ps1 start` | Chuẩn bị mã nguồn còn thiếu, tạo image nếu chưa có và khởi động |
| `.\netbox.ps1 status` | Xem trạng thái kể cả tác vụ đã kết thúc |
| `.\netbox.ps1 logs` | Theo dõi nhật ký, nhấn Ctrl+C để thoát |
| `.\netbox.ps1 test` | Kiểm tra Django, plugin và hội thoại với mô hình thật trên dữ liệu mẫu |
| `.\netbox.ps1 backup` | Sao lưu PostgreSQL vào `.local/backups` |
| `.\netbox.ps1 restore -Dump .local/db.dump` | Nhập bản sao vào cơ sở dữ liệu trống trước lần chạy web đầu tiên |
| `.\netbox.ps1 stop` | Dừng các dịch vụ và giữ dữ liệu |

Sau khi sửa mã plugin, chạy `docker compose restart web worker`. Khi thay đổi mã NetBox hoặc thư viện, chạy `docker compose up -d --build`. Các lệnh kiểm tra độc lập và cách kiểm tra bằng trình duyệt có trong [README](README.md#verify-the-installation).

## 5. Dữ liệu và sao lưu

Docker lưu PostgreSQL và Redis trong các volume riêng. Sao chép thư mục dự án sẽ thiếu cơ sở dữ liệu. `docker compose down` giữ các volume. **Lệnh có thêm `-v` sẽ xóa dữ liệu trong volume.** Thư mục `.local` lưu cấu hình riêng, mật khẩu, tệp tải lên và mô hình. Không đưa thư mục này hoặc `.env` lên GitHub.

Để chuyển máy, dừng ghi dữ liệu bằng `docker compose stop web worker`, chạy `.\netbox.ps1 backup` rồi lưu riêng bản sao cơ sở dữ liệu cùng `.local/auth`, `.local/demo-password.txt`, `.local/media` và `.env` nếu có. Có thể tải lại mô hình. Sau khi sao chép xong, chạy `docker compose start web worker`.

Hệ thống chỉ tạo dữ liệu mẫu khi cơ sở dữ liệu còn trống và **không tự khôi phục** từ tệp sao lưu. Làm theo [quy trình khôi phục](README.md#back-up-and-restore) trên một dự án Compose mới, nhập dữ liệu trước khi chạy web và kiểm tra lại bằng tài khoản đã khôi phục.

## 6. Xử lý lỗi thường gặp

- **Trùng cổng** — Dừng bản chạy WSL cũ hoặc Ollama trên máy. Có thể sao chép `.env.example` thành `.env` nếu chưa có, đổi `NETBOX_PORT` hoặc `OLLAMA_PORT`, rồi chạy `docker compose up -d`. Dùng cổng mới khi mở trình duyệt. Địa chỉ nội bộ vẫn là `http://ollama:11434/api/chat`.
- **Web chưa mở** — Xem `docker compose logs init db web`. Lần đầu NetBox cần tạo bảng và chuẩn bị giao diện.
- **Phản hồi chậm hoặc chuyển sang xử lý theo quy tắc** — Xem `docker compose logs model ollama`. Nếu tải lỗi, chạy `docker compose up -d model`. Có thể nạp trước bằng `docker compose exec ollama ollama run qwen3:4b "Say ready"`. Kiểm tra CPU/GPU bằng `docker compose exec ollama ollama ps` ngay sau khi hỏi. Nếu cần, tăng `DCIM_LLM_TIMEOUT` trong `.env` rồi chạy lại `docker compose up -d`.
- **Máy đã có bản sao Ollama ngoại tuyến** — Nếu `compose.override.yaml` dùng `netbox-ollama-local:0.40.21` và có tệp `.local/ollama-image.tar`, chạy `docker image load -i .local/ollama-image.tar` khi Docker mất image. Để chuyển về image chính thức, lưu lại tệp ghi đè rồi dùng bản `compose.gpu.yaml` cho GPU hoặc bỏ tệp ghi đè để chạy CPU. Bản clone mới từ GitHub dùng image chính thức ngay từ đầu.
- **GPU không khả dụng** — Đổi tên tệp ghi đè GPU `compose.override.yaml` để quay về CPU rồi chạy `docker compose up -d`.
- **Thiếu mã nguồn NetBox** — Chạy lại lệnh cập nhật submodule ở mục 1 rồi khởi động lại bằng script.
- **Muốn dùng API bên ngoài** — Xem [cấu hình nhà cung cấp](README.md#configuration-and-troubleshooting). Chỉ dùng dữ liệu được phép chia sẻ vì câu hỏi, thông tin thiết bị và nhóm phụ trách có thể được gửi ra ngoài.

[Bản chạy trực tiếp trên Ubuntu/WSL](runtime/README.md) vẫn có hướng dẫn riêng cho người dùng cũ. Bản này có cơ sở dữ liệu riêng và không cần khởi động cùng Docker Compose.
