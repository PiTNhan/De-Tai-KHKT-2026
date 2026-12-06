import json
import sys
import types
import unittest

# Stub Hybrid_matcher nếu môi trường không có sklearn/FlagEmbedding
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

from services.Outline_analyzer import _phan_tich_json_ollama, phan_tich_de_cuong


def _ollama_san_sang():
    return {
        "hoat_dong": True,
        "model_da_cai": True,
        "model": "qwen3:0.6b",
        "thong_bao": "Ollama và mô hình đã sẵn sàng.",
    }


def _ollama_offline():
    return {
        "hoat_dong": False,
        "model_da_cai": False,
        "model": "qwen3:0.6b",
        "thong_bao": "Không thể kết nối đến Ollama.",
    }


class TestPhase1BOllamaOutlineMock(unittest.TestCase):
    def test_01_de_cuong_toan_chon_mon_ro_rang(self):
        goi_dem = {"count": 0}

        def fake_hoi(noi_dung, system_prompt=None, temperature=0.1, num_predict=512):
            goi_dem["count"] += 1
            return json.dumps(
                {
                    "mon": "Toán",
                    "lop": "9",
                    "phan_mon": [],
                    "chu_de_chinh": ["Phương trình bậc nhất hai ẩn"],
                    "noi_dung_can_on_tap": ["Giải hệ phương trình"],
                    "do_chac_chan": "cao",
                    "can_xac_nhan_hoc_sinh": False,
                    "ly_do": "Nội dung thuộc chương 1 Toán 9",
                },
                ensure_ascii=False,
            )

        kq = phan_tich_de_cuong(
            van_ban="Phương trình bậc nhất hai ẩn và hệ hai phương trình bậc nhất hai ẩn.",
            mon="Toán",
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_san_sang,
            ham_hoi_ollama=fake_hoi,
        )
        self.assertEqual(goi_dem["count"], 1)
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "Toán")
        self.assertFalse(kq["canh_bao_khong_khop_mon"])
        self.assertTrue(all(x["mon"] == "Toán" for x in kq["kien_thuc_tong_hop"]))

    def test_02_de_cuong_khtn_chi_ghi_khoa_hoc_tu_nhien(self):
        def fake_hoi(noi_dung, system_prompt=None, temperature=0.1, num_predict=512):
            return (
                "```json\n"
                + json.dumps(
                    {
                        "mon": "KHTN",
                        "lop": "9",
                        "phan_mon": ["Vật lí", "Phân môn không tồn tại"],
                        "chu_de_chinh": ["Cơ năng"],
                        "noi_dung_can_on_tap": ["Động năng và thế năng"],
                        "do_chac_chan": "cao",
                        "can_xac_nhan_hoc_sinh": False,
                        "ly_do": "Đề cương Khoa học tự nhiên",
                    },
                    ensure_ascii=False,
                )
                + "\n```"
            )

        kq = phan_tich_de_cuong(
            van_ban="Khoa học tự nhiên\nÔn tập động năng, thế năng và công cơ học.",
            mon=None,
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_san_sang,
            ham_hoi_ollama=fake_hoi,
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertEqual(kq["phan_tich_ai"]["ket_qua"]["phan_mon"], ["Vật lí"])
        self.assertTrue(all(x["mon"] == "KHTN" for x in kq["kien_thuc_tong_hop"]))

    def test_03_de_cuong_khtn_co_vat_li_hoa_hoc_sinh_hoc(self):
        def fake_hoi(noi_dung, system_prompt=None, temperature=0.1, num_predict=512):
            return json.dumps(
                {
                    "mon": "KHTN",
                    "lop": "9",
                    "phan_mon": ["Vật lí", "Hóa học", "Sinh học"],
                    "chu_de_chinh": ["Cơ năng", "Kim loại", "Di truyền"],
                    "noi_dung_can_on_tap": ["Động năng", "Dãy hoạt động hóa học", "ADN"],
                    "do_chac_chan": "cao",
                    "can_xac_nhan_hoc_sinh": False,
                    "ly_do": "Có đủ 3 phân môn KHTN",
                },
                ensure_ascii=False,
            )

        van_ban = (
            "ĐỀ CƯƠNG KHOA HỌC TỰ NHIÊN 9\n"
            "I. Vật lí\nĐộng năng và thế năng.\n"
            "II. Hóa học\nTính chất hóa học của kim loại.\n"
            "III. Sinh học\nCấu trúc ADN và ARN."
        )
        kq = phan_tich_de_cuong(
            van_ban=van_ban,
            mon=None,
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_san_sang,
            ham_hoi_ollama=fake_hoi,
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertEqual(
            kq["phan_tich_ai"]["ket_qua"]["phan_mon"],
            ["Vật lí", "Hóa học", "Sinh học"],
        )
        self.assertTrue(all(x["mon"] == "KHTN" for x in kq["kien_thuc_tong_hop"]))

    def test_04_de_cuong_khtn_nhung_ollama_nhan_dien_nham_toan(self):
        def fake_hoi(noi_dung, system_prompt=None, temperature=0.1, num_predict=512):
            return json.dumps(
                {
                    "mon": "Toán",
                    "lop": "9",
                    "phan_mon": [],
                    "chu_de_chinh": ["Phương trình"],
                    "noi_dung_can_on_tap": [],
                    "do_chac_chan": "cao",
                    "can_xac_nhan_hoc_sinh": False,
                    "ly_do": "Nhầm lẫn",
                },
                ensure_ascii=False,
            )

        kq = phan_tich_de_cuong(
            van_ban="Đề cương Khoa học tự nhiên\nĐộng năng, thế năng và công cơ học.",
            mon=None,
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_san_sang,
            ham_hoi_ollama=fake_hoi,
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertTrue(kq["canh_bao_khong_khop_mon"])
        self.assertTrue(all(x["mon"] == "KHTN" for x in kq["kien_thuc_tong_hop"]))

    def test_05_hoc_sinh_chon_khtn_nhung_ollama_tra_ve_toan(self):
        def fake_hoi(noi_dung, system_prompt=None, temperature=0.1, num_predict=512):
            return json.dumps(
                {
                    "mon": "Toán",
                    "lop": "9",
                    "phan_mon": [],
                    "chu_de_chinh": ["Công thức"],
                    "noi_dung_can_on_tap": [],
                    "do_chac_chan": "cao",
                    "can_xac_nhan_hoc_sinh": False,
                    "ly_do": "AI đoán nhầm",
                },
                ensure_ascii=False,
            )

        kq = phan_tich_de_cuong(
            van_ban="Ôn tập công thức, tính chất và bài tập tính toán.",
            mon="KHTN",
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_san_sang,
            ham_hoi_ollama=fake_hoi,
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertTrue(kq["canh_bao_khong_khop_mon"])
        self.assertGreater(len(kq["canh_bao"]), 0)
        self.assertTrue(all(x["mon"] == "KHTN" for x in kq["kien_thuc_tong_hop"]))

    def test_06_ollama_tra_json_loi_fallback_an_toan(self):
        def fake_hoi_loi(noi_dung, system_prompt=None, temperature=0.1, num_predict=512):
            return "Đây là câu trả lời không phải JSON {hong_roi"

        # Khi học sinh đã chọn môn rõ ràng -> vẫn phân tích đúng môn đó
        kq = phan_tich_de_cuong(
            van_ban="Ôn tập công thức, tính chất và bài tập tính toán.",
            mon="KHTN",
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_san_sang,
            ham_hoi_ollama=fake_hoi_loi,
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertEqual(kq["phan_tich_ai"]["nguon"], "fallback_quy_tac")

        # Kiểm tra hàm parse JSON trực tiếp với thiếu trường
        parsed = _phan_tich_json_ollama('{"mon": "KHTN"}')
        self.assertEqual(parsed["mon"], "KHTN")
        self.assertEqual(parsed["do_chac_chan"], "thap")
        self.assertTrue(parsed["can_xac_nhan_hoc_sinh"])

    def test_07_ollama_khong_chay_fallback_an_toan(self):
        kq_co_mon = phan_tich_de_cuong(
            van_ban="Ôn tập công thức và tính chất.",
            mon="Toán",
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_offline,
        )
        self.assertTrue(kq_co_mon["thanh_cong"])
        self.assertEqual(kq_co_mon["mon"], "Toán")
        self.assertEqual(kq_co_mon["phan_tich_ai"]["nguon"], "fallback_quy_tac")

        kq_khong_mon = phan_tich_de_cuong(
            van_ban="Ôn tập công thức và tính chất tổng hợp.",
            mon=None,
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_offline,
        )
        self.assertFalse(kq_khong_mon["thanh_cong"])
        self.assertTrue(kq_khong_mon["can_xac_nhan_hoc_sinh"])
        self.assertEqual(kq_khong_mon["kien_thuc_tong_hop"], [])

    def test_08_noi_dung_mo_ho_ai_do_chac_chan_thap_yeu_cau_xac_nhan(self):
        def fake_hoi_mo_ho(noi_dung, system_prompt=None, temperature=0.1, num_predict=512):
            return json.dumps(
                {
                    "mon": "Toán",
                    "lop": "9",
                    "phan_mon": [],
                    "chu_de_chinh": [],
                    "noi_dung_can_on_tap": [],
                    "do_chac_chan": "thap",
                    "can_xac_nhan_hoc_sinh": True,
                    "ly_do": "Nội dung quá chung chung",
                },
                ensure_ascii=False,
            )

        kq = phan_tich_de_cuong(
            van_ban="Ôn tập các kiến thức cơ bản và làm bài tập tổng hợp.",
            mon=None,
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_san_sang,
            ham_hoi_ollama=fake_hoi_mo_ho,
        )
        self.assertFalse(kq["thanh_cong"])
        self.assertEqual(kq["trang_thai"], "can_xac_nhan_mon")
        self.assertTrue(kq["can_xac_nhan_hoc_sinh"])
        self.assertEqual(kq["kien_thuc_tong_hop"], [])

    def test_09_ket_qua_khong_chua_id_ngoai_mon_da_xac_nhan(self):
        def fake_hoi(noi_dung, system_prompt=None, temperature=0.1, num_predict=512):
            return json.dumps(
                {
                    "mon": "KHTN",
                    "lop": "9",
                    "phan_mon": ["Hóa học"],
                    "chu_de_chinh": ["Kim loại"],
                    "noi_dung_can_on_tap": ["Tính chất hóa học của kim loại"],
                    "do_chac_chan": "cao",
                    "can_xac_nhan_hoc_sinh": False,
                    "ly_do": "Nội dung Hóa học",
                },
                ensure_ascii=False,
            )

        kq = phan_tich_de_cuong(
            van_ban="Tính chất hóa học của kim loại và phi kim.",
            mon=None,
            su_dung_ai=True,
            ham_kiem_tra_ollama=_ollama_san_sang,
            ham_hoi_ollama=fake_hoi,
        )
        self.assertTrue(kq["thanh_cong"])
        self.assertEqual(kq["mon"], "KHTN")
        self.assertTrue(all(x["mon"] == "KHTN" for x in kq["kien_thuc_tong_hop"]))
        self.assertTrue(all(x["mon"] == "KHTN" for x in kq["kien_thuc_can_xac_minh"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
