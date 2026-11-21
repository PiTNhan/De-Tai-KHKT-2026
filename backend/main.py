from fastapi import FastAPI
from fastapi import HTTPException
from services.Database_reader import lay_bai
app = FastAPI()
CAC_PHAN = [
    "khai_niem",
    "tinh_chat",
    "cong_thuc",
    "ky_nang",
    "dang_bai"
]
def tim_muc(bai, ma_muc):
    for muc in bai.get("muc", []):
        if muc.get("id") == ma_muc:
            return muc
    return None

@app.get("/")
def trang_chu():
    return {"message": "Hello, World!"}
@app.get("/bai-hoc/{ma_bai}")
def lay_bai_hoc(ma_bai: str):
    danh_sach = lay_bai()
    for bai in danh_sach:
        if bai.get("id") == ma_bai:
            return bai
    raise HTTPException(
        status_code=404,
        detail="Khong tim thay bai hoc"
    )
@app.get("/bai-hoc/{ma_bai}/muc/{ma_muc}")
def lay_muc(ma_bai: str, ma_muc: str):
    danh_sach = lay_bai()
    for bai in danh_sach:
        if bai.get("id") == ma_bai:
            muc = tim_muc(bai, ma_muc)
            if muc is None:
                raise HTTPException(status_code=404, detail="Mục không tồn tại")
            return muc
    raise HTTPException(
        status_code=404,
        detail="Khong tim thay bai hoc"
    )
@app.get("/bai-hoc/{ma_bai}/muc/{ma_muc}/{phan}")
def lay_phan(ma_bai: str, ma_muc: str, phan: str):
    if phan not in CAC_PHAN:
        raise HTTPException(status_code=400, detail="Phần không hợp lệ")
    danh_sach = lay_bai()
    for bai in danh_sach:
        if bai.get("id") == ma_bai:
            muc = tim_muc(bai, ma_muc)
            if muc is None:
                raise HTTPException(status_code=404, detail="Mục không tồn tại")
            return {
                "id_bai": ma_bai,
                "id_muc": ma_muc,
                "loai_noi_dung": phan,
                "du_lieu": muc.get(phan, [])
            }
    raise HTTPException(
        status_code=404,
        detail="Khong tim thay bai hoc"
    )
@app.get("/bai-hoc")
def danh_sach_bai_hoc():
    danh_sach = lay_bai()
    return{
        "tong_so_bai": len(danh_sach),
        "danh_sach":[
            {
                "id": bai["id"],
                "mon": bai["mon"],
                "lop": bai["lop"],
                "chuong": bai["chuong"]["ten"],
                "ten_bai": bai["bai"]["ten"],

            }
            for bai in danh_sach
        ]
    }
@app.get("/tim-kiem")
def tim_kiem(q: str):
    danh_sach = lay_bai()
    ket_qua = []
    tu_khoa = q.strip().lower()
    if not tu_khoa:
        raise HTTPException(status_code=400, detail="Từ khóa tìm kiếm không hợp lệ")
    for bai in danh_sach:
        for muc in bai.get("muc", []):
            noi_dung_tim_kiem = [
                bai["bai"]["ten"],
                muc.get("ten", "")
            ]
            for phan in CAC_PHAN:
                noi_dung_tim_kiem.extend(str(item) for item in muc.get(phan, []))
            noi_dung = " ".join(noi_dung_tim_kiem).lower()
            if tu_khoa in noi_dung:
                ket_qua.append({
                    "id_bai": bai["id"],
                    "ten_bai": bai["bai"]["ten"],
                    "id_muc": muc["id"],
                    "ten_muc": muc["ten"]
                })
    return {
        "tu_khoa": q,
        "tong_so_ket_qua": len(ket_qua),
        "ket_qua": ket_qua
    }
