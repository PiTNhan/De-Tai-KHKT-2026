import io
import sys
import tempfile
import types
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

# Nếu môi trường thiếu sklearn/FlagEmbedding, stub Hybrid_matcher để kiểm thử chính xác luồng lọc môn của Outline_analyzer
if "services.Hybrid_matcher" not in sys.modules:
    try:
        import services.Hybrid_matcher  # noqa: F401
    except ImportError:
        stub_hm = types.ModuleType("services.Hybrid_matcher")

        def _fake_hybrid_nhieu(danh_sach_truy_van, danh_sach_kien_thuc, top_k=5, batch_size=2):
            ket_qua = []
            for _ in danh_sach_truy_van:
                ket_qua.append(
                    [
                        {
                            "id_toan_cuc": item.get("id_toan_cuc"),
                            "mon": item.get("mon"),
                            "phan_mon": item.get("phan_mon"),
                            "ma_bai": item.get("ma_bai"),
                            "ten_bai": item.get("ten_bai"),
                            "ma_muc": item.get("ma_muc"),
                            "ten_muc": item.get("ten_muc"),
                            "ma_kien_thuc": item.get("ma_kien_thuc"),
                            "loai": item.get("loai_kien_thuc"),
                            "ten_kien_thuc": item.get("ten_kien_thuc"),
                            "noi_dung": item.get("noi_dung"),
                            "diem_tfidf": 0.65,
                            "diem_semantic": 0.75,
                            "diem_hybrid": 0.72,
                        }
                        for item in danh_sach_kien_thuc[:top_k]
                    ]
                )
            return ket_qua

        stub_hm.tim_kiem_hybrid_nhieu = _fake_hybrid_nhieu
        stub_hm.tim_kiem_hybrid = lambda vb, ds, top_k=5: _fake_hybrid_nhieu([vb], ds, top_k=top_k)[0]
        sys.modules["services.Hybrid_matcher"] = stub_hm

import main as app_main
import services.Knowledge_Profile as kp
import services.Personalized_Planner as pp
from services.Database_reader import lay_danh_sach_kien_thuc
from services.Outline_analyzer import phan_tich_de_cuong
from services.Personalized_Planner import lay_lo_trinh_hien_tai, tao_lo_trinh_on_tap


