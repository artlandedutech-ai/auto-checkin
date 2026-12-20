import os
import gspread
import requests
import time
import re
from datetime import datetime, timedelta
from dotenv import load_dotenv

# ==========================================
# 1. CẤU HÌNH HỆ THỐNG
# ==========================================
FULL_SCAN = False # Chuyển thành True nếu muốn quét từ 01/11/2025

load_dotenv("GETFLY_API_KEY.env") 
API_KEY = os.getenv("GETFLY_API_KEY") 
headers = {"X-API-KEY": API_KEY}

KEYWORDS = ["check in", "checkin", "check-in", "điểm danh", "diem danh", "#diemdanh"]

if FULL_SCAN:
    START_DATE = datetime(2025, 6, 16, 0, 0, 0)
    GETFLY_LIMIT = 1000
else:
    # Quét từ 00:00:00 ngày hôm qua
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    START_DATE = today - timedelta(days=1)
    GETFLY_LIMIT = 100

# ==========================================
# 2. KIỂM TRA KẾT NỐI API
# ==========================================
def check_getfly_api(api_key):
    print("Đang kiểm tra kết nối Getfly API...")
    if not api_key:
        print("-> [LỖI NGHIÊM TRỌNG] Không tìm thấy API_KEY trong file .env!")
        return False
        
    # Đã sửa lại endpoint thành route hợp lệ để test kết nối
    test_url = "https://mtartland.getflycrm.com/api/v6/accounts"
    try:
        # Thêm params limit=1 để query nhẹ nhất có thể, chỉ mục đích test API Key
        res = requests.get(test_url, headers={"X-API-KEY": api_key}, params={"limit": 1}, timeout=10)
        
        if res.status_code == 200:
            print("-> [OK] Kết nối API Getfly thành công!")
            return True
        elif res.status_code in [401, 403]:
            print(f"-> [LỖI NGHIÊM TRỌNG] API Key không hợp lệ hoặc hết hạn! (Mã lỗi: {res.status_code})")
            return False
        else:
            print(f"-> [LỖI NGHIÊM TRỌNG] API Getfly từ chối truy cập! (Mã lỗi: {res.status_code})")
            print(f"Chi tiết: {res.text}")
            return False
    except Exception as e:
        print(f"-> [LỖI KẾT NỐI] Không thể kết nối tới Getfly: {e}")
        return False
# ==========================================
# 3. DANH SÁCH GID VÀ FILE ĐÍCH
# ==========================================
SOURCE_FILE_URL = "https://docs.google.com/spreadsheets/d/1HDqV74N8-i7FIQ4QVYfGMHuF0JdwSsVokiADXPPd-as/edit"

BRANCHES = {
    "Lê Đức Thọ (LDT)": {"gid": 1293018535, "target_url": "https://docs.google.com/spreadsheets/d/15weOoKn87DYXiiPQJF_2uGST12--42YJP1fOrrx2FwU/edit"},
    "Phạm Văn Xảo (PVX)": {"gid": 2047654213, "target_url": "https://docs.google.com/spreadsheets/d/1ny8Av_wb_oQ_R21oL9ZmmhEza036Hru_VCG8Xr8qlAQ/edit"},
    "Online (ONL)": {"gid": 1618453390, "target_url": "https://docs.google.com/spreadsheets/d/1SQGjDDPL9IMBVbwjkTAZ2eLVRFZA9UN-ibHEZcn2EuQ/edit"},
    "Tân Sơn (TS)": {"gid": 23167657, "target_url": "https://docs.google.com/spreadsheets/d/1mwPH4p32554toj4IOFDAO5OxeGe9OIbjI4uxq0Umqg0/edit"},
    "Quận 1 (Q1)": {"gid": 485135724, "target_url": "https://docs.google.com/spreadsheets/d/10zNUv4YP8ny9fvxOZZ6jaHX5zYPBH07036hpB03Xc6I/edit"},
    "Âu Cơ (AC)": {"gid": 787184550, "target_url": "https://docs.google.com/spreadsheets/d/1wxXtrzhVT4vDSIQHhtMtCp9aapjA0D5OTgvtfBE46QU/edit"},
    "Đường Số 1 (DS1)": {"gid": 1946946695, "target_url": "https://docs.google.com/spreadsheets/d/1w-C05U58w4StjoCU_uvHlAejlIIa1wfnzESq7ht06n0/edit"},
    "Nguyễn Sơn (NS)": {"gid": 575590633, "target_url": "https://docs.google.com/spreadsheets/d/1Ix3tXM6_J25mQtAcRZfUdnaMeOsbDxt1q6D9bVZuF7U/edit"},
    "Quận 5 (Q5)": {"gid": 1907138629, "target_url": "https://docs.google.com/spreadsheets/d/1MWIErJuDO8Q_RFC2db9cj-cPH8HqWQPr32CFRXAR8lo/edit"},
}

