"""Streamlit interface for OCR Book Search 2.5.4."""
import hashlib
import json
import tempfile
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit

import streamlit as st

from metadata_extractor import extract_metadata, isbn_valid, metadata_keywords
from metadata_verifier import suggest_metadata
from ocr_recovery import encode_preview, recognize_cover
from serper_search import search_book

APP_VERSION = "2.5.4"
st.set_page_config(page_title="Tìm sách từ ảnh bìa", page_icon="📚", layout="wide")


@st.cache_resource(show_spinner="Đang tải mô hình OCR...")
def load_ocr(lang):
    from paddleocr import PaddleOCR
    return PaddleOCR(
        lang=lang, use_doc_orientation_classify=False,
        use_doc_unwarping=False, use_textline_orientation=False,
        enable_mkldnn=False,
    )


with st.sidebar:
    st.header("OCR Book Search")
    st.caption(f"V{APP_VERSION} Fast")
    with st.expander("Cấu hình nâng cao"):
        lang = st.text_input("Ngôn ngữ OCR", "vi")
        recovery = st.checkbox("OCR bổ sung khi thiếu thông tin (tối đa 3 lượt)", False)
        use_ner = st.checkbox("Dùng NER nhận diện tác giả (chậm hơn)", False)
        max_side = st.select_slider(
            "Cạnh ảnh OCR tối đa (pixel)", [960, 1200, 1400, 1800, 2200], value=1400
        )
        min_score = st.slider("Ngưỡng tin cậy OCR", 0.0, 1.0, 0.6, 0.05)
        num = st.slider("Số kết quả Google", 3, 20, 10)
        use_cache = st.checkbox("Dùng cache tìm kiếm", True)

st.title("📚 Tìm sách từ ảnh bìa")
st.caption("Tải ảnh, kiểm tra thông tin nhận diện rồi tìm sách.")
uploaded = st.file_uploader("Tải ảnh bìa sách", type=["png", "jpg", "jpeg", "webp", "bmp"])
data = st.session_state.get("book_analysis")
payload = uploaded.getvalue() if uploaded is not None else None
fingerprint = hashlib.sha256(payload).hexdigest() if payload is not None else None
if data and (data.get("version") != APP_VERSION or (fingerprint and data["image_id"] != fingerprint)):
    st.session_state.pop("book_analysis", None)
    st.session_state.pop("book_search", None)
    data = None

if uploaded is not None and st.button("Phân tích ảnh", type="primary"):
    st.session_state.pop("book_analysis", None)
    st.session_state.pop("book_search", None)
    data = None
    config = dict(language=lang, recovery=recovery, use_ner=use_ner, max_side=max_side, min_score=min_score)
    click_started = perf_counter()
    progress = st.empty()
    progress.info("Đã nhận yêu cầu. Đang chuẩn bị mô hình OCR...")
    try:
        with tempfile.TemporaryDirectory(prefix="book_ocr_") as directory:
            path = Path(directory) / ("input" + Path(uploaded.name).suffix.lower())
            path.write_bytes(payload)
            with st.spinner("Đang nhận diện chữ..."):
                started = perf_counter()
                ocr = load_ocr(lang)
                timings = {"model_seconds": round(perf_counter() - started, 3)}
                progress.info("Đang nhận diện chữ trên ảnh...")
                results, img, ocr_warnings = recognize_cover(
                    ocr, path, recovery=recovery, min_score=min_score,
                    limit=max_side, stats=timings,
                )
            progress.info("Đang ghép tên sách và tạo ảnh xem trước...")
            started = perf_counter()
            metadata = extract_metadata(
                results, min_score=min_score,
                image_size=(img.shape[1], img.shape[0]), use_ner=use_ner,
            )
            timings["metadata_seconds"] = round(perf_counter() - started, 3)
            started = perf_counter()
            preview = encode_preview(img, results)
            timings["preview_seconds"] = round(perf_counter() - started, 3)
            timings["analysis_seconds"] = round(perf_counter() - click_started, 3)
            run_id = st.session_state.get("book_run", 0) + 1
            st.session_state["book_run"] = run_id
            data = dict(
                version=APP_VERSION, run_id=run_id, image_id=fingerprint,
                image_size=[int(img.shape[1]), int(img.shape[0])],
                results=results, metadata=metadata, timings=timings, config=config,
                warnings=ocr_warnings, preview=preview,
            )
            st.session_state["book_analysis"] = data
            progress.empty()
    except Exception as exc:
        progress.empty()
        st.error(f"Không phân tích được ảnh: {exc}")
        st.stop()

