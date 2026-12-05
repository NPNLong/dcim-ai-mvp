# DCIM AI Assistant — Nguyên mẫu Naive Bayes ban đầu

Ứng dụng Python này chạy riêng tại cổng 8765, với 11 đỉnh và 10 cạnh trong tệp JSON. Dữ liệu mẫu ở đây khác kịch bản ba máy chủ của [nguyên mẫu DCIM AI Assistant dùng LLM trên NetBox](README.md).

Khi chuẩn bị bảo trì máy chủ **H01**, kỹ sư cần biết dịch vụ nào có liên quan, nhóm nào phụ trách và liên kết nào cần xác minh lại. Nguyên mẫu này trả lời các câu hỏi đó bằng cách phân loại ý định tiếng Việt rồi truy vết quan hệ giữa máy chủ, máy ảo, mô-đun và dịch vụ.

Mỗi kết quả đi kèm đường liên kết và ngày xác nhận để người dùng có thể kiểm tra căn cứ. Bản độc lập chạy trên máy cá nhân bằng thư viện chuẩn của Python, không cần khóa API, GPU hoặc kết nối Internet sau khi tải mã nguồn.

> **Phạm vi thử nghiệm.** Tất cả hồ sơ, nhóm phụ trách, ngày xác nhận và quyền đọc đều giả lập. Bộ chọn vai trò chỉ mô phỏng phạm vi dữ liệu. Ứng dụng chưa xác thực người dùng và chưa kết nối NetBox hay hệ thống DCIM thực tế. Chỉ dùng với dữ liệu mẫu trên máy cá nhân.

![Hai dịch vụ và ba đường liên kết từ H01. Quan hệ E09 cần xác minh lại.](docs/mvp1.png)

## Chạy thử

Cần **Python 3.10 trở lên** và trình duyệt web. Nếu dùng Git, tải mã nguồn bằng hai lệnh sau.

```sh
git clone https://github.com/NPNLong/dcim-ai-mvp.git
cd dcim-ai-mvp
```

Nếu tải tệp ZIP, giải nén rồi mở cửa sổ lệnh trong thư mục chứa `server.py`. Có thể bỏ qua bước Git. Chương trình không yêu cầu cài thêm gói bằng pip.

### Windows · PowerShell

```powershell
python --version
python server.py
```

Nếu Windows dùng trình khởi chạy Python, thay `python` bằng `py -3`.

### Linux và macOS · Terminal

```sh
python3 --version
python3 server.py
```