# ==========================================
# 4. HÀM XỬ LÝ CHÍNH
# ==========================================
def process_branch(gc, sh_source, branch_name, config):
    print(f"\n{'='*60}\nĐANG CHẠY CHO: {branch_name} (GID: {config['gid']})\n{'='*60}")
    
    try:
        # 1. Mở tab nguồn và xác định vị trí cột
        ws_source = sh_source.get_worksheet_by_id(config["gid"])
        source_values = ws_source.get_all_values()
        if not source_values: return
        
        header_src = source_values[0]
        try:
            idx_link = header_src.index("Link GF") # Cột chứa link để lấy ID số
            idx_name = header_src.index("Tên Học Viên (Cơ Sở sửa lại)")
        except ValueError:
            print(f"  [LỖI] Không tìm thấy cột tiêu chuẩn tại {branch_name}.")
            return

        # 2. Chuẩn bị dữ liệu đích và dấu vân tay
        sh_target = gc.open_by_url(config["target_url"])
        ws_target = sh_target.worksheet("Auto_Checkin")
        existing_data = ws_target.get_all_values()
        
        existing_sheet_records = set()
        existing_fingerprints = set()
        for row in existing_data:
            if len(row) >= 4:
                fp = f"{row[1]}|{row[2]}|{row[3]}"
                existing_fingerprints.add(fp)
                if row[3]:
                    try:
                        if datetime.strptime(row[3][:19], '%Y-%m-%d %H:%M:%S') >= START_DATE:
                            existing_sheet_records.add(fp)
                    except: pass

        results_to_append = []
        getfly_fingerprints = set()
        failed_ids = set()  # ID gọi API lỗi -> không được xoá dữ liệu cũ của các ID này

        # 3. Quét từng học viên bằng ID số trích xuất từ link
        for idx, row_src in enumerate(source_values[1:]):
            link_gf = str(row_src[idx_link]).strip()
            account_name = str(row_src[idx_name]).strip()
            
            # Tách ID số từ cuối link (ví dụ: .../view/46350 -> 46350)
            match = re.search(r'/(\d+)$', link_gf)
            if not match: continue
            getfly_id = match.group(1)

            print(f"[{branch_name}] {idx+1}/{len(source_values)-1} - ID: {getfly_id}")
            url = f"https://mtartland.getflycrm.com/api/v6/accounts/{getfly_id}/comments"
            
            try:
                response = requests.get(url, headers=headers, params={"fields": "id,account_id,account_name,content,created_at", "limit": GETFLY_LIMIT}, timeout=10)
                
                # Ném lỗi ngay nếu API trả về mã lỗi (401, 403, 429...) thay vì "nuốt" lỗi
                response.raise_for_status() 
                
                data = response.json()
                comments = data.get('data', []) if 'data' in data else data.get('comments_data', {}).get('data', [])

                for c in comments:
                    content = str(c.get('content', ''))
                    created_at = c.get('created_at', '')
                    if any(kw in content.lower() for kw in KEYWORDS):
                        try:
                            if datetime.strptime(created_at[:19], '%Y-%m-%d %H:%M:%S') >= START_DATE:
                                fp = f"{c.get('account_name', account_name)}|{content}|{created_at}"
                                getfly_fingerprints.add(fp)
                                if fp not in existing_fingerprints:
                                    # Sử dụng getfly_id (từ CRM) để đảm bảo không nhầm với Mã học viên nội bộ
                                    results_to_append.append([getfly_id, c.get('account_name', account_name), content, created_at])
                                    existing_fingerprints.add(fp)
                        except: continue
                        
            # Bắt và in ra các lỗi phát sinh (quá tải rate limit, sập mạng, v.v.)
            except requests.exceptions.RequestException as e:
                failed_ids.add(getfly_id)
                print(f"    [CẢNH BÁO] Lỗi gọi API cho ID {getfly_id}: {e}")
            except Exception as e:
                failed_ids.add(getfly_id)
                print(f"    [CẢNH BÁO] Lỗi xử lý dữ liệu cho ID {getfly_id}: {e}")
                
            time.sleep(0.1)

        # 4. Đối soát và ghi đè toàn bộ (Tránh lỗi 429 từ Google Sheets)
        header_target = existing_data[0] if existing_data else ["ID", "Tên", "Nội dung", "Thời gian"]
        final_rows = [header_target]
        delete_count = 0
        
        for row in existing_data[1:]:
            if len(row) >= 4:
                fp = f"{row[1]}|{row[2]}|{row[3]}"
                if str(row[0]).strip() in failed_ids:
                    final_rows.append(row)  # giữ nguyên vì không lấy được dữ liệu mới
                    continue
                if fp in existing_sheet_records and fp not in getfly_fingerprints:
                    delete_count += 1
                    continue
            final_rows.append(row)
            
        final_rows.extend(results_to_append)

        if delete_count > 0 or results_to_append:
            print(f"-> Ghi dữ liệu: Xóa {delete_count}, Thêm {len(results_to_append)}")
            ws_target.clear()
            ws_target.update(final_rows, 'A1')
        else:
            print("-> Dữ liệu đã đồng bộ.")

    except Exception as e:
        print(f"  [LỖI] {branch_name}: {e}")

# ==========================================
# 5. CHƯƠNG TRÌNH CHÍNH
# ==========================================
if __name__ == "__main__":
    # 1. KIỂM TRA API TRƯỚC KHI CHẠY CODE CHÍNH
    if not check_getfly_api(API_KEY):
        print("\n[NGỪNG HOẠT ĐỘNG] Vui lòng kiểm tra lại file GETFLY_API_KEY.env và API Key của bạn!")
        exit()

    # 2. KHỞI TẠO KẾT NỐI GOOGLE SHEETS
    gc = gspread.oauth(credentials_filename='client_secret.json', authorized_user_filename='authorized_user.json')
    sh_source = gc.open_by_url(SOURCE_FILE_URL)
    
    # 3. CHẠY VÒNG LẶP CHO TỪNG CƠ SỞ
    for name, cfg in BRANCHES.items():
        process_branch(gc, sh_source, name, cfg)
        
    print("\n[HOÀN TẤT] ĐỒNG BỘ TOÀN BỘ CƠ SỞ!")