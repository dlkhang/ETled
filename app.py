import gradio as gr
import gspread
import base64
import os

# ==================== CẤU HÌNH Google Sheet ====================
SPREADSHEET_URL = "https://docs.google.com/spreadsheets/d/19-LX3OTpHZaZGJpDFL82ca-HeIc7d4ioSgNy2LoD-Rc/edit?usp=sharing"
SHEET_NAME = "Sheet1"
BG_IMAGE_PATH = "background.png"
CREDENTIALS_PATH = "credentials.json"
# ===============================================================

# Hàm đọc ảnh nền local sang base64
def get_base64_image(image_path):
    if os.path.exists(image_path):
        with open(image_path, "rb") as img_file:
            encoded_string = base64.b64encode(img_file.read()).decode('utf-8')
            ext = image_path.split('.')[-1].lower()
            mime_type = "image/png" if ext == "png" else "image/jpeg"
            return f"data:{mime_type};base64,{encoded_string}"
    return ""

bg_base64 = get_base64_image(BG_IMAGE_PATH)

# CSS giao diện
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

# JS cho phím tắt toàn màn hình (phím F)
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

# Đọc câu hỏi được tích hiển thị từ Google Sheet
def fetch_active_question():
    try:
        if not os.path.exists(CREDENTIALS_PATH):
            return "⚠️ Không tìm thấy file credentials.json!"

        gc = gspread.service_account(filename=CREDENTIALS_PATH)
        sh = gc.open_by_url(SPREADSHEET_URL)
        worksheet = sh.worksheet(SHEET_NAME)
        all_values = worksheet.get_all_values()

        if len(all_values) > 1:
            for row in all_values[1:]:
                if len(row) >= 3 and row[1].strip() != '':
                    status = str(row[2]).strip().lower()
                    if status in ['1', 'true', 'x', 'yes', 'hiển thị']:
                        return format_question(str(row[1]).strip())
                        
        return "⚠️ Chưa có câu hỏi nào được chọn hiển thị trên Trang tính!"
    except Exception as e:
        print(f"Lỗi: {e}")
        return "⚠️ Lỗi kết nối Google Sheet!"

# Tạo ứng dụng Gradio
with gr.Blocks(title="Full Screen Presenter") as demo:
    with gr.Column(elem_id="stage-container"):
        with gr.Column(elem_id="question-card"):
            q_display = gr.Markdown(elem_id="question-text")

    # Load dữ liệu lần đầu
    demo.load(fn=fetch_active_question, outputs=[q_display], show_progress="hidden")

    # Cấu hình quét tự động mỗi 1.5 giây
    timer = gr.Timer(1.5)
    timer.tick(fn=fetch_active_question, outputs=[q_display], show_progress="hidden")

if __name__ == "__main__":
    demo.launch(css=custom_css, js=custom_js)