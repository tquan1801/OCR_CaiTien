# OCR Book Search V2.5.2 Fast

Ngày cập nhật: 06/12/2026. Bản nâng cấp từ V2.5 và bản vá tìm kiếm V2.5.1.

Bản này tập trung vào ba việc: bỏ quản lý corpus, tự chọn cụm từ theo bố cục bìa sách, và giới hạn mỗi lần tìm kiếm ở một yêu cầu Serper. Tên sách/ISBN vẫn có thể sửa trước khi tìm; người dùng không cần đặt số từ khóa hay tự viết câu tìm kiếm.

## 1. Cập nhật trên máy đang chạy V2.5

1. Dừng ứng dụng đang chạy bằng `Ctrl+C` trong cửa sổ chạy Streamlit.
2. Sao lưu các file Python hiện tại nếu muốn có thể quay lại bản cũ.
3. Giải nén gói này ra một thư mục tạm. Copy **toàn bộ 10 file `.py` ở cấp ngoài cùng** vào `D:\Project\OCR-main` và chọn ghi đè. Copy thư mục `tests`, `docs`, tài liệu và `requirements-extra.txt` nếu cần kiểm thử hoặc lưu tài liệu.
4. Giữ môi trường Python/PaddleOCR 3.x, `.env`, `requirements.txt` và `chay_app.bat` đang hoạt động của bạn. Đây là gói source nâng cấp, không kèm môi trường Python hoặc trọng số mô hình.
5. Chạy lại bằng `chay_app.bat` hiện có, hoặc dùng PowerShell như bên dưới.

```powershell
cd D:\Project\OCR-main
.\venv\Scripts\python.exe -m streamlit run app.py
```

Nếu môi trường của bạn có tên `.venv`, thay `venv` bằng `.venv`. Không cần activate môi trường khi gọi trực tiếp đúng `python.exe` như trên.

