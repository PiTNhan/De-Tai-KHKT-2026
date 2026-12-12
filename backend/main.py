
import re
import unicodedata
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote

from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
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
from services.Account_Manager import (
    dang_ky_tai_khoan,
    dang_nhap_tai_khoan,
    dang_xuat_tai_khoan,
    lay_tai_khoan_tu_token,
    luu_lich_su_phan_tich,
    lay_lich_su_phan_tich,
    cap_nhat_tien_do_nhiem_vu,
    lay_tien_do_nhiem_vu
)
from services.Initial_Assessment import (
    tao_bai_danh_gia_ban_dau,
    nop_va_phan_tich_danh_gia_ban_dau
)
from services.AI_Service import kiem_tra_ollama, hoi_ollama
from services.AI_Prompt import tao_prompt_giai_thich
from services.Personalized_Planner import (
    tao_lo_trinh_on_tap,
    lay_lo_trinh_hien_tai,
    dieu_chinh_lo_trinh
)


PROJECT_DIR = Path(__file__).resolve().parents[1]
DATABASE_DIR = PROJECT_DIR / "database"
FRONTEND_DIR = PROJECT_DIR / "Frontend"

IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".webp",
    ".gif", ".svg", ".bmp"
}

IMAGE_KEY_PATTERN = re.compile(
    r"(anh|hinh|image|img|photo|picture)",
    re.IGNORECASE
)

TEN_CAC_PHAN = {
    "khai_niem": "Khái niệm",
    "tinh_chat": "Tính chất",
    "cong_thuc": "Công thức",
    "ky_nang": "Kỹ năng",
    "dang_bai": "Dạng bài"
}

CAC_PHAN = [
    "khai_niem",
    "tinh_chat",
    "cong_thuc",
    "ky_nang",
    "dang_bai"
]


