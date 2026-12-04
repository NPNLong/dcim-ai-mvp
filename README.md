# Trợ lý tra cứu DCIM ngoại tuyến

Nguyên mẫu đi kèm Chương 7 của đồ án Hệ thống quản lý hạ tầng trung tâm dữ liệu. Mọi tài nguyên, quyền, đơn vị phụ trách và thời điểm đều giả lập. Chương trình chỉ đọc dữ liệu cục bộ, không gọi mô hình trực tuyến hoặc hệ thống DCIM đang vận hành.

## Chạy trên Windows

Giải nén toàn bộ thư mục. Mở PowerShell trong thư mục có server.py. Cần Python 3.10 trở lên. Không cần pip, khóa API hay kết nối Internet.

```powershell
python server.py
```

Mở http://127.0.0.1:8765/ trong trình duyệt. Nếu cổng đã được dùng, chạy `python server.py --port 8766` rồi mở cổng tương ứng. Nhấn Ctrl+C trong cửa sổ lệnh để dừng. Có thể thay `python` bằng `py -3` trên Windows hoặc `python3` trên Linux và macOS.

## Bốn tình huống nên thử

1. Hỏi “Khi bảo trì H01, dịch vụ nào có thể bị ảnh hưởng?”. Có hai dịch vụ, ba đường dẫn. Mở bằng chứng của S02 để xem liên kết E09 quá hạn.
2. Chọn vai trò “Nhóm giám sát” rồi hỏi “Ai phụ trách H01?”. Kết quả còn S01 và một đường dẫn. Đổi lại vai trò đầy đủ trước bước sau.
3. Chọn “Thiếu liên kết lưu trú” rồi hỏi “Máy chủ nào chạy S02?”. Hệ thống không tìm được đường đi sau khi bỏ E02. Đây là trường hợp thiếu căn cứ.
4. Hỏi “Ai phụ trách S03?”. Trợ lý nhận diện dịch vụ nhưng không có thông tin đầu mối. Hỏi “H01 có những máy ảo nào?” sau khi khôi phục đủ liên kết.

## Tái lập kết quả

```powershell
python -m unittest -v
python evaluate.py
```

Lệnh thứ hai ghi lại results.json gồm từng câu hỏi, nhãn chuẩn, dự đoán, điểm mô hình và kết quả đối chiếu. Bộ huấn luyện train.txt có 80 câu. Bộ kiểm tra holdout.txt có 50 câu do cùng nhóm biên soạn riêng. Mỗi dòng gồm nhãn, dấu gạch đứng và câu tiếng Việt. Chương trình huấn luyện lại từ tệp mỗi lần khởi động. Không có bước điều chỉnh tham số bằng tập kiểm tra.

Bộ phân loại Naive Bayes đa thức dùng tần số từ đơn và cặp từ liền kề sau chuẩn hóa, bỏ mã đối tượng, làm trơn cộng một. Phương pháp đối chứng chọn câu huấn luyện có cosine lớn nhất trên cùng đặc trưng tần số. Khi bằng điểm, chọn câu xuất hiện trước. Điểm chuẩn hóa của mô hình chưa được hiệu chuẩn xác suất. Ngưỡng hỏi lại 0,53 là lựa chọn thử nghiệm.

Trên 50 câu giả lập, Naive Bayes nhận diện đúng 40 câu, macro-F1 0,793. Phương pháp đối chứng đúng 36 câu, macro-F1 0,710. Phép đo toàn luồng đạt 40/50 theo tiêu chí trong evaluate.py. Có 32/40 câu trong phạm vi trả đúng ý định, tập mã kết quả, đầu mối nếu cần và có đường dẫn. Có 8/10 câu ngoài phạm vi không nhận kết quả. Hai câu ngoài phạm vi vẫn bị trả lời sai chủ đề. Các số này không đại diện cho hiệu quả tại một đơn vị vận hành thực tế.

## Cấu trúc và giới hạn

- assistant_dcim.py huấn luyện mô hình, chọn ý định, lọc đồ thị, duyệt đường và gắn cảnh báo.
- graph.json chứa 11 đỉnh, 10 cạnh, hai phạm vi đọc, hai kịch bản. Ngưỡng 7 ngày so với 04/12/2026 chỉ phục vụ minh họa. Mã E01–E10 trỏ trực tiếp vào tệp này.
- server.py phục vụ giao diện index.html và POST /ask trên địa chỉ loopback. Chương trình không có API sửa dữ liệu.
- evaluate.py chứa đáp án đối chứng và hàm đo. test_assistant.py kiểm tra riêng quyền mô phỏng, đường dẫn, dữ liệu quá hạn và các ngoại lệ.

Đây là phòng thí nghiệm một người dùng. Bộ chọn vai trò mô phỏng phạm vi đọc, không có chức năng xác thực danh tính. Không dùng dữ liệu thật, không mở dịch vụ ra mạng và không dùng bản này làm cổng truy cập dữ liệu nội bộ. Khi tích hợp phải xác định quyền phía máy chủ theo danh tính đã xác thực. Trợ lý chưa biết phương án dự phòng, tải trực tiếp hoặc lịch sử di chuyển, không thể kết luận gián đoạn dịch vụ. Tập đường nhìn thấy có thể thiếu ngay cả khi mọi cạnh trả về còn trong hạn.
