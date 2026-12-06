# Kiểm chứng OCR Book Search V2.5.2

Ngày ghi nhận: 06/12/2026.

## Kết quả đã xác nhận

**Toàn bộ 56/56 bài kiểm thử đã đạt trong cùng một lần chạy, không lỗi và không bỏ qua.** Trong đó có **52/52 bài kiểm thử mô-đun**. Bộ này kiểm tra lựa chọn metadata, từ khóa tự động, giới hạn một lần gọi tìm kiếm, chuẩn hóa tiếng Việt, sắp xếp kết quả và điều khiển số lượt OCR bằng dữ liệu giả lập.

**4/4 bài kiểm thử giao diện Streamlit cũng đã đạt.** Chúng xác nhận giao diện giữ các mảnh OCR thô, các phần điều khiển đã yêu cầu xóa không xuất hiện, một lần bấm tìm chỉ gọi HTTP giả lập một lần, việc vẽ lại giao diện hoặc sửa tên sách không tự gọi lại OCR/tìm kiếm, và việc nhập tên sách hoặc ISBN hợp lệ có thể mở lại tìm kiếm sau khi thiếu thông tin.

Ba trường hợp người dùng gửi được chạy lại qua `extract_metadata()` và `metadata_keywords()` với dữ liệu trong [user_screenshots.json](../tests/fixtures/user_screenshots.json). Kết quả thực tế của lần chạy này được lưu tại [regression_outputs.json](regression_outputs.json).

Phần kiểm chứng này **chưa chạy PaddleOCR trên ảnh bìa gốc và chưa gọi Serper thật**. Các kết quả dưới đây chứng minh hành vi xử lý văn bản và bố cục trên dữ liệu đầu vào đã chuẩn bị; chưa xác nhận độ chính xác nhận dạng ảnh hoặc kết quả Google ngoài thực tế.

## Nguồn dữ liệu và giới hạn

Ảnh người dùng cung cấp là ảnh chụp giao diện sau khi OCR. Các chuỗi chữ được chép lại từ bảng kết quả trong ảnh; tọa độ các ô chữ được ước lượng theo hình xem trước. Tọa độ này không phải dữ liệu JSON xuất trực tiếp từ PaddleOCR.

Hai trường hợp đầu sử dụng kích thước hình xem trước và các ô chữ ước lượng để kiểm tra quan hệ giữa dòng chữ lớn, tác giả khả nghi và các dòng thuộc tên sách. Muốn đánh giá hình học chính xác trên hệ thống thật, cần ảnh bìa gốc cùng `rec_texts`, `rec_scores`, `rec_boxes` hoặc `rec_polys` do PaddleOCR trả về.

Riêng ảnh `image(20261206-100712).png` chỉ cho thấy phần cuối ảnh và ô tên sách dự đoán `BLOOM COLLECTION`. Bài kiểm tra dùng **đầu vào giả lập một dòng** và **tọa độ giả lập**. Nó kiểm tra chính sách xử lý khi đầu vào chỉ có tên bộ sưu tập; chưa xác nhận những chữ khác xuất hiện trên toàn bộ bìa.

## Kết quả chạy lại từng trường hợp

### 1. Dòng `HOANHTHAI` quá lớn so với tên sách

Nguồn: `image(20261206-100540).png`.

Trong ảnh chụp, phần từ khóa cũ chỉ còn `hoanhthai`. Dữ liệu chạy lại gồm `HOANHTHAI`, `tiếng th dài`, `qua`, `rằng kim tuác`. Dòng nhà xuất bản hiện trong bảng OCR nhưng không có ô chữ tương ứng nhìn thấy trong phần hình; vì vậy dòng đó không được đưa vào bộ tọa độ ước lượng này.

