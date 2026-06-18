import os
import gspread
import requests
import time
from datetime import datetime
from dotenv import load_dotenv

# --- 1. TẢI BIẾN MÔI TRƯỜNG ---
load_dotenv("GETFLY_API_KEY.env") 
API_KEY = os.getenv("GETFLY_API_KEY") 
headers = {"X-API-KEY": API_KEY}

# --- 2. CẤU HÌNH THỜI GIAN VÀ TỪ KHÓA ---
# Chạy quét toàn bộ từ mốc thời gian ban đầu
# Correct order: (year, month, day, hour, minute, second)
START_DATE = datetime(2026, 6, 15, 0, 0, 0)
KEYWORDS = ["check in", "checkin", "check-in", "điểm danh", "diem danh", "#diemdanh"]

# --- 3. CẤU HÌNH DANH SÁCH CÁC CƠ SỞ ---
SOURCE_FILE_URL = "https://docs.google.com/spreadsheets/d/1HDqV74N8-i7FIQ4QVYfGMHuF0JdwSsVokiADXPPd-as/edit"

BRANCHES = {
    "Lê Đức Thọ (LDT)": {"gid": 1293018535, "target_url": "https://docs.google.com/spreadsheets/d/15weOoKn87DYXiiPQJF_2uGST12--42YJP1fOrrx2FwU/edit"},

}

# --- 4. HÀM XỬ LÝ CHÍNH ---
def process_branch(gc, sh_source, branch_name, config):
    print(f"\n{'='*50}")
    print(f"BẮT ĐẦU ĐỒNG BỘ TOÀN BỘ CHO: {branch_name}")
    print(f"{'='*50}")
    
    try:
        ws_source = sh_source.get_worksheet_by_id(config["gid"]) 
        sh_target = gc.open_by_url(config["target_url"])
        ws_target = sh_target.worksheet("Auto_Checkin")
        
        # 3. Lấy dữ liệu cũ để đối chiếu
        existing_data = ws_target.get_all_values()
        existing_sheet_records = {} 
        existing_fingerprints = set() 

        for i, row in enumerate(existing_data):
            if len(row) >= 4:
                name, content, time_str = row[1], row[2], row[3]
                fingerprint = f"{name}|{content}|{time_str}"
                existing_fingerprints.add(fingerprint)
                
                if time_str:
                    try:
                        row_date = datetime.strptime(time_str[:19], '%Y-%m-%d %H:%M:%S')
                        if row_date >= START_DATE:
                            existing_sheet_records[fingerprint] = i + 1 
                    except ValueError:
                        pass

        records = ws_source.get_all_records()
        results_to_append = []
        getfly_fingerprints = set() 
        
        for idx, row in enumerate(records):
            account_id_raw = str(row.get('ID', '')).strip()
            # Trích xuất 5 số cuối nếu là link
            account_id = account_id_raw[-5:] if 'http' in account_id_raw else account_id_raw
            account_name = str(row.get('Tên', row.get('Họ và tên', ''))).strip() 
        
            if not account_id: continue
                
            print(f"[{branch_name}] Kiểm tra ID: {account_id} ({idx+1}/{len(records)})")
            url = f"https://mtartland.getflycrm.com/api/v6/accounts/{account_id}/comments"
            # Tăng limit lên 1000 để lấy tối đa comment cũ
            params = {"fields": "id,account_id,account_name,content,created_at", "limit": 1000} 
            
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    response = requests.get(url, headers=headers, params=params, timeout=15)
                    response.raise_for_status() 
                    data = response.json()
                    
                    comments_list = data.get('data', []) if 'data' in data else []
                    if 'comments_data' in data: 
                        comments_list = data['comments_data'].get('data', [])

                    for comment in comments_list:
                        content_raw = str(comment.get('content', ''))
                        created_at_str = comment.get('created_at', '')
                        content_lower = content_raw.lower()

                        has_keyword = any(kw in content_lower for kw in KEYWORDS)
                        
                        has_valid_time = False
                        if created_at_str:
                            try:
                                comment_date = datetime.strptime(created_at_str[:19], '%Y-%m-%d %H:%M:%S')
                                if comment_date >= START_DATE:
                                    has_valid_time = True
                            except ValueError:
                                pass 
                                
                        if has_keyword and has_valid_time:
                            fingerprint = f"{comment.get('account_name', account_name)}|{content_raw}|{created_at_str}"
                            getfly_fingerprints.add(fingerprint)
                            
                            if fingerprint not in existing_fingerprints:
                                results_to_append.append([
                                    account_id,                                
                                    comment.get('account_name', account_name), 
                                    content_raw,                               
                                    created_at_str                             
                                ])
                                existing_fingerprints.add(fingerprint)
                    break 

                except requests.exceptions.HTTPError as e:
                    if response.status_code == 500:
                        print(f"  -> Lỗi 500. Đang thử lại ({attempt + 1}/{max_retries})...")
                        time.sleep(2) 
                    else:
                        break 
                except Exception as e:
                    print(f"  -> Lỗi kết nối ở ID {account_id}")
                    time.sleep(2)
            
            time.sleep(0.3) 
            
        # --- QUÁ TRÌNH 1: DỌN DẸP DỮ LIỆU ĐÃ BỊ XÓA TRÊN GETFLY ---
        rows_to_delete = []
        for fp, row_idx in existing_sheet_records.items():
            if fp not in getfly_fingerprints:
                rows_to_delete.append(row_idx)

        if rows_to_delete:
            print(f"\n-> Phát hiện {len(rows_to_delete)} lượt điểm danh không còn trên Getfly. Đang tiến hành xóa...")
            for row_idx in sorted(rows_to_delete, reverse=True):
                ws_target.delete_rows(row_idx) # Đã thêm chữ 's'
                time.sleep(0.5)

        # --- QUÁ TRÌNH 2: GHI DỮ LIỆU MỚI ---
        if results_to_append:
            print(f"-> Tìm thấy {len(results_to_append)} lượt điểm danh mới. Đang ghi vào Sheet...")
            ws_target.append_rows(results_to_append)
        else:
            if not rows_to_delete:
                print(f"\n-> Mọi thứ đã đồng bộ đầy đủ cho {branch_name}.")
            else:
                print(f"-> Hoàn tất dọn dẹp. Không có lượt điểm danh mới.")
            
    except gspread.exceptions.WorksheetNotFound:
        print(f"  [LỖI] Không tìm thấy tab 'Auto_Checkin' trong file đích của {branch_name}. Vui lòng tạo tab này.")
    except Exception as e:
        print(f"  [LỖI CHUNG] Cơ sở {branch_name} gặp vấn đề: {e}")

if __name__ == "__main__":
    print("Đang xác thực với Google...")
    gc = gspread.oauth(
        credentials_filename='client_secret.json',
        authorized_user_filename='authorized_user.json'
    )
    
    print("Đang mở file nguồn chứa danh sách tất cả cơ sở...")
    sh_source = gc.open_by_url(SOURCE_FILE_URL)
    
    for branch_name, config in BRANCHES.items():
        process_branch(gc, sh_source, branch_name, config)
        
    print("\nĐÃ HOÀN THÀNH TOÀN BỘ TIẾN TRÌNH!")