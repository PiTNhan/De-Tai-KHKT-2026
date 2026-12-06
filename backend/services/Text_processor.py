import re
def lam_sach_van_ban(van_ban):
    cac_dong = van_ban.splitlines()
    ket_qua = []
    for dong in cac_dong:
        dong = re.sub(r'\s+', ' ', dong).strip()
        if dong:
            ket_qua.append(dong)
    return "\n".join(ket_qua)
