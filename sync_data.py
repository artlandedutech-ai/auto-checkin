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
    'Q1': 'https://docs.google.com/spreadsheets/d/14HUnJ5GofNlNzPvjrVnlna9_-6Z8wo6tdzgPSV_oXYY/edit',
    'AC': 'https://docs.google.com/spreadsheets/d/1wxXtrzhVT4vDSIQHhtMtCp9aapjA0D5OTgvtfBE46QU/edit',
    'DS1': 'https://docs.google.com/spreadsheets/d/1w-C05U58w4StjoCU_uvHlAejlIIa1wfnzESq7ht06n0/edit',
    'PVX': 'https://docs.google.com/spreadsheets/d/1ny8Av_wb_oQ_R21oL9ZmmhEza036Hru_VCG8Xr8qlAQ/edit',
    'NS': 'https://docs.google.com/spreadsheets/d/1Ix3tXM6_J25mQtAcRZfUdnaMeOsbDxt1q6D9bVZuF7U/edit',
}

def get_or_create_sheet(spreadsheet, sheet_name):
    for ws in spreadsheet.worksheets():
        if ws.title.strip().lower() == sheet_name.strip().lower(): return ws
    return spreadsheet.add_worksheet(title=sheet_name, rows=1000, cols=50)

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
            
            # --- TÁC VỤ 1: Khách hàng ---
            source_kh_sheet = master_ss.worksheet(district)
            kh_data = source_kh_sheet.get_all_values()
            ws_kh = get_or_create_sheet(target_ss, "Auto_Khachhang")
            ws_kh.clear()
            if kh_data: ws_kh.update(range_name='A1', values=kh_data)
            print("  ✔ Đã cập nhật: Auto_Khachhang")

            # --- TÁC VỤ 2: Đơn hàng ---
            try:
                source_dh_sheet = master_ss.worksheet(f"DH-{district}")
                dh_data = source_dh_sheet.get_all_values()
                ws_dh = get_or_create_sheet(target_ss, "Auto_Donhang")
                ws_dh.clear()
                if dh_data: ws_dh.update(range_name='A1', values=dh_data)
                print("  ✔ Đã cập nhật: Auto_Donhang")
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
                    gv_string = row[idx_gv].strip()
                    if not gv_string: continue
                    
                    gv_names = [g.strip() for g in gv_string.split(',')]
                    roles_in_this_row = []

                    # Ưu tiên lịch học cụ thể
                    if idx_mau != -1 and len(row) > idx_mau and row[idx_mau].strip(): roles_in_this_row.append("Giáo viên Luyện thi Màu")
                    if idx_chi != -1 and len(row) > idx_chi and row[idx_chi].strip(): roles_in_this_row.append("Giáo viên Luyện thi Chì")
                    if idx_cd != -1 and len(row) > idx_cd and row[idx_cd].strip(): roles_in_this_row.append("Giáo viên Chuyên đề")
                    if idx_tn != -1 and len(row) > idx_tn and row[idx_tn].strip(): roles_in_this_row.append("Giáo viên Thiếu nhi")

                    # Dự phòng bằng Nhóm Lớp
                    if not roles_in_this_row:
                        nhom = row[idx_nhom].upper() if (idx_nhom != -1 and len(row) > idx_nhom) else ""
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

                # TẠO DANH SÁCH GIÁO VIÊN VÀ SẮP XẾP THEO ALPHABET
                gv_export = [["Tên giáo viên", "Chức vụ"]]
                
                # Sắp xếp dictionary dựa trên tên giáo viên sau khi đã loại bỏ dấu tiếng Việt
                sorted_teachers = sorted(teacher_score.items(), key=lambda item: no_accent(item[0]))
                
                for name, scores in sorted_teachers:
                    main_role = max(scores, key=scores.get) if scores else "Chưa phân loại"
                    gv_export.append([name, main_role])
                
                ws_gv = get_or_create_sheet(target_ss, "Auto_Giaovien")
                ws_gv.batch_clear(["A:B"])
                ws_gv.update(range_name='A1', values=gv_export)
                try: 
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