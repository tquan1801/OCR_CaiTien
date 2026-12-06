# Tìm sách từ ảnh bìa: hướng dẫn cài đặt và sử dụng

Ứng dụng nhận diện chữ trên ảnh bìa sách tiếng Việt, rút ra từ khóa rồi tìm thông tin cuốn sách trên Google. Ứng dụng chạy ngay trên máy của bạn (Windows).

## 1. Yêu cầu

- Windows 10 hoặc 11, có kết nối mạng (Yêu cầu bộ nhớ 4GB trở lên).
- Khoảng 5 GB trống ổ đĩa và nên có RAM từ 8 GB.
- **Python 3.10 – 3.12**, tải tại https://www.python.org/downloads/. Khi cài nhớ **tick "Add Python to PATH"**. Không dùng Python 3.13 trở lên.

## 2. Cài đặt (chỉ làm một lần)

1. Tải mã nguồn từ GitHub: bấm **Code → Download ZIP**, rồi giải nén (hoặc dùng `git clone`).
   Nên giải nén vào thư mục có đường dẫn **ngắn và không có dấu** (ví dụ `D:\OCR`).
2. Trong File Explorer: copy `.env.example`, dán ra, đổi tên bản sao thành `.env`.
3. Bấm đúp file **`chay_app.bat`**.
4. Chờ trong lần chạy đầu tiên (khoảng 10 – 20 phút)
5. Khi cài xong, trình duyệt tự mở giao diện ứng dụng. Nếu không, mở thủ công địa chỉ `http://localhost:8501`.

## 3. Sử dụng hằng ngày

1. Bấm đúp **`chay_app.bat`**, trình duyệt tự mở ứng dụng (lần mở OCR đầu tiên sẽ chậm vì phải tải mô hình về máy).
2. Bấm **Browse files** và chọn ảnh bìa sách (png, jpg, jpeg, webp, bmp).
3. Bấm **Phân tích ảnh** và xem kết quả:
   - Ảnh có khung chữ: **xanh** là chữ được giữ lại, **đỏ** là chữ bị loại vì độ tin cậy thấp.
   - Bảng chữ nhận diện được kèm độ tin cậy, và từ khóa TF-IDF.
4. Chỉnh lại truy vấn nếu cần (ví dụ xóa từ bị đọc sai), rồi bấm **Tìm trên Google**.
5. Dùng xong thì đóng cửa sổ đen để tắt ứng dụng.

**Mẹo để kết quả tốt hơn**
- Dùng ảnh rõ nét, chụp thẳng, chữ không bị lóa.
- Kéo **Ngưỡng tin cậy OCR** lên khoảng 0.9 ở thanh bên để loại bớt chữ đọc sai.
- Thử bật hoặc tắt **Tiền xử lý ảnh** và so sánh kết quả.

## 4. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Báo chưa cài Python | Cài Python 3.10 – 3.12 và tick "Add Python to PATH", rồi chạy lại `chay_app.bat` |
| Cài thư viện lỗi giữa chừng | Kiểm tra mạng rồi chạy lại `chay_app.bat` |
| Cần cài lại từ đầu | Xóa thư mục `venv`, rồi chạy lại `chay_app.bat` |
| Báo thiếu `SERPER_API_KEY` | Chưa có file `.env`: chạy `copy .env.example .env` (xem mục 2, bước 2) |
| Tìm Google báo lỗi hoặc không ra kết quả | Key dùng chung có thể đã hết credit: dùng key riêng như mục 4 |
| Trình duyệt không tự mở | Mở thủ công địa chỉ `http://localhost:8501` |
| OCR đọc sai nhiều | Xem mục "Mẹo" ở trên hoặc chụp ảnh rõ hơn |
