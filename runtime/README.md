# Chạy plugin trên NetBox 4.4.10

Môi trường minh họa dùng Ubuntu 24.04 x86-64 hoặc WSL2 với bản Ubuntu này. Cần Git, Python 3.12, gói `python3-venv`, danh mục gói APT còn hiệu lực và kết nối tới GitHub, Ubuntu, PyPI. Chạy bằng tài khoản thường. Từ thư mục gốc dự án trong Bash, dùng các lệnh sau.

```bash
bash runtime/demo.sh setup
bash runtime/demo.sh serve
```

Mở [trợ lý trong NetBox](http://127.0.0.1:18080/plugins/dcim-assistant/). Đăng nhập bằng tài khoản chỉ đọc `demo`. Xem mật khẩu ngẫu nhiên tại máy bằng lệnh dưới đây trong cửa sổ Bash khác. Không đưa tệp này vào Git hoặc ảnh báo cáo.

```bash
cat "${DCIM_LAB:-$HOME/.local/share/dcim-assistant-lab}/demo-password.txt"
```

## Cơ chế cài đặt

Lệnh `setup` tải [mã nguồn NetBox](https://github.com/netbox-community/netbox/tree/v4.4.10), đối chiếu commit `fa8a9ef9de35b349d3ecd3c25ef98ba08a0a67c3`, tạo môi trường Python riêng và cài plugin ở chế độ editable. Bản thử dùng gói nhị phân psycopg cùng phiên bản trong danh sách phụ thuộc của NetBox để tránh yêu cầu biên dịch. Các gói PostgreSQL 16 và Redis 7 được tải bằng APT và giải nén trong thư mục riêng. Phiên bản vá phụ thuộc kho Ubuntu tại thời điểm cài.

PostgreSQL dùng socket trong thư mục riêng, không mở cổng TCP. Redis chỉ nghe tại 127.0.0.1 cổng 56441 và yêu cầu mật khẩu tự sinh. NetBox dùng máy chủ phát triển Django trên cổng 18080, phục vụ cả tệp tĩnh. Bản này dành cho dữ liệu giả lập trên máy cá nhân. Không mở cổng ra mạng hoặc dùng cho vận hành. Luồng tra cứu đồng bộ không cần worker nền.

Thư mục mặc định là `$HOME/.local/share/dcim-assistant-lab`. Có thể đặt biến `DCIM_LAB` thành một đường dẫn Linux riêng, ngắn và không có dấu cách. Dùng cùng giá trị trong mọi cửa sổ. Tệp cấu hình và mật khẩu thuộc môi trường này. Nếu APT báo gói hết hiệu lực, cập nhật danh mục gói Ubuntu rồi chạy lại bước cài đặt.

## Kiểm tra và dừng

```bash
bash runtime/demo.sh manage check
bash runtime/demo.sh manage test dcim_assistant.tests --noinput
```

Nhấn Ctrl+C ở cửa sổ chạy web, sau đó dùng `bash runtime/demo.sh stop` để dừng PostgreSQL và Redis. Dữ liệu vẫn được giữ lại. Chạy lại `serve` để mở ứng dụng. Sau khi sửa mã Python, khởi động lại web để nạp thay đổi. Nếu di chuyển thư mục dự án, chạy lại `setup` để cập nhật đường dẫn plugin.
