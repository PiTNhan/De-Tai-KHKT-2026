import json
from pathlib import Path
THU_MUC_GOC = Path(__file__).resolve().parents[2]
DATABASE_TOAN = THU_MUC_GOC / "database" / "Toan 9"
def lay_bai():
    danh_sach_bai = []
    for file_json in DATABASE_TOAN.rglob("*.json"):
        with open(file_json, "r", encoding="utf-8") as f:
            noi_dung = f.read()
            if not noi_dung.strip():
                continue
            try:
                bai = json.loads(noi_dung)
            except json.JSONDecodeError as e:
                raise ValueError(f"Lỗi khi đọc file {file_json}: {e}" ) from e
            danh_sach_bai.append(bai)
    return danh_sach_bai