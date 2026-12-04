# Plugin Trợ lý bảo trì cho NetBox 4.4.10

Gói Python này đăng ký ứng dụng `dcim_assistant`. Mỗi lần mở trang, plugin đọc dữ liệu qua Django ORM. Không cần xuất JSON từ NetBox hoặc chạy máy chủ Python độc lập.

- [Cài phòng thử nghiệm](../runtime/README.md)
- [Tình huống mẫu và phương pháp đánh giá](../README.md)
- [Mã nguồn kiểm thử tích hợp](dcim_assistant/tests/test_planner.py)

## Các điểm vào

| Điểm vào | Thao tác |
|---|---|
| Menu Plugins → Trợ lý bảo trì | Chọn thiết bị hoặc nhập câu hỏi bằng tiếng Việt. |
| Trang chi tiết Device → Phạm vi bảo trì | Mở trợ lý với khóa chính của thiết bị đang xem. |
| `GET /plugins/dcim-assistant/?device=1&compare=2` | Ví dụ mô phỏng theo hai khóa chính của cơ sở dữ liệu thử nghiệm. Khóa thực tế có thể khác. |
| `GET /plugins/dcim-assistant/?q=...` | Nhận diện ý định. Nếu cung cấp cả câu hỏi và khóa thiết bị, câu hỏi được ưu tiên. |

## Mô hình dữ liệu

- `dcim.Device` đại diện máy vật lý.
- `virtualization.VirtualMachine.device` xác định máy chủ lưu trú. Việc VM và Device cùng cụm chưa tạo ra quan hệ trực tiếp này.
- `ipam.Service.parent` chỉ tới VM hoặc Device. Đối tượng cha thuộc loại khác nằm ngoài phạm vi nguyên mẫu.
- Trường JSON `dcim_assistant` của Service lưu `code`, `module`, `title`, `owner` và `verified`. Ngày xác minh dùng định dạng YYYY-MM-DD. Các giá trị thiếu hoặc không rõ cần được rà soát.

Cùng tên hiển thị chưa đủ để gộp dịch vụ. Hai điểm triển khai phải cùng mã dịch vụ và mã mô-đun. Người quản trị dữ liệu cần bảo đảm mã này nhất quán giữa các đơn vị. Khi tên hoặc đầu mối khác nhau trong cùng nhóm, bảng bằng chứng cảnh báo để người phụ trách kiểm tra.

## Luồng xử lý

1. `views.py` yêu cầu đăng nhập, nhận câu hỏi hoặc khóa thiết bị. HTTP GET là phương thức duy nhất của trang.
2. `inventory.py` giới hạn từng tập Device, VirtualMachine, Service theo quyền xem của người dùng. Kết quả chỉ giữ đường có đủ đầu mút trong phạm vi đọc.
3. `classifier.py` học từ 80 câu trong `train.txt` ngay khi nạp ứng dụng. Trọng số nằm trong bộ nhớ của tiến trình. Khi cập nhật tập huấn luyện cần khởi động lại ứng dụng. Bộ chọn thiết bị và câu lệnh ngắn “So sánh H01 và H02” thực hiện mô phỏng trực tiếp. Giao diện ghi rõ khi sử dụng quy tắc này thay cho dự đoán ý định.
4. `planning.py` tính tập vị trí còn lại và so sánh dừng cùng lúc với hai đợt riêng. Chỉ các đường có Device và VM liên quan ở trạng thái Active mới được tính là vị trí còn lại. Với dịch vụ gắn thẳng vào Device, chỉ kiểm tra Device. Trạng thái Active chưa xác nhận khả năng tiếp nhận tải.
5. `diagram.py` bố trí đường liên kết. Các mẫu HTML dựng SVG và liên kết tới trang chi tiết NetBox. Khi có nhiều hồ sơ cho cùng nhóm, nút dịch vụ mở hồ sơ đầu tiên và bảng bên dưới liệt kê từng hồ sơ.

Không có bộ chọn quyền như bản độc lập. NetBox quyết định quyền hiệu lực. Kết luận thiếu máy thay thế chỉ áp dụng trong tập hồ sơ nhìn thấy. Thông tin ngày xác minh do người quản lý dữ liệu cung cấp cho điểm triển khai, không phải thời điểm quan sát trực tiếp của từng cạnh.

## Cài vào môi trường NetBox thử nghiệm đã có

Trong môi trường Python của **bản NetBox 4.4.10 thử nghiệm riêng**, cài thư mục này bằng `python -m pip install -e /duong-dan/toi/plugin`. Thêm `dcim_assistant` vào danh sách `PLUGINS` trong cấu hình. Có thể đặt `PLUGINS_CONFIG["dcim_assistant"] = {"max_age_days": 7}` để thay đổi ngưỡng xác minh.

Khởi động lại ứng dụng và chạy `python manage.py check` từ thư mục có manage.py. Nếu dùng cơ sở dữ liệu thử nghiệm trống, chạy `python manage.py seed_dcim_assistant` để tạo dữ liệu minh họa. Lệnh này ghi dữ liệu và tạo trường tùy chỉnh. Không dùng lệnh trên cơ sở dữ liệu vận hành.

Khi dùng kịch bản tự động trong thư mục runtime, các bước này đã được thực hiện sẵn. Để kiểm thử, từ thư mục gốc chạy `bash runtime/demo.sh manage test dcim_assistant.tests --noinput`.
