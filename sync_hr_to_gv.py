import os
import re
import unicodedata
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']

# ==========================================
# CẤU HÌNH BẢNG MÀU PASTEL CHO CÁC CƠ SỞ
# ==========================================
COLORS = [
    {"red": 0.85, "green": 0.93, "blue": 0.83}, # Xanh lá nhạt
    {"red": 0.80, "green": 0.88, "blue": 0.97}, # Xanh dương nhạt
    {"red": 1.00, "green": 0.95, "blue": 0.80}, # Vàng nhạt
    {"red": 0.96, "green": 0.87, "blue": 0.88}, # Hồng nhạt
    {"red": 0.91, "green": 0.85, "blue": 0.95}, # Tím nhạt
    {"red": 0.80, "green": 0.96, "blue": 0.94}, # Cyan nhạt
    {"red": 1.00, "green": 0.89, "blue": 0.77}, # Cam nhạt
    {"red": 0.90, "green": 0.90, "blue": 0.90}, # Xám nhạt
]

# ==========================================
# CÁC HÀM XỬ LÝ CHUỖI & DỮ LIỆU
# ==========================================
def remove_accents(input_str):
    s1 = unicodedata.normalize('NFD', str(input_str))
    s2 = re.sub(r'[\u0300-\u036f]', '', s1)
    return s2.replace('đ', 'd').replace('Đ', 'D')

def clean_hr_name(name):
    name = re.sub(r'^NS\s*-\s*', '', str(name), flags=re.IGNORECASE)
    name = re.sub(r'\s+', ' ', name).strip().lower()
    return remove_accents(name)

def clean_name(name):
    name = re.sub(r'^(Thầy |Cô )', '', str(name), flags=re.IGNORECASE)
    name = re.sub(r'\s+', ' ', name).strip().lower()
    return remove_accents(name)

def get_val(row, idx):
    return str(row[idx]).strip() if idx != -1 and idx < len(row) else ""

def get_level_weight(level_str):
    if not level_str: return 999
    clean_lvl = remove_accents(level_str).lower()
    match = re.search(r'\d+', clean_lvl)
    if match: return int(match.group())
    if "cao cap" in clean_lvl: return 100
    if "training" in clean_lvl: return 0
    return 200

