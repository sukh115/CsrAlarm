import os
import time
import threading
import json
import base64
import ctypes
import tkinter as tk
import webbrowser 
import customtkinter as ctk
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning) # 🛑 SSL 잔소리 영구 음소거
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, NoSuchFrameException, TimeoutException
from webdriver_manager.chrome import ChromeDriverManager
from win10toast_click import ToastNotifier # 🛑 신규 알림 엔진 탑재
import pystray
from PIL import Image, ImageDraw 
from datetime import datetime
import pandas as pd

os.environ['WDM_SSL_VERIFY'] = '0'

# ==========================================
# 🛑 1. 설정 및 환경 변수 영역
# ==========================================
LOGO_PATH = r"C:\Users\seokhyeon\Desktop\업무\logo_v6.ico"
EXCEL_FILE = r"C:\Users\seokhyeon\Desktop\업무\WINS_CSR_Log.xlsx"
CONFIG_FILE = r"C:\Users\seokhyeon\Desktop\업무\config.json"

LOGIN_URL = "https://itms.singlex.com"
ALL_CSR_URL = "https://itms.singlex.com/nav_to.do?uri=%2Fsc_req_item_list.do%3Fsysparm_query%3Dactive%3Dtrue%5Ebusiness_service%3D3b8ca659db98601064c4de4dd3961920%26sysparm_view%26sysparm_clear_stack%3Dtrue%26sysparm_first_row%3D1"
MY_CSR_URL = "https://itms.singlex.com/nav_to.do?uri=%2Fsc_req_item_list.do%3Fsysparm_query%3Dactive%3Dtrue%5Ebusiness_service%3D3b8ca659db98601064c4de4dd3961920%5Eassigned_to%3D60a1c38e47f87a54e407eae8736d432e%26sysparm_view%26sysparm_clear_stack%3Dtrue%26sysparm_first_row%3D1"

KEYWORD_RED = ["오류", "장애", "긴급", "에러", "누락", "조치"]
KEYWORD_BLUE = ["권한", "현장", "출고", "내역", "실적", "자료", "명세서", "품목", "BOM", "모형", "공지", "간접분", "특판", "발주", "ID", "매출", "변경"]

COL_RITM = 3
COL_TITLE = 5
COL_TYPE = 9
COL_STATUS = 12
COL_DUE_DATE = 13
COL_ASSIGNEE = 15

ctk.set_appearance_mode("dark")

# ==========================================
# 🛑 2. 보안 유틸리티
# ==========================================
def encode_pw(pw):
    return base64.b64encode(pw.encode('utf-8')).decode('utf-8')

def decode_pw(encoded_pw):
    return base64.b64decode(encoded_pw.encode('utf-8')).decode('utf-8')

