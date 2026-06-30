import gspread
import schedule
import time
import unicodedata

# Hàm khử dấu tiếng Việt để tìm cột và sắp xếp chính xác
def no_accent(s):
    if not s: return ""
    s = s.lower().strip()
    s = unicodedata.normalize('NFD', s)
    s = "".join([c for c in s if unicodedata.category(c) != 'Mn'])
    return s.replace('đ', 'd')

print("⏳ Đang kiểm tra quyền xác thực Google...")
try:
    client = gspread.oauth(
        credentials_filename='client_secret.json',
        authorized_user_filename='authorized_user.json'
    )
    print("✅ Xác thực thành công!")
except Exception as e:
    print(f"❌ Lỗi xác thực: {e}")
    exit()

MASTER_FILE_URL = 'https://docs.google.com/spreadsheets/d/1HDqV74N8-i7FIQ4QVYfGMHuF0JdwSsVokiADXPPd-as/edit'

DISTRICT_CONFIG = {
    'LDT': 'https://docs.google.com/spreadsheets/d/15weOoKn87DYXiiPQJF_2uGST12--42YJP1fOrrx2FwU/edit',
    'Q5': 'https://docs.google.com/spreadsheets/d/1MWIErJuDO8Q_RFC2db9cj-cPH8HqWQPr32CFRXAR8lo/edit',
    'ONL': 'https://docs.google.com/spreadsheets/d/1SQGjDDPL9IMBVbwjkTAZ2eLVRFZA9UN-ibHEZcn2EuQ/edit',
    'PN': 'https://docs.google.com/spreadsheets/d/1mwPH4p32554toj4IOFDAO5OxeGe9OIbjI4uxq0Umqg0/edit',
    'Q1': 'https://docs.google.com/spreadsheets/d/10zNUv4YP8ny9fvxOZZ6jaHX5zYPBH07036hpB03Xc6I/edit',
    'AC': 'https://docs.google.com/spreadsheets/d/1wxXtrzhVT4vDSIQHhtMtCp9aapjA0D5OTgvtfBE46QU/edit',
    'DS1': 'https://docs.google.com/spreadsheets/d/1w-C05U58w4StjoCU_uvHlAejlIIa1wfnzESq7ht06n0/edit',
    'PVX': 'https://docs.google.com/spreadsheets/d/1ny8Av_wb_oQ_R21oL9ZmmhEza036Hru_VCG8Xr8qlAQ/edit',
    'NS': 'https://docs.google.com/spreadsheets/d/1Ix3tXM6_J25mQtAcRZfUdnaMeOsbDxt1q6D9bVZuF7U/edit',
}

def get_or_create_sheet(spreadsheet, sheet_name):
    for ws in spreadsheet.worksheets():
        if ws.title.strip().lower() == sheet_name.strip().lower(): return ws
    return spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=50)

