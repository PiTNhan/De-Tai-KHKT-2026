import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File
from pydantic import BaseModel, Field

from services.Text_processor import lam_sach_van_ban
from services.Outline_analyzer import phan_tich_de_cuong
from services.Document_reader import doc_noi_dung
from services.Database_reader import lay_bai, lay_danh_sach_kien_thuc
from services.Knowledge_Profile import lay_ho_so_knowledge, lay_lich_su_kiem_tra
from services.Knowledge_Assessor import tao_de_kiem_tra, cham_bai
from services.Knowledge_Exam_Manager import (
    tao_phien_kiem_tra,
    lay_phien_kiem_tra,
    luu_ket_qua_phien
)
from services.Knowledge_Gap_Analyzer import phan_tich_khoang_trong_knowledge


app = FastAPI(
    title="He thong AI ho tro on tap",
    version="1.1.0"
)

CAC_PHAN = [
    "khai_niem",
    "tinh_chat",
    "cong_thuc",
    "ky_nang",
    "dang_bai"
]


class YeuCauTaoDe(BaseModel):
    ma_hoc_sinh: str = Field(min_length=1, max_length=128)
    mon: str | None = None
    phan_mon: str | None = None
    so_cau: int = Field(default=10, ge=1, le=100)
    do_kho: str | None = None
    seed: int | None = None


class YeuCauChamBai(BaseModel):
    ma_hoc_sinh: str = Field(min_length=1, max_length=128)
    cau_tra_loi: dict[str, str]


class YeuCauPhanTichDeCuong(BaseModel):
    van_ban: str = Field(min_length=1)
    mon: str | None = None
    phan_mon: str | None = None
    top_k_moi_doan: int = Field(default=3, ge=1, le=10)


def tim_muc(bai, ma_muc):
    for muc in bai.get("muc", []):
        if muc.get("id") == ma_muc:
            return muc
    return None


def lay_ho_so_hoc_sinh(ma_hoc_sinh):
    if not ma_hoc_sinh.strip():
        raise HTTPException(
            status_code=400,
            detail="Mã học sinh không hợp lệ"
        )

    danh_sach = lay_danh_sach_kien_thuc()
    return lay_ho_so_knowledge(ma_hoc_sinh, danh_sach)


@app.get("/")
def trang_chu():
    return {
        "message": "He thong AI ho tro on tap dang hoat dong"
    }


@app.get("/bai-hoc/{ma_bai}")
def lay_bai_hoc(ma_bai: str):
    danh_sach = lay_bai()
    for bai in danh_sach:
        if bai.get("id") == ma_bai:
            return bai
    raise HTTPException(status_code=404, detail="Khong tim thay bai hoc")


@app.get("/bai-hoc/{ma_bai}/muc/{ma_muc}")
def lay_muc(ma_bai: str, ma_muc: str):
    danh_sach = lay_bai()
    for bai in danh_sach:
        if bai.get("id") == ma_bai:
            muc = tim_muc(bai, ma_muc)
            if muc is None:
                raise HTTPException(status_code=404, detail="Muc khong ton tai")
            return muc
    raise HTTPException(status_code=404, detail="Khong tim thay bai hoc")


@app.get("/bai-hoc/{ma_bai}/muc/{ma_muc}/{phan}")
def lay_phan(ma_bai: str, ma_muc: str, phan: str):
    if phan not in CAC_PHAN:
        raise HTTPException(status_code=400, detail="Phan khong hop le")

    danh_sach = lay_bai()
    for bai in danh_sach:
        if bai.get("id") == ma_bai:
            muc = tim_muc(bai, ma_muc)
            if muc is None:
                raise HTTPException(status_code=404, detail="Muc khong ton tai")
            return {
                "id_bai": ma_bai,
                "id_muc": ma_muc,
                "loai_noi_dung": phan,
                "du_lieu": muc.get(phan, [])
            }
    raise HTTPException(status_code=404, detail="Khong tim thay bai hoc")