Bản này không thêm thư viện ngoài bộ phụ thuộc của V2.5. RapidFuzz vẫn được dùng để so khớp kết quả. Nếu môi trường cũ còn thiếu RapidFuzz:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements-extra.txt
```

`requirements-extra.txt` chỉ là phần bổ sung cho môi trường V2.5, không phải danh sách cài đặt đầy đủ cho máy trắng. Nếu bàn giao sang máy chưa cài Python/PaddleOCR, cần dùng bộ cài hoặc cơ chế cài phụ thuộc của dự án hiện tại; ZIP này chưa phải ứng dụng `.exe` độc lập.

### Corpus cũ

Runtime mới không đọc/ghi `corpus`, không nạp `corpus.json`, không lưu các ảnh đã xử lý để học IDF, và không có nút thêm/xóa corpus. Thư mục corpus cũ, nếu còn trên máy, không ảnh hưởng đến bản này; bạn có thể xóa riêng sau khi cập nhật. Gói nâng cấp không chạy lệnh xóa dữ liệu cũ.

Cache phản hồi Serper đặt tại `.cache/serper` ở thư mục dự án, tách khỏi cơ chế corpus đã bỏ. Cache này chỉ lưu kết quả tìm kiếm để tránh gọi lại cùng nội dung, không dùng để học từ khóa. Cache cũ không được chuyển sang nên lần tìm đầu sau cập nhật có thể cần gọi mạng.

## 2. Giao diện và cách dùng

1. Tải ảnh bìa và bấm **Phân tích ảnh**.
2. Xem văn bản OCR, tên sách dự đoán, tác giả và các cảnh báo nếu có.
3. Sửa tên sách/tác giả/ISBN khi bạn nhận ra OCR đọc sai.
4. Bấm **Tìm thông tin sách**.

Đã bỏ khỏi giao diện: quản lý corpus, số từ khóa TF-IDF, ô nhập truy vấn ưu tiên, thanh chọn số truy vấn tối đa và danh sách truy vấn đã dùng.

Các tùy chọn còn lại nằm trong **Cấu hình nâng cao**. Mặc định:

| Tùy chọn | Giá trị |
| --- | --- |
| OCR | 1 lượt màu |
| Cạnh ảnh OCR tối đa | 1400 pixel, không phóng to ảnh nhỏ |
| OCR bổ sung | Tắt; khi bật, tối đa 3 lượt có điều kiện |
| NER | Tắt |
| Ngưỡng tin cậy OCR | 0,60 |
| Số kết quả Google yêu cầu | 10 |
| Số yêu cầu Serper mỗi lần bấm tìm | Tối đa 1 |
| Cache tìm kiếm | Bật |

**Số kết quả Google** là số mục kết quả muốn lấy trong cùng một phản hồi. Nó không phải số lần tìm kiếm. Kết quả thực nhận có thể ít hơn số đã yêu cầu.

Khi cache có sẵn hoặc chưa đủ tên sách/ISBN, số lần gọi API là **0**. Khi xảy ra lỗi hoặc kết quả yếu, ứng dụng không tự đổi câu tìm kiếm và không tự retry. Timeout HTTP được đặt 15 giây; đây không phải cam kết toàn bộ ứng dụng hoàn tất trong 15 giây.

## 3. Cách chọn tên sách và cụm từ

### Ưu tiên bố cục trước TF-IDF

Luồng xử lý: đọc các vùng chữ và tọa độ → phân loại vai trò → ghép dòng thành các khối ứng viên → chấm điểm tên sách → chọn cụm từ → tạo một nội dung tìm kiếm nội bộ → xếp hạng phản hồi.

Thông tin nhà xuất bản, quảng bá, nhận xét dài, người dịch, cơ quan và đối tượng sử dụng được tách theo các quy tắc có sẵn. Các dòng còn lại được xét cùng vị trí, chiều cao chữ, độ chồng lấn ngang, khoảng cách và thứ tự đọc.

Điểm ứng viên tên sách dùng kích thước tương đối, sự liền mạch của khối, vị trí, độ tin cậy OCR và TF-IDF cục bộ. Thành phần TF-IDF có trọng số 0,10 trong công thức; nó không quyết định một từ có phải tên sách hay tác giả. Điểm này là heuristic, không phải xác suất nhận diện đúng.

### Bỏ corpus lưu trên đĩa, vẫn tính IDF cục bộ

Mỗi dòng OCR phù hợp trong ảnh hiện tại được xem là một tài liệu ngắn để tính IDF. Chỉ số tạm thời này không được tích lũy qua các ảnh.

```text
idf(t) = 1 + ln((1 + N) / (1 + df(t)))
tf(t, dòng) = 1 + ln(số lần xuất hiện của t trong dòng)
```

`N` là số dòng không rỗng được đưa vào phép tính; `df(t)` là số dòng có từ `t`. Hàm lấy trọng số TF × IDF lớn nhất theo dòng của mỗi từ, không chuẩn hóa L2 như mặc định của một số thư viện.

Nếu chỉ có một dòng, IDF của các từ đều bằng 1. Vì vậy cách này không có tri thức ngôn ngữ hay danh mục sách như một mô hình được huấn luyện. Nó chỉ là tín hiệu phụ rẻ và dễ kiểm soát. Xem công thức smoothing trong [tài liệu TfidfTransformer của scikit-learn](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfTransformer.html).

### Số cụm từ tự thay đổi

Các dòng ngắn, mảnh chữ và từ nối được ghép thành cụm có ngữ cảnh. Hệ thống giữ các cụm đạt khoảng 90% tổng trọng số cụm, rồi giữ lại thứ tự đọc. Tác giả hoặc ứng viên tác giả có bằng chứng bố cục có thể được thêm làm thông tin hỗ trợ. Đây là ngưỡng nội bộ; người dùng không có thanh chỉnh số lượng.

Câu tìm kiếm nội bộ dùng **tên sách đã chọn đầy đủ**, cộng thông tin tác giả phù hợp; không cắt tên sách theo số cụm đang hiển thị. Những từ như `qua`, `và`, `trên` vẫn được giữ trong tên tác phẩm. Nếu có ISBN hợp lệ, ISBN được ưu tiên làm điểm tựa tìm kiếm.

## 4. Xử lý ba trường hợp trong ảnh đã gửi

| Trường hợp | Hành vi mới trên dữ liệu kiểm thử |
| --- | --- |
| `HOANHTHAI` rất lớn, ba dòng tên sách nhỏ hơn phía dưới | Ưu tiên khối ba dòng; giữ `HOANHTHAI` là ứng viên tác giả chưa xác nhận. Giữ nguyên chuỗi OCR `tiếng th dài qua rằng kim tuác`. |
| `KawabataYasunari`, tên sách tách thành `rp`, `ròn`, `cánh`, `hc` | Giữ cả bốn mảnh khi cùng một khối hình học. Tách ranh giới CamelCase thành `Kawabata Yasunari` làm ứng viên tác giả, không tự sửa chữ trong tên sách. |
| Chỉ có `BLOOM COLLECTION` | Xem là tín hiệu bộ sưu tập chưa đủ xác định tác phẩm. Để trống tên sách và yêu cầu ảnh rõ hơn hoặc người dùng nhập tên/ISBN. |

Quy tắc dòng tác giả lớn dựa trên chữ dính, kiểu viết hoa/CamelCase và khối nhiều dòng bên dưới; không có danh sách tên tác phẩm/tác giả viết riêng để khớp những ví dụ này. Một tiêu đề thật rất lớn ở trên phụ đề vẫn có thể giống mẫu này, nên ứng viên phải được gắn cảnh báo.

`COLLECTION`/`SERIES` là tín hiệu cần dè dặt khi xuất hiện trong nhãn ngắn viết hoa. Một tác phẩm thực sự có tên tương tự có thể cần người dùng xác nhận và nhập lại tên. Hệ thống không khẳng định mọi chuỗi có từ “collection” đều không phải tên sách.

**Các kết quả trên xác nhận lựa chọn vùng chữ và phép ghép dòng. Chúng không xác nhận PaddleOCR đã đọc đúng chính tả hoặc Google chắc chắn trả đúng cuốn sách.**

## 5. Chữ có dấu và đối chiếu kết quả

OCR, tên sách, tác giả và nội dung hiển thị giữ nguyên dấu. Ngay trước khi gửi Serper, chỉ bản dùng để tìm kiếm được chuyển các chữ Latin có dấu sang không dấu, gồm `đ → d`, `Đ → D`. Giữ dấu gạch nối và dấu thuộc các hệ chữ khác.

Bỏ dấu không khôi phục ký tự bị thiếu: `rp` vẫn là `rp`. Khi OCR đọc sai quá nhiều, hãy sửa tên đã nhận diện hoặc thử ảnh rõ hơn. Bật OCR bổ sung hoặc tăng cạnh tối đa lên 1800 chỉ khi cần, vì chúng có thể tăng thời gian xử lý.

RapidFuzz xếp hạng các kết quả đã nhận. Bộ `metadata_verifier.py` tiếp tục đề xuất tên từ các tiêu đề trang trong chính phản hồi đó, không gọi mạng thêm và không ghi đè tên OCR. Đề xuất này cần đối chiếu nguồn; các tên miền khác nhau không đảm bảo nội dung độc lập.

## 6. Thời gian xử lý

Mô hình OCR được cache qua `st.cache_resource`. Kết quả phân tích ảnh được giữ trong `st.session_state`; sửa trường tên sách hoặc bấm tìm không chạy lại OCR. Thay ảnh hoặc chủ động bấm **Phân tích ảnh** sẽ tạo lần phân tích mới. Thay thông tin tên/tác giả/ISBN làm mất kết quả tìm cũ để tránh trình bày kết quả không khớp.

Bản này không thêm mô hình, LLM hay dịch vụ tìm kiếm khác. Chưa có benchmark thực tế trên máy Windows của bạn nên không đưa ra mức tăng tốc hoặc số giây dự kiến.

## 7. JSON chẩn đoán

Mở **Chi tiết nhận diện và thời gian** rồi bấm **Tải JSON chẩn đoán**. File chứa văn bản OCR, điểm tin cậy, tọa độ, metadata, ứng viên, cấu hình phân tích và thời gian từng phần. Nó giữ dữ liệu OCR ban đầu, không thay bằng tên người dùng đã chỉnh và không chứa khóa Serper.

Khi gặp một bìa khác bị sai, gửi ảnh gốc kèm JSON này sẽ giúp tái hiện chính xác hơn screenshot. Ảnh gốc cần để kiểm tra OCR; JSON cần để kiểm tra phần chọn tên/tác giả.

## 8. Chạy bằng dòng lệnh

```powershell
.\venv\Scripts\python.exe ocr_search.py "bia_sach.jpg" --google
.\venv\Scripts\python.exe ocr_search.py "bia_sach.jpg" --google --recovery --max-side 1800
.\venv\Scripts\python.exe ocr_search.py "bia_sach.jpg" --save-preview --output ocr_output
```

`--num-results` điều chỉnh số kết quả trong một yêu cầu. `--single-pass` ưu tiên một lượt OCR ngay cả khi đồng thời có `--recovery`. `--preprocess` vẫn là tên cũ của `--recovery`. `--ner` tùy chọn dùng Underthesea nếu môi trường có cài.

Các tham số corpus, top-k và max-queries cũ đã bị bỏ. Không ghép chúng vào lệnh mới. CLI lưu `ket_qua.txt`, `ket_qua.json`; ảnh đánh dấu chỉ lưu khi có `--save-preview`.

## 9. Kiểm thử và giới hạn

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

**56/56 bài kiểm thử đã đạt trong cùng một lần chạy**, không lỗi và không bỏ qua. Bộ kiểm thử gồm logic metadata, ghép dòng, xếp hạng, số lần gọi OCR/API giả lập, Unicode, cache và giao diện Streamlit bằng AppTest. Runtime kiểm thử: Python 3.12, Streamlit 1.68.0, RapidFuzz 3.14.7; môi trường OCR V2.5 của người dùng không được thay thế bởi các phiên bản này.

Xem `docs/VALIDATION_V2_5_2.md` và `docs/regression_outputs.json` để biết kết quả và nguồn fixture. Tọa độ hai bìa được ước lượng từ screenshot; ca bộ sưu tập là giả lập tối thiểu vì screenshot không có toàn bộ OCR/bìa. Không có cuộc gọi Serper thật hoặc chạy PaddleOCR thật trong lần kiểm chứng này.

## 10. Các module

| File | Vai trò |
| --- | --- |
| `app.py` | Giao diện và trạng thái phiên |
| `ocr_search.py` | CLI |
| `ocr_recovery.py` | OCR một lượt/bổ sung có điều kiện và gộp tọa độ |
| `layout_analyzer.py` | Dòng, hàng chữ và quan hệ hình học |
| `metadata_extractor.py` | Phân loại và chọn metadata |
| `keywords.py` | TF-IDF cục bộ, cụm từ tự động |
| `query_builder.py` | Tạo tối đa một nội dung tìm kiếm nội bộ |
| `serper_search.py` | Bỏ dấu, cache và một yêu cầu Serper |
| `result_ranker.py` | Chấm điểm kết quả |
| `metadata_verifier.py` | Gợi ý tên từ các kết quả đã có |

API mới dành cho code tích hợp: `extract_metadata(results, min_score=.6, image_size=None, use_ner=False)`, `metadata_keywords(metadata) -> list[str]`, `search_book(metadata, num=10, use_cache=True)`. Không truyền corpus, k hoặc ngân sách nhiều truy vấn. `build_queries()` còn là wrapper tương thích nhưng luôn trả danh sách có 0 hoặc 1 phần tử.
