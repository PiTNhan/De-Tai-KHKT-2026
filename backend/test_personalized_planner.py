import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
from pathlib import Path

from services.Database_reader import lay_danh_sach_kien_thuc
from services.Knowledge_Profile import (
    ghi_nhan_lan_kiem_tra,
    khoi_tao_co_so_du_lieu,
    lay_lich_su_kiem_tra,
)
from services.Personalized_Planner import (
    dieu_chinh_lo_trinh,
    lay_lo_trinh_hien_tai,
    tao_lo_trinh_on_tap,
)


def _tao_ban_ghi_cham_bai_gia_lap(ma_hoc_sinh, danh_sach_kt_va_ty_le, db_path):
    """Tạo dữ liệu kiểm tra giả lập trong DB tạm (không đụng dữ liệu thật)."""
    de_noi_bo = []
    chi_tiet = []
    so_cau_dung_tong = 0

    for idx_kt, (kt, so_cau, so_dung) in enumerate(danh_sach_kt_va_ty_le):
        for q in range(so_cau):
            id_cau = f"Q_TEST_{idx_kt}_{q}"
            dung = q < so_dung
            so_cau_dung_tong += int(dung)
            de_noi_bo.append(
                {
                    "id_cau_hoi": id_cau,
                    "id_toan_cuc": kt["id_toan_cuc"],
                    "ten_kien_thuc": kt["ten_kien_thuc"],
                    "mon": kt["mon"],
                    "phan_mon": kt.get("phan_mon"),
                    "ma_chuong": kt.get("ma_chuong", ""),
                    "ma_bai": kt.get("ma_bai", ""),
                    "ma_muc": kt.get("ma_muc", ""),
                    "diem": 1.0,
                }
            )
            chi_tiet.append(
                {
                    "id_cau_hoi": id_cau,
                    "id_toan_cuc": kt["id_toan_cuc"],
                    "dung": dung,
                    "diem_dat_duoc": 1.0 if dung else 0.0,
                    "diem_toi_da": 1.0,
                }
            )

    tong = len(de_noi_bo)
    ket_qua = {
        "tong_so_cau": tong,
        "so_cau_dung": so_cau_dung_tong,
        "tong_diem": float(tong),
        "diem_dat_duoc": float(so_cau_dung_tong),
        "ty_le": round(so_cau_dung_tong / tong * 100, 2) if tong else 0.0,
        "chi_tiet": chi_tiet,
    }
    ghi_nhan_lan_kiem_tra(
        ma_hoc_sinh=ma_hoc_sinh,
        de_noi_bo=de_noi_bo,
        ket_qua=ket_qua,
        metadata={"nguon": "test_gia_lap"},
        duong_dan_co_so_du_lieu=db_path,
    )