app = FastAPI(
    title="He thong AI ho tro on tap",
    version="1.3.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:5501",
        "http://localhost:5501",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "https://pitnhan.github.io"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

if DATABASE_DIR.is_dir():
    app.mount(
        "/database",
        StaticFiles(directory=str(DATABASE_DIR)),
        name="database"
    )

if FRONTEND_DIR.is_dir():
    app.mount(
        "/frontend-files",
        StaticFiles(directory=str(FRONTEND_DIR)),
        name="frontend-files"
    )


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


class YeuCauTaoLoTrinh(BaseModel):
    ngay_thi: str = Field(min_length=10, max_length=10)
    so_phut_moi_ngay: int = Field(ge=10, le=600)
    cac_thu_hoc: list[str | int]
    van_ban_de_cuong: str | None = None
    danh_sach_id_toan_cuc: list[str] | None = None
    ket_qua_doi_sanh: list[dict] | None = None
    mon: str | None = None
    phan_mon: str | None = None
    thoi_luong_phien_phut: int | None = Field(default=None, ge=10, le=600)
    top_k_moi_doan: int = Field(default=3, ge=1, le=10)
    trong_so: dict[str, float] | None = None
    su_dung_ai: bool = True
    ngay_bat_dau: str | None = None


class YeuCauDangKy(BaseModel):
    ten_dang_nhap: str = Field(min_length=3, max_length=64)
    mat_khau: str = Field(min_length=4, max_length=128)
    ho_ten: str = Field(min_length=1, max_length=128)
    lop: str = Field(default="9", max_length=16)


class YeuCauDangNhap(BaseModel):
    ten_dang_nhap: str = Field(min_length=1, max_length=64)
    mat_khau: str = Field(min_length=1, max_length=128)


class YeuCauDanhGiaBanDau(BaseModel):
    ma_hoc_sinh: str = Field(min_length=1, max_length=128)
    danh_sach_id_toan_cuc: list[str] = Field(default_factory=list)
    mon: str | None = None
    phan_mon: str | None = None
    so_cau_moi_kien_thuc: int = Field(default=3, ge=1, le=5)
    tong_so_cau_toi_da: int = Field(default=20, ge=20, le=25)
    su_dung_lo_trinh: bool = True
    su_dung_ai: bool = True
    seed: int | None = None


class YeuCauNopDanhGiaBanDau(BaseModel):
    ma_hoc_sinh: str = Field(min_length=1, max_length=128)
    cau_tra_loi: dict[str, str]
    su_dung_ai: bool = True


class YeuCauTienDoNhiemVu(BaseModel):
    ma_lo_trinh: str = Field(min_length=1, max_length=128)
    ngay: str = Field(min_length=10, max_length=10)
    nhiem_vu_index: int = Field(ge=0)
    id_toan_cuc: str = Field(min_length=1, max_length=128)
    hoan_thanh: bool


class YeuCauGiaiThichAI(BaseModel):
    cau_hoi: str = Field(min_length=1, max_length=1000)
    id_toan_cuc: str | None = None
    ten_kien_thuc: str | None = None
    noi_dung: str | None = None


class YeuCauDieuChinhLoTrinh(BaseModel):
    ngay_thi: str | None = Field(default=None, min_length=10, max_length=10)
    so_phut_moi_ngay: int | None = Field(default=None, ge=10, le=600)
    cac_thu_hoc: list[str | int] | None = None
    thoi_luong_phien_phut: int | None = Field(default=None, ge=10, le=600)
    trong_so: dict[str, float] | None = None
    su_dung_ai: bool = True
    ngay_bat_dau: str | None = None
    ly_do_tao: str = Field(default="dieu_chinh_sau_kiem_tra", min_length=1, max_length=128)


def tim_muc(bai, ma_muc):
    for muc in bai.get("muc", []):
        if muc.get("id") == ma_muc:
            return muc
    return None


def lay_ho_so_hoc_sinh(ma_hoc_sinh):
    if not ma_hoc_sinh.strip():
        raise HTTPException(
            status_code=400,
            detail="Ma hoc sinh khong hop le"
        )

    danh_sach = lay_danh_sach_kien_thuc()
    return lay_ho_so_knowledge(ma_hoc_sinh, danh_sach)


def chuan_hoa_tim_kiem(text):
    text = str(text).lower().strip()
    text = text.replace("đ", "d")

    text = unicodedata.normalize("NFD", text)

    return "".join(
        char for char in text
        if unicodedata.category(char) != "Mn"
    )


def la_truong_anh(key):
    return bool(IMAGE_KEY_PATTERN.search(str(key)))


def la_duong_dan_anh(value):
    if not isinstance(value, str):
        return False

    value = value.strip()

    if value.startswith(("http://", "https://")):
        return True

    duong_dan = value.split("?")[0].split("#")[0]
    suffix = PurePosixPath(
        duong_dan.replace("\\", "/")
    ).suffix.lower()

    return suffix in IMAGE_EXTENSIONS


def tao_url_anh(duong_dan):
    if not isinstance(duong_dan, str):
        return None

    raw = unquote(duong_dan.strip().strip("\"'"))

    if not raw:
        return None

    if raw.startswith(("http://", "https://")):
        return raw

    raw = raw.replace("\\", "/")
    parts = [part for part in raw.split("/") if part]
    parts_lower = [part.lower() for part in parts]

    candidates = []

    if "database" in parts_lower:
        index = parts_lower.index("database")
        relative = Path(*parts[index + 1:])
        candidates.append(("database", DATABASE_DIR, relative))

    if "frontend" in parts_lower:
        index = parts_lower.index("frontend")
        relative = Path(*parts[index + 1:])
        candidates.append(("frontend-files", FRONTEND_DIR, relative))

    if raw.startswith("/database/"):
        candidates.append((
            "database",
            DATABASE_DIR,
            Path(raw[len("/database/"):])
        ))

    if raw.startswith("/frontend-files/"):
        candidates.append((
            "frontend-files",
            FRONTEND_DIR,
            Path(raw[len("/frontend-files/"):])
        ))

    if not candidates:
        candidates.extend([
            ("database", DATABASE_DIR, Path(raw)),
            ("frontend-files", FRONTEND_DIR, Path(raw))
        ])

    for mount_name, base_dir, relative in candidates:
        try:
            base_resolved = base_dir.resolve()
            file_resolved = (base_dir / relative).resolve()
            relative_path = file_resolved.relative_to(base_resolved)

            if not file_resolved.is_file():
                continue

            encoded_path = quote(
                relative_path.as_posix(),
                safe="/"
            )

            return f"/{mount_name}/{encoded_path}"

        except (ValueError, OSError):
            continue

    file_name = PurePosixPath(raw).name

    if not file_name:
        return None

    matches = []

    for mount_name, base_dir in [
        ("database", DATABASE_DIR),
        ("frontend-files", FRONTEND_DIR)
    ]:
        if not base_dir.is_dir():
            continue

        for candidate in base_dir.rglob(file_name):
            try:
                relative_path = candidate.resolve().relative_to(
                    base_dir.resolve()
                )

                candidate_text = relative_path.as_posix().lower()
                raw_text = raw.lower().lstrip("/")

                if candidate_text.endswith(raw_text):
                    matches.append((
                        mount_name,
                        relative_path
                    ))

            except (ValueError, OSError):
                continue

    if len(matches) == 1:
        mount_name, relative_path = matches[0]

        return (
            f"/{mount_name}/"
            + quote(relative_path.as_posix(), safe="/")
        )

    return None


def tim_anh_trong_du_lieu(du_lieu):
    ket_qua = []
    da_tim_thay = set()

    def duyet(value, ten_truong=""):
        co_truong_anh = la_truong_anh(ten_truong)

        if isinstance(value, dict):
            for key, item in value.items():
                duyet(item, key)

        elif isinstance(value, list):
            for item in value:
                duyet(item, ten_truong)

        elif isinstance(value, str):
            if co_truong_anh or la_duong_dan_anh(value):
                if not la_duong_dan_anh(value):
                    return

                url = tao_url_anh(value)

                if url and url not in da_tim_thay:
                    da_tim_thay.add(url)

                    ket_qua.append({
                        "url": url,
                        "alt": PurePosixPath(
                            value.replace("\\", "/")
                        ).name
                    })

    duyet(du_lieu)

    return ket_qua


def chuyen_thanh_van_ban(du_lieu):
    if du_lieu is None:
        return ""

    if isinstance(du_lieu, dict):
        cac_gia_tri = []

        for key, value in du_lieu.items():
            if la_truong_anh(key):
                continue

            cac_gia_tri.append(
                chuyen_thanh_van_ban(value)
            )

        return " ".join(cac_gia_tri)

    if isinstance(du_lieu, list):
        return " ".join(
            chuyen_thanh_van_ban(item)
            for item in du_lieu
        )

    return str(du_lieu)


def lay_gia_tri_text(du_lieu, cac_khoa):
    if not isinstance(du_lieu, dict):
        return ""

    for key in cac_khoa:
        value = du_lieu.get(key)

        if isinstance(value, str):
            return value

        if isinstance(value, (int, float)):
            return str(value)

        if isinstance(value, dict):
            for sub_key in ["ten", "title", "name"]:
                sub_value = value.get(sub_key)

                if isinstance(sub_value, str):
                    return sub_value

    return ""


def lay_mon_hien_thi(du_lieu):
    mon = lay_gia_tri_text(
        du_lieu,
        ["mon", "ten_mon", "subject"]
    )

    phan_mon = lay_gia_tri_text(
        du_lieu,
        ["phan_mon", "phan", "mon_con", "sub_subject"]
    )

    if phan_mon and chuan_hoa_tim_kiem(phan_mon) != chuan_hoa_tim_kiem(mon):
        if mon:
            return f"{mon} - {phan_mon}"

        return phan_mon

    return mon or phan_mon


def lay_ten_bai(du_lieu):
    return lay_gia_tri_text(
        du_lieu,
        ["ten_bai", "bai", "bai_hoc", "lesson"]
    )


def lay_ten_chuong(du_lieu):
    return lay_gia_tri_text(
        du_lieu,
        ["ten_chuong", "chuong", "chapter"]
    )


def lay_ten_kien_thuc(du_lieu):
    return lay_gia_tri_text(
        du_lieu,
        [
            "ten_kien_thuc",
            "ten_muc",
            "ten",
            "tieu_de",
            "title",
            "name"
        ]
    )


def tao_ket_qua_tim_kiem(item):
    return {
        "ten": lay_ten_kien_thuc(item) or "Kiến thức",
        "mon": lay_mon_hien_thi(item),
        "lop": lay_gia_tri_text(
            item,
            ["lop", "khoi", "grade"]
        ),
        "ten_chuong": lay_ten_chuong(item),
        "ten_bai": lay_ten_bai(item),
        "noi_dung": item,
        "hinh_anh": tim_anh_trong_du_lieu(item)
    }


def _trich_token_bearer(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None


def _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh: str, authorization: str | None):
    token = _trich_token_bearer(authorization)
    if not token:
        return None
    tai_khoan = lay_tai_khoan_tu_token(token)
    if tai_khoan is None:
        raise HTTPException(status_code=401, detail="Phien dang nhap khong hop le hoac da het han.")
    if tai_khoan["ma_hoc_sinh"] != ma_hoc_sinh.strip():
        raise HTTPException(status_code=403, detail="Ban khong co quyen truy cap du lieu cua hoc sinh khac.")
    return tai_khoan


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
                raise HTTPException(
                    status_code=404,
                    detail="Muc khong ton tai"
                )

            return muc

    raise HTTPException(
        status_code=404,
        detail="Khong tim thay bai hoc"
    )


@app.get("/bai-hoc/{ma_bai}/muc/{ma_muc}/{phan}")
def lay_phan(ma_bai: str, ma_muc: str, phan: str):
    if phan not in CAC_PHAN:
        raise HTTPException(
            status_code=400,
            detail="Phan khong hop le"
        )

    danh_sach = lay_bai()

    for bai in danh_sach:
        if bai.get("id") == ma_bai:
            muc = tim_muc(bai, ma_muc)

            if muc is None:
                raise HTTPException(
                    status_code=404,
                    detail="Muc khong ton tai"
                )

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
def tim_kiem(q: str, mon: str | None = None, phan_mon: str | None = None):
    tu_khoa = chuan_hoa_tim_kiem(q)

    if not tu_khoa:
        raise HTTPException(
            status_code=400,
            detail="Tu khoa tim kiem khong hop le"
        )

    # Tách nhiều cụm từ khóa nếu có dấu ',', ';', '|' hoặc nhiều từ
    if any(sep in tu_khoa for sep in (",", ";", "|")):
        cac_cum = [
            c.strip()
            for c in re.split(r"[,;|]+", tu_khoa)
            if c.strip()
        ]
    else:
        cac_cum = [tu_khoa]

    cac_tu_don = [t for t in re.split(r"[\s,;.|]+", tu_khoa) if len(t) >= 2]

    danh_sach = lay_danh_sach_kien_thuc(mon=mon, phan_mon=phan_mon)
    ket_qua_co_diem = []

    for item in danh_sach:
        if not isinstance(item, dict):
            continue

        van_ban = chuan_hoa_tim_kiem(chuyen_thanh_van_ban(item))
        tieu_de_chuan = chuan_hoa_tim_kiem(
            f"{lay_ten_kien_thuc(item)} {lay_ten_bai(item)} {lay_ten_chuong(item)}"
        )

        diem = 0.0
        if tu_khoa in van_ban:
            diem = 1.0 if tu_khoa in tieu_de_chuan else 0.9
        elif len(cac_cum) > 1:
            so_cum_khop = sum(1 for c in cac_cum if c in van_ban)
            if so_cum_khop > 0:
                diem = round(0.4 + 0.5 * (so_cum_khop / len(cac_cum)), 2)
        elif len(cac_tu_don) > 1:
            so_tu_khop = sum(1 for t in cac_tu_don if t in van_ban)
            if so_tu_khop == len(cac_tu_don):
                diem = 0.85 if sum(1 for t in cac_tu_don if t in tieu_de_chuan) >= 1 else 0.75
            elif so_tu_khop >= max(2, (len(cac_tu_don) + 1) // 2):
                diem = round(0.35 + 0.35 * (so_tu_khop / len(cac_tu_don)), 2)

        if diem > 0:
            ban_ghi = tao_ket_qua_tim_kiem(item)
            ban_ghi["muc_do_phu_hop"] = diem
            ket_qua_co_diem.append((diem, ban_ghi))

    ket_qua_co_diem.sort(key=lambda x: x[0], reverse=True)
    ket_qua = [x[1] for x in ket_qua_co_diem]

    return {
        "tu_khoa": q,
        "cac_tu_khoa": cac_cum if len(cac_cum) > 1 else cac_tu_don,
        "tong_so_ket_qua": len(ket_qua),
        "ket_qua": ket_qua
    }


@app.post("/tai-lieu")
async def tai_lieu(
    file: UploadFile = File(...),
    mon: str | None = Form(default=None),
    phan_mon: str | None = Form(default=None),
    authorization: str | None = Header(default=None)
):
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Ten file khong hop le"
        )

    duoi_file = Path(file.filename).suffix.lower()

    if duoi_file not in [".pdf", ".docx"]:
        raise HTTPException(
            status_code=400,
            detail="Chi chap nhan file PDF va DOCX"
        )

    noi_dung = await file.read()

    if not noi_dung:
        raise HTTPException(
            status_code=400,
            detail="File rong hoac khong the doc"
        )

    van_ban = doc_noi_dung(noi_dung, duoi_file)

    if not van_ban or not van_ban.strip():
        raise HTTPException(
            status_code=400,
            detail="Khong trich xuat duoc noi dung tai lieu"
        )

    van_ban = lam_sach_van_ban(van_ban)
    try:
        ket_qua_phan_tich = phan_tich_de_cuong(
            van_ban,
            mon=mon,
            phan_mon=phan_mon
        )
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    ket_qua_tra_ve = {
        "filename": file.filename,
        "dinh_dang": duoi_file,
        "dung_luong": round(len(noi_dung) / (1024 ** 2), 2),
        "noi_dung": van_ban.splitlines(),
        "phan_tich": ket_qua_phan_tich,
        "thong_bao": "File da duoc tai len thanh cong"
    }

    token = _trich_token_bearer(authorization)
    if token:
        tai_khoan = lay_tai_khoan_tu_token(token)
        if tai_khoan:
            luu_lich_su_phan_tich(
                tai_khoan["ma_hoc_sinh"],
                file.filename,
                duoi_file,
                ket_qua_tra_ve
            )

    return ket_qua_tra_ve


@app.get("/knowledge/{ma_hoc_sinh}")
def xem_ho_so_knowledge(ma_hoc_sinh: str, authorization: str | None = Header(default=None)):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
    return lay_ho_so_hoc_sinh(ma_hoc_sinh)


@app.get("/knowledge/{ma_hoc_sinh}/thong-ke")
def thong_ke_knowledge(ma_hoc_sinh: str, authorization: str | None = Header(default=None)):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
    ho_so = lay_ho_so_hoc_sinh(ma_hoc_sinh)
    return ho_so["tong_quan"]


@app.get("/knowledge/{ma_hoc_sinh}/yeu")
def kien_thuc_can_cung_co(ma_hoc_sinh: str, authorization: str | None = Header(default=None)):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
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
def kien_thuc_chua_danh_gia(ma_hoc_sinh: str, authorization: str | None = Header(default=None)):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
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
def lich_su_kiem_tra(ma_hoc_sinh: str, gioi_han: int = 20, authorization: str | None = Header(default=None)):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
    try:
        return {
            "ma_hoc_sinh": ma_hoc_sinh,
            "lich_su": lay_lich_su_kiem_tra(ma_hoc_sinh, gioi_han)
        }
    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )


