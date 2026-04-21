import os
import gspread
import requests
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv

# --- 1. TẢI BIẾN MÔI TRƯỜNG ---
load_dotenv("GETFLY_API_KEY.env") 

# --- 2. CẤU HÌNH GOOGLE SHEETS ---
print("Đang xác thực với Google...")
gc = gspread.oauth(
    credentials_filename='client_secret.json',
    authorized_user_filename='authorized_user.json'
)

source_sheet_url = "https://docs.google.com/spreadsheets/d/1HDqV74N8-i7FIQ4QVYfGMHuF0JdwSsVokiADXPPd-as/edit"
target_sheet_url = "https://docs.google.com/spreadsheets/d/1MWIErJuDO8Q_RFC2db9cj-cPH8HqWQPr32CFRXAR8lo/edit"

sh_source = gc.open_by_url(source_sheet_url)
ws_source = sh_source.get_worksheet_by_id(1329603330) 

sh_target = gc.open_by_url(target_sheet_url)
ws_target = sh_target.worksheet("Auto_Checkin") # Ghi vào sheet đầu tiên của file đích

# --- 3. CẤU HÌNH API GETFLY ---
API_KEY = os.getenv("GETFLY_API_KEY") 
headers = {"X-API-KEY": API_KEY}

# --- 4. LOGIC LỌC (LẤY 3 NGÀY GẦN NHẤT CHO CHẮC CHẮN) ---
today = datetime.now().date()
# Quét luôn hôm nay, hôm qua và hôm kia để chống trượt dữ liệu
target_dates = [today, today - timedelta(days=1), today - timedelta(days=2)]

KEYWORDS = ["check in", "checkin", "check-in", "điểm danh", "diem danh"]

def process_sync():
    print(f"Bắt đầu quét dữ liệu từ ngày: {target_dates[-1]} đến {today}")
    
    # Lấy dữ liệu cũ để chống trùng
    existing_data = ws_target.get_all_values()
    existing_fingerprints = set()
    
    # Xử lý an toàn cho trường hợp sheet có dòng bị thiếu cột
    for row in existing_data:
        name = row[1] if len(row) > 1 else ""
        content = row[2] if len(row) > 2 else ""
        time_str = row[3] if len(row) > 3 else ""
        existing_fingerprints.add(f"{name}|{content}|{time_str}")

    records = ws_source.get_all_records()
    results_to_append = []
    
    for idx, row in enumerate(records):
        account_id = str(row.get('ID', '')).strip()
        account_name = str(row.get('Tên', row.get('Họ và tên', ''))).strip() 
        if not account_id: continue
            
        print(f"Đang kiểm tra ID: {account_id} ({idx+1}/{len(records)})")
        
        url = f"https://mtartland.getflycrm.com/api/v6/accounts/{account_id}/comments"
        # QUAN TRỌNG: Đã trả lại limit 1000 giống n8n để không bị rớt dữ liệu mới
        params = {"fields": "id,account_id,account_name,content,created_at", "limit": 1000}
        
        # ... (giữ nguyên phần url và params)
        
        max_retries = 3
        for attempt in range(max_retries):
            try:
                # Thêm timeout=15 để tránh bị treo script nếu server Getfly không phản hồi
                response = requests.get(url, headers=headers, params=params, timeout=15)
                response.raise_for_status() 
                data = response.json()
                
                comments_list = data.get('data', []) if 'data' in data else []
                if 'comments_data' in data: comments_list = data['comments_data'].get('data', [])

                for comment in comments_list:
                    content_raw = str(comment.get('content', ''))
                    created_at_str = comment.get('created_at', '')
                    
                    if created_at_str:
                        try:
                            comment_date = datetime.strptime(created_at_str[:10], '%Y-%m-%d').date()
                            
                            if comment_date in target_dates and any(kw in content_raw.lower() for kw in KEYWORDS):
                                fingerprint = f"{comment.get('account_name', account_name)}|{content_raw}|{created_at_str}"
                                
                                if fingerprint not in existing_fingerprints:
                                    results_to_append.append([
                                        account_id,
                                        comment.get('account_name', account_name),
                                        content_raw,
                                        created_at_str
                                    ])
                                    existing_fingerprints.add(fingerprint)
                        except ValueError:
                            pass # Bỏ qua ngày tháng dị dạng
                
                # Nếu chạy đến đây không lỗi -> Break khỏi vòng lặp retry
                break 

            except requests.exceptions.HTTPError as e:
                if response.status_code == 500:
                    print(f"  -> Lỗi 500 ở ID {account_id}. Đang thử lại ({attempt + 1}/{max_retries})...")
                    time.sleep(2) # Nghỉ 2 giây để server Getfly thở rồi gọi lại
                else:
                    print(f"  -> Lỗi HTTP {response.status_code} ở ID {account_id}: {e}")
                    break # Các lỗi khác (401, 403, 404) thì không cần thử lại
                    
            except Exception as e:
                print(f"  -> Lỗi kết nối/Timeout ở ID {account_id}: {e}")
                time.sleep(2)
        
        # Tăng thời gian nghỉ giữa các ID lên 0.3s hoặc 0.5s để an toàn hơn cho server
        time.sleep(0.3)
    # --- 5. GHI DỮ LIỆU ---
    if results_to_append:
        print(f"\nTuyệt vời! Tìm thấy {len(results_to_append)} lượt điểm danh mới.")
        ws_target.append_rows(results_to_append)
        print("Đã cập nhật dữ liệu vào Sheet thành công!")
    else:
        print("\nKhông có dữ liệu mới nào được tìm thấy. Mọi thứ đã được đồng bộ.")

if __name__ == "__main__":
    process_sync()