| Trường kết quả | Giá trị thực tế V2.5.2 |
| --- | --- |
| Tên sách chọn từ OCR | `tiếng th dài qua rằng kim tuác` |
| Tác giả đã xác định | Rỗng |
| Ứng viên tác giả | `HOANHTHAI` |
| Trạng thái | `needs_review` — cần người dùng kiểm tra |
| Cho phép tìm kiếm | Có |
| Các cụm từ khóa | `tiếng th dài qua rằng kim tuác`; `HOANHTHAI` |

Khối tên sách phía dưới được giữ đủ ba dòng, bao gồm từ nối `qua`. Dòng chữ lớn phía trên được xem là ứng viên tác giả dựa trên bố cục; hệ thống chưa xác nhận đó là tên tác giả và chưa tự chèn khoảng trắng vào chuỗi viết hoa.

Chữ OCR sai vẫn được giữ nguyên. Kết quả này **không có nghĩa chương trình đã nhận dạng hoặc sửa đúng chính tả tên sách thật**.

### 2. Tên sách xếp thành nhiều dòng rất ngắn

Nguồn: `image(20261206-100629).png`.

Trong ảnh chụp, phần từ khóa cũ chỉ còn `ròn, cánh`. Dữ liệu đầu vào có bốn dòng tên sách `rp`, `ròn`, `cánh`, `hc`, bên cạnh dòng `KawabataYasunari`, dòng bình chọn và dòng chữ nhỏ phía dưới.

| Trường kết quả | Giá trị thực tế V2.5.2 |
| --- | --- |
| Tên sách chọn từ OCR | `rp ròn cánh hc` |
| Tác giả đã xác định | Rỗng |
| Ứng viên tác giả | `Kawabata Yasunari` |
| Trạng thái | `needs_review` — cần người dùng kiểm tra |
| Cho phép tìm kiếm | Có |
| Các cụm từ khóa | `rp ròn cánh hc`; `Kawabata Yasunari` |

Bốn dòng gần nhau được giữ thành một khối. Các mảnh `rp` và `hc` được giữ vì có ngữ cảnh hình học trong khối tên sách; một mảnh `rp` đứng riêng vẫn bị từ chối làm tên sách. Chuỗi `KawabataYasunari` được tách tại ranh giới chữ hoa đã có sẵn thành `Kawabata Yasunari`, nhưng chỉ ghi nhận là ứng viên tác giả.

Hệ thống phát cảnh báo rằng tên sách chứa mảnh OCR chưa rõ. **Bộ kiểm thử không yêu cầu và kết quả không tự biến `rp` thành `rập` hoặc `hc` thành `hạc`.** Nếu OCR đầu vào thiếu ký tự, cần ảnh rõ hơn, OCR bổ sung hoặc sửa trường tên sách trước khi tìm.

### 3. Chỉ còn dòng `BLOOM COLLECTION`

Nguồn: `image(20261206-100712).png`; đầu vào một dòng và tọa độ giả lập như đã nêu ở phần giới hạn.

| Trường kết quả | Giá trị thực tế V2.5.2 |
| --- | --- |
| Tên sách chọn từ OCR | Rỗng |
| Tác giả / ứng viên tác giả | Rỗng |
| Trạng thái | `insufficient` — chưa đủ thông tin |
| Cho phép tìm kiếm | Không |
| Các cụm từ khóa | Danh sách rỗng |
| Số lần gọi tìm kiếm trong bài kiểm tra | 0 |

Khi chỉ có dòng có thể là nhãn bộ sưu tập, chương trình yêu cầu kiểm tra ảnh hoặc nhập tên sách. Bài kiểm thử riêng cũng xác nhận người dùng có thể nhập tên sách để tiếp tục sau trạng thái này.

## Các hành vi được bảo vệ bởi kiểm thử

### Lựa chọn tên sách theo bố cục