# ==========================================
# CHƯƠNG TRÌNH CHÍNH
# ==========================================
def main():
    # 1. XÁC THỰC
    creds = None
    if os.path.exists('authorized_user.json'):
        creds = Credentials.from_authorized_user_file('authorized_user.json', SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file('client_secret.json', SCOPES)
            creds = flow.run_local_server(port=0)
        with open('authorized_user.json', 'w') as token:
            token.write(creds.to_json())

    service = build('sheets', 'v4', credentials=creds)
    sheet = service.spreadsheets()

    # 2. CẤU HÌNH SPREADSHEET ID
    KHACHHANG_ID = '1HDqV74N8-i7FIQ4QVYfGMHuF0JdwSsVokiADXPPd-as'
    HR_SPREADSHEET_ID = '1QK9-6qye2D9jJnqe22IUOPRvNnuIq_5hP75GXwF2AoY' 
    REPORT_SPREADSHEET_ID = '1x5TEUvds5umZ95iQ_eGd0a94meuM0xTG63hCCrmFQ7c'

    # ---------------------------------------------------------
    # BƯỚC 1: XỬ LÝ TAB 'KHÁCH HÀNG'
    # ---------------------------------------------------------
    print("1. Đang tính toán Tên & Chức vụ từ sheet Khách hàng...")
    kh_result = sheet.values().get(spreadsheetId=KHACHHANG_ID, range='Khách hàng!A:Z').execute()
    kh_values = kh_result.get('values', [])
    if not kh_values: return

    kh_headers = kh_values[0]
    idx_gv = kh_headers.index("Giáo Viên Phụ Trách") if "Giáo Viên Phụ Trách" in kh_headers else -1
    idx_trangthai = kh_headers.index("Trạng thái (Mối quan hệ)") if "Trạng thái (Mối quan hệ)" in kh_headers else -1
    idx_mau = kh_headers.index("Lịch học LT Màu") if "Lịch học LT Màu" in kh_headers else -1
    idx_chi = kh_headers.index("Lịch học LT Chì") if "Lịch học LT Chì" in kh_headers else -1
    idx_cd = kh_headers.index("Lịch học Chuyên đề") if "Lịch học Chuyên đề" in kh_headers else -1
    idx_tn = kh_headers.index("Lịch học Thiếu nhi") if "Lịch học Thiếu nhi" in kh_headers else -1

    teacher_scores = {}
    for row in kh_values[1:]:
        gv_str = get_val(row, idx_gv)
        if not gv_str: continue

        gv_names = [n.strip() for n in gv_str.split(',') if n.strip()]
        roles = []

        if get_val(row, idx_mau): roles.append("Giáo viên Luyện thi Màu")
        if get_val(row, idx_chi): roles.append("Giáo viên Luyện thi Chì")
        if get_val(row, idx_cd): roles.append("Giáo viên Chuyên đề")
        if get_val(row, idx_tn): roles.append("Giáo viên Thiếu nhi")

        if not roles and get_val(row, idx_trangthai):
            trangthai = get_val(row, idx_trangthai).upper()
            if any(x in trangthai for x in ["A1", "A2", "A3"]):
                roles.extend(["Giáo viên Luyện thi Màu", "Giáo viên Luyện thi Chì"])
            elif any(x in trangthai for x in ["B1", "B2"]):
                roles.append("Giáo viên Thiếu nhi")
            elif "B3" in trangthai:
                roles.append("Giáo viên Chuyên đề")

        if not roles: roles.append("Chưa phân loại")

        for name in gv_names:
            if name not in teacher_scores: teacher_scores[name] = {}
            for r in roles: teacher_scores[name][r] = teacher_scores[name].get(r, 0) + 1

    teacher_main_role = {}
    for name, scores in teacher_scores.items():
        main_role = "Chưa phân loại"
        max_score = -1
        for r, score in scores.items():
            if score > max_score: max_score = score; main_role = r
        teacher_main_role[name] = main_role

    # ---------------------------------------------------------
    # BƯỚC 2: XỬ LÝ DATA HR (ĐỐI SOÁT BỘ PHẬN GIẢNG DẠY)
    # ---------------------------------------------------------
    print("2. Đang kéo dữ liệu Cơ sở & Level từ HR...")
    hr_result = sheet.values().get(spreadsheetId=HR_SPREADSHEET_ID, range='DATA HR!A:Z').execute()
    hr_values = hr_result.get('values', [])
    hr_map = {}
    if hr_values:
        hr_headers = hr_values[0]
        try:
            name_idx = hr_headers.index("Tên Học Viên (Cơ Sở sửa lại)")
            level_idx = hr_headers.index("HR-Level")
            coso_idx = hr_headers.index("Cơ sở")
            bophan_idx = hr_headers.index("HR-Bộ phận") 
            for row in hr_values[1:]:
                bophan = get_val(row, bophan_idx)
                if bophan.lower() != "giảng dạy": continue
                
                name = get_val(row, name_idx)
                c_name = clean_hr_name(name)
                if c_name:
                    hr_map[c_name] = {"level": get_val(row, level_idx), "coso": get_val(row, coso_idx)}
        except ValueError as e:
            print(f"Cảnh báo: Thiếu cột trong DATA HR. Chi tiết: {e}")

    # ---------------------------------------------------------
    # BƯỚC 3: ĐỌC DỮ LIỆU CŨ TRONG AUTO_GIAOVIEN
    # ---------------------------------------------------------
    print("3. Đang sao lưu dữ liệu hiện tại của Auto_Giaovien...")
    gv_result = sheet.values().get(spreadsheetId=REPORT_SPREADSHEET_ID, range='Auto_Giaovien!A:Z').execute()
    gv_values = gv_result.get('values', [])
    existing_data, extra_headers = {}, []
    if gv_values:
        old_headers = gv_values[0]
        if len(old_headers) > 4: extra_headers = old_headers[4:]
        for row in gv_values[1:]:
            if len(row) > 0: existing_data[clean_name(row[0])] = row[2:]

    # ---------------------------------------------------------
    # BƯỚC 4: GỘP TOÀN BỘ DỮ LIỆU VÀ SẮP XẾP THỨ TỰ (SORT)
    # ---------------------------------------------------------
    print("4. Đang gộp mảng và thực hiện sắp xếp đa tầng...")
    data_rows = []
    for original_name, role in teacher_main_role.items():
        c_name = clean_name(original_name)
        old_data = existing_data.get(c_name, [])
        hr_info = hr_map.get(c_name, {})

        level = hr_info.get("level")
        if level is None: level = old_data[0] if len(old_data) > 0 else ""
        coso = hr_info.get("coso")
        if coso is None: coso = old_data[1] if len(old_data) > 1 else ""

        row_data = [original_name, role, level, coso]
        if len(old_data) > 2: row_data.extend(old_data[2:])
        else:
            if extra_headers: row_data.extend([""] * len(extra_headers))
        data_rows.append(row_data)

    data_rows.sort(key=lambda x: (
        remove_accents(x[3]).lower(), 
        remove_accents(x[1]).lower(), 
        get_level_weight(x[2])
    ))

    final_headers = ["Tên giáo viên", "Chức vụ", "Level", "Cơ Sở Trực Thuộc"]
    if extra_headers: final_headers.extend(extra_headers)
    final_output = [final_headers] + data_rows

    # ---------------------------------------------------------
    # BƯỚC 5: ĐẨY LÊN GOOGLE SHEETS
    # ---------------------------------------------------------
    print("5. Đang cập nhật danh sách đã sắp xếp lên Google Sheets...")
    sheet.values().clear(spreadsheetId=REPORT_SPREADSHEET_ID, range='Auto_Giaovien!A:Z').execute()
    sheet.values().update(
        spreadsheetId=REPORT_SPREADSHEET_ID, range='Auto_Giaovien!A1',
        valueInputOption='USER_ENTERED', body={'values': final_output}
    ).execute()

    # ---------------------------------------------------------
    # BƯỚC 6: ÁP DỤNG ĐỊNH DẠNG MÀU SẮC DỰA VÀO CƠ SỞ
    # ---------------------------------------------------------
    print("6. Đang thiết lập tự động tô màu theo cụm Cơ sở...")
    
    # 6.1. Lấy Sheet ID ẩn của Tab "Auto_Giaovien"
    spreadsheet_info = sheet.get(spreadsheetId=REPORT_SPREADSHEET_ID).execute()
    sheet_id = None
    for s in spreadsheet_info.get('sheets', []):
        if s.get("properties", {}).get("title") == "Auto_Giaovien":
            sheet_id = s.get("properties", {}).get("sheetId")
            break

    if sheet_id is not None:
        # Lập danh sách các cơ sở duy nhất và gán màu luân phiên
        unique_bases = []
        for row in data_rows:
            if row[3] not in unique_bases: unique_bases.append(row[3])
                
        base_colors = {}
        for i, base in enumerate(unique_bases):
            base_colors[base] = COLORS[i % len(COLORS)]
            
        format_requests = []
        total_cols = len(final_headers)
        
        # Request 1: Tô màu xám, in đậm cho hàng tiêu đề
        format_requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": 0, "endRowIndex": 1, "startColumnIndex": 0, "endColumnIndex": total_cols},
                "cell": {"userEnteredFormat": {
                    "backgroundColor": {"red": 0.85, "green": 0.85, "blue": 0.85},
                    "textFormat": {"bold": True}
                }},
                "fields": "userEnteredFormat(backgroundColor,textFormat)"
            }
        })
        
        # Request 2: Gom nhóm các dòng cùng 1 cơ sở để tô màu chung
        current_start_row = 1
        last_base = None
        for i, row in enumerate(data_rows):
            base = row[3]
            if base != last_base:
                if last_base is not None:
                    format_requests.append({
                        "repeatCell": {
                            "range": {"sheetId": sheet_id, "startRowIndex": current_start_row, "endRowIndex": i + 1, "startColumnIndex": 0, "endColumnIndex": total_cols},
                            "cell": {"userEnteredFormat": {"backgroundColor": base_colors[last_base]}},
                            "fields": "userEnteredFormat.backgroundColor"
                        }
                    })
                current_start_row = i + 1
                last_base = base
                
        # Tô màu cho nhóm cơ sở cuối cùng
        if last_base is not None:
            format_requests.append({
                "repeatCell": {
                    "range": {"sheetId": sheet_id, "startRowIndex": current_start_row, "endRowIndex": len(data_rows) + 1, "startColumnIndex": 0, "endColumnIndex": total_cols},
                    "cell": {"userEnteredFormat": {"backgroundColor": base_colors[last_base]}},
                    "fields": "userEnteredFormat.backgroundColor"
                }
            })
            
        # Request 3: Xóa màu nền các dòng trống bên dưới (nếu có)
        format_requests.append({
            "repeatCell": {
                "range": {"sheetId": sheet_id, "startRowIndex": len(data_rows) + 1, "startColumnIndex": 0, "endColumnIndex": total_cols},
                "cell": {"userEnteredFormat": {"backgroundColor": {"red": 1.0, "green": 1.0, "blue": 1.0}}},
                "fields": "userEnteredFormat.backgroundColor"
            }
        })

        # Thực thi lệnh đổi màu
        sheet.batchUpdate(
            spreadsheetId=REPORT_SPREADSHEET_ID,
            body={"requests": format_requests}
        ).execute()

    print(f"✅ HOÀN TẤT! Đã đồng bộ và phân màu cho {len(data_rows)} Giáo viên.")

if __name__ == '__main__':
    main()