# ==========================================
# 🛑 3. 메인 애플리케이션 클래스
# ==========================================
class CSRWidget(ctk.CTk):
    def __init__(self):
        super().__init__()

        try:
            myappid = 'mycompany.wins.csr.v1.0' 
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
            
            self.iconbitmap(LOGO_PATH)
        except Exception as e:
            pass
        
        self.title("WINS CSR 비서 V1.0")
        self.geometry("420x620") 
        self.configure(fg_color="#121212")
        self.protocol('WM_DELETE_WINDOW', self.hide_window)
        
        self.driver = None
        self.is_monitoring = False
        self.force_refresh = False
        self.wait_time = 300
        self.time_passed = 0
        
        self.current_id = ""
        self.current_pw = ""
        
        self.csr_db = {}
        self.load_excel_to_db()

        self.login_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.tray_icon = None 
        self.toaster = ToastNotifier()
        
        self.setup_login_ui()
        self.setup_main_ui()

        self.check_auto_login()

    # === 로그인 UI 및 로직 ===
    def setup_login_ui(self):
        card = ctk.CTkFrame(self.login_frame, fg_color="#1E1E1E", corner_radius=15)
        card.pack(pady=80, padx=40, fill="both", expand=True)

        title = ctk.CTkLabel(card, text="🛡️ WINS 로그인", font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"), text_color="#FFFFFF")
        title.pack(pady=(40, 30))

        self.entry_id = ctk.CTkEntry(card, placeholder_text="사번 (ID)", height=45, font=ctk.CTkFont(family="맑은 고딕", size=14))
        self.entry_id.pack(pady=(0, 15), padx=30, fill="x")

        self.entry_pw = ctk.CTkEntry(card, placeholder_text="비밀번호 (Password)", show="*", height=45, font=ctk.CTkFont(family="맑은 고딕", size=14))
        self.entry_pw.pack(pady=(0, 15), padx=30, fill="x")
        self.entry_pw.bind("<Return>", lambda event: self.process_login()) 

        self.chk_auto_login_var = ctk.BooleanVar(value=False)
        chk_auto = ctk.CTkCheckBox(card, text="자동 로그인", variable=self.chk_auto_login_var, font=ctk.CTkFont(family="맑은 고딕", size=12))
        chk_auto.pack(pady=(0, 20), padx=30, anchor="w")

        btn_login = ctk.CTkButton(card, text="로그인", height=45, fg_color="#5C52E5", hover_color="#4A41B8", font=ctk.CTkFont(family="맑은 고딕", size=15, weight="bold"), command=self.process_login)
        btn_login.pack(pady=(0, 30), padx=30, fill="x")

    def check_auto_login(self):
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r") as f:
                    data = json.load(f)
                    if data.get("auto_login"):
                        self.current_id = data["id"]
                        self.current_pw = decode_pw(data["pw"])
                        self.switch_to_main()
                        self.after(500, self.start_monitoring_thread) 
                        return
            except:
                pass
        self.login_frame.pack(fill="both", expand=True)

    def process_login(self):
        user_id = self.entry_id.get().strip()
        user_pw = self.entry_pw.get().strip()

        if not user_id or not user_pw:
            self.send_notification("입력 오류", "아이디와 비밀번호를 모두 입력해주세요.")
            return

        self.current_id = user_id
        self.current_pw = user_pw

        if self.chk_auto_login_var.get():
            data = {"id": user_id, "pw": encode_pw(user_pw), "auto_login": True}
            try:
                with open(CONFIG_FILE, "w") as f:
                    json.dump(data, f)
            except:
                pass

        self.switch_to_main()

    def process_logout(self):
        self.reset_monitoring_state() 
        self.current_id = ""
        self.current_pw = ""
        self.entry_pw.delete(0, 'end')
        self.chk_auto_login_var.set(False)
        if os.path.exists(CONFIG_FILE): os.remove(CONFIG_FILE) 
        self.main_frame.pack_forget()
        self.login_frame.pack(fill="both", expand=True)
        self.log_message("로그아웃 되었습니다.", "white_text")

    def switch_to_main(self):
        self.login_frame.pack_forget()
        self.main_frame.pack(fill="both", expand=True)
        self.status_label.configure(text=f"👤 {self.current_id} 님 환영합니다.", text_color="#8A8A8E")

    # === 메인 대시보드 UI ===
    def setup_main_ui(self):
        self.header_card = ctk.CTkFrame(self.main_frame, fg_color="#1E1E1E", corner_radius=15)
        self.header_card.pack(pady=(15, 10), padx=15, fill="x")

        header_top_frame = ctk.CTkFrame(self.header_card, fg_color="transparent")
        header_top_frame.pack(fill="x", padx=15, pady=(15, 0))
        
        btn_logout = ctk.CTkButton(header_top_frame, text="로그아웃", width=60, height=25, fg_color="#D32F2F", hover_color="#B71C1C", font=ctk.CTkFont(family="맑은 고딕", size=11), command=self.process_logout)
        btn_logout.pack(side="right")

        self.title_label = ctk.CTkLabel(header_top_frame, text="WINS Monitor", font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"), text_color="#FFFFFF")
        self.title_label.pack(side="left", expand=True, padx=(60, 0))

        self.status_label = ctk.CTkLabel(self.header_card, text="● 대기 중", font=ctk.CTkFont(family="맑은 고딕", size=12), text_color="#8A8A8E")
        self.status_label.pack(pady=(10, 15))

        self.control_card = ctk.CTkFrame(self.main_frame, fg_color="#1E1E1E", corner_radius=15)
        self.control_card.pack(pady=0, padx=15, fill="x")

        chk_frame = ctk.CTkFrame(self.control_card, fg_color="transparent")
        chk_frame.pack(pady=(15, 0), padx=15, fill="x")

        self.headless_var = ctk.BooleanVar(value=True)
        self.chk_headless = ctk.CTkCheckBox(chk_frame, text="브라우저 숨기기", variable=self.headless_var, font=ctk.CTkFont(family="맑은 고딕", size=12), fg_color="#5C52E5")
        self.chk_headless.pack(side="left", padx=(0, 20))

        self.topmost_var = ctk.BooleanVar(value=False)
        self.chk_topmost = ctk.CTkCheckBox(chk_frame, text="창 항상 위로", variable=self.topmost_var, font=ctk.CTkFont(family="맑은 고딕", size=12), fg_color="#5C52E5", command=self.toggle_topmost)
        self.chk_topmost.pack(side="left")

        btn_frame = ctk.CTkFrame(self.control_card, fg_color="transparent")
        btn_frame.pack(fill="x", pady=10)

        self.btn_start = ctk.CTkButton(btn_frame, text="▶ 시작", fg_color="#5C52E5", hover_color="#4A41B8", corner_radius=8, font=ctk.CTkFont(family="맑은 고딕", size=13, weight="bold"), command=self.start_monitoring_thread)
        self.btn_start.pack(side="left", expand=True, fill="x", padx=(15, 2))

        self.btn_stop = ctk.CTkButton(btn_frame, text="⏹ 중지", fg_color="#333333", text_color="#888888", corner_radius=8, font=ctk.CTkFont(family="맑은 고딕", size=13, weight="bold"), command=self.reset_monitoring_state, state="disabled")
        self.btn_stop.pack(side="left", expand=True, fill="x", padx=(2, 2))

        self.btn_refresh = ctk.CTkButton(btn_frame, text="🔄 스캔", fg_color="#333333", hover_color="#444444", text_color="#EBEBF5", corner_radius=8, font=ctk.CTkFont(family="맑은 고딕", size=13), command=self.trigger_refresh, state="disabled")
        self.btn_refresh.pack(side="right", expand=True, fill="x", padx=(2, 15))

        self.log_card = ctk.CTkFrame(self.main_frame, fg_color="#1E1E1E", corner_radius=15)
        self.log_card.pack(pady=10, padx=15, fill="both", expand=True)

        self.log_area = ctk.CTkTextbox(self.log_card, fg_color="transparent", font=ctk.CTkFont(family="맑은 고딕", size=12), wrap="word")
        self.log_area.pack(pady=10, padx=10, fill="both", expand=True)
        
        self.log_area.tag_config("red_text", foreground="#FF6B6B")
        self.log_area.tag_config("blue_text", foreground="#4DA8DA")
        self.log_area.tag_config("white_text", foreground="#A1A1AA")
        self.log_area.tag_config("green_text", foreground="#3FB950")
        self.log_area.tag_config("yellow_text", foreground="#F5A623")
        
        self.log_area.insert("0.0", f"시스템 준비 완료. (기존 데이터 {len(self.csr_db)}건 로딩됨)\n시작 버튼을 눌러주세요.", "white_text")
        self.log_area.configure(state="disabled")

        self.log_menu = tk.Menu(self, tearoff=0, font=("맑은 고딕", 10))
        self.log_menu.add_command(label="🧹 로그 화면 지우기", command=self.clear_log)
        self.log_area.bind("<Button-3>", self.show_context_menu)

        action_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        action_frame.pack(pady=(0, 15), padx=15, fill="x")

        self.btn_open_excel = ctk.CTkButton(action_frame, text="📊 누적 엑셀 열기", fg_color="#107C41", hover_color="#0B5A2F", text_color="#FFFFFF", corner_radius=10, height=40, font=ctk.CTkFont(family="맑은 고딕", size=13, weight="bold"), command=self.open_excel)
        self.btn_open_excel.pack(side="left", expand=True, fill="x", padx=(0, 5))

        self.btn_my_csr = ctk.CTkButton(action_frame, text="내 업무 (진행) →", fg_color="#0078D4", hover_color="#0067B8", text_color="#FFFFFF", corner_radius=10, height=40, font=ctk.CTkFont(family="맑은 고딕", size=13, weight="bold"), command=self.open_my_csr, state="disabled")
        self.btn_my_csr.pack(side="right", expand=True, fill="x", padx=(5, 0))

    def toggle_topmost(self):
        is_topmost = self.topmost_var.get()
        self.attributes('-topmost', is_topmost)

    def show_context_menu(self, event):
        self.log_menu.tk_popup(event.x_root, event.y_root)

    def clear_log(self):
        self.log_area.configure(state="normal")
        self.log_area.delete("0.0", "end")
        self.log_area.insert("0.0", f"[{datetime.now().strftime('%H:%M:%S')}] 🧹 로그 화면이 깔끔하게 정리되었습니다.", "green_text")
        self.log_area.configure(state="disabled")

    # 알림 발송 및 클릭 감지 통합 함수
    def send_notification(self, title, message):
        icon = LOGO_PATH if os.path.exists(LOGO_PATH) else None
        try:
            self.toaster.show_toast(
                title, 
                message, 
                icon_path=icon, 
                duration=7, 
                threaded=True, 
                callback_on_click=self.show_window 
            )
        except Exception as e:
            pass

    def log_message(self, msg, tag="white_text", link_url=None):
        self.log_area.configure(state="normal")
        self.log_area.insert("end", f"\n{msg}", tag)
        
        if link_url:
            link_tag = f"link_{int(time.time() * 1000)}"
            self.log_area.insert("end", "   🔗 [바로가기]", link_tag)
            self.log_area.tag_config(link_tag, foreground="#58A6FF", underline=True)
            self.log_area.tag_bind(link_tag, "<Button-1>", lambda e, url=link_url: webbrowser.open(url))
            self.log_area.tag_bind(link_tag, "<Enter>", lambda e: self.log_area.configure(cursor="hand2"))
            self.log_area.tag_bind(link_tag, "<Leave>", lambda e: self.log_area.configure(cursor="arrow"))

        self.log_area.see("end")
        self.log_area.configure(state="disabled")

    # === 고스트 방지 & 팝업 애니메이션 엔진 ===
    def create_tray_image(self):
        try:
            if os.path.exists(LOGO_PATH): return Image.open(LOGO_PATH)
            else: raise FileNotFoundError
        except Exception:
            img = Image.new('RGB', (64, 64), color=(92, 82, 229))
            d = ImageDraw.Draw(img)
            d.rectangle([10, 10, 54, 54], fill=(255, 255, 255))
            return img

    def hide_window(self):
        self.withdraw()
        self.send_notification("WINS 알리미", "트레이 아이콘으로 숨김 전환되었습니다. 클릭 시 다시 열립니다.")
        
        if self.tray_icon is not None:
            try: self.tray_icon.stop()
            except: pass

        threading.Thread(target=self._run_tray_thread, daemon=True).start()

    def _run_tray_thread(self):
        image = self.create_tray_image()
        menu = pystray.Menu(pystray.MenuItem("대시보드 열기", self.show_window, default=True), pystray.MenuItem("완전히 종료", self.quit_app))
        self.tray_icon = pystray.Icon("WINS_CSR", image, "WINS 알리미", menu)
        self.tray_icon.run() 

    # 🛑 [핵심] 알림/트레이 클릭 시 팝업 액션
    def show_window(self, *args):
        if self.tray_icon:
            try: self.tray_icon.stop()
            except: pass
            self.tray_icon = None
        # UI 스레드 안전성을 위해 after 사용
        self.after(0, self.pop_up_window)
        return 0

    def pop_up_window(self):
        self.deiconify() # 창 보이기
        self.attributes('-topmost', True) # 일단 무조건 1순위로 화면 위로 잡아끌기
        self.after(500, self.toggle_topmost) # 0.5초 뒤에 사용자의 체크박스 설정 상태로 되돌려놓기

    def quit_app(self, icon=None, item=None):
        if self.tray_icon:
            try: self.tray_icon.stop()
            except: pass
        if self.driver:
            try: self.driver.quit()
            except: pass
        os._exit(0) 

    # === 엑셀 및 유틸리티 ===
    def open_excel(self):
        if os.path.exists(EXCEL_FILE): os.startfile(EXCEL_FILE)
        else: self.log_message("⚠️ 아직 생성된 엑셀 파일이 없습니다.", "white_text")

    def open_my_csr(self): webbrowser.open(MY_CSR_URL)

    def reset_monitoring_state(self): 
        self.is_monitoring = False
        if self.driver:
            try: self.driver.quit()
            except: pass
            self.driver = None
        self.btn_start.configure(state="normal", fg_color="#5C52E5", text_color="#FFFFFF")
        self.btn_stop.configure(state="disabled", fg_color="#333333", text_color="#888888")
        self.btn_refresh.configure(state="disabled")
        self.chk_headless.configure(state="normal")
        self.status_label.configure(text=f"👤 {self.current_id} (대기 중)", text_color="#8A8A8E")
        self.log_message("🔄 모니터링이 중지/초기화되었습니다.", "yellow_text")

    # === 엑셀 동기화 엔진 ===
    def load_excel_to_db(self):
        if os.path.exists(EXCEL_FILE):
            try:
                df = pd.read_excel(EXCEL_FILE)
                for index, row in df.iterrows():
                    self.csr_db[row['요청번호(RITM)']] = {
                        "제목": str(row.get('제목', '')), "요청유형": str(row.get('요청유형', '')),
                        "상태": str(row.get('진행상태', '')), "완료합의일": str(row.get('완료합의일', '')),
                        "담당자": str(row.get('담당자', ''))
                    }
            except Exception as e: pass

    def upsert_to_excel(self, ritm_number, current_data, category, is_update=False):
        now = datetime.now()
        columns = ["최근확인일자", "시간", "요청번호(RITM)", "진행상태", "요청유형", "담당자", "완료합의일", "제목", "자동분류"]
        if os.path.exists(EXCEL_FILE):
            try: df = pd.read_excel(EXCEL_FILE)
            except PermissionError: return False 
            for col in columns:
                if col not in df.columns: df[col] = ""
        else: df = pd.DataFrame(columns=columns)
            
        if is_update:
            mask = df['요청번호(RITM)'] == ritm_number
            if mask.any():
                df.loc[mask, '제목'] = current_data["제목"]
                df.loc[mask, '요청유형'] = current_data["요청유형"]
                df.loc[mask, '진행상태'] = current_data["상태"]
                df.loc[mask, '완료합의일'] = current_data["완료합의일"]
                df.loc[mask, '담당자'] = current_data["담당자"]
                df.loc[mask, '최근확인일자'] = now.strftime("%Y-%m-%d")
                df.loc[mask, '시간'] = now.strftime("%H:%M:%S")
        else:
            new_row = {
                "최근확인일자": now.strftime("%Y-%m-%d"), "시간": now.strftime("%H:%M:%S"), "요청번호(RITM)": ritm_number, 
                "진행상태": current_data["상태"], "요청유형": current_data["요청유형"], "담당자": current_data["담당자"],
                "완료합의일": current_data["완료합의일"], "제목": current_data["제목"], "자동분류": category
            }
            df = pd.concat([df, pd.DataFrame([new_row])], ignore_index=True)
            
        try:
            df.to_excel(EXCEL_FILE, index=False)
            self.csr_db[ritm_number] = current_data 
            return True
        except: return False

    # === 크롤링 코어 ===
    def init_driver(self):
        options = Options()
        if self.headless_var.get(): options.add_argument("--headless=new") 
        options.add_argument("--window-size=1920,1080")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        service = Service(ChromeDriverManager().install())
        self.driver = webdriver.Chrome(service=service, options=options)

    def start_monitoring_thread(self):
        if not self.is_monitoring:
            self.is_monitoring = True
            self.chk_headless.configure(state="disabled")
            self.btn_start.configure(state="disabled", fg_color="#333333", text_color="#888888")
            self.btn_stop.configure(state="normal", fg_color="#D32F2F", text_color="#FFFFFF", hover_color="#B71C1C")
            self.btn_refresh.configure(state="normal")
            self.btn_my_csr.configure(state="normal")
            mode_text = "백그라운드" if self.headless_var.get() else "화면 표시"
            self.status_label.configure(text=f"● {mode_text} 브라우저 연결 중...", text_color="#F5A623")
            threading.Thread(target=self.monitoring_loop, daemon=True).start()

    def trigger_refresh(self):
        self.force_refresh = True
        self.status_label.configure(text="● 즉시 스캔 중...", text_color="#0078D4")

    def monitoring_loop(self):
        try:
            self.init_driver()
            self.log_message("🔑 인증 시도 중...", "white_text")
            self.driver.get(LOGIN_URL)
            
            try:
                WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.NAME, "ID")))
                self.driver.find_element(By.NAME, "ID").send_keys(self.current_id)
                pw_input = self.driver.find_element(By.NAME, "Password")
                pw_input.send_keys(self.current_pw)
                pw_input.send_keys(Keys.RETURN)
                self.log_message("✅ 로그인 성공! 데이터를 불러옵니다.", "white_text")
            except TimeoutException:
                self.send_notification("에러 발생", "로그인 폼을 찾을 수 없습니다.")
                self.log_message("❌ 로그인 폼을 찾을 수 없습니다.", "red_text")
                self.reset_monitoring_state() 
                return

            self.driver.get(ALL_CSR_URL)
            self.log_message(f"[{datetime.now().strftime('%H:%M:%S')}] 감시 모듈 가동 완료", "blue_text")
            
            while self.is_monitoring:
                if self.time_passed >= self.wait_time or self.force_refresh:
                    self.check_multiple_csrs()
                    self.time_passed = 0
                    self.force_refresh = False
                else:
                    time.sleep(1)
                    self.time_passed += 1
                    if not self.force_refresh:
                        remain = self.wait_time - self.time_passed
                        self.status_label.configure(text=f"● 라이브 감시 중 ({remain}s)", text_color="#3FB950")
                        
        except Exception as e:
            self.status_label.configure(text="● 시스템 오류", text_color="#F85149")
            self.log_message(f"에러: {e}", "red_text")
            self.reset_monitoring_state() 

    def check_multiple_csrs(self):
        try:
            if "sysparm_first_row" not in self.driver.current_url: self.driver.get(ALL_CSR_URL)
            else: self.driver.refresh()
            
            try:
                WebDriverWait(self.driver, 10).until(EC.frame_to_be_available_and_switch_to_it("gsft_main"))
                rows = WebDriverWait(self.driver, 10).until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, "tr.list_row")))
            except TimeoutException:
                self.driver.switch_to.default_content()
                return

            for row in rows:
                try:
                    ritm_td = row.find_element(By.CSS_SELECTOR, f"td:nth-child({COL_RITM})")
                    ritm_number = ritm_td.text.strip()
                    
                    try: link_url = ritm_td.find_element(By.TAG_NAME, "a").get_attribute("href")
                    except: link_url = f"https://itms.singlex.com/nav_to.do?uri=%2Fsc_req_item_list.do%3Fsysparm_query%3Dnumber%3D{ritm_number}"

                    title = row.find_element(By.CSS_SELECTOR, f"td:nth-child({COL_TITLE})").text.strip()
                    req_type = row.find_element(By.CSS_SELECTOR, f"td:nth-child({COL_TYPE})").text.strip() 
                    status = row.find_element(By.CSS_SELECTOR, f"td:nth-child({COL_STATUS})").text.strip()   
                    due_date = row.find_element(By.CSS_SELECTOR, f"td:nth-child({COL_DUE_DATE})").text.strip() 
                    assignee = row.find_element(By.CSS_SELECTOR, f"td:nth-child({COL_ASSIGNEE})").text.strip() 
                except NoSuchElementException:
                    continue

                if len(due_date) >= 4 and due_date[:4].isdigit():
                    if int(due_date[:4]) < 2026:
                        continue

                current_data = {
                    "제목": title, "요청유형": req_type, "상태": status, 
                    "완료합의일": due_date, "담당자": assignee
                }

                if any(k in title for k in KEYWORD_RED): tag, icon, category = "red_text", "🔴", "긴급/오류"
                elif any(k in title for k in KEYWORD_BLUE): tag, icon, category = "blue_text", "🔵", "내 담당"
                else: tag, icon, category = "white_text", "⚪", "일반"

                if ritm_number not in self.csr_db:
                    # 🛑 신규 알림 발송 (클릭하면 프로그램이 자동으로 올라옴!)
                    self.send_notification(f"신규 접수 {icon}", f"[{ritm_number}]\n담당: {assignee}\n상태: {status}")
                    
                    log_msg = f"[{datetime.now().strftime('%H:%M:%S')}] {icon} [신규] {ritm_number}\n├ {title}\n└ 담당: {assignee} | 상태: {status}"
                    self.log_message(log_msg, tag, link_url=link_url)
                    
                    self.upsert_to_excel(ritm_number, current_data, category, is_update=False)
                else:
                    old_data = self.csr_db[ritm_number]
                    changed_items = []
                    
                    if old_data["상태"] != current_data["상태"]: changed_items.append(f"상태({old_data['상태']}→{current_data['상태']})")
                    if old_data.get("담당자", "") != current_data["담당자"]: changed_items.append(f"담당({old_data.get('담당자', '')}→{current_data['담당자']})")
                    if old_data["완료합의일"] != current_data["완료합의일"]: changed_items.append("합의일")
                    if old_data["요청유형"] != current_data["요청유형"]: changed_items.append("유형")
                    if old_data["제목"] != current_data["제목"]: changed_items.append("제목")

                    if changed_items:
                        change_str = ", ".join(changed_items)
                        # 🛑 변경 알림 발송 (마찬가지로 클릭하면 올라옴)
                        self.send_notification(f"정보 업데이트 ⚠️", f"[{ritm_number}]\n{change_str} 변경됨")
                        
                        log_msg = f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ [업데이트] {ritm_number}\n└ {change_str} 변경 완료"
                        self.log_message(log_msg, "yellow_text", link_url=link_url)
                        
                        self.upsert_to_excel(ritm_number, current_data, category, is_update=True)
                        
            self.driver.switch_to.default_content()

        except Exception as e:
            pass

if __name__ == "__main__":
    app = CSRWidget()
    app.mainloop()