"""Giao diện web: tìm sách từ ảnh bìa. Chạy: streamlit run app.py"""
import tempfile
import shutil
from time import perf_counter
from pathlib import Path

import cv2
import numpy as np
import streamlit as st
from paddleocr import PaddleOCR

from keywords import load_corpus, save_corpus
from ocr_recovery import recognize_cover, draw_result
from serper_search import search_book
from metadata_extractor import extract_metadata, metadata_keywords
from query_builder import build_queries
from metadata_verifier import suggest_metadata

st.set_page_config(page_title="Tìm sách từ ảnh bìa", page_icon="📚", layout="wide")


@st.cache_resource(show_spinner="Đang tải mô hình OCR...")
def load_ocr(lang):
    return PaddleOCR(lang=lang, use_doc_orientation_classify=False,
                     use_doc_unwarping=False, use_textline_orientation=False,
                     enable_mkldnn=False)


# ---------- Thanh bên: cấu hình ----------
with st.sidebar:
    st.header("Cấu hình")
    lang = st.text_input("Ngôn ngữ OCR", "vi")
    recovery = st.checkbox("OCR bổ sung khi thiếu thông tin (tối đa 3 lượt)", False)
    use_ner = st.checkbox("Dùng NER nhận diện tác giả (chậm hơn)", False)
    max_side = st.select_slider("Cạnh ảnh OCR tối đa (pixel)", options=[960, 1200, 1400, 1800, 2200], value=1400)
    top_k = st.slider("Số từ khóa TF-IDF", 2, 4, 3)
    min_score = st.slider("Ngưỡng tin cậy OCR", 0.0, 1.0, 0.6, 0.05)
    num = st.slider("Số kết quả Google", 3, 20, 10)
    use_cache = st.checkbox("Dùng cache Serper (tiết kiệm credit)", True)
    st.caption(f"Corpus hiện có {len(load_corpus())} tài liệu")

st.title("📚 Tìm sách từ ảnh bìa")
uploaded = st.file_uploader("Tải ảnh bìa sách", type=["png", "jpg", "jpeg", "webp", "bmp"])

