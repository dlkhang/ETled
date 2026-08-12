import gradio as gr
import pandas as pd
import base64
import os
import json
import time
import gspread
from google.oauth2.service_account import Credentials

# ==================== CẤU HÌNH LINK SHEET & ẢNH ====================
SPREADSHEET_URL = "https://docs.google.com/spreadsheets/d/19-LX3OTpHZaZGJpDFL82ca-HeIc7d4ioSgNy2LoD-Rc/edit?usp=sharing"
SHEET_NAME = "Sheet1"

BG_IMAGE_PATH = "background.png"
JSON_KEY_PATH = "credentials.json"

# GLOBAL CACHE DÙNG ĐỂ CHỐNG Quota Exceeded (429)
CACHE_QUESTION = "⚠️ Đang tải dữ liệu câu hỏi..."
LAST_FETCH_TIME = 0
CACHE_TTL = 3.0  # Đọc Google Sheet tối đa 1 lần mỗi 3 giây
GSPREAD_CLIENT = None
# ===================================================================

def init_gspread():
    global GSPREAD_CLIENT
    if GSPREAD_CLIENT is not None:
        return GSPREAD_CLIENT
    try:
        if not os.path.exists(JSON_KEY_PATH):
            print(f"⚠️ Chưa tìm thấy file {JSON_KEY_PATH}!")
            return None
        scopes = [
            'https://www.googleapis.com/auth/spreadsheets',
            'https://www.googleapis.com/auth/drive'
        ]
        creds = Credentials.from_service_account_file(JSON_KEY_PATH, scopes=scopes)
        GSPREAD_CLIENT = gspread.authorize(creds)
        return GSPREAD_CLIENT
    except Exception as e:
        print(f"Lỗi khởi tạo Service Account: {e}")
        return None

def get_base64_image(image_path):
    if os.path.exists(image_path):
        with open(image_path, "rb") as img_file:
            encoded_string = base64.b64encode(img_file.read()).decode('utf-8')
            ext = image_path.split('.')[-1].lower()
            mime_type = "image/png" if ext == "png" else "image/jpeg"
            return f"data:{mime_type};base64,{encoded_string}"
    return ""

bg_base64 = get_base64_image(BG_IMAGE_PATH)

# ==================== CSS CĂN CHỈNH 1 CÂU HỎI TRÌNH CHIẾU ====================
custom_css = f"""
html, body, .gradio-container {{
    width: 100vw !important;
    height: 100vh !important;
    max-width: 100vw !important;
    margin: 0 !important;
    padding: 0 !important;
    background-image: url('{bg_base64}') !important;
    background-size: cover !important;
    background-position: center !important;
    background-repeat: no-repeat !important;
    overflow: hidden !important;
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif !important;
}}

footer, header, .svelte-1517215, .toast-container, .loading, .pending, .progress-text {{
    display: none !important;
    visibility: hidden !important;
    opacity: 0 !important;
}}

#stage-container {{
    width: 100vw !important;
    height: 100vh !important;
    position: fixed !important;
    top: 0 !important;
    left: 0 !important;
    padding: 0 !important;
    margin: 0 !important;
}}

#question-card {{
    background: transparent !important;
    backdrop-filter: none !important;
    border: none !important;
    box-shadow: none !important;
    position: absolute !important;
    top: 10% !important;
    left: 50% !important;
    transform: translateX(-50%) !important;
    width: 86vw !important;
    max-width: 1600px;
    padding: 0 !important;
}}

#question-text p {{
    font-size: 3.2rem !important;
    font-weight: 600 !important;
    color: #ffffff !important;
    line-height: 1.45 !important;
    letter-spacing: 0.5px !important;
    text-align: justify !important;
    text-justify: inter-word !important;
    text-shadow: 2px 2px 6px rgba(0, 0, 0, 0.5) !important;
    margin: 0 !important;
}}
"""

custom_js = """
function initShortcuts() {
    document.addEventListener('keydown', function(e) {
        if (e.key === 'f' || e.key === 'F') {
            if (!document.fullscreenElement) {
                document.documentElement.requestFullscreen();
            } else {
                document.exitFullscreen();
            }
        }
    });
}
"""

def format_question(text):
    return f"Câu hỏi: {text}"

# LẤY DỮ LIỆU CÂU HỎI ĐƯỢC CHỌN VỚI CACHE VÀ RETRY
def fetch_active_question():
    global CACHE_QUESTION, LAST_FETCH_TIME, GSPREAD_CLIENT

    current_time = time.time()

    # BƯỚC 1: Nếu thời gian giữa các lần quét < CACHE_TTL (3s), trả về Cache
    if CACHE_QUESTION and (current_time - LAST_FETCH_TIME < CACHE_TTL):
        return CACHE_QUESTION

    # BƯỚC 2: Thử kết nối và lọc câu hỏi có tích hiển thị ở Cột C
    retries = 3
    for attempt in range(retries):
        try:
            client = init_gspread()
            if not client:
                break

            sh = client.open_by_url(SPREADSHEET_URL)
            worksheet = sh.worksheet(SHEET_NAME)
            all_values = worksheet.get_all_values()

            if len(all_values) > 1:
                active_q = "⚠️ Chưa có câu hỏi nào được chọn hiển thị trên Trang tính!"
                for row in all_values[1:]:
                    if len(row) >= 3 and str(row[1]).strip() != '':
                        status = str(row[2]).strip().lower()
                        if status in ['1', 'true', 'x', 'yes', 'hiển thị']:
                            active_q = format_question(str(row[1]).strip())
                            break
                
                CACHE_QUESTION = active_q
                LAST_FETCH_TIME = current_time
                return CACHE_QUESTION
            break
        except Exception as e:
            print(f"Lần thử {attempt + 1}/{retries} thất bại: {e}")
            GSPREAD_CLIENT = None
            time.sleep(0.5)

    # BƯỚC 3: Nếu lỗi kết nối hoàn toàn, dùng lại kết quả Cache cũ
    return CACHE_QUESTION

# DỰNG GIAO DIỆN GRADIO
with gr.Blocks(title="Full Screen Presenter") as demo:
    with gr.Column(elem_id="stage-container"):
        with gr.Column(elem_id="question-card"):
            q_display = gr.Markdown(elem_id="question-text")

    # Load dữ liệu đầu tiên
    demo.load(fn=fetch_active_question, outputs=[q_display], show_progress="hidden")

    # Quét tự động
    timer = gr.Timer(1.5)
    timer.tick(fn=fetch_active_question, outputs=[q_display], show_progress="hidden")

if __name__ == "__main__":
    # Đọc Port động do Render cấp phát để sửa lỗi "No open ports detected"
    port = int(os.environ.get("PORT", 7860))
    demo.launch(
        server_name="0.0.0.0",
        server_port=port,
        css=custom_css,
        js=custom_js
    )
