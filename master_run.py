import schedule
import time
import subprocess

# Đường dẫn đến Python của bạn
PYTHON_EXE = r"C:\Users\Admin\AppData\Local\Programs\Python\Python314\python.exe"

def run_all_scripts():
    print(f"\n{'='*50}")
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] BẮT ĐẦU CHU KỲ 10H TỐI")
    print(f"{'='*50}")
    
    # Danh sách các file cần chạy theo thứ tự
    scripts = ["sync_data.py","AUTOCHECKIN.py", "sync_hr_to_gv.py" ]
    
    for script in scripts:
        print(f"▶ Đang xử lý: {script}...")
        try:
            # subprocess.run sẽ gọi file Python như khi bạn gõ trên terminal
            subprocess.run([PYTHON_EXE, script], check=True)
            print(f"  ✔ Chạy thành công: {script}\n")
        except subprocess.CalledProcessError as e:
            print(f"  ❌ Lỗi khi chạy {script}: {e}\n")
        except Exception as e:
            print(f"  ❌ Lỗi hệ thống với {script}: {e}\n")
            
    print("✅ ĐÃ HOÀN TẤT CHU KỲ. Chờ đến 22:00 ngày mai...")

run_all_scripts()   

# Cài đặt lịch trình: 22:00 (10h tối) mỗi ngày
schedule.every().day.at("22:00").do(run_all_scripts)

print("🚀 HỆ THỐNG AUTO ĐÃ KÍCH HOẠT!")
print("⏳ Vui lòng treo Terminal này. Tool sẽ tự động chạy vào 22:00 mỗi ngày...")

# Vòng lặp duy trì chương trình
while True:
    try:
        schedule.run_pending()
        time.sleep(1)
    except KeyboardInterrupt:
        print("\n🛑 Đã dừng tiến trình thủ công (Ctrl+C).")
        break
    except Exception as e:
        print(f"\n⚠️ Lỗi vòng lặp chính: {e}")
        time.sleep(60) # Nghỉ 1 phút rồi thử lại để tránh crash toàn bộ