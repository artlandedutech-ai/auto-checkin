// ==========================================
// 6. TẠO TÊN & CHỨC VỤ GIÁO VIÊN (LOGIC TỪ PYTHON) - KHÔNG ĐỔI
// ==========================================
function taoDuLieuGiaoVien() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const dataSheet = ss.getSheetByName("Khách hàng");
  if (!dataSheet) throw new Error("Cần Tab 'Khách hàng'!");
  
  const data = dataSheet.getDataRange().getValues();
  const rawHeaders = data[0];

  let validColIndices = [];
  let headers = [];
  let seen = new Set();
  for(let i = 0; i < rawHeaders.length; i++) {
    let name = rawHeaders[i] ? rawHeaders[i].toString().trim() : "";
    if (name !== "" && !seen.has(name.toLowerCase()) && !EXCLUDE_COLUMNS.includes(name.toLowerCase())) {
        seen.add(name.toLowerCase());
        validColIndices.push(i);
        headers.push(name);
    }
  }

  const idxGV = findColumnIndex(headers, "Giáo Viên Phụ Trách"); 
  const idxTrangThai = findColumnIndex(headers, "Trạng thái (Mối quan hệ)");
  const idxMau = findColumnIndex(headers, "Lịch học LT Màu");
  const idxChi = findColumnIndex(headers, "Lịch học LT Chì");
  const idxCD = findColumnIndex(headers, "Lịch học Chuyên đề");
  const idxTN = findColumnIndex(headers, "Lịch học Thiếu nhi");

  let teacherScore = {};

  for (let i = 1; i < data.length; i++) {
    let rawRow = data[i];
    let row = validColIndices.map(index => rawRow[index]);

    let gvStr = (idxGV !== -1 && row[idxGV]) ? row[idxGV].toString().trim() : "";
    if (!gvStr || !laTenNhanSuHopLe(gvStr)) continue;

    let gvNames = gvStr.split(',').map(g => g.trim()).filter(g => g !== "");
    let rolesInThisRow = [];

    if (idxMau !== -1 && row[idxMau] && row[idxMau].toString().trim() !== "") rolesInThisRow.push("Giáo viên Luyện thi Màu");
    if (idxChi !== -1 && row[idxChi] && row[idxChi].toString().trim() !== "") rolesInThisRow.push("Giáo viên Luyện thi Chì");
    if (idxCD !== -1 && row[idxCD] && row[idxCD].toString().trim() !== "") rolesInThisRow.push("Giáo viên Chuyên đề");
    if (idxTN !== -1 && row[idxTN] && row[idxTN].toString().trim() !== "") rolesInThisRow.push("Giáo viên Thiếu nhi");

    if (rolesInThisRow.length === 0 && idxTrangThai !== -1) {
      let trangThai = row[idxTrangThai] ? row[idxTrangThai].toString().toUpperCase() : "";
      if (["A1", "A2", "A3"].some(x => trangThai.includes(x))) {
        rolesInThisRow.push("Giáo viên Luyện thi Màu"); rolesInThisRow.push("Giáo viên Luyện thi Chì");
      } else if (["B1", "B2"].some(x => trangThai.includes(x))) {
        rolesInThisRow.push("Giáo viên Thiếu nhi");
      } else if (trangThai.includes("B3")) {
        rolesInThisRow.push("Giáo viên Chuyên đề");
      }
    }

    if (rolesInThisRow.length === 0) rolesInThisRow.push("Chưa phân loại");

    gvNames.forEach(name => {
      if (!teacherScore[name]) teacherScore[name] = {};
      rolesInThisRow.forEach(role => { teacherScore[name][role] = (teacherScore[name][role] || 0) + 1; });
    });
  }

  const reportSs = getReportFile();
  let wsGv = reportSs.getSheetByName("Auto_Giaovien") || reportSs.insertSheet("Auto_Giaovien");

  // =========================================================
  // BẮT ĐẦU LOGIC ĐIỀU CHỈNH: BẢO TOÀN CÁC CỘT DỮ LIỆU KHÁC
  // =========================================================
  let existingDataMap = {};
  let additionalHeaders = [];

  if (wsGv.getLastRow() > 0 && wsGv.getLastColumn() > 0) {
    const oldData = wsGv.getDataRange().getValues();
    const maxCols = oldData[0].length;

    if (maxCols > 2) {
      additionalHeaders = oldData[0].slice(2);
    }

    for (let i = 1; i < oldData.length; i++) {
      let row = oldData[i];
      let teacherName = row[0] ? row[0].toString().trim() : "";
      if (teacherName) {
        existingDataMap[teacherName] = row.slice(2); 
      }
    }
  }

  let gvExport = [["Tên giáo viên", "Chức vụ"].concat(additionalHeaders)];

  for (let name in teacherScore) {
    let scores = teacherScore[name];
    let mainRole = "Chưa phân loại";
    let maxScore = -1;
    for (let role in scores) {
      if (scores[role] > maxScore) { maxScore = scores[role]; mainRole = role; }
    }

    let newRow = [name, mainRole];

    if (existingDataMap[name]) {
      newRow = newRow.concat(existingDataMap[name]);
    } else {
      newRow = newRow.concat(new Array(additionalHeaders.length).fill(""));
    }
    gvExport.push(newRow);
  }

  wsGv.clear();
  
  const totalCols = gvExport[0].length;
  wsGv.getRange(1, 1, gvExport.length, totalCols).setValues(gvExport);
  wsGv.getRange(1, 1, 1, totalCols).setBackground("#e0e0e0").setFontWeight("bold");
  wsGv.autoResizeColumns(1, totalCols);
  // =========================================================
  // KẾT THÚC LOGIC ĐIỀU CHỈNH
  // =========================================================

  return { msg: "Tạo dữ liệu Chức Vụ thành công!", url: reportSs.getUrl() };
}