Mở [http://127.0.0.1:8765/](http://127.0.0.1:8765/) và giữ cửa sổ lệnh đang chạy. Giao diện tự gửi câu hỏi đầu tiên. Nhấn **Ctrl+C** trong cửa sổ lệnh để dừng. Máy chủ chỉ lắng nghe trên địa chỉ loopback IPv4.

## Sáu tình huống minh họa

Mặc định chọn **Toàn bộ hồ sơ mẫu** và **Đủ liên kết**. Mỗi khi đổi một trong hai lựa chọn, giao diện tự thực hiện lại câu hỏi hiện tại.

| Tình huống | Thao tác | Kết quả mong đợi |
|---|---|---|
| Tra cứu trước bảo trì | Hỏi “Khi bảo trì H01, dịch vụ nào có thể bị ảnh hưởng?” | Hai dịch vụ, ba đường liên kết. S01 xuất hiện một lần với hai đường. S02 có cảnh báo tại E09. |
| Tìm đầu mối theo phạm vi | Chọn **Nhóm giám sát**, hỏi “Ai phụ trách H01?”, mở **Xem bằng chứng** | Chỉ còn S01, nhóm giám sát và ba cạnh E01, E04, E07. |
| Truy ngược dịch vụ | Chọn lại **Toàn bộ hồ sơ mẫu**, hỏi “Máy chủ nào chạy S01?” | Hai đường truy ngược đều về H01. |
| Mô phỏng đứt liên kết | Chọn **Thiếu liên kết lưu trú**, hỏi “Máy chủ nào chạy S02?” | Không đủ căn cứ xác định máy chủ vì thiếu E02 giữa H01 và VM02. |
| Thiếu thông tin phụ trách | Khôi phục **Đủ liên kết**, hỏi “Ai phụ trách S03?” | Tìm được S03 nhưng hồ sơ chưa ghi nhóm phụ trách. |
| Kiểm kê máy ảo | Hỏi “H01 có những máy ảo nào?” | Danh sách gồm VM01 và VM02. |

![Phạm vi nhóm giám sát chỉ hiển thị S01 và bằng chứng thuộc nhánh được đọc.](docs/mvp2.png)

**Cách đọc kết quả.** Mũi tên biểu diễn chiều tra cứu. Ngày đối chiếu cố định là 04/12/2026 để thí nghiệm có thể lặp lại. Quan hệ thiếu ngày, có ngày trong tương lai hoặc quá bảy ngày được đánh dấu cần kiểm tra. E09 được xác nhận ngày 19/11/2026 nên đã qua 15 ngày tại mốc này. Cảnh báo cho biết cần đối chiếu lại quan hệ. Nó không khẳng định dịch vụ đã ngừng hoạt động.

## Cơ chế xử lý câu hỏi

1. **Xác định phạm vi.** Chương trình giữ các đỉnh thuộc vai trò mô phỏng và các cạnh có cả hai đầu trong phạm vi đó. Kịch bản thiếu liên kết loại thêm E02. Tên và mã đối tượng được đối chiếu trên tập được phép đọc.
2. **Nhận diện ý định.** Bộ phân loại Naive Bayes đa thức học từ 80 câu có nhãn. Câu được chuyển về chữ thường, bỏ dấu, tách thành các đơn vị từ và cặp liền kề. Mã tài nguyên được loại khỏi đặc trưng học nhưng vẫn được dùng để truy vấn. Từ vựng huấn luyện có 414 đặc trưng.
3. **Chọn thao tác.** Bốn nhóm nghiệp vụ gồm tìm dịch vụ, máy chủ, đầu mối và máy ảo. Lớp thứ năm dành cho yêu cầu ngoài phạm vi. Mô hình dùng phép làm trơn cộng một. Điểm cao nhất sau chuẩn hóa dưới 0,53 dẫn đến yêu cầu làm rõ. Ngưỡng này là lựa chọn thử nghiệm. Điểm mô hình chưa được hiệu chuẩn thành xác suất đúng.
4. **Duyệt đồ thị.** Chương trình đi xuôi hoặc ngược tùy mục tiêu. Mỗi nhánh giữ tập đỉnh đã đi qua để tránh chu trình. Kết quả được nhóm theo mã đích và giữ các đường đi riêng để người dùng đối chiếu.
5. **Trình bày bằng chứng.** Câu trả lời theo mẫu lấy tên, mã và mốc thời gian trực tiếp từ hồ sơ. Người dùng có thể tìm từng mã cạnh trong [graph.json](graph.json). Không có mô hình ngôn ngữ sinh văn bản hoặc lệnh thay đổi hạ tầng.

### Gọi dịch vụ từ mã Python

Khi máy chủ đang chạy, có thể gửi yêu cầu đến `POST /ask` từ một cửa sổ Python khác.

```python
import json
from urllib.request import Request, urlopen

payload = {"q": "Ai phụ trách H01?", "role": "limited", "scenario": "full"}
request = Request(
    "http://127.0.0.1:8765/ask",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"},
)
with urlopen(request, timeout=5) as response:
    print(json.dumps(json.load(response), ensure_ascii=False, indent=2))
```

`role` nhận `all` hoặc `limited`. `scenario` nhận `full` hoặc `gap`. Câu hỏi dài tối đa 300 ký tự. Khi có kết quả, `results[].paths` chứa các đỉnh và cạnh làm căn cứ. Trạng thái `review` yêu cầu xác minh, `clarify` yêu cầu làm rõ, `unknown` cho biết chưa đủ liên kết, `unavailable` cho biết chưa tìm thấy hồ sơ trong phạm vi hiện tại và `unsupported` báo yêu cầu nằm ngoài chức năng hỗ trợ.

## Kiểm thử và tái lập số liệu

Chạy các lệnh dưới đây từ thư mục gốc. Trên Linux và macOS, thay `python` bằng `python3`. Các phép thử chạy độc lập với máy chủ web.

```sh
python -m unittest -v
python evaluate.py
python experiments/Kiem-thu-mo-hinh.py
```

### Kiểm thử phần mềm

Bộ [14 ca kiểm thử](test_assistant.py) kiểm tra phạm vi đọc, đường truy ngược, nhiều đường tới cùng đích, thiếu liên kết, thiếu đầu mối, ngày quá hạn, câu hỏi mơ hồ, chuẩn hóa, tách dữ liệu và khả năng lặp lại kết quả. Kết quả mong đợi là `Ran 14 tests` và `OK`.

### Đánh giá nhận diện ý định

[train.txt](train.txt) có 16 câu mỗi lớp. [holdout.txt](holdout.txt) có 10 câu mỗi lớp, tổng cộng 50 câu tách riêng để đánh giá. Mỗi dòng gồm nhãn và câu hỏi, phân cách bằng dấu gạch đứng. Chương trình huấn luyện lại khi khởi động. Hai tập không có câu trùng hoàn toàn sau chuẩn hóa đặc trưng.

Phương pháp đối chứng chọn nhãn của câu huấn luyện gần nhất theo độ tương đồng cosin trên vectơ tần số. Khi bằng điểm, chương trình chọn câu xuất hiện trước. Hai phương pháp được chấm bằng nhãn đứng đầu trước bước hỏi lại. Macro-F1 là trung bình cộng F1 của năm lớp.

| Phương pháp | Số câu đúng | Độ chính xác | Macro-F1 |
|---|---:|---:|---:|
| Câu gần nhất theo cosin | 36/50 | 72% | 0,710 |
| Naive Bayes đa thức | 40/50 | 80% | 0,793 |

Lệnh `python evaluate.py` ghi lại [results.json](results.json) với nhãn chuẩn, dự đoán, điểm và kết quả từng câu. Để tái lập số liệu ban đầu, giữ nguyên các tệp dữ liệu và tham số mô hình.

### Đánh giá toàn bộ luồng trả lời

Trong 40 câu thuộc phạm vi hỗ trợ, **32 câu** trả đúng ý định, đúng tập mã đích, có đường dẫn và đúng đầu mối nếu được hỏi. Trong 10 câu ngoài phạm vi, **8 câu** không nhận danh sách tài nguyên. Tổng cộng có 40/50 phản hồi đạt tiêu chí. Dù cùng tổng số với phép đo phân loại, hai phép đo khác nhau ở từng câu.

Hai yêu cầu ngoài phạm vi vẫn nhận danh sách sai chủ đề, gồm câu hỏi nhiệt độ H02 và yêu cầu lên lịch bảo trì H02. Người dùng cần kiểm tra mục đích tra cứu mà giao diện hiển thị. Trợ lý không thực hiện thay đổi nào. Bộ câu hỏi do cùng nguồn biên soạn nên các tỷ lệ trên chưa đại diện cho câu hỏi tại một đơn vị vận hành thực tế.

### Thí nghiệm riêng về độ đầy đủ của đồ thị

[Tệp thí nghiệm](experiments/Kiem-thu-mo-hinh.py) dùng 11 đỉnh và 10 cạnh. Chương trình tạo đủ tổ hợp bỏ từ 0 đến 3 cạnh và thêm một trường hợp thừa cạnh cũ. Mỗi biến thể được truy vấn cho hai máy chủ, tổng cộng **177 đồ thị và 354 lượt truy vấn**. Thí nghiệm này đánh giá ảnh hưởng của chất lượng dữ liệu, độc lập với bộ phân loại ngôn ngữ.

| Biến thể | Số đồ thị | Độ bao phủ | Tỷ lệ khớp hoàn toàn |
|---|---:|---:|---:|
| Đủ liên kết | 1 | 100% | 100% |
| Bỏ một cạnh | 10 | 80% | 70% |
| Bỏ hai cạnh | 45 | 57,78% | 43,33% |
| Bỏ ba cạnh | 120 | 37,78% | 24,17% |
| Thừa một cạnh cũ | 1 | 100% | 50% |

Độ bao phủ đếm các cặp máy chủ và dịch vụ đúng đã tìm thấy trên tổng số cặp cần tìm. Một lượt chỉ khớp hoàn toàn khi tập dịch vụ trả về trùng với tập đối chứng. Do đó, một cạnh cũ có thể giữ độ bao phủ ở 100% nhưng làm xuất hiện thêm dịch vụ sai.

## Cấu trúc mã nguồn

| Tệp | Chức năng |
|---|---|
| [assistant_dcim.py](assistant_dcim.py) | Chuẩn hóa, huấn luyện, suy luận, lọc đồ thị và lập bằng chứng. |
| [server.py](server.py), [index.html](index.html) | Dịch vụ HTTP cục bộ và giao diện tiếng Việt. |
| [graph.json](graph.json) | Dữ liệu giả lập, mốc đối chiếu, phạm vi đọc và kịch bản. |
| [train.txt](train.txt), [holdout.txt](holdout.txt) | Câu huấn luyện và câu kiểm tra. |
| [evaluate.py](evaluate.py), [results.json](results.json) | Đáp án đối chứng, cách tính chỉ số và kết quả chi tiết. |
| [test_assistant.py](test_assistant.py) | Kiểm thử tự động bằng unittest. |
| [experiments](experiments/) | Thí nghiệm độc lập về độ đầy đủ của đồ thị. |
| [docs](docs/) | Ảnh chụp giao diện với dữ liệu giả lập. |

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Máy không nhận lệnh Python | Thử `py -3 --version` trên Windows hoặc `python3 --version` trên Linux và macOS. Cài [Python](https://www.python.org/downloads/) nếu chưa có. |
| Không tìm thấy server.py | Chuyển vào đúng thư mục đã giải nén hoặc đã clone. |
| Cổng đã được dùng | Chạy `python server.py --port 8766` và mở [cổng 8766](http://127.0.0.1:8766/). |
| Trang không kết nối được | Mở địa chỉ HTTP do máy chủ in ra và giữ tiến trình đang chạy. Mở trực tiếp tệp HTML sẽ thiếu dịch vụ tra cứu. |
| Câu hỏi mẫu thiếu kết quả | Kiểm tra phạm vi đọc và kịch bản. Chọn lại **Toàn bộ hồ sơ mẫu** và **Đủ liên kết** để trở về tình huống ban đầu. |
| Đã sửa dữ liệu nhưng kết quả cũ | Dừng rồi chạy lại máy chủ để nạp đồ thị và huấn luyện lại. Chạy lại đánh giá nếu thay đổi bộ câu hỏi. |
| Lỗi hiển thị tiếng Việt trong cửa sổ lệnh | Dùng terminal hỗ trợ UTF-8. Có thể chạy `python -X utf8 experiments/Kiem-thu-mo-hinh.py`. |

## Giới hạn khi áp dụng

- Dữ liệu là ảnh chụp trạng thái giả lập tại một mốc cố định. Một liên kết còn trong hạn không bảo đảm đồ thị đã đủ.
- Một dịch vụ có nhiều đường liên kết chưa chắc có khả năng chuyển tải. Quyết định bảo trì còn cần thông tin dự phòng, tải thực tế và xác nhận của người phụ trách.
- Việc duyệt mọi đường có thể tốn tài nguyên trên đồ thị lớn. Phiên bản mở rộng cần giới hạn độ sâu, phân trang và báo rõ khi kết quả bị cắt.
- Phạm vi đọc do người dùng chọn chỉ phục vụ minh họa. Không đưa thông tin thật vào bản này hoặc mở dịch vụ ra mạng. Bản tích hợp cần xác thực danh tính và thực thi quyền phía máy chủ.
- Nếu dùng kết quả hiện tại để sửa bộ phân loại, cần dành một tập kiểm tra độc lập mới cho lần đánh giá tiếp theo.

## Tài liệu phương pháp

C. D. Manning, P. Raghavan và H. Schütze, [Introduction to Information Retrieval](https://nlp.stanford.edu/IR-book/), Cambridge University Press, 2008. Chương 13 trình bày phân loại văn bản bằng Naive Bayes. Chương 14 trình bày các phương pháp phân loại trong không gian vectơ.
