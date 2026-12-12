import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from services.Database_reader import lay_danh_sach_kien_thuc
from services.Initial_Assessment import (
    nop_va_phan_tich_danh_gia_ban_dau,
    tao_bai_danh_gia_ban_dau,
)
from services.Personalized_Planner import tao_lo_trinh_on_tap


class TestPersonalizedAssessment20To25(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = lay_danh_sach_kien_thuc()
        cls.toan_ids = [
            x["id_toan_cuc"] for x in cls.db if x.get("mon") == "Toán"
        ]
        cls.khtn_ids = [
            x["id_toan_cuc"] for x in cls.db if x.get("mon") == "KHTN"
        ]

    def test_tao_de_20_den_25_cau_tu_de_cuong_nhieu_kien_thuc(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_phien = Path(tmpdir) / "sessions.sqlite3"
            db_ho_so = Path(tmpdir) / "profile.sqlite3"

            res_20 = tao_bai_danh_gia_ban_dau(
                ma_hoc_sinh="HS_TEST_20",
                danh_sach_id_toan_cuc=self.toan_ids[:12],
                mon="Toán",
                tong_so_cau_toi_da=20,
                seed=42,
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.db,
                duong_dan_db_phien=db_phien,
                duong_dan_db_ho_so=db_ho_so,
            )
            self.assertTrue(res_20["thanh_cong"])
            self.assertEqual(res_20["de_hien_thi"]["tong_so_cau"], 20)
            self.assertEqual(len(res_20["de_hien_thi"]["cau_hoi"]), 20)

            res_25 = tao_bai_danh_gia_ban_dau(
                ma_hoc_sinh="HS_TEST_25",
                danh_sach_id_toan_cuc=self.khtn_ids[:15],
                mon="KHTN",
                tong_so_cau_toi_da=25,
                seed=99,
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.db,
                duong_dan_db_phien=db_phien,
                duong_dan_db_ho_so=db_ho_so,
            )
            self.assertTrue(res_25["thanh_cong"])
            self.assertEqual(res_25["de_hien_thi"]["tong_so_cau"], 25)
            ids = [q["id_cau_hoi"] for q in res_25["de_hien_thi"]["cau_hoi"]]
            self.assertEqual(len(ids), len(set(ids)))

    def test_tao_de_tu_lo_trinh_ca_nhan_hoa_va_nop_bai(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_phien = Path(tmpdir) / "sessions.sqlite3"
            db_ho_so = Path(tmpdir) / "profile.sqlite3"
            ngay_thi = (date.today() + timedelta(days=14)).isoformat()

            tao_lo_trinh_on_tap(
                ma_hoc_sinh="HS_TEST_ROADMAP",
                ngay_thi=ngay_thi,
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2", "thu_4", "thu_6", "chu_nhat"],
                danh_sach_id_toan_cuc=self.toan_ids[:8],
                mon="Toán",
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.db,
                duong_dan_co_so_du_lieu=db_ho_so,
            )

            # Không truyền danh_sach_id_toan_cuc -> tự lấy từ lộ trình cá nhân hóa
            res = tao_bai_danh_gia_ban_dau(
                ma_hoc_sinh="HS_TEST_ROADMAP",
                danh_sach_id_toan_cuc=[],
                mon="Toán",
                tong_so_cau_toi_da=22,
                seed=7,
                su_dung_lo_trinh=True,
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.db,
                duong_dan_db_phien=db_phien,
                duong_dan_db_ho_so=db_ho_so,
            )
            self.assertTrue(res["thanh_cong"])
            self.assertEqual(res["nguon_de"], "lo_trinh_ca_nhan_hoa")
            self.assertEqual(res["de_hien_thi"]["tong_so_cau"], 22)

            for q in res["de_hien_thi"]["cau_hoi"]:
                self.assertEqual(set(q["lua_chon"].keys()), {"A", "B", "C", "D"})
                self.assertTrue(all(str(v).strip() for v in q["lua_chon"].values()))

            # Giả lập nộp bài
            answers = {
                q["id_cau_hoi"]: "A"
                for q in res["de_hien_thi"]["cau_hoi"]
            }
            nop = nop_va_phan_tich_danh_gia_ban_dau(
                ma_phien=res["ma_phien"],
                ma_hoc_sinh="HS_TEST_ROADMAP",
                cau_tra_loi=answers,
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.db,
                duong_dan_db_phien=db_phien,
                duong_dan_db_ho_so=db_ho_so,
            )
            self.assertTrue(nop["thanh_cong"])
            self.assertEqual(nop["ket_qua"]["tong_so_cau"], 22)


if __name__ == "__main__":
    unittest.main()
