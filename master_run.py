import schedule
import time
import subprocess
import sys
import os

# Đường dẫn tương đối theo vị trí file này -> chạy được ở bất kỳ máy/thư mục nào
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(BASE_DIR, "datalog", "log_auto.txt")
os.chdir(BASE_DIR)  # các script con đọc client_secret.json, .env... theo thư mục hiện hành

# ==========================================
# 1. CẤU HÌNH BỘ GHI LOG (DUAL LOGGER)
# ==========================================
class Logger:
    # Gắn cứng đường dẫn tuyệt đối để file log luôn lưu đúng vị trí cố định
    def __init__(self, filename=None):
        filename = filename or LOG_FILE
        # Tự động tạo thư mục datalog nếu chưa tồn tại
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        
        self.terminal = sys.stdout
        # Mở file ở chế độ "a" (append) để ghi nối tiếp qua từng ngày
        # Thêm errors="replace" để bảo vệ hệ thống không bị crash nếu có ký tự lạ không lọt qua được UTF-8
        self.log = open(filename, "a", encoding="utf-8", errors="replace")

    def write(self, message):
        self.terminal.write(message)  # In trực tiếp ra Terminal để theo dõi nhanh
        self.log.write(message)       # Ghi sao lưu vào file text log_auto.txt
        self.log.flush()              # Ép hệ thống lưu ngay lập tức đề phòng mất điện/crash

    def flush(self):
        self.terminal.flush()
        self.log.flush()

# Áp dụng bộ ghi log hệ thống cho cả lệnh print và thông báo lỗi hệ thống
sys.stdout = Logger()
sys.stderr = sys.stdout 

# ==========================================
# 2. CẤU HÌNH HỆ THỐNG VÀ LUỒNG CHẠY CODE
# ==========================================
PYTHON_EXE = sys.executable  # dùng chính Python đang chạy master_run.py

def run_all_scripts():
    print(f"\n{'='*60}")
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] BẮT ĐẦU CHU KỲ 10H TỐI")
    print(f"{'='*60}")
    
    # Danh sách các file tác vụ chạy tuần tự
    scripts = ["sync_data.py", "AUTOCHECKIN.py", "sync_hr_to_gv.py"]
    
    # Tạo cấu hình môi trường ép các file con giao tiếp bằng chuẩn mã hóa tiếng Việt (UTF-8)
    custom_env = os.environ.copy()
    custom_env["PYTHONIOENCODING"] = "utf-8"
    
    for script in scripts:
        print(f"\n▶ ĐANG XỬ LÝ: {script}...")
        try:
            # Sử dụng Popen để đọc trực tiếp từng dòng chữ in ra từ file con theo thời gian thực
            process = subprocess.Popen(
                [PYTHON_EXE, script], 
                stdout=subprocess.PIPE, 
                stderr=subprocess.STDOUT, # Gom toàn bộ thông báo lỗi của file con vào chung một chỗ để ghi log
                text=True, 
                encoding='utf-8',
                errors='replace',         # Tránh lỗi dội ngược mã hóa khi Windows xuất ký tự lạ
                env=custom_env            # Kích hoạt chuẩn giao tiếp tiếng Việt UTF-8 cho file con
            )
            
            # Đọc và đồng bộ log từ file con lên terminal chính và file text
            for line in process.stdout:
                print("  " + line, end="")
                
            process.wait() # Chờ file tác vụ hiện tại hoàn thành 100% rồi mới chuyển sang file tiếp theo
            
            if process.returncode == 0:
                print(f"\n  ✔ Chạy thành công: {script}")
            else:
                print(f"\n  ❌ Lỗi khi chạy {script} (Mã lỗi hệ thống: {process.returncode})")
                
        except Exception as e:
            print(f"\n  ❌ Lỗi nghiêm trọng không thể gọi file {script}: {e}")
            
    # Ghi lại chính xác thời gian hoàn thành chu kỳ để sáng hôm sau dễ kiểm tra
    end_time = time.strftime('%Y-%m-%d %H:%M:%S')
    print(f"\n✅ ĐÃ HOÀN TẤT CHU KỲ LÚC [{end_time}]. Chờ đến 22:00 ngày mai...\n")

# ==========================================
# 3. ĐIỀU KHIỂN LỊCH TRÌNH TỰ ĐỘNG
# ==========================================
# Chạy thử nghiệm ngay khi bật tool (nếu muốn tắt chạy thử, bạn chỉ cần thêm dấu # ở đầu dòng dưới)
run_all_scripts()   

# Khởi động lịch trình: Đúng 22:00 mỗi tối sẽ kích hoạt hàm run_all_scripts
schedule.every().day.at("22:00").do(run_all_scripts)

print("🚀 HỆ THỐNG AUTO ĐÃ KÍCH HOẠT VÀ SẴN SÀNG!")
print("⏳ Vui lòng treo Terminal này. Bộ lọc lịch trình sẽ tự động chạy vào 22:00 mỗi ngày...")
print(f"📂 Đường dẫn file nhật ký lưu trữ: {LOG_FILE}")

# Vòng lặp vô hạn để duy trì trạng thái ngủ đông cho tool qua đêm
while True:
    try:
        schedule.run_pending()
        time.sleep(1)
    except KeyboardInterrupt:
        print(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] 🛑 Đã dừng tiến trình tự động bằng tay (Ctrl+C).")
        break
    except Exception as e:
        # Nếu vòng lặp chính gặp lỗi bất ngờ, nghỉ 1 phút rồi tự khôi phục, tránh sập app hoàn toàn
        print(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] ⚠️ Lỗi vòng lặp chính: {e}")
        time.sleep(60)