if uploaded and st.button("Phân tích ảnh", type="primary"):
    tmp = Path(tempfile.mkdtemp())
    path = tmp / ("input" + Path(uploaded.name).suffix)
    path.write_bytes(uploaded.getvalue())
    try:
        with st.spinner("Đang nhận diện chữ..."):
            t0 = perf_counter()
            ocr = load_ocr(lang)
            timings = {"model_seconds": round(perf_counter()-t0, 3)}
            corpus = load_corpus()
            results, img, warnings = recognize_cover(ocr, path, recovery, min_score, limit=max_side, corpus=corpus, stats=timings)
            for warning in warnings: st.warning(warning)
    except Exception as e:
        shutil.rmtree(tmp, ignore_errors=True)
        st.error(f"Lỗi OCR: {e}")
        st.stop()
    lines = [{"Văn bản": t, "Độ tin cậy": f"{float(s):.1%}"}
             for r in results for t, s in zip(r.get("rec_texts", []), r.get("rec_scores", []))]
    t0 = perf_counter()
    metadata = extract_metadata(results, corpus, min_score, (img.shape[1], img.shape[0]), use_ner=use_ner)
    keywords, doc = metadata_keywords(metadata, corpus, top_k)
    timings["metadata_seconds"] = round(perf_counter()-t0, 3)
    preview = draw_result(img, results)
    scale = min(1, 1100/max(preview.shape[:2]))
    if scale < 1:
        preview = cv2.resize(preview, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    st.session_state.update(
        run=st.session_state.get("run", 0) + 1, lines=lines, keywords=keywords, doc=doc,
        metadata=metadata, attempted=[], timings=timings, search_seconds=None,
        boxed=cv2.cvtColor(preview, cv2.COLOR_BGR2RGB), google=None)
    shutil.rmtree(tmp, ignore_errors=True)

if "run" in st.session_state:
    ss = st.session_state
    timing = ss.timings
    st.caption(f"OCR: {timing['seconds']} giây / {timing['ocr_calls']} lượt | Lấy model: {timing['model_seconds']} giây | Lọc metadata: {timing['metadata_seconds']} giây")
    with st.expander("Thời gian từng lượt OCR"):
        st.dataframe(timing["passes"])
    left, right = st.columns(2)
    left.image(ss.boxed, caption="Xanh: vùng OCR được giữ sau khi hợp nhất", use_container_width=True)
    right.subheader("Chữ nhận diện được")
    right.dataframe(ss.lines, use_container_width=True, hide_index=True)
    right.write("**Từ khóa (TF-IDF):** " + (", ".join(ss.keywords) or "không có"))

    st.subheader("Tìm trên Google")
    st.caption("Tên sách là ứng viên OCR, có thể thiếu chữ. Nếu thiếu tác giả, hệ thống không tự đoán.")
    title = st.text_input("Tên sách dự đoán", ss.metadata['title'], key=f"t{ss.run}")
    author = st.text_input("Tác giả dự đoán", ss.metadata['author'], key=f"a{ss.run}")
    for field, label in (("subtitle", "Tên dịch / phụ đề"), ("institution", "Cơ quan trên bìa"), ("audience", "Đối tượng sử dụng")):
        if ss.metadata.get(field):
            st.write(f"**{label}:** {ss.metadata[field]}")
    isbn = st.text_input("ISBN", ss.metadata['isbn'] or '', key=f"i{ss.run}")
    from metadata_extractor import isbn_valid
    isbn = isbn.replace('-', '').replace(' ', '').upper()
    if isbn and not isbn_valid(isbn):
        st.warning("ISBN không hợp lệ; sẽ không dùng để tìm kiếm.")
    metadata = {**ss.metadata, 'title': title.strip(), 'author': author.strip(), 'isbn': isbn if isbn_valid(isbn) else None, 'title_is_partial': title.strip() == ss.metadata['title']}
    queries = build_queries(metadata, ss.keywords)
    query = st.text_input("Truy vấn ưu tiên (có thể chỉnh)", queries[0] if queries else '', key=f"q{ss.run}:{title}:{author}:{isbn}")
    with st.expander("Chi tiết phân loại OCR và ứng viên tên sách"):
        st.dataframe(ss.metadata['lines'])
        st.dataframe(ss.metadata['candidates'])
    max_queries = st.slider("Số truy vấn tối đa", 1, 5, 1)
    c1, c2 = st.columns(2)
    signature = (title, author, isbn, query, max_queries, num)
    if ss.get("search_signature") != signature:
        ss.google = None
    if c1.button("🔍 Tìm trên Google"):
        ss.google = None
        ss.search_signature = signature
        try:
            with st.spinner("Đang tìm..."):
                t0 = perf_counter()
                ss.google, ss.attempted = search_book(metadata, ([query.strip()] if query.strip() else []) + queries, num=num, use_cache=use_cache, max_queries=max_queries)
                ss.suggestion = suggest_metadata(metadata, ss.google)
                ss.search_seconds = round(perf_counter()-t0, 3)
        except Exception as e:
            st.error(f"Lỗi Serper: {e}")
    if c2.button("➕ Thêm vào corpus", disabled=not ss.doc):
        corpus = load_corpus()
        if ss.doc in corpus:
            st.info("Tài liệu này đã có trong corpus.")
        else:
            save_corpus(corpus + [ss.doc])
            st.success("Đã thêm vào corpus.")

    if ss.google is not None:
        st.caption(f"Tìm kiếm và xếp hạng: {ss.search_seconds} giây")
        st.write("Truy vấn đã dùng:", ss.attempted)
        suggestion = ss.get("suggestion")
        if suggestion:
            st.subheader("Tên sách đề xuất từ kết quả Google")
            st.write(suggestion["title"])
            st.caption(f"Độ tương đồng tên: {suggestion['title_match']}/100 | {suggestion['source_count']} tên miền. Đây là gợi ý, chưa xác thực; không tự ghi đè OCR.")
            for source in suggestion["sources"]:
                st.write(source["link"])
        if ss.google and not ss.google[0]["strong_match"]:
            st.warning("Chưa có kết quả khớp mạnh cả tên và tác giả/ISBN. Hãy kiểm tra lại.")
        if not ss.google:
            st.warning("Google không trả về kết quả nào.")
        for r in ss.google:
            st.markdown(f"**[{r['title']}]({r['link']})** — điểm khớp {r['match_score']}/100  \n{r.get('snippet') or ''}")