class TestPersonalizedPlanner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds_tat_ca = lay_danh_sach_kien_thuc()
        cls.ds_toan = [x for x in cls.ds_tat_ca if x.get("mon") == "Toán"]
        cls.ds_khtn = [x for x in cls.ds_tat_ca if x.get("mon") == "KHTN"]
        cls.ds_vat_li = [x for x in cls.ds_khtn if x.get("phan_mon") == "Vật lí"]
        cls.ds_hoa_hoc = [x for x in cls.ds_khtn if x.get("phan_mon") == "Hóa học"]

        assert len(cls.ds_toan) >= 6
        assert len(cls.ds_vat_li) >= 3
        assert len(cls.ds_hoa_hoc) >= 3

        cls.kt_mau = cls.ds_toan[:6]
        cls.ids_mau = [x["id_toan_cuc"] for x in cls.kt_mau]

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "test_profiles.sqlite3"
        khoi_tao_co_so_du_lieu(self.db_path)

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_01_hai_hoc_sinh_khac_nhau_nhan_ke_hoach_khac_nhau(self):
        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_test_a",
            [(self.kt_mau[0], 3, 0), (self.kt_mau[1], 3, 3)],
            self.db_path,
        )
        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_test_b",
            [(self.kt_mau[0], 3, 3), (self.kt_mau[1], 3, 0)],
            self.db_path,
        )

        plan_a = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_test_a",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4", "thu_6"],
            danh_sach_id_toan_cuc=self.ids_mau[:3],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        plan_b = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_test_b",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4", "thu_6"],
            danh_sach_id_toan_cuc=self.ids_mau[:3],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        self.assertEqual(plan_a["danh_sach_uu_tien"][0]["id_toan_cuc"], self.ids_mau[0])
        self.assertEqual(plan_b["danh_sach_uu_tien"][0]["id_toan_cuc"], self.ids_mau[1])
        self.assertNotEqual(
            plan_a["lich_hoc_theo_ngay"][0]["nhiem_vu"][0]["id_toan_cuc"],
            plan_b["lich_hoc_theo_ngay"][0]["nhiem_vu"][0]["id_toan_cuc"],
        )

    def test_02_chua_danh_gia_va_chua_du_du_lieu_khong_bi_mac_dinh_yeu(self):
        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_test_missing",
            [(self.kt_mau[0], 3, 0), (self.kt_mau[1], 2, 0)],
            self.db_path,
        )

        plan = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_test_missing",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_3", "thu_5"],
            danh_sach_id_toan_cuc=self.ids_mau[:3],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        uu_tien_theo_id = {x["id_toan_cuc"]: x for x in plan["danh_sach_uu_tien"]}
        self.assertEqual(uu_tien_theo_id[self.ids_mau[0]]["muc_do_hien_tai"], "chua_nam_vung")
        self.assertEqual(uu_tien_theo_id[self.ids_mau[1]]["muc_do_hien_tai"], "chua_du_du_lieu")
        self.assertEqual(uu_tien_theo_id[self.ids_mau[2]]["muc_do_hien_tai"], "chua_danh_gia")

        self.assertGreater(
            uu_tien_theo_id[self.ids_mau[0]]["diem_uu_tien"],
            uu_tien_theo_id[self.ids_mau[1]]["diem_uu_tien"],
        )
        self.assertGreater(
            uu_tien_theo_id[self.ids_mau[0]]["diem_uu_tien"],
            uu_tien_theo_id[self.ids_mau[2]]["diem_uu_tien"],
        )

        tat_ca_nv = [
            nv for ngay in plan["lich_hoc_theo_ngay"] for nv in ngay["nhiem_vu"]
        ]
        nv_kt1 = [nv for nv in tat_ca_nv if nv["id_toan_cuc"] == self.ids_mau[1]]
        nv_kt2 = [nv for nv in tat_ca_nv if nv["id_toan_cuc"] == self.ids_mau[2]]
        self.assertEqual(nv_kt1[0]["loai_nhiem_vu"], "kiem_tra")
        self.assertEqual(nv_kt2[0]["loai_nhiem_vu"], "kiem_tra")

    def test_03_da_nam_vung_giam_uu_tien(self):
        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_test_mastered",
            [(self.kt_mau[0], 3, 3), (self.kt_mau[1], 3, 2), (self.kt_mau[2], 3, 1)],
            self.db_path,
        )

        plan = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_test_mastered",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4", "thu_6"],
            danh_sach_id_toan_cuc=self.ids_mau[:3],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        thu_tu = [x["id_toan_cuc"] for x in plan["danh_sach_uu_tien"]]
        self.assertEqual(thu_tu, [self.ids_mau[2], self.ids_mau[1], self.ids_mau[0]])
        self.assertEqual(plan["danh_sach_uu_tien"][2]["muc_do_hien_tai"], "da_nam_vung")

    def test_04_thoi_gian_han_che_khong_vuot_thoi_luong_va_dung_thu(self):
        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_test_tight",
            [(kt, 3, 0) for kt in self.kt_mau[:4]],
            self.db_path,
        )

        plan = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_test_tight",
            ngay_thi="2026-12-12",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=30,
            cac_thu_hoc=["thu_2", "thu_5"],
            danh_sach_id_toan_cuc=self.ids_mau,
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        ngay_duoc_xep = [x["ngay"] for x in plan["lich_hoc_theo_ngay"]]
        self.assertEqual(ngay_duoc_xep, ["2026-12-07", "2026-12-10"])

        for ngay in plan["lich_hoc_theo_ngay"]:
            self.assertIn(ngay["thu"], ["thu_2", "thu_5"])
            self.assertLessEqual(ngay["tong_phut_da_xep"], 30)
            self.assertEqual(
                ngay["tong_phut_da_xep"],
                sum(nv["thoi_luong_phut"] for nv in ngay["nhiem_vu"]),
            )

        self.assertGreater(len(plan["kien_thuc_chua_xep_lich"]), 0)

    def test_05_sap_den_ngay_thi_tang_diem_cap_bach(self):
        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_test_urgent",
            [(self.kt_mau[0], 3, 1)],
            self.db_path,
        )

        plan_xa = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_test_urgent",
            ngay_thi="2027-01-15",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4", "thu_6"],
            danh_sach_id_toan_cuc=self.ids_mau[:2],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        plan_gan = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_test_urgent",
            ngay_thi="2026-12-10",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_3", "thu_4"],
            danh_sach_id_toan_cuc=self.ids_mau[:2],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        cap_bach_xa = plan_xa["danh_sach_uu_tien"][0]["phan_tich_uu_tien"]["thanh_phan"]["diem_cap_bach_thoi_gian"]
        cap_bach_gan = plan_gan["danh_sach_uu_tien"][0]["phan_tich_uu_tien"]["thanh_phan"]["diem_cap_bach_thoi_gian"]
        self.assertGreater(cap_bach_gan, cap_bach_xa)
        self.assertGreater(
            plan_gan["danh_sach_uu_tien"][0]["diem_uu_tien"],
            plan_xa["danh_sach_uu_tien"][0]["diem_uu_tien"],
        )

    def test_06_thich_nghi_sau_khi_lam_bai_kiem_tra(self):
        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_test_adapt",
            [(self.kt_mau[0], 3, 0), (self.kt_mau[1], 3, 2)],
            self.db_path,
        )

        plan_v1 = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_test_adapt",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4", "thu_6"],
            danh_sach_id_toan_cuc=self.ids_mau[:2],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        self.assertEqual(plan_v1["danh_sach_uu_tien"][0]["id_toan_cuc"], self.ids_mau[0])
        self.assertEqual(plan_v1["danh_sach_uu_tien"][0]["muc_do_hien_tai"], "chua_nam_vung")

        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_test_adapt",
            [(self.kt_mau[0], 3, 3)],
            self.db_path,
        )

        plan_v2 = dieu_chinh_lo_trinh(
            ma_hoc_sinh="hs_test_adapt",
            ngay_bat_dau="2026-12-08",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        self.assertEqual(plan_v2["phien_ban"], 2)
        uu_tien_v2 = {x["id_toan_cuc"]: x for x in plan_v2["danh_sach_uu_tien"]}
        self.assertEqual(uu_tien_v2[self.ids_mau[0]]["muc_do_hien_tai"], "da_nam_vung")
        self.assertEqual(plan_v2["danh_sach_uu_tien"][0]["id_toan_cuc"], self.ids_mau[1])

    def test_07_tu_choi_du_lieu_khong_hop_le(self):
        with self.assertRaises(ValueError):
            tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_err",
                ngay_thi="2026-12-20",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2"],
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.ds_toan,
                duong_dan_co_so_du_lieu=self.db_path,
            )

        with self.assertRaises(ValueError):
            tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_err",
                ngay_thi="2026-12-20",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2"],
                danh_sach_id_toan_cuc=["khong_ton_tai_123"],
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.ds_toan,
                duong_dan_co_so_du_lieu=self.db_path,
            )

        with self.assertRaises(ValueError):
            tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_err",
                ngay_thi="2026-12-07",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2"],
                danh_sach_id_toan_cuc=self.ids_mau[:1],
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.ds_toan,
                duong_dan_co_so_du_lieu=self.db_path,
            )

        with self.assertRaises(ValueError):
            tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_err",
                ngay_thi="2026-12-20",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_9"],
                danh_sach_id_toan_cuc=self.ids_mau[:1],
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.ds_toan,
                duong_dan_co_so_du_lieu=self.db_path,
            )

        with self.assertRaises(ValueError):
            tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_err",
                ngay_thi="2026-12-20",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2"],
                danh_sach_id_toan_cuc=self.ids_mau[:1],
                mon="KHTN",
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.ds_tat_ca,
                duong_dan_co_so_du_lieu=self.db_path,
            )

    def test_08_luu_lich_su_va_chi_co_mot_lo_trinh_hien_tai(self):
        tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_history",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_5"],
            danh_sach_id_toan_cuc=self.ids_mau[:2],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        p2 = dieu_chinh_lo_trinh(
            ma_hoc_sinh="hs_history",
            ngay_bat_dau="2026-12-08",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        p3 = dieu_chinh_lo_trinh(
            ma_hoc_sinh="hs_history",
            ngay_bat_dau="2026-12-09",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_toan,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        hien_tai = lay_lo_trinh_hien_tai(
            "hs_history",
            bao_gom_lich_su=True,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        self.assertEqual(hien_tai["ma_lo_trinh"], p3["ma_lo_trinh"])
        self.assertEqual(hien_tai["phien_ban"], 3)
        self.assertEqual(hien_tai["ma_lo_trinh_truoc"], p2["ma_lo_trinh"])
        self.assertEqual(len(hien_tai["lich_su_lo_trinh"]), 3)

        trang_thai_ls = {
            x["phien_ban"]: x["trang_thai"] for x in hien_tai["lich_su_lo_trinh"]
        }
        self.assertEqual(trang_thai_ls, {1: "da_thay_the", 2: "da_thay_the", 3: "hien_tai"})

        conn = sqlite3.connect(str(self.db_path))
        cnt_active = conn.execute(
            "SELECT COUNT(*) FROM lo_trinh_on_tap WHERE ma_hoc_sinh = ? AND trang_thai = 'hien_tai'",
            ("hs_history",),
        ).fetchone()[0]
        conn.close()
        self.assertEqual(cnt_active, 1)

    def test_09_hinh_thuc_a_va_ollama_offline_fallback(self):
        def fake_analyzer(van_ban, mon=None, phan_mon=None, top_k_moi_doan=3):
            return {
                "mon": "Toán",
                "phan_mon": None,
                "kien_thuc_tong_hop": [
                    {**self.kt_mau[0], "diem_hybrid": 0.85, "so_lan_duoc_tim_thay": 2},
                    {**self.kt_mau[1], "diem_hybrid": 0.62, "so_lan_duoc_tim_thay": 1},
                ],
            }

        with (
            patch(
                "services.Personalized_Planner.kiem_tra_ollama",
                return_value={
                    "hoat_dong": False,
                    "model_da_cai": False,
                    "thong_bao": "Ollama đang tắt trong kiểm thử.",
                },
            ),
            patch("services.Personalized_Planner.hoi_ollama") as mock_hoi,
        ):
            plan = tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_shape_a",
                ngay_thi="2026-12-20",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2", "thu_4", "thu_6"],
                van_ban_de_cuong="Đề cương ôn tập Phương trình bậc nhất hai ẩn",
                mon="Toán",
                su_dung_ai=True,
                danh_sach_kien_thuc_db=self.ds_toan,
                ham_phan_tich_de_cuong=fake_analyzer,
                duong_dan_co_so_du_lieu=self.db_path,
            )

        mock_hoi.assert_not_called()
        self.assertEqual(plan["pham_vi_on_tap"]["nguon_de_cuong"], "van_ban_de_cuong")
        self.assertEqual(plan["trang_thai_ai"]["nguon"], "fallback_he_thong")
        self.assertEqual(plan["trang_thai_ai"]["thong_bao"], "Ollama đang tắt trong kiểm thử.")
        self.assertTrue(plan["giai_thich_ai"]["loi_gioi_thieu"])

    def test_10_tich_hop_fastapi_endpoints(self):
        if "services.Outline_analyzer" not in sys.modules:
            try:
                import services.Outline_analyzer  # noqa: F401
            except ImportError:
                stub = types.ModuleType("services.Outline_analyzer")
                stub.phan_tich_de_cuong = lambda *args, **kwargs: {}
                sys.modules["services.Outline_analyzer"] = stub

        from fastapi.testclient import TestClient
        import main as app_main
        import services.Knowledge_Profile as kp
        import services.Personalized_Planner as pp

        old_kp_db = kp.FILE_CO_SO_DU_LIEU
        old_pp_db = pp.FILE_CO_SO_DU_LIEU
        kp.FILE_CO_SO_DU_LIEU = self.db_path
        pp.FILE_CO_SO_DU_LIEU = self.db_path

        try:
            client = TestClient(app_main.app)

            r_tao = client.post(
                "/lo-trinh/hs_api_01/tao",
                json={
                    "ngay_thi": "2026-12-20",
                    "ngay_bat_dau": "2026-12-07",
                    "so_phut_moi_ngay": 45,
                    "cac_thu_hoc": ["thu_2", "thu_4", "thu_6"],
                    "danh_sach_id_toan_cuc": self.ids_mau[:3],
                    "mon": "Toán",
                    "su_dung_ai": False,
                },
            )
            self.assertEqual(r_tao.status_code, 200, r_tao.text)
            data_tao = r_tao.json()
            self.assertEqual(data_tao["phien_ban"], 1)
            self.assertEqual(data_tao["trang_thai"], "hien_tai")

            r_get = client.get("/lo-trinh/hs_api_01")
            self.assertEqual(r_get.status_code, 200, r_get.text)
            self.assertEqual(r_get.json()["ma_lo_trinh"], data_tao["ma_lo_trinh"])

            r_adj = client.post(
                "/lo-trinh/hs_api_01/dieu-chinh",
                json={"ngay_bat_dau": "2026-12-08", "su_dung_ai": False},
            )
            self.assertEqual(r_adj.status_code, 200, r_adj.text)
            self.assertEqual(r_adj.json()["phien_ban"], 2)

            r_404 = client.get("/lo-trinh/hs_khong_ton_tai")
            self.assertEqual(r_404.status_code, 404)

            r_400 = client.post(
                "/lo-trinh/hs_api_01/tao",
                json={
                    "ngay_thi": "2026-12-20",
                    "so_phut_moi_ngay": 45,
                    "cac_thu_hoc": [],
                    "danh_sach_id_toan_cuc": self.ids_mau[:1],
                },
            )
            self.assertEqual(r_400.status_code, 400)
        finally:
            kp.FILE_CO_SO_DU_LIEU = old_kp_db
            pp.FILE_CO_SO_DU_LIEU = old_pp_db

    def test_11_tao_lo_trinh_toan_va_khtn_rieng_biet(self):
        plan_toan = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_toan_1a",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4"],
            danh_sach_id_toan_cuc=[self.ds_toan[0]["id_toan_cuc"], self.ds_toan[1]["id_toan_cuc"]],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_tat_ca,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        self.assertEqual(plan_toan["pham_vi_on_tap"]["mon"], "Toán")
        self.assertTrue(all(x["mon"] == "Toán" for x in plan_toan["danh_sach_uu_tien"]))

        plan_khtn = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_khtn_1a",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4"],
            danh_sach_id_toan_cuc=[self.ds_vat_li[0]["id_toan_cuc"], self.ds_hoa_hoc[0]["id_toan_cuc"]],
            mon="KHTN",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_tat_ca,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        self.assertEqual(plan_khtn["pham_vi_on_tap"]["mon"], "KHTN")
        self.assertTrue(all(x["mon"] == "KHTN" for x in plan_khtn["danh_sach_uu_tien"]))

    def test_12_loc_dung_phan_mon_khtn(self):
        plan_vl = tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_vl_1a",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_5"],
            danh_sach_id_toan_cuc=[self.ds_vat_li[0]["id_toan_cuc"], self.ds_vat_li[1]["id_toan_cuc"]],
            mon="KHTN",
            phan_mon="Vật lý",  # kiểm tra chuẩn hóa Vật lý -> Vật lí
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_tat_ca,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        self.assertEqual(plan_vl["pham_vi_on_tap"]["mon"], "KHTN")
        self.assertEqual(plan_vl["pham_vi_on_tap"]["phan_mon"], "Vật lí")
        self.assertTrue(
            all(x["phan_mon"] == "Vật lí" for x in plan_vl["danh_sach_uu_tien"])
        )

        # Từ chối ID Hóa học khi đang lọc phân môn Vật lí
        with self.assertRaises(ValueError):
            tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_vl_1a",
                ngay_thi="2026-12-20",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2"],
                danh_sach_id_toan_cuc=[self.ds_hoa_hoc[0]["id_toan_cuc"]],
                mon="KHTN",
                phan_mon="Vật lí",
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.ds_tat_ca,
                duong_dan_co_so_du_lieu=self.db_path,
            )

    def test_13_tu_choi_danh_sach_id_tron_toan_va_khtn(self):
        with self.assertRaises(ValueError):
            tao_lo_trinh_on_tap(
                ma_hoc_sinh="hs_mixed",
                ngay_thi="2026-12-20",
                ngay_bat_dau="2026-12-07",
                so_phut_moi_ngay=60,
                cac_thu_hoc=["thu_2", "thu_4"],
                danh_sach_id_toan_cuc=[
                    self.ds_toan[0]["id_toan_cuc"],
                    self.ds_vat_li[0]["id_toan_cuc"],
                ],
                mon=None,
                su_dung_ai=False,
                danh_sach_kien_thuc_db=self.ds_tat_ca,
                duong_dan_co_so_du_lieu=self.db_path,
            )

    def test_14_khong_tra_ve_lo_trinh_khac_mon_duoc_yeu_cau(self):
        tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_mon_filter",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4"],
            danh_sach_id_toan_cuc=[self.ds_toan[0]["id_toan_cuc"]],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_tat_ca,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        # Yêu cầu lộ trình KHTN -> không được trả về lộ trình Toán cũ
        self.assertIsNone(
            lay_lo_trinh_hien_tai(
                "hs_mon_filter",
                mon="KHTN",
                duong_dan_co_so_du_lieu=self.db_path,
            )
        )
        # Yêu cầu đúng môn Toán -> trả về bình thường
        lt_toan = lay_lo_trinh_hien_tai(
            "hs_mon_filter",
            mon="Toán",
            duong_dan_co_so_du_lieu=self.db_path,
        )
        self.assertIsNotNone(lt_toan)
        self.assertEqual(lt_toan["pham_vi_on_tap"]["mon"], "Toán")

    def test_15_khong_lam_mat_du_lieu_sqlite_hien_co(self):
        # Ghi nhận 1 phiên kiểm tra ban đầu cho học sinh
        _tao_ban_ghi_cham_bai_gia_lap(
            "hs_preserve",
            [(self.ds_toan[0], 3, 2)],
            self.db_path,
        )
        ls_truoc = lay_lich_su_kiem_tra("hs_preserve", duong_dan_co_so_du_lieu=self.db_path)
        self.assertEqual(len(ls_truoc), 1)

        # Tạo lộ trình v1 (Toán), sau đó tạo lộ trình v2 (KHTN), rồi điều chỉnh thành v3
        tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_preserve",
            ngay_thi="2026-12-20",
            ngay_bat_dau="2026-12-07",
            so_phut_moi_ngay=60,
            cac_thu_hoc=["thu_2", "thu_4"],
            danh_sach_id_toan_cuc=[self.ds_toan[0]["id_toan_cuc"]],
            mon="Toán",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_tat_ca,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        tao_lo_trinh_on_tap(
            ma_hoc_sinh="hs_preserve",
            ngay_thi="2026-12-22",
            ngay_bat_dau="2026-12-08",
            so_phut_moi_ngay=45,
            cac_thu_hoc=["thu_3", "thu_5"],
            danh_sach_id_toan_cuc=[self.ds_vat_li[0]["id_toan_cuc"]],
            mon="KHTN",
            phan_mon="Vật lí",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_tat_ca,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        dieu_chinh_lo_trinh(
            ma_hoc_sinh="hs_preserve",
            ngay_bat_dau="2026-12-09",
            su_dung_ai=False,
            danh_sach_kien_thuc_db=self.ds_tat_ca,
            duong_dan_co_so_du_lieu=self.db_path,
        )

        # Lịch sử kiểm tra và toàn bộ 3 phiên bản lộ trình đều còn nguyên
        ls_sau = lay_lich_su_kiem_tra("hs_preserve", duong_dan_co_so_du_lieu=self.db_path)
        self.assertEqual(len(ls_sau), 1)
        self.assertEqual(ls_sau[0]["ma_phien"], ls_truoc[0]["ma_phien"])

        lt = lay_lo_trinh_hien_tai(
            "hs_preserve",
            bao_gom_lich_su=True,
            duong_dan_co_so_du_lieu=self.db_path,
        )
        self.assertEqual(lt["phien_ban"], 3)
        self.assertEqual(len(lt["lich_su_lo_trinh"]), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