if data:
    raw = data["metadata"]
    timing = data["timings"]
    st.caption(f"Xử lý phía máy chủ: {timing.get('analysis_seconds', timing.get('seconds', 0))} giây | Model: {timing.get('model_seconds', 0)} giây | OCR: {timing.get('seconds', 0)} giây | Xem trước: {timing.get('preview_seconds', 0)} giây")
    run_id = data["run_id"]
    left, right = st.columns(2)
    left.image(data["preview"], caption="Các vùng chữ OCR nhận diện được", use_container_width=True)
    right.subheader("Chữ nhận diện được")
    right.dataframe([
        {"Văn bản": text, "Độ tin cậy OCR": f"{float(score):.1%}"}
        for result in data["results"]
        for text, score in zip(result.get("rec_texts", []), result.get("rec_scores", []))
    ], hide_index=True, use_container_width=True)
    for warning in data.get("warnings", []) + raw.get("warnings", []):
        right.warning(warning)

    st.subheader("Thông tin sách")
    title = st.text_input("Tên sách dự đoán (có thể sửa)", raw.get("title", ""), key=f"title_{run_id}").strip()
    author = st.text_input("Tác giả dự đoán (có thể sửa)", raw.get("author", ""), key=f"author_{run_id}").strip()
    if raw.get("author_candidate") and not author:
        st.caption(f"Ứng viên tên tác giả chưa xác nhận: {raw['author_candidate']}")
    isbn = st.text_input("ISBN (nếu có)", raw.get("isbn") or "", key=f"isbn_{run_id}")
    isbn = isbn.replace("-", "").replace(" ", "").upper()
    valid_isbn = isbn if isbn_valid(isbn) else None
    if isbn and valid_isbn is None:
        st.warning("ISBN không hợp lệ; hãy kiểm tra hoặc để trống.")

    title_changed = title != raw.get("title", "")
    author_changed = author != raw.get("author", "")
    effective = {
        **raw, "title": title, "author": author, "isbn": valid_isbn,
        "title_is_partial": not title_changed,
        "user_corrected": title_changed or author_changed,
        "can_search": bool(valid_isbn or (title and (raw.get("can_search", True) or title_changed))),
    }
    if title_changed:
        effective.update(title_fragments=[title], status="candidate", candidates=[], author_candidate="")
    if author_changed:
        effective.update(author_candidate="", author_evidence="user", author_confidence=1.0 if author else 0.0)
    keywords = metadata_keywords(effective)
    st.write("**Cụm từ tự chọn:** " + (" · ".join(keywords) if keywords else "Chưa đủ dữ liệu"))
    for field, label in (("subtitle", "Tên dịch / phụ đề"), ("institution", "Cơ quan trên bìa"), ("audience", "Đối tượng sử dụng")):
        if raw.get(field):
            st.write(f"**{label}:** {raw[field]}")

    signature = (data["image_id"], title, author, valid_isbn, effective.get("author_candidate", ""), num, use_cache)
    search_state = st.session_state.get("book_search")
    if search_state and search_state["signature"] != signature:
        st.session_state.pop("book_search", None)
        search_state = None
    if not effective["can_search"]:
        st.info("Chưa xác định được tên sách. Bạn có thể nhập tên hoặc tải lại ảnh có đủ bìa sách.")
    if st.button("🔍 Tìm thông tin sách", type="primary", disabled=not effective["can_search"]):
        st.session_state.pop("book_search", None)
        search_state = None
        try:
            with st.spinner("Đang tìm thông tin sách..."):
                started = perf_counter()
                results, _attempted = search_book(effective, num=num, use_cache=use_cache)
                suggestion = suggest_metadata(effective, results)
                search_state = dict(
                    signature=signature, results=results, suggestion=suggestion,
                    seconds=round(perf_counter() - started, 3),
                )
                st.session_state["book_search"] = search_state
        except Exception as exc:
            st.error(f"Không tìm kiếm được: {exc}")

    if search_state:
        st.caption(f"Tìm kiếm và đối chiếu: {search_state['seconds']} giây")
        suggestion = search_state.get("suggestion")
        if suggestion:
            st.subheader("Tên sách đề xuất từ kết quả Google")
            st.write(suggestion["title"])
            st.caption(f"Đề xuất dựa trên {suggestion['source_count']} tên miền; cần kiểm tra nguồn để xác nhận.")
            for source in suggestion["sources"]:
                if urlsplit(source["link"]).scheme in ("https", "http"):
                    st.write(source["link"])
        results = search_state["results"]
        if not results:
            st.info("Chưa tìm thấy kết quả. Hãy kiểm tra tên sách hoặc thử ảnh rõ hơn.")
        elif not results[0].get("strong_match"):
            st.caption("Các kết quả dưới đây là ứng viên, chưa xác thực đúng tác phẩm hoặc ấn bản.")
        for index, result in enumerate(results, 1):
            link = result.get("link") or ""
            heading = result.get("title") or "Kết quả tìm kiếm"
            if urlsplit(link).scheme in ("https", "http"):
                st.link_button(f"{index}. {heading}", link)
            else:
                st.write(f"{index}. {heading}")
            st.caption(f"Điểm tương đồng: {result.get('match_score', 0)}/100")
            st.write(result.get("snippet") or "")

    with st.expander("Chi tiết nhận diện và thời gian"):
        timing = data["timings"]
        st.caption(
            f"OCR: {timing.get('seconds', 0)} giây / {timing.get('ocr_calls', 0)} lượt | "
            f"Lấy model: {timing.get('model_seconds', 0)} giây | "
            f"Lọc thông tin: {timing.get('metadata_seconds', 0)} giây"
        )
        if st.checkbox("Hiện bảng chẩn đoán chi tiết", value=False):
            st.dataframe(raw.get("lines", []), use_container_width=True)
            st.dataframe(raw.get("candidates", []), use_container_width=True)
        diagnostic = {k: data[k] for k in ("version", "image_size", "results", "metadata", "timings", "config", "warnings")}
        diagnostic["keywords"] = metadata_keywords(raw)
        st.download_button(
            "Tải JSON chẩn đoán", json.dumps(diagnostic, ensure_ascii=False, indent=2),
            file_name="ocr_diagnostic.json", mime="application/json",
        )