# --- HÀM ĐỒNG BỘ TOÀN VẸN DỮ LIỆU + ĐỊNH DẠNG (TRƯỜNG HỢP 1) ---
def sync_sheet_with_formatting(source_sheet, target_ss, target_sheet_name):
    # 1. Tìm hoặc tạo sheet đích (Giữ nguyên ID để không đứt công thức/AppSheet)
    ws_target = get_or_create_sheet(target_ss, target_sheet_name)
    
    # 2. Đo đạc kích thước thực tế của dữ liệu nguồn để chuẩn bị mở rộng lưới
    source_rows = source_sheet.row_count
    source_cols = source_sheet.col_count
    
    # 3. Tạo một bản sao tạm thời từ Master sang file Đích
    res = source_sheet.copy_to(target_ss.id)
    temp_sheet_id = res['sheetId']
    
    try:
        # 4. Gửi yêu cầu đồng bộ xử lý hàng loạt (Batch Update)
        body = {
            "requests": [
                {
                    # [XỬ LÝ 1]: Xóa sạch hoàn toàn cả CHỮ (Value) và MÀU NỀN CŨ (Format) trên sheet đích
                    "updateCells": {
                        "range": {"sheetId": ws_target.id},
                        "fields": "userEnteredValue,userEnteredFormat" 
                    }
                },
                {
                    # [XỬ LÝ 2]: Kéo giãn kích thước dòng/cột của sheet đích khớp 100% với file Master
                    "updateSheetProperties": {
                        "properties": {
                            "sheetId": ws_target.id,
                            "gridProperties": {
                                "rowCount": source_rows,
                                "columnCount": source_cols
                            }
                        },
                        "fields": "gridProperties(rowCount,columnCount)"
                    }
                },
                {
                    # [XỬ LÝ 3]: Dán đè toàn bộ dữ liệu kèm màu sắc, viền, font chữ mới từ bản sao sang
                    "copyPaste": {
                        "source": {"sheetId": temp_sheet_id},
                        "destination": {
                            "sheetId": ws_target.id, 
                            "startRowIndex": 0, 
                            "startColumnIndex": 0
                        },
                        "pasteType": "PASTE_NORMAL", # Giữ nguyên định dạng màu từ file gốc
                        "pasteOrientation": "NORMAL"
                    }
                }
            ]
        }
        target_ss.batch_update(body)
        
    finally:
        # 5. DỌN DẸP: Ép hệ thống bắt buộc phải xóa bản sao tạm thời để không để lại tab rác
        try:
            temp_ws = target_ss.get_worksheet_by_id(temp_sheet_id)
            target_ss.del_worksheet(temp_ws)
        except Exception:
            pass

