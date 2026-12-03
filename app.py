import base64
from io import BytesIO
from pathlib import Path

import streamlit as st
from openai import OpenAI

st.set_page_config(page_title="ANGEL — универсальный ИИ-помощник", page_icon="👼", layout="wide")

SYSTEM = """Ты — ANGEL, универсальный ИИ-помощник. Отвечай на русском, если пользователь не просит другой язык.
Будь доброжелательным, точным и практичным. Уточняй важные недостающие детали.
Помогай с текстами, документами, учебой, анализом файлов, изображениями, видео-сценариями,
идеями, программированием и исследованиями. Не утверждай, что создал/изменил файл или выполнил
действие, если этого не произошло. Отделяй проверенные факты от предположений.
Если пользователь прикрепил файлы, учитывай извлечённый из них текст и изображения.
"""

st.title("👼 ANGEL")
st.caption("Твой универсальный ИИ-помощник для идей, документов, учебы, изображений и кода")

with st.sidebar:
    st.header("Настройки")
    api_key = st.text_input("OpenAI API-ключ", type="password", help="Ключ хранится только в настройках этого приложения. Не отправляй его в чат.")
    model = st.text_input("Модель", value="gpt-4.1-mini")
    use_web = st.toggle("Поиск в интернете", value=False)
    st.caption("Использование OpenAI API может быть платным. Расходы зависят от модели и объёма запросов.")
    if st.button("Очистить диалог"):
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

uploads = st.file_uploader(
    "Прикрепи документы или изображения",
    type=["txt", "md", "pdf", "docx", "csv", "xlsx", "png", "jpg", "jpeg", "webp"],
    accept_multiple_files=True
)

def extract_file(upload):
    name = upload.name.lower()
    raw = upload.getvalue()
    if name.endswith((".txt", ".md", ".csv")):
        return raw.decode("utf-8", errors="replace")[:30000]
    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader
            reader = PdfReader(BytesIO(raw))
            return "\n".join(p.extract_text() or "" for p in reader.pages)[:30000]
        except Exception as e:
            return f"[Не удалось прочитать PDF: {e}]"
    if name.endswith(".docx"):
        try:
            from docx import Document
            doc = Document(BytesIO(raw))
            return "\n".join(p.text for p in doc.paragraphs)[:30000]
        except Exception as e:
            return f"[Не удалось прочитать DOCX: {e}]"
    if name.endswith(".xlsx"):
        try:
            from openpyxl import load_workbook
            wb = load_workbook(BytesIO(raw), data_only=True, read_only=True)
            out = []
            for ws in wb.worksheets:
                out.append(f"Лист: {ws.title}")
                for row in ws.iter_rows(values_only=True):
                    out.append(" | ".join("" if v is None else str(v) for v in row))
            return "\n".join(out)[:30000]
        except Exception as e:
            return f"[Не удалось прочитать XLSX: {e}]"
    return None

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

prompt = st.chat_input("Напиши ANGEL, что нужно сделать…")
if prompt:
    if not api_key:
        st.error("Добавь OpenAI API-ключ в боковой панели. Создать ключ можно на https://platform.openai.com/api-keys")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    file_context = []
    image_parts = []
    for up in uploads or []:
        text = extract_file(up)
        if text is not None:
            file_context.append(f"\n\n--- Файл: {up.name} ---\n{text}")
        elif up.type and up.type.startswith("image/"):
            encoded = base64.b64encode(up.getvalue()).decode("ascii")
            image_parts.append({
                "type": "input_image",
                "image_url": f"data:{up.type};base64,{encoded}"
            })

    user_text = prompt
    if file_context:
        user_text += "\n\nСодержимое прикреплённых файлов:\n" + "\n".join(file_context)
    content = [{"type": "input_text", "text": user_text}] + image_parts

    history = [{"role": "system", "content": SYSTEM}]
    for item in st.session_state.messages[:-1][-12:]:
        history.append({"role": item["role"], "content": item["content"]})
    history.append({"role": "user", "content": content})

    try:
        client = OpenAI(api_key=api_key)
        kwargs = {"model": model, "input": history}
        if use_web:
            kwargs["tools"] = [{"type": "web_search"}]
        with st.chat_message("assistant"):
            with st.spinner("ANGEL думает…"):
                response = client.responses.create(**kwargs)
                answer = response.output_text or "Не удалось получить текстовый ответ."
                st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
    except Exception as e:
        st.error(f"Ошибка API: {e}")