- Giữ đủ cụm tiêu đề nhiều dòng, kể cả từ nối và mảnh chữ ngắn có ngữ cảnh.
- Không chọn một mảnh chỉ có phụ âm làm tên sách khi nó đứng riêng.
- Giữ một tên sách lớn, hợp lệ như `BẦU TRỜI`; không mặc định dòng chữ lớn là tác giả.
- Vẫn chọn cùng tên sách khi phóng đồng đều tọa độ và kích thước ảnh lên hai lần hoặc đảo thứ tự các phần tử OCR nhưng giữ tọa độ.
- Giữ cách chọn khối phía dưới khi thay nội dung ví dụ đầu bằng văn bản giả lập khác. Điều này giúp kiểm tra quy tắc bố cục không phụ thuộc riêng vào tên sách trong ảnh mẫu.
- Giữ các kiểm thử có sẵn cho nội dung bình luận trên bìa, lời trích, tiêu đề dài và bố cục nhiều ngôn ngữ.

### Từ khóa tự điều chỉnh

- Tính điểm TF-IDF cục bộ trên các dòng OCR, không cần người dùng cung cấp corpus.
- Số cụm từ khóa thay đổi theo nội dung; không có tham số top-k để người dùng phải điều chỉnh.
- Giữ số trong tên sách và không lọc mất từ ngắn chỉ vì độ dài.
- Dùng tên sách đầy đủ làm dữ liệu tìm kiếm, kể cả khi danh sách cụm từ khóa hiển thị ngắn hơn.
- Khi người dùng sửa tên sách, không lấy lại các mảnh tên sách cũ để thay thế nội dung vừa sửa.

### Một lần tìm kiếm và xử lý Unicode

- Một thao tác tìm kiếm có metadata phù hợp tạo tối đa **một lần gọi Serper HTTP**; dữ liệu thiếu thông tin không tạo yêu cầu.
- Kết quả đã lưu trong bộ nhớ đệm được tái sử dụng; lần trùng khớp không phát sinh HTTP mới trong bài kiểm tra.
- Lỗi thời gian chờ không tự kích hoạt lần thử HTTP thứ hai.
- Chuẩn hóa dấu tiếng Việt ở bước gửi tìm kiếm; giữ nguyên chữ có dấu trong metadata và giao diện.
- Giữ dấu gạch nối, nội dung tiếng Anh và dấu thuộc chữ không phải Latin khi chuẩn hóa.
- Kiểm tra ISBN hợp lệ; không dùng một dãy ISBN sai làm căn cứ tìm kiếm.

Các kiểm thử tìm kiếm sử dụng đối tượng giả lập và không gửi yêu cầu tới Google hoặc Serper.

### Giới hạn lượt OCR

- Chế độ mặc định gọi mô hình OCR một lần.
- Ảnh lớn được thu về giới hạn kích thước 1.400 pixel; tọa độ kết quả được quy đổi về ảnh gốc.
- Chế độ OCR bổ sung dừng nếu lượt đầu đã đủ thông tin và giới hạn tối đa ba lượt trong trường hợp cần tiếp tục.

Các kiểm thử trên sử dụng mô hình OCR giả lập. Chúng kiểm tra số lần gọi, kích thước ảnh và việc quy đổi tọa độ; **không đo tốc độ suy luận PaddleOCR**. Thời gian chạy bộ kiểm thử không thể dùng làm thời gian xử lý một ảnh thật.

## Cách kiểm tra lại

Từ thư mục dự án, sau khi cài các phụ thuộc cho môi trường chạy:

```powershell
python -m unittest discover -s tests -v
```

Lệnh trên chạy cả bài kiểm thử mô-đun và bài kiểm thử giao diện nếu có trong thư mục `tests`. Các đầu vào của ba trường hợp nằm ở `tests/fixtures/user_screenshots.json`; đầu ra đối chiếu nằm ở `docs/regression_outputs.json`.

Để đánh giá tiếp trên dữ liệu thực tế, dùng chính ảnh bìa gốc chưa vẽ ô nhận dạng, lưu JSON OCR tương ứng và đối chiếu tên sách/tác giả với thông tin đã xác minh. Cần ghi riêng thời gian nạp mô hình, thời gian OCR và thời gian chờ mạng; kết quả hiện tại chưa có số đo cho ba phần này.