class TestPhase1ASubjectIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds_toan = lay_danh_sach_kien_thuc(mon="Toán")
        cls.ds_khtn = lay_danh_sach_kien_thuc(mon="KHTN")
        cls.ds_vat_li = lay_danh_sach_kien_thuc(mon="KHTN", phan_mon="Vật lí")

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_1a.sqlite3"
        kp.khoi_tao_co_so_du_lieu(self.db_path)
        self.old_kp_db = kp.FILE_CO_SO_DU_LIEU
        self.old_pp_db = pp.FILE_CO_SO_DU_LIEU
        kp.FILE_CO_SO_DU_LIEU = self.db_path
        pp.FILE_CO_SO_DU_LIEU = self.db_path

    def tearDown(self):
        kp.FILE_CO_SO_DU_LIEU = self.old_kp_db
        pp.FILE_CO_SO_DU_LIEU = self.old_pp_db
        self.tmp_dir.cleanup()

    def test_01_chon_toan_tai_de_cuong_toan_chi_co_toan(self):
        kq = phan_tich_de_cuong(
            van_ban="Phương trình bậc nhất hai ẩn và hệ phương trình bậc nhất hai ẩn.",
            mon="Toán",
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "Toán")
        self.assertGreater(len(kq["kien_thuc_tong_hop"]), 0)
        self.assertTrue(all(x["mon"] == "Toán" for x in kq["kien_thuc_tong_hop"]))

    def test_02_chon_khtn_de_cuong_chi_ghi_khoa_hoc_tu_nhien(self):
        kq = phan_tich_de_cuong(
            van_ban="Khoa học tự nhiên\nĐộng năng, thế năng và công cơ học của vật chuyển động.",
            mon="KHTN",
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertGreater(len(kq["kien_thuc_tong_hop"]), 0)
        self.assertTrue(all(x["mon"] == "KHTN" for x in kq["kien_thuc_tong_hop"]))

        # Kiểm tra cả trường hợp không truyền mon nhưng tiêu đề chỉ ghi "Khoa học tự nhiên"
        kq_auto = phan_tich_de_cuong(
            van_ban="Đề cương Khoa học tự nhiên\nĐộng năng, thế năng và công cơ học của vật chuyển động.",
            mon=None,
        )
        self.assertTrue(kq_auto["thanh_cong"])
        self.assertEqual(kq_auto["mon"], "KHTN")
        self.assertTrue(all(x["mon"] == "KHTN" for x in kq_auto["kien_thuc_tong_hop"]))

    def test_03_chon_khtn_nhieu_tu_khoa_chung_khong_xuat_hien_toan(self):
        van_ban = (
            "Ôn tập công thức tính, tính chất biến đổi, phương trình và hệ thức tỉ lệ "
            "trong chuyển động, phản ứng và cân bằng."
        )
        kq = phan_tich_de_cuong(van_ban=van_ban, mon="KHTN")
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertFalse(any(x["mon"] == "Toán" for x in kq["kien_thuc_tong_hop"]))
        self.assertFalse(any(x["mon"] == "Toán" for x in kq["kien_thuc_can_xac_minh"]))

    def test_04_chon_khtn_phan_mon_vat_li_chi_lay_vat_li(self):
        kq = phan_tich_de_cuong(
            van_ban="Động năng, thế năng, định luật bảo toàn cơ năng và khúc xạ ánh sáng.",
            mon="KHTN",
            phan_mon="Vật lý",  # kiểm tra chuẩn hóa Vật lý -> Vật lí
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertEqual(kq["phan_mon"], "Vật lí")
        self.assertTrue(
            all(x["mon"] == "KHTN" and x["phan_mon"] == "Vật lí" for x in kq["kien_thuc_tong_hop"])
        )

    def test_05_chuyen_tu_toan_sang_khtn_khong_hien_thi_lo_trinh_toan_cu(self):
        tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_switch",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4"],
            danh_sach_id_toan_cuc=[self.ds_toan[0]["id_toan_cuc"]],
            mon="Toán",
            su_dung_ai=False,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        # Khi hỏi lộ trình KHTN trước khi tạo lộ trình KHTN mới -> không được trả về lộ trình Toán cũ
        self.assertIsNone(
            lay_lo_trinh_hien_tai("hs_switch", mon="KHTN", duong_dan_co_so_du_lieu=self.db_path)
        )

        client = TestClient(app_main.app)
        r_404 = client.get("/lo-trinh/hs_switch?mon=KHTN")
        self.assertEqual(r_404.status_code, 404)

        # Không được phép đưa ID Toán vào lộ trình KHTN
        with self.assertRaises(ValueError):
            tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_switch",
                ngay_thi="2026-12-20",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2", "thu_4"],
                danh_sach_id_toan_cuc=[self.ds_toan[0]["id_toan_cuc"]],
                mon="KHTN",
                su_dung_ai=False,
                duong_dan_co_so_du_lieu=self.db_path,
            )

        # Tạo lộ trình KHTN mới -> GET trả đúng lộ trình KHTN
        tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_switch",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4"],
            danh_sach_id_toan_cuc=[self.ds_vat_li[0]["id_toan_cuc"]],
            mon="KHTN",
            su_dung_ai=False,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        r_ok = client.get("/lo-trinh/hs_switch?mon=KHTN")
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.json()["pham_vi_on_tap"]["mon"], "KHTN")

    def test_06_khong_gui_mon_va_noi_dung_mo_ho_phai_yeu_cau_xac_nhan(self):
        kq = phan_tich_de_cuong(
            van_ban="Ôn tập các công thức tính toán cơ bản và bài tập tổng hợp cuối kì.",
            mon=None,
        )
        self.assertFalse(kq["thanh_cong"])
        self.assertEqual(kq["trang_thai"], "can_xac_nhan_mon")
        self.assertTrue(kq["can_xac_nhan_hoc_sinh"])
        self.assertEqual(kq["kien_thuc_tong_hop"], [])
        self.assertEqual(kq["tong_so_doan"], 0)

    def test_07_api_tai_lieu_nhan_mon_tu_form(self):
        # Kiểm tra /tai-lieu nhận Form mon='KHTN' thông qua mock doc_noi_dung cho file giả lập
        old_doc = app_main.doc_noi_dung
        app_main.doc_noi_dung = lambda content, ext: content.decode("utf-8")
        try:
            client = TestClient(app_main.app)
            resp = client.post(
                "/tai-lieu",
                files={"file": ("de_cuong.pdf", io.BytesIO("Công thức, tính chất và phương trình".encode("utf-8")), "application/pdf")},
                data={"mon": "KHTN"},
            )
            self.assertEqual(resp.status_code, 200, resp.text)
            pt = resp.json()["phan_tich"]
            self.assertEqual(pt["mon"], "KHTN")
            self.assertTrue(all(x["mon"] == "KHTN" for x in pt["kien_thuc_tong_hop"]))
        finally:
            app_main.doc_noi_dung = old_doc


if __name__ == "__main__":
    unittest.main(verbosity=2)