def sync_dual_data():
    print("\n--------------------------------------------------")
    print(f"🔄 BẮT ĐẦU CHU KỲ ĐỒNG BỘ: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("--------------------------------------------------")
    
    try: 
        master_ss = client.open_by_url(MASTER_FILE_URL)
    except Exception as e: 
        print(f"❌ Lỗi File Master: {e}")
        return

    for district, target_url in DISTRICT_CONFIG.items():
        try:
            print(f"▶ Xử lý cơ sở: {district}")
            target_ss = client.open_by_url(target_url)
            
            # --- TÁC VỤ 1: Khách hàng (Áp dụng Trường hợp 1) ---
            source_kh_sheet = master_ss.worksheet(district)
            kh_data = source_kh_sheet.get_all_values() 
            
            sync_sheet_with_formatting(source_kh_sheet, target_ss, "Auto_Khachhang")
            print("  ✔ Đã cập nhật (Kèm định dạng): Auto_Khachhang")

            # --- TÁC VỤ 2: Đơn hàng (Áp dụng Trường hợp 1) ---
            try:
                source_dh_sheet = master_ss.worksheet(f"DH-{district}")
                sync_sheet_with_formatting(source_dh_sheet, target_ss, "Auto_Donhang")
                print("  ✔ Đã cập nhật (Kèm định dạng): Auto_Donhang")
            except: 
                print(f"  ⚠️ Bỏ qua Auto_Donhang (Không có tab DH-{district})")

            # --- TÁC VỤ 3: Tách môn Chì / Màu & Đếm số phiếu GV ---
            if kh_data and len(kh_data) > 1:
                headers = [no_accent(h) for h in kh_data[0]]
                idx_gv = headers.index('giao vien phu trach') if 'giao vien phu trach' in headers else -1
                idx_nhom = headers.index('trang thai (moi quan he)') if 'trang thai (moi quan he)' in headers else -1
                idx_mau = headers.index('lich hoc lt mau') if 'lich hoc lt mau' in headers else -1
                idx_chi = headers.index('lich hoc lt chi') if 'lich hoc lt chi' in headers else -1
                idx_cd = headers.index('lich hoc chuyen de') if 'lich hoc chuyen de' in headers else -1
                idx_tn = headers.index('lich hoc thieu nhi') if 'lich hoc thieu nhi' in headers else -1

                teacher_score = {}
                
                for row in kh_data[1:]:
                    if idx_gv == -1 or len(row) <= idx_gv: continue
                    
                    # 1. Lấy trạng thái của học viên hiện tại
                    trang_thai = row[idx_nhom].strip() if (idx_nhom != -1 and len(row) > idx_nhom) else ""
                    
                    # 2. KIỂM TRA ĐIỀU KIỆN: Bỏ qua nếu trạng thái chứa "H3" hoặc "H1"
                    if "H3" in trang_thai or "H1" in trang_thai:
                        continue

                    gv_string = row[idx_gv].strip()
                    if not gv_string: continue
                    
                    gv_names = [g.strip() for g in gv_string.split(',')]
                    roles_in_this_row = []

                    # 3. Lấy lại biến 'nhom' cho phần logic phân loại bên dưới (để đồng nhất với code cũ)
                    nhom = trang_thai.upper()

                    if idx_mau != -1 and len(row) > idx_mau and row[idx_mau].strip(): roles_in_this_row.append("Giáo viên Luyện thi Màu")
                    if idx_chi != -1 and len(row) > idx_chi and row[idx_chi].strip(): roles_in_this_row.append("Giáo viên Luyện thi Chì")
                    if idx_cd != -1 and len(row) > idx_cd and row[idx_cd].strip(): roles_in_this_row.append("Giáo viên Chuyên đề")
                    if idx_tn != -1 and len(row) > idx_tn and row[idx_tn].strip(): roles_in_this_row.append("Giáo viên Thiếu nhi")

                    if not roles_in_this_row:
                        # Sử dụng biến 'nhom' đã được gán ở bước 3
                        if any(x in nhom for x in ["A1", "A2", "A3"]): 
                            roles_in_this_row.append("Giáo viên Luyện thi Màu")
                            roles_in_this_row.append("Giáo viên Luyện thi Chì")
                        elif any(x in nhom for x in ["B1", "B2"]): roles_in_this_row.append("Giáo viên Thiếu nhi")
                        elif "B3" in nhom: roles_in_this_row.append("Giáo viên Chuyên đề")

                    if not roles_in_this_row: roles_in_this_row.append("Chưa phân loại")

                    for name in gv_names:
                        if not name: continue
                        if name not in teacher_score: teacher_score[name] = {}
                        for role in roles_in_this_row:
                            teacher_score[name][role] = teacher_score[name].get(role, 0) + 1

                gv_export = [["Tên giáo viên", "Chức vụ"]]
                sorted_teachers = sorted(teacher_score.items(), key=lambda item: no_accent(item[0]))
                
                for name, scores in sorted_teachers:
                    main_role = max(scores, key=scores.get) if scores else "Chưa phân loại"
                    gv_export.append([name, main_role])
                
                ws_gv = get_or_create_sheet(target_ss, "Auto_Giaovien")
                ws_gv.batch_clear(["A:B"])
                ws_gv.update(range_name='A1', values=gv_export)
                try: 
                    # Đổ định dạng xám in đậm tiêu chuẩn cho tab giáo viên
                    ws_gv.format('A1:B1', {'textFormat': {'bold': True}, 'backgroundColor': {'red': 0.9, 'green': 0.9, 'blue': 0.9}})
                except: 
                    pass
                print(f"  ✔ Đã cập nhật: Auto_Giaovien ({len(gv_export)-1} GV)")

        except Exception as e: 
            print(f"  ❌ Lỗi cơ sở {district}: {e}")
        
        print(f"  ⏳ Tạm nghỉ 8 giây để tránh quá tải Google API...")
        time.sleep(8)

if __name__ == "__main__":
    print("\n🚀 ĐANG BẮT ĐẦU ĐỒNG BỘ DỮ LIỆU...")
    sync_dual_data()
    print("\n✅ ĐÃ HOÀN TẤT ĐỒNG BỘ CHO CHU KỲ NÀY!")