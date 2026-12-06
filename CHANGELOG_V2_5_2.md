# Thay đổi OCR Book Search V2.5.2 Fast

Ngày: 06/12/2026. Cơ sở: gói V2.5 Fast và bản vá truy vấn V2.5.1 đã gửi trước đó.

## Mục tiêu

Bỏ thao tác quản lý corpus và chỉnh truy vấn; tự chọn số cụm từ; cải thiện chọn tên tác phẩm khi tác giả in lớn, tên sách xuống nhiều dòng ngắn hoặc chỉ thấy nhãn bộ sưu tập.

## Đã loại bỏ

- Đọc/ghi và các hàm quản lý corpus trong runtime.
- Giao diện corpus, ô câu truy vấn ưu tiên, số truy vấn tối đa, truy vấn đã dùng.
- Thanh chọn số từ khóa TF-IDF và tham số top-k người dùng.
- Vòng lặp thử nhiều câu tìm kiếm và các tham số CLI corpus/top-k/max-queries cũ.

## Đã thay đổi

### Chọn tên sách theo khối chữ

- Dùng bố cục, kích thước tương đối, sự liền mạch và vị trí để chọn khối tên sách; TF-IDF chỉ là tín hiệu phụ.
- Hạ vai trò dòng chữ dính in lớn phía trên khối nhiều dòng thành ứng viên tác giả khi có bằng chứng bố cục; không tự khẳng định đó là tên người.
- Giữ mảnh OCR ngắn thiếu nguyên âm nếu chúng nằm trong khối có dòng đọc được. Mảnh đứng riêng như `rp` vẫn không đủ làm tên sách.
- Ưu tiên khối đầy đủ so với tập con có điểm tương đương để tránh mất từ đầu/cuối hoặc từ nối.
- Giữ nguyên các lỗi chữ OCR; chỉ tách CamelCase tại ranh giới viết hoa có sẵn.
- Trường hợp chỉ có nhãn bộ sưu tập ngắn viết hoa sẽ báo chưa đủ thông tin.

### TF-IDF và số cụm từ

- Tính TF-IDF cục bộ từ các dòng phù hợp của chính ảnh, không lưu thống kê giữa các ảnh.
- Ghép dòng ngắn và từ nối thành cụm; chọn cụm theo mức phủ trọng số thay vì số k cố định.
- Nội dung gửi tìm sách vẫn có tên tác phẩm đầy đủ, không phụ thuộc số cụm từ đang hiển thị.

### Tìm kiếm

- Mỗi lần tìm có tối đa một yêu cầu Serper; có cache hoặc thiếu thông tin thì không gọi API.
- Ưu tiên ISBN hợp lệ; cho phép người dùng nhập ISBN khi OCR không tìm được tên sách.
- Giữ dấu trong giao diện; chỉ bỏ dấu Latin khi gửi Serper và giữ các hệ chữ khác.
- Cache phản hồi chuyển sang `.cache/serper` tại thư mục dự án; không còn phụ thuộc thư mục corpus.
- Không tự retry hoặc tìm tiếp khi kết quả yếu. Xếp hạng và đề xuất metadata chỉ dùng phản hồi đã nhận.

### Giao diện và tốc độ

- Giữ mặc định một lượt OCR, cạnh tối đa 1400 pixel, NER tắt.
- Cache model và lưu kết quả phân tích trong phiên. Sửa tên/tác giả/ISBN và thao tác tìm kiếm không tự chạy lại OCR.
- Xóa kết quả tìm cũ khi đầu vào tìm kiếm đổi.
- Hiển thị rõ ứng viên tác giả chưa xác nhận và cảnh báo chữ OCR chưa rõ.
- Thêm nút tải JSON chẩn đoán để tái hiện lỗi bằng tọa độ thật ở các lần kiểm tra tiếp theo.

## Kết quả trên dữ liệu tái dựng từ screenshot

| Ca | Kết quả mới |
| --- | --- |
| `HOANHTHAI` | Tên: `tiếng th dài qua rằng kim tuác`; `HOANHTHAI` là ứng viên tác giả. |
| `KawabataYasunari` | Tên: `rp ròn cánh hc`; ứng viên tác giả `Kawabata Yasunari`. |
| Chỉ `BLOOM COLLECTION` | Chưa đủ thông tin, tên rỗng, dừng tìm tự động; cho nhập tên hoặc ISBN. |

Đây là kết quả kiểm thử phần lựa chọn/ghép chữ. Hai ca đầu dùng văn bản chép và tọa độ ước lượng từ screenshot; ca thứ ba dùng đầu vào một dòng giả lập. Không khẳng định đã khôi phục đúng chính tả tên sách hay tìm Google thành công trên ảnh gốc.

## Kiểm chứng

**56/56 bài kiểm thử đạt**, gồm 52 bài logic/mô-đun và 4 bài giao diện Streamlit AppTest. Bộ test có các ca lịch sử, các ca mới và đối chứng: đổi tên dòng lớn, đảo thứ tự OCR, thay đổi tỷ lệ tọa độ, tên sách lớn thật, mảnh chữ cô lập, một yêu cầu HTTP, cache, lỗi mạng không retry, bỏ dấu và giao diện. Kết quả chi tiết nằm trong `docs/VALIDATION_V2_5_2.md`.

Chưa chạy PaddleOCR/Serper thật hoặc benchmark trên Windows. Thời gian chạy bộ test không phải thời gian OCR ảnh.

## Cách cập nhật

Dừng app, copy toàn bộ 10 file Python ngoài cùng của gói vào `D:\Project\OCR-main`, ghi đè rồi mở lại `chay_app.bat`. Giữ môi trường V2.5 đang chạy và khóa Serper hiện có. Xem README để chạy trực tiếp bằng Python của venv.

Bản này không thêm dependency mới. `requirements-extra.txt` vẫn khai báo RapidFuzz. ZIP là gói source nâng cấp, không phải bộ cài máy mới hoặc file thực thi độc lập.
