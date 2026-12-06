import io
import json
import sqlite3
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

# Stub Outline_analyzer nếu môi trường thiếu sklearn/FlagEmbedding khi import main
if "services.Outline_analyzer" not in sys.modules:
    try:
        import services.Outline_analyzer  # noqa: F401
    except ImportError:
        stub_oa = types.ModuleType("services.Outline_analyzer")
        stub_oa.phan_tich_de_cuong = lambda van_ban, mon=None, phan_mon=None, top_k_moi_doan=3: {
            "thanh_cong": True,
            "mon": mon or "Toán",
            "phan_mon": phan_mon,
            "tong_so_doan": 1,
            "kien_thuc_tong_hop": [],
            "kien_thuc_can_xac_minh": [],
        }
        sys.modules["services.Outline_analyzer"] = stub_oa

from fastapi.testclient import TestClient

import main as app_main
import services.Database_reader as dr
import services.Knowledge_Exam_Manager as kem
import services.Knowledge_Profile as kp
import services.Personalized_Planner as pp


class TestFullStudyAISystem(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_profile = Path(self.tmp_dir.name) / "profiles.sqlite3"
        self.db_exam = Path(self.tmp_dir.name) / "exams.sqlite3"
        kp.khoi_tao_co_so_du_lieu(self.db_profile)
        kem.khoi_tao_bang_de(self.db_exam)

        self.old_kp = kp.FILE_CO_SO_DU_LIEU
        self.old_pp = pp.FILE_CO_SO_DU_LIEU
        self.old_kem = kem.FILE_CO_SO_DU_LIEU
        kp.FILE_CO_SO_DU_LIEU = self.db_profile
        pp.FILE_CO_SO_DU_LIEU = self.db_profile
        kem.FILE_CO_SO_DU_LIEU = self.db_exam

        self.client = TestClient(app_main.app)

    def tearDown(self):
        kp.FILE_CO_SO_DU_LIEU = self.old_kp
        pp.FILE_CO_SO_DU_LIEU = self.old_pp
        kem.FILE_CO_SO_DU_LIEU = self.old_kem
        self.tmp_dir.cleanup()

    def test_01_dang_ky_dang_nhap_dang_xuat_va_phan_quyen(self):
        # Đăng ký tài khoản A -> tự sinh ma_hoc_sinh
        r_reg = self.client.post(
            "/tai-khoan/dang-ky",
            json={
                "ten_dang_nhap": "minhanh9a",
                "mat_khau": "matkhau123",
                "ho_ten": "Nguyễn Minh Anh",
                "lop": "9",
            },
        )
        self.assertEqual(r_reg.status_code, 200, r_reg.text)
        data_a = r_reg.json()
        token_a = data_a["token"]
        ma_hs_a = data_a["tai_khoan"]["ma_hoc_sinh"]
        self.assertTrue(ma_hs_a.startswith("HS_"))

        # Kiểm tra mật khẩu được băm trong SQLite (không lưu plaintext)
        conn = sqlite3.connect(str(self.db_profile))
        row = conn.execute(
            "SELECT mat_khau_hash FROM tai_khoan_hoc_sinh WHERE ma_hoc_sinh = ?",
            (ma_hs_a,),
        ).fetchone()
        conn.close()
        self.assertIsNotNone(row)
        self.assertTrue(row[0].startswith("pbkdf2_sha256$"))
        self.assertNotIn("matkhau123", row[0])

        # Khôi phục phiên qua /tai-khoan/hien-tai
        r_me = self.client.get(
            "/tai-khoan/hien-tai",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(r_me.status_code, 200)
        self.assertEqual(r_me.json()["tai_khoan"]["ma_hoc_sinh"], ma_hs_a)

        # Đăng ký tài khoản B và kiểm tra A không truy cập được dữ liệu B (403)
        r_reg_b = self.client.post(
            "/tai-khoan/dang-ky",
            json={
                "ten_dang_nhap": "hoangnam9b",
                "mat_khau": "matkhau456",
                "ho_ten": "Trần Hoàng Nam",
                "lop": "9",
            },
        )
        ma_hs_b = r_reg_b.json()["tai_khoan"]["ma_hoc_sinh"]
        r_forbidden = self.client.get(
            f"/knowledge/{ma_hs_b}",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(r_forbidden.status_code, 403)

        # Đăng xuất -> token hết hiệu lực
        self.client.post("/tai-khoan/dang-xuat", headers={"Authorization": f"Bearer {token_a}"})
        r_after_logout = self.client.get(
            "/tai-khoan/hien-tai",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertEqual(r_after_logout.status_code, 401)

        # Đăng nhập lại
        r_login = self.client.post(
            "/tai-khoan/dang-nhap",
            json={"ten_dang_nhap": "minhanh9a", "mat_khau": "matkhau123"},
        )
        self.assertEqual(r_login.status_code, 200)
        self.assertEqual(r_login.json()["tai_khoan"]["ma_hoc_sinh"], ma_hs_a)

    def test_02_tim_kiem_nhieu_tu_khoa_bai_hoc_toan_va_anh(self):
        # Tìm kiếm nhiều cụm từ cách nhau bởi dấu phẩy
        r_multi = self.client.get(
            "/tim-kiem",
            params={"q": "phương trình bậc nhất, công thức", "mon": "Toán"},
        )
        self.assertEqual(r_multi.status_code, 200, r_multi.text)
        data = r_multi.json()
        self.assertGreater(data["tong_so_ket_qua"], 0)
        self.assertIn("muc_do_phu_hop", data["ket_qua"][0])

        # Tìm kiếm kiến thức có hình ảnh (đường tròn)
        r_img = self.client.get("/tim-kiem", params={"q": "Khái niệm đường tròn", "mon": "Toán"})
        self.assertEqual(r_img.status_code, 200)
        co_anh = any(len(x.get("hinh_anh", [])) > 0 for x in r_img.json()["ket_qua"])
        self.assertTrue(co_anh)

        # Kiểm tra API danh sách & chi tiết bài học Toán 9
        r_ds = self.client.get("/bai-hoc")
        self.assertEqual(r_ds.status_code, 200)
        self.assertGreater(r_ds.json()["tong_so_bai"], 0)
        ma_bai = r_ds.json()["danh_sach"][0]["id"]
        r_bai = self.client.get(f"/bai-hoc/{ma_bai}")
        self.assertEqual(r_bai.status_code, 200)
        self.assertEqual(r_bai.json()["id"], ma_bai)

    def test_03_luu_lich_su_phan_tich_va_tien_do_lo_trinh_theo_tai_khoan(self):
        r_reg = self.client.post(
            "/tai-khoan/dang-ky",
            json={
                "ten_dang_nhap": "linhchi9c",
                "mat_khau": "pass1234",
                "ho_ten": "Lê Linh Chi",
                "lop": "9",
            },
        )
        token = r_reg.json()["token"]
        ma_hs = r_reg.json()["tai_khoan"]["ma_hoc_sinh"]
        headers = {"Authorization": f"Bearer {token}"}

        ds_toan = dr.lay_danh_sach_kien_thuc(mon="Toán")
        ids = [ds_toan[0]["id_toan_cuc"], ds_toan[1]["id_toan_cuc"]]

        # Lưu lịch sử phân tích đề cương qua /tai-lieu
        old_doc = app_main.doc_noi_dung
        old_pt = app_main.phan_tich_de_cuong
        app_main.doc_noi_dung = lambda b, ext: b.decode("utf-8")
        app_main.phan_tich_de_cuong = lambda vb, mon=None, phan_mon=None: {
            "thanh_cong": True,
            "mon": mon or "Toán",
            "phan_mon": phan_mon,
            "tong_so_doan": 1,
            "kien_thuc_tong_hop": [ds_toan[0], ds_toan[1]],
            "kien_thuc_can_xac_minh": [],
        }
        try:
            r_up = self.client.post(
                "/tai-lieu",
                files={"file": ("de_cuong_toan.pdf", io.BytesIO(b"Phuong trinh bac nhat hai an"), "application/pdf")},
                data={"mon": "Toán"},
                headers=headers,
            )
            self.assertEqual(r_up.status_code, 200, r_up.text)
        finally:
            app_main.doc_noi_dung = old_doc
            app_main.phan_tich_de_cuong = old_pt

        r_hist = self.client.get("/tai-lieu/lich-su", headers=headers)
        self.assertEqual(r_hist.status_code, 200)
        self.assertEqual(len(r_hist.json()["lich_su"]), 1)
        self.assertEqual(r_hist.json()["lich_su"][0]["ten_file"], "de_cuong_toan.pdf")

        # Tạo lộ trình và lưu tiến độ nhiệm vụ
        r_plan = self.client.post(
            f"/lo-trinh/{ma_hs}/tao",
            json={
                "ngay_thi": "2026-12-20",
                "ngay_bat_dau": "2026-12-07",
                "so_phut_moi_ngay": 60,
                "cac_thu_hoc": ["thu_2", "thu_4", "thu_6"],
                "danh_sach_id_toan_cuc": ids,
                "mon": "Toán",
                "su_dung_ai": False,
            },
            headers=headers,
        )
        self.assertEqual(r_plan.status_code, 200, r_plan.text)
        plan = r_plan.json()
        ngay_dau = plan["lich_hoc_theo_ngay"][0]["ngay"]
        nv_dau = plan["lich_hoc_theo_ngay"][0]["nhiem_vu"][0]

        r_save_prog = self.client.post(
            f"/lo-trinh/{ma_hs}/tien-do",
            json={
                "ma_lo_trinh": plan["ma_lo_trinh"],
                "ngay": ngay_dau,
                "nhiem_vu_index": 0,
                "id_toan_cuc": nv_dau["id_toan_cuc"],
                "hoan_thanh": True,
            },
            headers=headers,
        )
        self.assertEqual(r_save_prog.status_code, 200)
        self.assertTrue(r_save_prog.json()["hoan_thanh"])

        r_get_prog = self.client.get(
            f"/lo-trinh/{ma_hs}/tien-do",
            params={"ma_lo_trinh": plan["ma_lo_trinh"]},
            headers=headers,
        )
        self.assertEqual(r_get_prog.status_code, 200)
        self.assertTrue(r_get_prog.json()["tien_do"][f"{ngay_dau}__0"]["hoan_thanh"])

    def test_04_danh_gia_ban_dau_va_ai_fallback_khi_ollama_tat(self):
        ds_vl = dr.lay_danh_sach_kien_thuc(mon="KHTN", phan_mon="Vật lí")
        # vl_dong_nang_001 trong question_bank.json thuộc c01_b02 m01 kn01 khai_niem
        kt_co_cau = next(
            x for x in ds_vl
            if x["ma_bai"] == "c01_b02" and x["ma_muc"] == "m01" and x["ma_kien_thuc"] == "kn01"
        )
        kt_khong_cau = next(x for x in ds_vl if x["id_toan_cuc"] != kt_co_cau["id_toan_cuc"])

        r_reg = self.client.post(
            "/tai-khoan/dang-ky",
            json={"ten_dang_nhap": "tuananh9d", "mat_khau": "123456", "ho_ten": "Tuấn Anh", "lop": "9"},
        )
        token = r_reg.json()["token"]
        ma_hs = r_reg.json()["tai_khoan"]["ma_hoc_sinh"]
        headers = {"Authorization": f"Bearer {token}"}

        with patch(
            "services.Initial_Assessment.kiem_tra_ollama",
            return_value={"hoat_dong": False, "model_da_cai": False, "thong_bao": "Offline"},
        ):
            r_tao = self.client.post(
                "/danh-gia-ban-dau/tao",
                json={
                    "ma_hoc_sinh": ma_hs,
                    "danh_sach_id_toan_cuc": [kt_co_cau["id_toan_cuc"], kt_khong_cau["id_toan_cuc"]],
                    "mon": "KHTN",
                    "phan_mon": "Vật lí",
                },
                headers=headers,
            )
            self.assertEqual(r_tao.status_code, 200, r_tao.text)
            d_tao = r_tao.json()
            self.assertTrue(d_tao["thanh_cong"])
            # Không lộ đáp án hay de_noi_bo
            self.assertNotIn("de_noi_bo", d_tao)
            self.assertNotIn("dap_an", d_tao["de_hien_thi"]["cau_hoi"][0])
            # Báo rõ kiến thức thiếu câu hỏi (< 3 câu)
            self.assertEqual(len(d_tao["kien_thuc_thieu_cau_hoi"]), 2)

            q_id = d_tao["de_hien_thi"]["cau_hoi"][0]["id_cau_hoi"]
            r_nop = self.client.post(
                f"/danh-gia-ban-dau/{d_tao['ma_phien']}/nop",
                json={"ma_hoc_sinh": ma_hs, "cau_tra_loi": {q_id: "A"}, "su_dung_ai": True},
                headers=headers,
            )
            self.assertEqual(r_nop.status_code, 200, r_nop.text)
            d_nop = r_nop.json()
            self.assertEqual(d_nop["ket_qua"]["so_cau_dung"], 1)
            self.assertFalse(d_nop["du_du_lieu_tin_cay"])
            self.assertEqual(d_nop["trang_thai_ai"]["nguon"], "fallback_he_thong")

        # Kiểm tra /ai/giai-thich-kien-thuc khi Ollama tắt -> vẫn trả nội dung chuẩn không sập
        with patch(
            "main.kiem_tra_ollama",
            return_value={"hoat_dong": False, "model_da_cai": False, "thong_bao": "Offline"},
        ):
            r_ai = self.client.post(
                "/ai/giai-thich-kien-thuc",
                json={
                    "cau_hoi": "Giải thích động năng",
                    "id_toan_cuc": kt_co_cau["id_toan_cuc"],
                    "ten_kien_thuc": kt_co_cau["ten_kien_thuc"],
                },
            )
            self.assertEqual(r_ai.status_code, 200)
            self.assertEqual(r_ai.json()["nguon"], "fallback_he_thong")
            self.assertTrue(r_ai.json()["giai_thich"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