@app.get("/bai-hoc")
def danh_sach_bai_hoc():
    danh_sach = lay_bai()
    return {
        "tong_so_bai": len(danh_sach),
        "danh_sach": [
            {
                "id": bai["id"],
                "mon": bai["mon"],
                "lop": bai["lop"],
                "chuong": bai["chuong"]["ten"],
                "ten_bai": bai["bai"]["ten"]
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
        raise HTTPException(status_code=400, detail="Tu khoa tim kiem khong hop le")

    for bai in danh_sach:
        for muc in bai.get("muc", []):
            noi_dung_tim_kiem = [bai["bai"]["ten"], muc.get("ten", "")]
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


@app.post("/tai-lieu")
async def tai_lieu(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Ten file khong hop le")

    duoi_file = Path(file.filename).suffix.lower()
    if duoi_file not in [".pdf", ".docx"]:
        raise HTTPException(
            status_code=400,
            detail="Chi chap nhan file PDF va DOCX"
        )

    noi_dung = await file.read()
    if not noi_dung:
        raise HTTPException(status_code=400, detail="File rong hoac khong the doc")

    van_ban = doc_noi_dung(noi_dung, duoi_file)
    if not van_ban or not van_ban.strip():
        raise HTTPException(
            status_code=400,
            detail="Khong trich xuat duoc noi dung tai lieu"
        )

    van_ban = lam_sach_van_ban(van_ban)
    ket_qua_phan_tich = phan_tich_de_cuong(van_ban)

    return {
        "filename": file.filename,
        "dinh_dang": duoi_file,
        "dung_luong": round(len(noi_dung) / (1024 ** 2), 2),
        "noi_dung": van_ban.splitlines(),
        "phan_tich": ket_qua_phan_tich,
        "thong_bao": "File da duoc tai len thanh cong"
    }


@app.get("/knowledge/{ma_hoc_sinh}")
def xem_ho_so_knowledge(ma_hoc_sinh: str):
    return lay_ho_so_hoc_sinh(ma_hoc_sinh)


@app.get("/knowledge/{ma_hoc_sinh}/thong-ke")
def thong_ke_knowledge(ma_hoc_sinh: str):
    ho_so = lay_ho_so_hoc_sinh(ma_hoc_sinh)
    return ho_so["tong_quan"]


@app.get("/knowledge/{ma_hoc_sinh}/yeu")
def kien_thuc_can_cung_co(ma_hoc_sinh: str):
    ho_so = lay_ho_so_hoc_sinh(ma_hoc_sinh)
    danh_sach = ho_so["danh_sach_kien_thuc"]

    ket_qua = [
        item for item in danh_sach
        if item.get("muc_do") in ["dang_cung_co", "chua_nam_vung"]
    ]

    return {
        "ma_hoc_sinh": ma_hoc_sinh,
        "tong_so": len(ket_qua),
        "kien_thuc": ket_qua
    }


@app.get("/knowledge/{ma_hoc_sinh}/chua-danh-gia")
def kien_thuc_chua_danh_gia(ma_hoc_sinh: str):
    ho_so = lay_ho_so_hoc_sinh(ma_hoc_sinh)
    danh_sach = ho_so["danh_sach_kien_thuc"]

    ket_qua = [
        item for item in danh_sach
        if item.get("muc_do") == "chua_danh_gia"
    ]

    return {
        "ma_hoc_sinh": ma_hoc_sinh,
        "tong_so": len(ket_qua),
        "kien_thuc": ket_qua
    }


@app.get("/knowledge/{ma_hoc_sinh}/lich-su")
def lich_su_kiem_tra(ma_hoc_sinh: str, gioi_han: int = 20):
    try:
        return {
            "ma_hoc_sinh": ma_hoc_sinh,
            "lich_su": lay_lich_su_kiem_tra(ma_hoc_sinh, gioi_han)
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/kiem-tra/tao")
def tao_kiem_tra(request: YeuCauTaoDe):
    try:
        danh_sach = lay_danh_sach_kien_thuc()
        de = tao_de_kiem_tra(
            danh_sach_kien_thuc=danh_sach,
            mon=request.mon,
            phan_mon=request.phan_mon,
            so_cau=request.so_cau,
            do_kho=request.do_kho,
            seed=request.seed
        )
        ma_hoc_sinh = request.ma_hoc_sinh.strip()
        ma_phien = tao_phien_kiem_tra(ma_hoc_sinh, de["de_noi_bo"])
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {
        "ma_phien": ma_phien,
        "ma_hoc_sinh": ma_hoc_sinh,
        "de_hien_thi": de["de_hien_thi"]
    }


@app.post("/kiem-tra/{ma_phien}/nop")
def nop_bai_kiem_tra(ma_phien: str, request: YeuCauChamBai):
    ma_hoc_sinh = request.ma_hoc_sinh.strip()
    phien = lay_phien_kiem_tra(ma_phien, ma_hoc_sinh)

    if phien is None:
        raise HTTPException(
            status_code=404,
            detail="Khong tim thay phien kiem tra cua hoc sinh nay"
        )

    if phien["trang_thai"] == "da_cham" and phien["ket_qua"] is not None:
        return phien["ket_qua"]

    try:
        ket_qua = cham_bai(
            de_noi_bo=phien["de_noi_bo"],
            cau_tra_loi=request.cau_tra_loi,
            ma_hoc_sinh=ma_hoc_sinh,
            ma_phien=ma_phien
        )
        ket_qua = luu_ket_qua_phien(ma_phien, ma_hoc_sinh, ket_qua)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Khong the cham va luu ket qua: {e}"
        )

    return ket_qua


@app.post("/knowledge/{ma_hoc_sinh}/phan-tich-de-cuong")
def phan_tich_khoang_trong_hoc_sinh(
    ma_hoc_sinh: str,
    request: YeuCauPhanTichDeCuong
):
    try:
        return phan_tich_khoang_trong_knowledge(
            van_ban=request.van_ban,
            ma_hoc_sinh=ma_hoc_sinh,
            mon=request.mon,
            phan_mon=request.phan_mon,
            top_k_moi_doan=request.top_k_moi_doan
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