@app.post("/kiem-tra/tao")
def tao_kiem_tra(request: YeuCauTaoDe, authorization: str | None = Header(default=None)):
    _kiem_tra_quyen_hoc_sinh(request.ma_hoc_sinh, authorization)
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

        ma_phien = tao_phien_kiem_tra(
            ma_hoc_sinh,
            de["de_noi_bo"]
        )

    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    return {
        "ma_phien": ma_phien,
        "ma_hoc_sinh": ma_hoc_sinh,
        "de_hien_thi": de["de_hien_thi"]
    }


@app.post("/kiem-tra/{ma_phien}/nop")
def nop_bai_kiem_tra(ma_phien: str, request: YeuCauChamBai, authorization: str | None = Header(default=None)):
    ma_hoc_sinh = request.ma_hoc_sinh.strip()
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)

    phien = lay_phien_kiem_tra(
        ma_phien,
        ma_hoc_sinh
    )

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

        ket_qua = luu_ket_qua_phien(
            ma_phien,
            ma_hoc_sinh,
            ket_qua
        )

    except ValueError as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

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
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

@app.post("/lo-trinh/{ma_hoc_sinh}/tao")
def tao_lo_trinh_hoc_sinh(ma_hoc_sinh: str, request: YeuCauTaoLoTrinh, authorization: str | None = Header(default=None)):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
    try:
        return tao_lo_trinh_on_tap(
            ma_hoc_sinh=ma_hoc_sinh,
            ngay_thi=request.ngay_thi,
            so_phut_moi_ngay=request.so_phut_moi_ngay,
            cac_thu_hoc=request.cac_thu_hoc,
            van_ban_de_cuong=request.van_ban_de_cuong,
            danh_sach_id_toan_cuc=request.danh_sach_id_toan_cuc,
            ket_qua_doi_sanh=request.ket_qua_doi_sanh,
            mon=request.mon,
            phan_mon=request.phan_mon,
            thoi_luong_phien_phut=request.thoi_luong_phien_phut,
            top_k_moi_doan=request.top_k_moi_doan,
            trong_so=request.trong_so,
            su_dung_ai=request.su_dung_ai,
            ngay_bat_dau=request.ngay_bat_dau
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Khong the tao lo trinh: {e}")


@app.get("/lo-trinh/{ma_hoc_sinh}")
def xem_lo_trinh_hoc_sinh(
    ma_hoc_sinh: str,
    bao_gom_lich_su: bool = True,
    mon: str | None = None,
    phan_mon: str | None = None,
    authorization: str | None = Header(default=None)
):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
    try:
        lo_trinh = lay_lo_trinh_hien_tai(
            ma_hoc_sinh=ma_hoc_sinh,
            bao_gom_lich_su=bao_gom_lich_su,
            mon=mon,
            phan_mon=phan_mon
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if lo_trinh is None:
        raise HTTPException(
            status_code=404,
            detail="Hoc sinh chua co lo trinh on tap"
        )

    return lo_trinh


@app.post("/lo-trinh/{ma_hoc_sinh}/dieu-chinh")
def dieu_chinh_lo_trinh_hoc_sinh(
    ma_hoc_sinh: str,
    request: YeuCauDieuChinhLoTrinh | None = None,
    authorization: str | None = Header(default=None)
):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
    req = request or YeuCauDieuChinhLoTrinh()
    try:
        return dieu_chinh_lo_trinh(
            ma_hoc_sinh=ma_hoc_sinh,
            ngay_thi=req.ngay_thi,
            so_phut_moi_ngay=req.so_phut_moi_ngay,
            cac_thu_hoc=req.cac_thu_hoc,
            thoi_luong_phien_phut=req.thoi_luong_phien_phut,
            trong_so=req.trong_so,
            su_dung_ai=req.su_dung_ai,
            ngay_bat_dau=req.ngay_bat_dau,
            ly_do_tao=req.ly_do_tao
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Khong the dieu chinh lo trinh: {e}")

@app.post("/tai-khoan/dang-ky")
def api_dang_ky(request: YeuCauDangKy):
    try:
        return dang_ky_tai_khoan(
            ten_dang_nhap=request.ten_dang_nhap,
            mat_khau=request.mat_khau,
            ho_ten=request.ho_ten,
            lop=request.lop
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/tai-khoan/dang-nhap")
def api_dang_nhap(request: YeuCauDangNhap):
    try:
        return dang_nhap_tai_khoan(
            ten_dang_nhap=request.ten_dang_nhap,
            mat_khau=request.mat_khau
        )
    except PermissionError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/tai-khoan/dang-xuat")
def api_dang_xuat(authorization: str | None = Header(default=None)):
    token = _trich_token_bearer(authorization)
    if token:
        dang_xuat_tai_khoan(token)
    return {"thanh_cong": True}


@app.get("/tai-khoan/hien-tai")
def api_tai_khoan_hien_tai(authorization: str | None = Header(default=None)):
    token = _trich_token_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Chua dang nhap.")
    tai_khoan = lay_tai_khoan_tu_token(token)
    if tai_khoan is None:
        raise HTTPException(status_code=401, detail="Phien dang nhap khong hop le hoac da het han.")
    return {"tai_khoan": tai_khoan}


@app.get("/tai-lieu/lich-su")
def api_lich_su_tai_lieu(gioi_han: int = 10, authorization: str | None = Header(default=None)):
    token = _trich_token_bearer(authorization)
    if not token:
        raise HTTPException(status_code=401, detail="Chua dang nhap.")
    tai_khoan = lay_tai_khoan_tu_token(token)
    if tai_khoan is None:
        raise HTTPException(status_code=401, detail="Phien dang nhap khong hop le hoac da het han.")
    return {
        "ma_hoc_sinh": tai_khoan["ma_hoc_sinh"],
        "lich_su": lay_lich_su_phan_tich(tai_khoan["ma_hoc_sinh"], gioi_han=gioi_han)
    }


@app.post("/danh-gia-ban-dau/tao")
def api_tao_danh_gia_ban_dau(
    request: YeuCauDanhGiaBanDau,
    authorization: str | None = Header(default=None)
):
    _kiem_tra_quyen_hoc_sinh(request.ma_hoc_sinh, authorization)
    try:
        return tao_bai_danh_gia_ban_dau(
            ma_hoc_sinh=request.ma_hoc_sinh,
            danh_sach_id_toan_cuc=request.danh_sach_id_toan_cuc,
            mon=request.mon,
            phan_mon=request.phan_mon,
            so_cau_moi_kien_thuc=request.so_cau_moi_kien_thuc,
            tong_so_cau_toi_da=request.tong_so_cau_toi_da,
            su_dung_lo_trinh=request.su_dung_lo_trinh,
            su_dung_ai=request.su_dung_ai,
            seed=request.seed
        )
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/danh-gia-ban-dau/{ma_phien}/nop")
def api_nop_danh_gia_ban_dau(
    ma_phien: str,
    request: YeuCauNopDanhGiaBanDau,
    authorization: str | None = Header(default=None)
):
    _kiem_tra_quyen_hoc_sinh(request.ma_hoc_sinh, authorization)
    try:
        return nop_va_phan_tich_danh_gia_ban_dau(
            ma_phien=ma_phien,
            ma_hoc_sinh=request.ma_hoc_sinh,
            cau_tra_loi=request.cau_tra_loi,
            su_dung_ai=request.su_dung_ai
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/lo-trinh/{ma_hoc_sinh}/tien-do")
def api_lay_tien_do_lo_trinh(
    ma_hoc_sinh: str,
    ma_lo_trinh: str,
    authorization: str | None = Header(default=None)
):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
    return {
        "ma_hoc_sinh": ma_hoc_sinh,
        "ma_lo_trinh": ma_lo_trinh,
        "tien_do": lay_tien_do_nhiem_vu(ma_hoc_sinh, ma_lo_trinh)
    }


@app.post("/lo-trinh/{ma_hoc_sinh}/tien-do")
def api_luu_tien_do_lo_trinh(
    ma_hoc_sinh: str,
    request: YeuCauTienDoNhiemVu,
    authorization: str | None = Header(default=None)
):
    _kiem_tra_quyen_hoc_sinh(ma_hoc_sinh, authorization)
    try:
        return cap_nhat_tien_do_nhiem_vu(
            ma_hoc_sinh=ma_hoc_sinh,
            ma_lo_trinh=request.ma_lo_trinh,
            ngay=request.ngay,
            nhiem_vu_index=request.nhiem_vu_index,
            id_toan_cuc=request.id_toan_cuc,
            hoan_thanh=request.hoan_thanh
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/ai/giai-thich-kien-thuc")
def api_giai_thich_kien_thuc(request: YeuCauGiaiThichAI):
    danh_sach_kien_thuc = []
    if request.id_toan_cuc:
        for item in lay_danh_sach_kien_thuc():
            if item.get("id_toan_cuc") == request.id_toan_cuc:
                danh_sach_kien_thuc.append({
                    "ten": item.get("ten_kien_thuc"),
                    "noi_dung": item.get("noi_dung"),
                    "bieu_thuc": item.get("bieu_thuc"),
                    "mon": item.get("mon"),
                    "phan_mon": item.get("phan_mon"),
                    "ten_bai": item.get("ten_bai"),
                })
                break

    if not danh_sach_kien_thuc and (request.ten_kien_thuc or request.noi_dung):
        danh_sach_kien_thuc.append({
            "ten": request.ten_kien_thuc or "Kiến thức",
            "noi_dung": request.noi_dung or ""
        })

    noi_dung_goc = danh_sach_kien_thuc[0].get("noi_dung", "") if danh_sach_kien_thuc else ""
    trang_thai = kiem_tra_ollama()
    if trang_thai.get("hoat_dong") and trang_thai.get("model_da_cai") and danh_sach_kien_thuc:
        try:
            sys_prompt, usr_prompt = tao_prompt_giai_thich(request.cau_hoi, danh_sach_kien_thuc)
            tra_loi = hoi_ollama(usr_prompt, system_prompt=sys_prompt, temperature=0.2, num_predict=450)
            return {
                "thanh_cong": True,
                "nguon": "ollama_qwen3",
                "giai_thich": tra_loi,
                "noi_dung_goc": noi_dung_goc
            }
        except Exception:
            pass

    fallback = (
        f"Nội dung chuẩn trong cơ sở dữ liệu: {noi_dung_goc}"
        if noi_dung_goc
        else "Hiện chưa có dữ liệu chi tiết trong cơ sở dữ liệu hoặc Ollama chưa hoạt động."
    )
    return {
        "thanh_cong": True,
        "nguon": "fallback_he_thong",
        "giai_thich": fallback,
        "noi_dung_goc": noi_dung_goc
    }
