const API_BASE_URL = ["127.0.0.1", "localhost"].includes(window.location.hostname)
    ? "http://127.0.0.1:8000"
    : "https://you-applied-distinguished-daily.trycloudflare.com";
const TOKEN_STORAGE_KEY = "studyai_auth_token";

const state = {
    token: localStorage.getItem(TOKEN_STORAGE_KEY) || null,
    user: null,
    currentFile: null,
    latestOutlineAnalysis: null,
    latestOutlineIds: [],
    latestOutlineMon: "Toán",
    latestOutlinePhanMon: null,
    currentExamSession: null,
    currentExamMode: "initial",
    profileData: null,
    currentRoadmap: null,
    roadmapProgress: {}
};

// === Navigation & Layout ===
const sidebar = document.getElementById("sidebar");
const sidebarOpenBtn = document.getElementById("sidebar-open");
const sidebarCloseBtn = document.getElementById("sidebar-close");
const navItems = document.querySelectorAll(".nav-item");
const pages = document.querySelectorAll(".page");
const pageTitle = document.getElementById("page-title");
const pageDescription = document.getElementById("page-description");

const pageInformation = {
    home: { title: "Trang chủ", description: "Không gian học tập thông minh của bạn." },
    auth: { title: "Đăng nhập / Đăng ký", description: "Quản lý tài khoản và mã học sinh duy nhất." },
    analysis: { title: "Phân tích đề cương", description: "Tải đề cương PDF/DOCX và đối sánh kiến thức SGK." },
    search: { title: "Tra cứu kiến thức", description: "Tìm kiếm nhiều từ khóa và duyệt bài học Toán 9." },
    profile: { title: "Hồ sơ kiến thức", description: "Theo dõi mức độ nắm vững từng kiến thức." },
    assessment: { title: "Đánh giá kiến thức", description: "Làm bài đánh giá ban đầu và kiểm tra luyện tập." },
    roadmap: { title: "Lộ trình học tập", description: "Kế hoạch ôn tập cá nhân hóa và tiến độ theo ngày." },
    account: { title: "Thông tin tài khoản", description: "Chi tiết tài khoản và mã học sinh của bạn." }
};

function showPage(pageName) {
    const targetPage = document.getElementById(pageName);
    if (!targetPage || !pageInformation[pageName]) return;

    pages.forEach(page => page.classList.toggle("active", page.id === pageName));
    navItems.forEach(item => item.classList.toggle("active", item.dataset.page === pageName));

    pageTitle.textContent = pageInformation[pageName].title;
    pageDescription.textContent = pageInformation[pageName].description;

    if (sidebar) sidebar.classList.remove("open");
    window.scrollTo({ top: 0, behavior: "smooth" });

    if (pageName === "profile" && state.user) loadStudentProfile();
    if (pageName === "roadmap" && state.user) loadCurrentRoadmap(false);
    if (pageName === "analysis" && state.user) loadAnalysisHistory();
    if (pageName === "assessment") updateAssessmentOutlineSummary();
    if (pageName === "account" && state.user) renderAccountPage();
}

navItems.forEach(item => {
    item.addEventListener("click", () => showPage(item.dataset.page));
});

document.addEventListener("click", event => {
    const btn = event.target.closest("[data-go]");
    if (btn) showPage(btn.dataset.go);
});

if (sidebarOpenBtn) {
    sidebarOpenBtn.addEventListener("click", () => sidebar.classList.add("open"));
}
if (sidebarCloseBtn) {
    sidebarCloseBtn.addEventListener("click", () => sidebar.classList.remove("open"));
}

// === Helpers: API, Escape HTML, Math Rendering, Images ===
function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}

function buildAuthHeaders(extra = {}) {
    const headers = { ...extra };
    if (state.token) {
        headers["Authorization"] = `Bearer ${state.token}`;
    }
    return headers;
}

async function apiFetch(path, options = {}) {
    const response = await fetch(`${API_BASE_URL}${path}`, {
        ...options,
        headers: buildAuthHeaders(options.headers || {})
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        const msg = typeof data.detail === "string"
            ? data.detail
            : Array.isArray(data.detail)
                ? data.detail.map(e => e.msg || JSON.stringify(e)).join("; ")
                : "Yêu cầu thất bại.";
        const err = new Error(msg);
        err.status = response.status;
        err.data = data;
        throw err;
    }
    return data;
}

function setNotice(el, message, type = "") {
    if (!el) return;
    el.textContent = message;
    el.className = type ? `notice-area ${type}` : "notice-area";
}

function formatPlainMathToHtml(rawText) {
    let html = escapeHtml(rawText);
    // Bảo toàn chỉ số trên / dưới dạng ^{...}, _{...} hoặc ^2, x_1
    html = html.replace(/\^\{([^}]+)\}/g, "<sup>$1</sup>");
    html = html.replace(/_\{([^}]+)\}/g, "<sub>$1</sub>");
    html = html.replace(/([A-Za-z0-9\)α-ωΑ-Ω])\^([A-Za-z0-9+-]+)/g, "$1<sup>$2</sup>");
    html = html.replace(/([A-Za-z\)])_([0-9a-zA-Z]+)/g, "$1<sub>$2</sub>");
    html = html.replace(/\n/g, "<br>");
    return html;
}

function renderMathElement(el, text) {
    const str = String(text ?? "");
    if (window.katex && (str.includes("$") || /\\(frac|sqrt|cdot|times|le|ge|ne|alpha|beta|Delta)/.test(str))) {
        try {
            const latex = str.replace(/^\$+|\$+$/g, "");
            el.innerHTML = window.katex.renderToString(latex, {
                throwOnError: false,
                displayMode: false
            });
            return;
        } catch (_) {
            // Fallback xuống HTML bảo toàn sub/sup
        }
    }
    el.innerHTML = formatPlainMathToHtml(str);
}

function resolveLessonImageUrl(maChuong, duongDan) {
    if (!duongDan || typeof duongDan !== "string") return null;
    if (duongDan.startsWith("http://") || duongDan.startsWith("https://")) return duongDan;
    if (duongDan.startsWith("/database/") || duongDan.startsWith("/frontend-files/")) {
        return `${API_BASE_URL}${duongDan}`;
    }
    const match = String(maChuong || "").match(/(\d+)/);
    if (match) {
        const chuongNum = parseInt(match[1], 10);
        const cleanRel = duongDan.replace(/\\/g, "/").replace(/^\/+/, "");
        return `${API_BASE_URL}/database/Toan%209/Chuong%20${chuongNum}/${cleanRel}`;
    }
    return null;
}

function createImageFigure(url, altText, captionText = "") {
    const figure = document.createElement("figure");
    figure.className = "knowledge-image-card";

    const img = document.createElement("img");
    img.src = url;
    img.alt = altText || "Hình minh họa";
    img.loading = "lazy";
    img.addEventListener("error", () => {
        img.remove();
        const err = document.createElement("div");
        err.className = "image-error-msg";
        err.textContent = `Không thể tải hình ảnh minh họa (${altText || "ảnh"}).`;
        figure.prepend(err);
    });
    figure.appendChild(img);

    if (captionText) {
        const cap = document.createElement("figcaption");
        cap.textContent = captionText;
        figure.appendChild(cap);
    }
    return figure;
}

function badgeForStatus(mucDo) {
    const map = {
        da_nam_vung: ["Đã nắm vững", "badge-green"],
        dang_cung_co: ["Đang củng cố", "badge-amber"],
        chua_nam_vung: ["Chưa nắm vững", "badge-red"],
        chua_du_du_lieu: ["Chưa đủ dữ liệu", "badge-blue"],
        chua_danh_gia: ["Chưa đánh giá", "badge-gray"]
    };
    const [label, cls] = map[mucDo] || [mucDo || "Chưa rõ", "badge-gray"];
    return `<span class="badge ${cls}">${escapeHtml(label)}</span>`;
}

// === AI Modal ===
const aiModal = document.getElementById("ai-modal");
const aiModalTitle = document.getElementById("ai-modal-title");
const aiModalBody = document.getElementById("ai-modal-body");
const aiModalClose = document.getElementById("ai-modal-close");

if (aiModalClose) {
    aiModalClose.addEventListener("click", () => { aiModal.hidden = true; });
}
if (aiModal) {
    aiModal.addEventListener("click", e => {
        if (e.target === aiModal) aiModal.hidden = true;
    });
}

async function askAiExplain({ cauHoi, idToanCuc = null, tenKienThuc = "", noiDung = "" }) {
    aiModalTitle.textContent = `AI giải thích: ${tenKienThuc || "Kiến thức"}`;
    aiModalBody.textContent = "Đang hỏi trợ lý AI (Ollama)...";
    aiModal.hidden = false;
    try {
        const res = await apiFetch("/ai/giai-thich-kien-thuc", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                cau_hoi: cauHoi || `Hãy giải thích ngắn gọn kiến thức: ${tenKienThuc}`,
                id_toan_cuc: idToanCuc,
                ten_kien_thuc: tenKienThuc,
                noi_dung: noiDung
            })
        });
        const sourceLabel = res.nguon === "ollama_qwen3"
            ? "Nguồn: Ollama (qwen3:0.6b) dựa trên SGK"
            : "Nguồn: Dữ liệu chuẩn trong hệ thống (Ollama tạm offline)";
        aiModalBody.innerHTML = `<p class="k-card-meta">${escapeHtml(sourceLabel)}</p><div class="section-gap-sm">${formatPlainMathToHtml(res.giai_thich || "")}</div>`;
    } catch (err) {
        aiModalBody.textContent = "Không thể tải giải thích AI: " + err.message;
    }
}

// === 1. Tài khoản & Phiên đăng nhập ===
const headerAvatar = document.getElementById("header-avatar");
const headerUserName = document.getElementById("header-user-name");
const headerUserCode = document.getElementById("header-user-code");
const headerAuthBtn = document.getElementById("header-auth-btn");
const headerLogoutBtn = document.getElementById("header-logout-btn");
const navAuth = document.getElementById("nav-auth");
const navAccount = document.getElementById("nav-account");
const homeAuthCta = document.getElementById("home-auth-cta");

function updateAuthUI() {
    const user = state.user;
    if (user) {
        headerAvatar.textContent = (user.ho_ten || "H").trim().charAt(0).toUpperCase();
        headerUserName.textContent = user.ho_ten;
        headerUserCode.textContent = `Mã HS: ${user.ma_hoc_sinh} · Lớp ${user.lop || "9"}`;
        headerAuthBtn.hidden = true;
        headerLogoutBtn.hidden = false;
        navAuth.hidden = true;
        navAccount.hidden = false;
        if (homeAuthCta) homeAuthCta.hidden = true;
    } else {
        headerAvatar.textContent = "H";
        headerUserName.textContent = "Chưa đăng nhập";
        headerUserCode.textContent = "Vui lòng đăng nhập hoặc đăng ký";
        headerAuthBtn.hidden = false;
        headerLogoutBtn.hidden = true;
        navAuth.hidden = false;
        navAccount.hidden = true;
        if (homeAuthCta) homeAuthCta.hidden = false;
    }
}

async function restoreSession() {
    if (!state.token) {
        updateAuthUI();
        return;
    }
    try {
        const data = await apiFetch("/tai-khoan/hien-tai");
        state.user = data.tai_khoan;
        updateAuthUI();
        loadAnalysisHistory();
    } catch (_) {
        state.token = null;
        state.user = null;
        localStorage.removeItem(TOKEN_STORAGE_KEY);
        updateAuthUI();
    }
}

async function handleLogout() {
    try {
        if (state.token) await apiFetch("/tai-khoan/dang-xuat", { method: "POST" });
    } catch (_) {}
    state.token = null;
    state.user = null;
    state.latestOutlineAnalysis = null;
    state.latestOutlineIds = [];
    state.currentRoadmap = null;
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    updateAuthUI();
    showPage("auth");
}

if (headerLogoutBtn) headerLogoutBtn.addEventListener("click", handleLogout);
document.getElementById("account-logout-btn")?.addEventListener("click", handleLogout);

document.querySelectorAll("[data-auth-tab]").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll("[data-auth-tab]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        const tab = btn.dataset.authTab;
        document.getElementById("login-form").hidden = tab !== "login";
        document.getElementById("register-form").hidden = tab !== "register";
        setNotice(document.getElementById("auth-notice"), "");
    });
});

document.getElementById("login-form").addEventListener("submit", async e => {
    e.preventDefault();
    const notice = document.getElementById("auth-notice");
    setNotice(notice, "Đang đăng nhập...", "loading");
    try {
        const res = await apiFetch("/tai-khoan/dang-nhap", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ten_dang_nhap: document.getElementById("login-username").value.trim(),
                mat_khau: document.getElementById("login-password").value
            })
        });
        state.token = res.token;
        state.user = res.tai_khoan;
        localStorage.setItem(TOKEN_STORAGE_KEY, res.token);
        updateAuthUI();
        setNotice(notice, `Đăng nhập thành công! Mã học sinh: ${res.tai_khoan.ma_hoc_sinh}`, "success");
        loadAnalysisHistory();
        setTimeout(() => showPage("profile"), 500);
    } catch (err) {
        setNotice(notice, err.message, "error");
    }
});

document.getElementById("register-form").addEventListener("submit", async e => {
    e.preventDefault();
    const notice = document.getElementById("auth-notice");
    setNotice(notice, "Đang tạo tài khoản và sinh mã học sinh...", "loading");
    try {
        const res = await apiFetch("/tai-khoan/dang-ky", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ho_ten: document.getElementById("reg-fullname").value.trim(),
                lop: document.getElementById("reg-grade").value,
                ten_dang_nhap: document.getElementById("reg-username").value.trim(),
                mat_khau: document.getElementById("reg-password").value
            })
        });
        state.token = res.token;
        state.user = res.tai_khoan;
        localStorage.setItem(TOKEN_STORAGE_KEY, res.token);
        updateAuthUI();
        setNotice(notice, `Đăng ký thành công! Mã học sinh của bạn là: ${res.tai_khoan.ma_hoc_sinh}`, "success");
        setTimeout(() => showPage("account"), 600);
    } catch (err) {
        setNotice(notice, err.message, "error");
    }
});

function renderAccountPage() {
    const grid = document.getElementById("account-details-grid");
    if (!state.user || !grid) return;
    grid.innerHTML = `
        <div class="stat-box"><small>Họ và tên</small><strong>${escapeHtml(state.user.ho_ten)}</strong></div>
        <div class="stat-box"><small>Mã học sinh</small><strong>${escapeHtml(state.user.ma_hoc_sinh)}</strong></div>
        <div class="stat-box"><small>Tên đăng nhập</small><strong>${escapeHtml(state.user.ten_dang_nhap)}</strong></div>
        <div class="stat-box"><small>Khối lớp</small><strong>Lớp ${escapeHtml(state.user.lop || "9")}</strong></div>
    `;
}

// === 2. Phân tích đề cương (có cấu trúc, không đổ JSON thô) ===
const fileInput = document.getElementById("file-input");
const selectedFileEl = document.getElementById("selected-file");
const subjectSelect = document.getElementById("subject-select");
const subSubjectGroup = document.getElementById("sub-subject-group");
const subSubjectSelect = document.getElementById("sub-subject-select");
const analyzeButton = document.getElementById("analyze-button");
const analysisNotice = document.getElementById("analysis-notice");
const analysisResults = document.getElementById("analysis-results");

subjectSelect.addEventListener("change", () => {
    subSubjectGroup.hidden = subjectSelect.value !== "KHTN";
    if (subjectSelect.value !== "KHTN") subSubjectSelect.value = "";
});

fileInput.addEventListener("change", () => {
    const file = fileInput.files[0];
    state.currentFile = file || null;
    if (file) {
        selectedFileEl.textContent = `Đã chọn: ${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
        analyzeButton.disabled = false;
    } else {
        selectedFileEl.textContent = "Chưa có tài liệu được chọn.";
        analyzeButton.disabled = true;
    }
});

function createOutlineKnowledgeCard(item, isVerify = false) {
    const card = document.createElement("article");
    card.className = "k-card";

    const phuHopMap = { cao: ["Độ khớp cao", "badge-green"], trung_binh: ["Độ khớp trung bình", "badge-blue"], thap: ["Cần xác minh", "badge-amber"] };
    const [lbl, cls] = phuHopMap[item.muc_do_phu_hop] || [isVerify ? "Cần kiểm tra" : "Đã đối sánh", isVerify ? "badge-amber" : "badge-blue"];

    const header = document.createElement("div");
    header.className = "k-card-header";
    header.innerHTML = `
        <div>
            <div class="k-card-title">${escapeHtml(item.ten_kien_thuc || "Kiến thức")}</div>
            <div class="k-card-meta">${escapeHtml([item.mon, item.phan_mon, item.ten_bai, item.ten_muc].filter(Boolean).join(" · "))}</div>
        </div>
        <span class="badge ${cls}">${escapeHtml(lbl)}</span>
    `;
    card.appendChild(header);

    const body = document.createElement("div");
    body.className = "k-card-body";
    renderMathElement(body, item.noi_dung || "Chưa có mô tả chi tiết.");
    card.appendChild(body);

    const scores = document.createElement("div");
    scores.className = "k-card-scores";
    scores.innerHTML = `
        <span class="badge badge-gray">TF-IDF: ${Number(item.diem_tfidf || 0).toFixed(3)}</span>
        <span class="badge badge-gray">Semantic: ${Number(item.diem_semantic || 0).toFixed(3)}</span>
        <span class="badge badge-blue">Hybrid: ${Number(item.diem_hybrid || 0).toFixed(3)}</span>
        ${item.can_kiem_tra ? '<span class="badge badge-amber">can_kiem_tra: true</span>' : ""}
    `;
    card.appendChild(scores);

    const idInfo = document.createElement("div");
    idInfo.className = "k-card-meta";
    idInfo.textContent = `ID: ${(item.id_toan_cuc || "").slice(0, 16)}...`;
    card.appendChild(idInfo);

    const btnExplain = document.createElement("button");
    btnExplain.type = "button";
    btnExplain.className = "secondary-btn small-btn";
    btnExplain.textContent = "AI giải thích kiến thức";
    btnExplain.addEventListener("click", () => askAiExplain({
        cauHoi: `Hãy giải thích rõ kiến thức "${item.ten_kien_thuc}" cho học sinh lớp 9.`,
        idToanCuc: item.id_toan_cuc,
        tenKienThuc: item.ten_kien_thuc,
        noiDung: item.noi_dung
    }));
    card.appendChild(btnExplain);

    return card;
}

function showAnalysisResult(data) {
    const pt = data.phan_tich || {};
    const metaEl = document.getElementById("result-meta");
    metaEl.innerHTML = `
        <div class="result-meta-item">Tên file: ${escapeHtml(data.filename || "Không rõ")}</div>
        <div class="result-meta-item">Môn học: ${escapeHtml(pt.mon || "Chưa xác định")} ${pt.phan_mon ? `(${escapeHtml(pt.phan_mon)})` : ""}</div>
        <div class="result-meta-item">Số đoạn: ${escapeHtml(pt.tong_so_doan ?? 0)}</div>
    `;

    const aiBox = document.getElementById("result-ai-context");
    const aiInfo = pt.phan_tich_ai && pt.phan_tich_ai.ket_qua;
    if (aiInfo) {
        aiBox.hidden = false;
        aiBox.innerHTML = `
            <strong>Nhận diện ngữ cảnh AI (${escapeHtml(pt.phan_tich_ai.nguon || "AI")}):</strong>
            Lớp ${escapeHtml(aiInfo.lop || "9")} · Độ chắc chắn: ${escapeHtml(aiInfo.do_chac_chan || "chưa rõ")}
            ${aiInfo.chu_de_chinh?.length ? `<br>Chủ đề chính: ${escapeHtml(aiInfo.chu_de_chinh.join(", "))}` : ""}
            ${pt.canh_bao?.length ? `<br><span class="badge badge-amber">${escapeHtml(pt.canh_bao.join(" "))}</span>` : ""}
        `;
    } else {
        aiBox.hidden = true;
    }

    const matched = Array.isArray(pt.kien_thuc_tong_hop) ? pt.kien_thuc_tong_hop : [];
    const verify = Array.isArray(pt.kien_thuc_can_xac_minh) ? pt.kien_thuc_can_xac_minh : [];

    document.getElementById("count-matched").textContent = matched.length;
    document.getElementById("count-verify").textContent = verify.length;

    const matchedGrid = document.getElementById("matched-knowledge-cards");
    const verifyGrid = document.getElementById("verify-knowledge-cards");
    matchedGrid.replaceChildren();
    verifyGrid.replaceChildren();

    if (matched.length === 0) {
        matchedGrid.innerHTML = `<p class="k-card-meta">Chưa có kiến thức nào đạt ngưỡng đối sánh.</p>`;
    } else {
        matched.forEach(item => matchedGrid.appendChild(createOutlineKnowledgeCard(item, false)));
    }

    if (verify.length === 0) {
        verifyGrid.innerHTML = `<p class="k-card-meta">Không có kiến thức dưới ngưỡng cần xác minh.</p>`;
    } else {
        verify.forEach(item => verifyGrid.appendChild(createOutlineKnowledgeCard(item, true)));
    }

    document.getElementById("result-text").textContent = Array.isArray(data.noi_dung)
        ? data.noi_dung.join("\n")
        : String(data.noi_dung || "");

    state.latestOutlineAnalysis = pt;
    state.latestOutlineIds = matched.map(x => x.id_toan_cuc).filter(Boolean);
    state.latestOutlineMon = pt.mon || subjectSelect.value;
    state.latestOutlinePhanMon = pt.phan_mon || (subSubjectSelect.value || null);
    updateAssessmentOutlineSummary();

    analysisResults.hidden = false;
}

async function loadAnalysisHistory() {
    const listEl = document.getElementById("analysis-history-list");
    if (!state.user || !state.token) {
        listEl.innerHTML = `<p class="k-card-meta">Đăng nhập để lưu và xem lại lịch sử phân tích đề cương.</p>`;
        return;
    }
    try {
        const res = await apiFetch("/tai-lieu/lich-su?gioi_han=10");
        const items = res.lich_su || [];
        listEl.replaceChildren();
        if (items.length === 0) {
            listEl.innerHTML = `<p class="k-card-meta">Chưa có đề cương nào được lưu cho tài khoản này.</p>`;
            return;
        }
        items.forEach((entry, idx) => {
            const row = document.createElement("div");
            row.className = "history-item";
            row.innerHTML = `
                <div>
                    <strong>${escapeHtml(entry.ten_file)}</strong>
                    <div class="k-card-meta">${escapeHtml([entry.mon, entry.phan_mon, entry.ngay_tao].filter(Boolean).join(" · "))}</div>
                </div>
            `;
            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "secondary-btn small-btn";
            btn.textContent = "Mở lại kết quả";
            btn.addEventListener("click", () => {
                showAnalysisResult(entry.du_lieu);
                analysisResults.scrollIntoView({ behavior: "smooth" });
            });
            row.appendChild(btn);
            listEl.appendChild(row);
            if (idx === 0 && !state.latestOutlineAnalysis && entry.du_lieu) {
                showAnalysisResult(entry.du_lieu);
            }
        });
    } catch (err) {
        listEl.innerHTML = `<p class="k-card-meta">Không tải được lịch sử: ${escapeHtml(err.message)}</p>`;
    }
}

document.getElementById("refresh-analysis-history")?.addEventListener("click", loadAnalysisHistory);

analyzeButton.addEventListener("click", async () => {
    if (!state.currentFile) {
        setNotice(analysisNotice, "Vui lòng chọn tài liệu trước khi tiếp tục.", "error");
        return;
    }

    const formData = new FormData();
    formData.append("file", state.currentFile);
    if (subjectSelect.value) formData.append("mon", subjectSelect.value);
    if (subjectSelect.value === "KHTN" && subSubjectSelect.value) {
        formData.append("phan_mon", subSubjectSelect.value);
    }

    analyzeButton.disabled = true;
    analyzeButton.textContent = "Đang phân tích...";
    analysisResults.hidden = true;
    setNotice(analysisNotice, "Đang gửi tài liệu đến hệ thống AI...", "loading");

    try {
        const data = await apiFetch("/tai-lieu", { method: "POST", body: formData });
        showAnalysisResult(data);
        if (data.phan_tich && data.phan_tich.can_xac_nhan_hoc_sinh) {
            setNotice(analysisNotice, data.phan_tich.thong_bao || "Vui lòng xác nhận môn học.", "error");
        } else {
            setNotice(analysisNotice, data.thong_bao || "Phân tích đề cương hoàn tất.", "success");
        }
        if (state.user) loadAnalysisHistory();
    } catch (err) {
        setNotice(analysisNotice, "Không thể phân tích tài liệu: " + err.message, "error");
    } finally {
        analyzeButton.disabled = !state.currentFile;
        analyzeButton.textContent = "Bắt đầu phân tích →";
    }
});

document.getElementById("btn-go-assessment-from-outline").addEventListener("click", () => {
    showPage("assessment");
});
document.getElementById("btn-go-roadmap-from-outline").addEventListener("click", () => {
    if (state.latestOutlineMon) {
        document.getElementById("roadmap-mon").value = state.latestOutlineMon;
        document.getElementById("roadmap-phan-mon-group").hidden = state.latestOutlineMon !== "KHTN";
    }
    showPage("roadmap");
});

// === 3. Tra cứu kiến thức (Tìm kiếm nhiều từ khóa + Duyệt bài học Toán 9 + Công thức & Hình ảnh) ===
document.querySelectorAll("[data-search-tab]").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll("[data-search-tab]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        const tab = btn.dataset.searchTab;
        document.getElementById("search-tab-keyword").hidden = tab !== "keyword";
        document.getElementById("search-tab-lessons").hidden = tab !== "lessons";
        if (tab === "lessons") loadLessonsList();
    });
});

function renderStructuredFields(obj, container, maChuongForImg = null) {
    if (obj === null || obj === undefined) return;
    if (typeof obj === "string" || typeof obj === "number") {
        const p = document.createElement("p");
        p.className = "knowledge-entry-text";
        renderMathElement(p, obj);
        container.appendChild(p);
        return;
    }
    if (Array.isArray(obj)) {
        obj.forEach(item => {
            if (item && typeof item === "object") {
                const entry = document.createElement("article");
                entry.className = "knowledge-entry";
                renderStructuredFields(item, entry, maChuongForImg);
                container.appendChild(entry);
            } else {
                renderStructuredFields(item, container, maChuongForImg);
            }
        });
        return;
    }
    if (typeof obj === "object") {
        if (obj.duong_dan) {
            const imgUrl = resolveLessonImageUrl(maChuongForImg, obj.duong_dan);
            if (imgUrl) {
                const gallery = document.createElement("div");
                gallery.className = "knowledge-image-gallery";
                gallery.appendChild(createImageFigure(imgUrl, obj.mo_ta || obj.duong_dan, obj.mo_ta || ""));
                container.appendChild(gallery);
            }
            return;
        }
        const title = obj.ten || obj.ten_kien_thuc || obj.tieu_de || obj.title;
        if (title) {
            const h = document.createElement("h5");
            h.className = "knowledge-entry-title";
            h.textContent = title;
            container.appendChild(h);
        }
        const skipKeys = new Set(["id", "ten", "ten_kien_thuc", "tieu_de", "title", "id_toan_cuc", "van_ban_doi_chieu", "mon", "phan_mon", "ten_chuong", "ten_bai", "ten_muc", "loai", "loai_kien_thuc"]);
        Object.entries(obj).forEach(([k, v]) => {
            if (skipKeys.has(k) || k.startsWith("ma_") || v === null || v === undefined || v === "") return;
            if (k === "bieu_thuc" || k === "cong_thuc") {
                const formula = document.createElement("div");
                formula.className = "knowledge-expression";
                renderMathElement(formula, Array.isArray(v) ? v.join("\n") : v);
                container.appendChild(formula);
                return;
            }
            if (k === "hinh_ve" && typeof v === "object") {
                renderStructuredFields(v, container, maChuongForImg || obj.ma_chuong);
                return;
            }
            renderStructuredFields(v, container, maChuongForImg || obj.ma_chuong);
        });
    }
}

function renderSearchResultCard(item) {
    const card = document.createElement("article");
    card.className = "search-result-card";

    const header = document.createElement("div");
    header.className = "k-card-header";
    const scoreBadge = item.muc_do_phu_hop !== undefined
        ? `<span class="badge badge-blue">Phù hợp ${Math.round(item.muc_do_phu_hop * 100)}%</span>`
        : "";
    header.innerHTML = `
        <div>
            <h3 class="search-result-title">${escapeHtml(item.ten || item.ten_muc || "Kiến thức")}</h3>
            <p class="search-result-subtitle">${escapeHtml([item.ten_bai, item.ten_chuong, item.mon, item.lop ? "Lớp " + item.lop : ""].filter(Boolean).join(" · "))}</p>
        </div>
        ${scoreBadge}
    `;
    card.appendChild(header);

    const content = document.createElement("div");
    content.className = "section-gap-sm";
    if (item.noi_dung) {
        renderStructuredFields(item.noi_dung, content, item.noi_dung.ma_chuong);
    }
    card.appendChild(content);

    if (Array.isArray(item.hinh_anh) && item.hinh_anh.length > 0) {
        const gallery = document.createElement("div");
        gallery.className = "knowledge-image-gallery";
        item.hinh_anh.forEach(imgObj => {
            const fullUrl = imgObj.url.startsWith("http") ? imgObj.url : `${API_BASE_URL}${imgObj.url}`;
            gallery.appendChild(createImageFigure(fullUrl, imgObj.alt, imgObj.alt));
        });
        card.appendChild(gallery);
    }

    const actions = document.createElement("div");
    actions.className = "action-row";
    const btnAi = document.createElement("button");
    btnAi.type = "button";
    btnAi.className = "secondary-btn small-btn";
    btnAi.textContent = "AI giải thích";
    btnAi.addEventListener("click", () => askAiExplain({
        cauHoi: `Hãy giải thích dễ hiểu kiến thức "${item.ten}" cho học sinh lớp 9.`,
        idToanCuc: item.noi_dung?.id_toan_cuc || null,
        tenKienThuc: item.ten,
        noiDung: item.noi_dung?.noi_dung || ""
    }));
    actions.appendChild(btnAi);
    card.appendChild(actions);

    return card;
}

const searchForm = document.getElementById("search-form");
const searchInput = document.getElementById("search-input");
const searchButton = document.getElementById("search-button");
const searchNotice = document.getElementById("search-notice");
const searchResults = document.getElementById("search-results");
const searchEmpty = document.getElementById("search-empty");

searchForm.addEventListener("submit", async e => {
    e.preventDefault();
    const q = searchInput.value.trim();
    if (!q) return;

    const mon = document.getElementById("search-mon-filter").value;
    const phanMon = document.getElementById("search-phan-mon-filter").value;
    const params = new URLSearchParams({ q });
    if (mon) params.set("mon", mon);
    if (phanMon) params.set("phan_mon", phanMon);

    searchButton.disabled = true;
    searchButton.textContent = "Đang tìm...";
    setNotice(searchNotice, "Đang tìm kiếm trong cơ sở dữ liệu...", "loading");
    searchResults.replaceChildren();
    searchEmpty.hidden = true;

    try {
        const data = await apiFetch(`/tim-kiem?${params.toString()}`);
        const list = Array.isArray(data.ket_qua) ? data.ket_qua : [];
        if (list.length === 0) {
            searchEmpty.hidden = false;
            searchEmpty.querySelector("h3").textContent = "Không tìm thấy kết quả";
            searchEmpty.querySelector("p").textContent = `Không có kiến thức phù hợp với "${q}".`;
            setNotice(searchNotice, "Không có kết quả phù hợp.", "error");
        } else {
            const countEl = document.createElement("p");
            countEl.className = "result-count";
            countEl.textContent = `Tìm thấy ${data.tong_so_ket_qua ?? list.length} kết quả cho "${q}"`;
            searchResults.appendChild(countEl);
            list.forEach(item => searchResults.appendChild(renderSearchResultCard(item)));
            setNotice(searchNotice, "Tìm kiếm thành công.", "success");
        }
    } catch (err) {
        setNotice(searchNotice, "Lỗi tìm kiếm: " + err.message, "error");
        searchEmpty.hidden = false;
    } finally {
        searchButton.disabled = false;
        searchButton.textContent = "Tìm kiếm";
    }
});

let lessonsLoaded = false;
async function loadLessonsList() {
    if (lessonsLoaded) return;
    const select = document.getElementById("lesson-select");
    const notice = document.getElementById("lesson-notice");
    try {
        const data = await apiFetch("/bai-hoc");
        select.innerHTML = `<option value="">-- Chọn một bài học Toán 9 --</option>`;
        (data.danh_sach || []).forEach(bai => {
            const opt = document.createElement("option");
            opt.value = bai.id;
            opt.textContent = `${bai.chuong} — ${bai.ten_bai}`;
            select.appendChild(opt);
        });
        lessonsLoaded = true;
    } catch (err) {
        setNotice(notice, "Không thể tải danh sách bài học: " + err.message, "error");
    }
}

document.getElementById("lesson-select")?.addEventListener("change", async e => {
    const maBai = e.target.value;
    const container = document.getElementById("lesson-detail-container");
    const notice = document.getElementById("lesson-notice");
    container.replaceChildren();
    if (!maBai) return;

    setNotice(notice, "Đang tải nội dung bài học...", "loading");
    try {
        const bai = await apiFetch(`/bai-hoc/${encodeURIComponent(maBai)}`);
        const maChuong = bai.chuong?.id || maBai.split("_")[0];
        const phanNames = { khai_niem: "Khái niệm", tinh_chat: "Tính chất", cong_thuc: "Công thức", ky_nang: "Kỹ năng", dang_bai: "Dạng bài" };

        const header = document.createElement("div");
        header.innerHTML = `<h3>${escapeHtml(bai.bai?.ten || maBai)}</h3><p class="k-card-meta">${escapeHtml(bai.chuong?.ten || "")} · Lớp ${escapeHtml(bai.lop || 9)}</p>`;
        container.appendChild(header);

        (bai.muc || []).forEach(muc => {
            const mucCard = document.createElement("div");
            mucCard.className = "lesson-muc-card";
            mucCard.innerHTML = `<h4>${escapeHtml(muc.ten || "Mục kiến thức")}</h4>`;
            Object.entries(phanNames).forEach(([key, label]) => {
                const arr = muc[key];
                if (!Array.isArray(arr) || arr.length === 0) return;
                const sec = document.createElement("div");
                sec.className = "search-result-section";
                sec.innerHTML = `<h4>${escapeHtml(label)}</h4>`;
                renderStructuredFields(arr, sec, maChuong);
                mucCard.appendChild(sec);
            });
            container.appendChild(mucCard);
        });
        setNotice(notice, "Đã tải đầy đủ nội dung bài học.", "success");
    } catch (err) {
        setNotice(notice, "Không thể tải bài học: " + err.message, "error");
    }
});

// === 4. Hồ sơ kiến thức ===
async function loadStudentProfile() {
    const notice = document.getElementById("profile-notice");
    const statsGrid = document.getElementById("profile-stats-grid");
    const listEl = document.getElementById("profile-knowledge-list");
    const histEl = document.getElementById("profile-exam-history");

    if (!state.user) {
        setNotice(notice, "Vui lòng đăng nhập để xem hồ sơ kiến thức của bạn.", "error");
        statsGrid.replaceChildren();
        listEl.replaceChildren();
        histEl.replaceChildren();
        return;
    }

    setNotice(notice, "Đang tải hồ sơ kiến thức...", "loading");
    try {
        const [hoSo, lichSu] = await Promise.all([
            apiFetch(`/knowledge/${encodeURIComponent(state.user.ma_hoc_sinh)}`),
            apiFetch(`/knowledge/${encodeURIComponent(state.user.ma_hoc_sinh)}/lich-su?gioi_han=15`)
        ]);
        state.profileData = hoSo;
        const tq = hoSo.tong_quan || {};
        statsGrid.innerHTML = `
            <div class="stat-box"><small>Tổng kiến thức</small><strong>${tq.tong_kien_thuc ?? 0}</strong></div>
            <div class="stat-box"><small>Đã nắm vững</small><strong>${tq.da_nam_vung ?? 0}</strong></div>
            <div class="stat-box"><small>Đang củng cố</small><strong>${tq.dang_cung_co ?? 0}</strong></div>
            <div class="stat-box"><small>Chưa nắm vững</small><strong>${tq.chua_nam_vung ?? 0}</strong></div>
            <div class="stat-box"><small>Chưa đủ dữ liệu</small><strong>${tq.chua_du_du_lieu ?? 0}</strong></div>
            <div class="stat-box"><small>Số bài đã làm</small><strong>${tq.so_phien_kiem_tra ?? 0}</strong></div>
        `;
        renderProfileKnowledgeList();

        histEl.replaceChildren();
        const ls = lichSu.lich_su || [];
        if (ls.length === 0) {
            histEl.innerHTML = `<p class="k-card-meta">Chưa có lịch sử làm bài kiểm tra.</p>`;
        } else {
            ls.forEach(p => {
                const item = document.createElement("div");
                item.className = "history-item";
                item.innerHTML = `
                    <div>
                        <strong>${escapeHtml([p.mon, p.phan_mon].filter(Boolean).join(" - ") || "Kiểm tra")}</strong>
                        <div class="k-card-meta">${escapeHtml(p.ngay_tao)} · Đúng ${p.so_cau_dung}/${p.tong_so_cau} câu</div>
                    </div>
                    <span class="badge badge-blue">${p.ty_le}%</span>
                `;
                histEl.appendChild(item);
            });
        }
        setNotice(notice, "Đã tải hồ sơ kiến thức.", "success");
    } catch (err) {
        setNotice(notice, "Lỗi tải hồ sơ: " + err.message, "error");
    }
}

function renderProfileKnowledgeList() {
    const listEl = document.getElementById("profile-knowledge-list");
    if (!state.profileData) return;
    const statusFilter = document.getElementById("profile-status-filter").value;
    const monFilter = document.getElementById("profile-mon-filter").value;

    const filtered = (state.profileData.danh_sach_kien_thuc || []).filter(item => {
        if (statusFilter !== "all" && item.muc_do !== statusFilter) return false;
        if (monFilter && item.mon !== monFilter) return false;
        return true;
    }).slice(0, 60);

    listEl.replaceChildren();
    if (filtered.length === 0) {
        listEl.innerHTML = `<p class="k-card-meta">Không có kiến thức nào khớp bộ lọc.</p>`;
        return;
    }
    filtered.forEach(item => {
        const card = document.createElement("article");
        card.className = "k-card";
        card.innerHTML = `
            <div class="k-card-header">
                <div>
                    <div class="k-card-title">${escapeHtml(item.ten_kien_thuc || "Kiến thức")}</div>
                    <div class="k-card-meta">${escapeHtml([item.mon, item.phan_mon, item.ten_bai].filter(Boolean).join(" · "))}</div>
                </div>
                ${badgeForStatus(item.muc_do)}
            </div>
            <div class="k-card-scores">
                <span class="badge badge-gray">Số câu khác nhau: ${item.so_cau_hoi_khac_nhau ?? 0}/3</span>
                <span class="badge badge-gray">Tỷ lệ đúng: ${item.ty_le_dung !== null ? item.ty_le_dung + "%" : "Chưa có"}</span>
                <span class="badge badge-gray">Độ tin cậy: ${item.do_tin_cay ?? 0}%</span>
            </div>
        `;
        listEl.appendChild(card);
    });
}

document.getElementById("refresh-profile-btn")?.addEventListener("click", loadStudentProfile);
document.getElementById("profile-status-filter")?.addEventListener("change", renderProfileKnowledgeList);
document.getElementById("profile-mon-filter")?.addEventListener("change", renderProfileKnowledgeList);

// === 5. Đánh giá kiến thức (Đánh giá ban đầu + Luyện tập) ===
document.querySelectorAll("[data-assess-tab]").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll("[data-assess-tab]").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        const tab = btn.dataset.assessTab;
        document.getElementById("assess-panel-initial").hidden = tab !== "initial";
        document.getElementById("assess-panel-practice").hidden = tab !== "practice";
    });
});

function updateAssessmentOutlineSummary() {
    const el = document.getElementById("assess-outline-summary");
    if (!el) return;
    const roadmapIds = (state.currentRoadmap?.danh_sach_uu_tien || []).map(x => x.id_toan_cuc).filter(Boolean);
    if (state.currentRoadmap && roadmapIds.length > 0) {
        el.textContent = `Đang liên kết lộ trình cá nhân hóa v${state.currentRoadmap.phien_ban} (${state.currentRoadmap.pham_vi_on_tap?.mon || state.latestOutlineMon || ""} · ${roadmapIds.length} phần kiến thức ưu tiên).`;
    } else if (state.latestOutlineIds.length > 0) {
        el.textContent = `Đề cương đang chọn: ${state.latestOutlineMon || ""} (${state.latestOutlineIds.length} kiến thức đối sánh).`;
    } else {
        el.textContent = "Chưa có đề cương hoặc lộ trình được chọn. Hãy phân tích đề cương hoặc tải lộ trình cá nhân hóa trước.";
    }
}

function renderExamForm(maPhien, deHienThi, mode) {
    state.currentExamSession = maPhien;
    state.currentExamMode = mode;
    const form = document.getElementById("assessment-exam-form");
    const resultBox = document.getElementById("assessment-result-box");
    resultBox.hidden = true;
    form.replaceChildren();

    const tongSoCau = (deHienThi.cau_hoi || []).length;
    (deHienThi.cau_hoi || []).forEach((q, idx) => {
        const card = document.createElement("div");
        card.className = "exam-question-card";
        const ktBadge = q.ten_kien_thuc
            ? `<div class="k-card-scores" style="margin-bottom:6px;"><span class="badge badge-blue">${escapeHtml(q.ten_kien_thuc)}</span>${q.muc_do_hien_tai ? badgeForStatus(q.muc_do_hien_tai) : ""}</div>`
            : "";
        card.innerHTML = `${ktBadge}<strong>Câu ${idx + 1}/${tongSoCau}:</strong> `;
        const qText = document.createElement("span");
        renderMathElement(qText, q.noi_dung);
        card.appendChild(qText);

        const opts = document.createElement("div");
        opts.className = "exam-options";
        Object.entries(q.lua_chon || {}).forEach(([key, val]) => {
            const lbl = document.createElement("label");
            lbl.className = "exam-option";
            lbl.innerHTML = `<input type="radio" name="q_${escapeHtml(q.id_cau_hoi)}" value="${escapeHtml(key)}"> <strong>${escapeHtml(key)}.</strong> `;
            const valSpan = document.createElement("span");
            renderMathElement(valSpan, val);
            lbl.appendChild(valSpan);
            opts.appendChild(lbl);
        });
        card.appendChild(opts);
        form.appendChild(card);
    });

    const submitBtn = document.createElement("button");
    submitBtn.type = "submit";
    submitBtn.className = "primary-btn";
    submitBtn.textContent = "Nộp bài và chấm điểm →";
    form.appendChild(submitBtn);
    form.hidden = false;
}

async function startPersonalizedAssessment() {
    const notice = document.getElementById("assessment-notice");
    const covBox = document.getElementById("assessment-coverage-box");
    if (!state.user) {
        setNotice(notice, "Vui lòng đăng nhập trước khi làm bài đánh giá.", "error");
        return;
    }

    const useRoadmap = document.getElementById("initial-assess-use-roadmap")?.checked ?? true;
    const roadmapIds = (state.currentRoadmap?.danh_sach_uu_tien || []).map(x => x.id_toan_cuc).filter(Boolean);
    const targetIds = (useRoadmap && roadmapIds.length > 0) ? roadmapIds : state.latestOutlineIds;

    if (targetIds.length === 0 && !useRoadmap) {
        setNotice(notice, "Chưa có kiến thức từ đề cương. Hãy phân tích đề cương trước.", "error");
        return;
    }

    const countInput = document.getElementById("initial-assess-count");
    let soCau = parseInt(countInput?.value || "20", 10);
    if (Number.isNaN(soCau) || soCau < 20) soCau = 20;
    if (soCau > 25) soCau = 25;
    if (countInput) countInput.value = String(soCau);

    const mon = (useRoadmap && state.currentRoadmap?.pham_vi_on_tap?.mon) || state.latestOutlineMon || null;
    const phanMon = (useRoadmap && state.currentRoadmap?.pham_vi_on_tap?.phan_mon) || state.latestOutlinePhanMon || null;

    setNotice(notice, `Đang tạo bài đánh giá ${soCau} câu theo các phần kiến thức cá nhân hóa...`, "loading");
    covBox.hidden = true;

    try {
        const res = await apiFetch("/danh-gia-ban-dau/tao", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ma_hoc_sinh: state.user.ma_hoc_sinh,
                danh_sach_id_toan_cuc: targetIds,
                mon,
                phan_mon: phanMon,
                tong_so_cau_toi_da: soCau,
                su_dung_lo_trinh: useRoadmap,
                su_dung_ai: true
            })
        });

        const phanBo = res.bao_cao_do_phu_cau_hoi || [];
        const nguon = res.thong_ke_nguon_cau_hoi || {};
        if (phanBo.length > 0) {
            covBox.hidden = false;
            covBox.innerHTML = `
                <h3>Phân bổ bài đánh giá (${res.de_hien_thi?.tong_so_cau ?? 0} câu · ${res.nguon_de === "lo_trinh_ca_nhan_hoa" ? "Theo lộ trình cá nhân hóa" : "Theo đề cương & hồ sơ"})</h3>
                <p class="k-card-meta">Nguồn câu hỏi: Ngân hàng (${nguon.ngan_hang ?? 0}) · AI Ollama (${nguon.ai_ollama ?? 0}) · Tổng hợp CSDL (${nguon.tu_dong_csdl ?? 0})</p>
                <div class="k-card-scores section-gap-sm">
                    ${phanBo.filter(x => x.so_cau_duoc_chon > 0).slice(0, 12).map(x => `<span class="badge badge-blue">${escapeHtml(x.ten_kien_thuc)} (${x.so_cau_duoc_chon} câu)</span>`).join("")}
                </div>
            `;
        }

        if (!res.thanh_cong || !res.de_hien_thi) {
            setNotice(notice, res.thong_bao || "Không thể tạo bài đánh giá cho đề cương/lộ trình này.", "error");
            return;
        }
        renderExamForm(res.ma_phien, res.de_hien_thi, "initial");
        setNotice(notice, `Đã tạo bài đánh giá ${res.de_hien_thi.tong_so_cau} câu. Hãy hoàn thành các câu hỏi bên dưới.`, "success");
    } catch (err) {
        setNotice(notice, "Không thể tạo bài đánh giá: " + err.message, "error");
    }
}

document.getElementById("btn-create-initial-assessment")?.addEventListener("click", startPersonalizedAssessment);

document.getElementById("btn-assess-from-roadmap")?.addEventListener("click", () => {
    if (!state.currentRoadmap) {
        setNotice(document.getElementById("roadmap-notice"), "Chưa có lộ trình hiện tại. Hãy tạo hoặc tải lộ trình trước.", "error");
        return;
    }
    const useRoadmapCb = document.getElementById("initial-assess-use-roadmap");
    if (useRoadmapCb) useRoadmapCb.checked = true;
    showPage("assessment");
    startPersonalizedAssessment();
});

document.getElementById("btn-create-practice-exam")?.addEventListener("click", async () => {
    const notice = document.getElementById("assessment-notice");
    if (!state.user) {
        setNotice(notice, "Vui lòng đăng nhập trước khi làm bài kiểm tra.", "error");
        return;
    }
    setNotice(notice, "Đang tạo bài kiểm tra luyện tập...", "loading");
    try {
        const mon = document.getElementById("practice-mon").value || null;
        const soCau = parseInt(document.getElementById("practice-count").value || "5", 10);
        const res = await apiFetch("/kiem-tra/tao", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ma_hoc_sinh: state.user.ma_hoc_sinh,
                mon,
                so_cau: soCau
            })
        });
        renderExamForm(res.ma_phien, res.de_hien_thi, "practice");
        setNotice(notice, "Đã tạo đề kiểm tra.", "success");
    } catch (err) {
        setNotice(notice, "Không thể tạo đề kiểm tra: " + err.message, "error");
    }
});

document.getElementById("assessment-exam-form")?.addEventListener("submit", async e => {
    e.preventDefault();
    const notice = document.getElementById("assessment-notice");
    const resultBox = document.getElementById("assessment-result-box");
    const form = e.target;
    const answers = {};
    form.querySelectorAll("input[type='radio']:checked").forEach(input => {
        const qId = input.name.replace(/^q_/, "");
        answers[qId] = input.value;
    });

    setNotice(notice, "Đang chấm điểm và cập nhật Knowledge Profile...", "loading");
    try {
        const endpoint = state.currentExamMode === "initial"
            ? `/danh-gia-ban-dau/${encodeURIComponent(state.currentExamSession)}/nop`
            : `/kiem-tra/${encodeURIComponent(state.currentExamSession)}/nop`;

        const res = await apiFetch(endpoint, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ma_hoc_sinh: state.user.ma_hoc_sinh,
                cau_tra_loi: answers
            })
        });

        const kq = state.currentExamMode === "initial" ? res.ket_qua : res;
        const aiFeedback = res.phan_hoi_ai;
        resultBox.hidden = false;
        resultBox.innerHTML = `
            <h3>Kết quả đánh giá: ${kq.so_cau_dung}/${kq.tong_so_cau} câu đúng (${kq.ty_le}%)</h3>
            ${aiFeedback ? `<div class="ai-context-box"><strong>Nhận xét AI:</strong> ${escapeHtml(aiFeedback.nhan_xet_tong_quan)}<br>${escapeHtml(aiFeedback.diem_can_cai_thien)}<br><em>${escapeHtml(aiFeedback.huong_on_tap)}</em></div>` : ""}
            <div class="knowledge-card-grid section-gap-sm">
                ${(kq.ket_qua_theo_kien_thuc || []).map(kt => `
                    <div class="k-card">
                        <div class="k-card-header">
                            <div class="k-card-title">${escapeHtml(kt.ten_kien_thuc)}</div>
                            ${badgeForStatus(kt.muc_do)}
                        </div>
                        <div class="k-card-meta">Đúng ${kt.so_cau_dung}/${kt.so_cau} câu (${kt.ty_le}%)</div>
                    </div>
                `).join("")}
            </div>
        `;
        setNotice(notice, "Đã chấm bài và cập nhật hồ sơ kiến thức!", "success");
    } catch (err) {
        setNotice(notice, "Lỗi nộp bài: " + err.message, "error");
    }
});

// === 6. Lộ trình ôn tập cá nhân hóa ===
const roadmapMonSelect = document.getElementById("roadmap-mon");
const roadmapPhanMonGroup = document.getElementById("roadmap-phan-mon-group");
const roadmapExamDate = document.getElementById("roadmap-exam-date");

if (roadmapExamDate && !roadmapExamDate.value) {
    const d = new Date();
    d.setDate(d.getDate() + 14);
    roadmapExamDate.value = d.toISOString().slice(0, 10);
}

roadmapMonSelect?.addEventListener("change", () => {
    roadmapPhanMonGroup.hidden = roadmapMonSelect.value !== "KHTN";
    if (roadmapMonSelect.value !== "KHTN") document.getElementById("roadmap-phan-mon").value = "";
});

function renderRoadmap(plan) {
    state.currentRoadmap = plan;
    document.getElementById("roadmap-empty").hidden = true;
    document.getElementById("roadmap-content").hidden = false;

    const info = plan.thong_tin_lich_hoc || {};
    const tq = plan.tom_tat_ho_so || {};
    document.getElementById("roadmap-summary-bar").innerHTML = `
        <div class="stat-box"><small>Phiên bản</small><strong>v${plan.phien_ban} (${escapeHtml(plan.pham_vi_on_tap?.mon || "")})</strong></div>
        <div class="stat-box"><small>Ngày thi</small><strong>${escapeHtml(info.ngay_thi)}</strong></div>
        <div class="stat-box"><small>Số buổi học</small><strong>${info.so_buoi_hoc} buổi</strong></div>
        <div class="stat-box"><small>Thời lượng đã xếp</small><strong>${info.tong_phut_da_xep}/${info.tong_phut_kha_dung} phút</strong></div>
        <div class="stat-box"><small>Chưa nắm vững</small><strong>${tq.chua_nam_vung ?? 0}</strong></div>
        <div class="stat-box"><small>Đang củng cố</small><strong>${tq.dang_cung_co ?? 0}</strong></div>
    `;

    const ai = plan.giai_thich_ai || {};
    document.getElementById("roadmap-ai-explanation").innerHTML = `
        <strong>${escapeHtml(ai.loi_gioi_thieu || "")}</strong>
        <p class="section-gap-sm">${escapeHtml(ai.giai_thich_ke_hoach || "")}</p>
        <p class="k-card-meta section-gap-sm">${escapeHtml(ai.huong_dan_hoc_tap || "")}</p>
    `;

    const daysEl = document.getElementById("roadmap-days-list");
    daysEl.replaceChildren();
    (plan.lich_hoc_theo_ngay || []).forEach(day => {
        const dayCard = document.createElement("div");
        dayCard.className = "roadmap-day-card";
        dayCard.innerHTML = `
            <div class="roadmap-day-header">
                <div><strong>${escapeHtml(day.thu_hien_thi)} (${escapeHtml(day.ngay)})</strong></div>
                <span class="badge badge-blue">${day.tong_phut_da_xep}/${day.tong_phut_toi_da} phút</span>
            </div>
        `;
        if (!day.nhiem_vu || day.nhiem_vu.length === 0) {
            dayCard.innerHTML += `<p class="k-card-meta">Ngày dự phòng / nghỉ ngơi hoặc đã hoàn thành hết nội dung trước đó.</p>`;
        } else {
            day.nhiem_vu.forEach((nv, idx) => {
                const key = `${day.ngay}__${idx}`;
                const done = Boolean(state.roadmapProgress[key]?.hoan_thanh);
                const row = document.createElement("div");
                row.className = done ? "task-row completed" : "task-row";

                const cb = document.createElement("input");
                cb.type = "checkbox";
                cb.checked = done;
                cb.addEventListener("change", async () => {
                    try {
                        await apiFetch(`/lo-trinh/${encodeURIComponent(state.user.ma_hoc_sinh)}/tien-do`, {
                            method: "POST",
                            headers: { "Content-Type": "application/json" },
                            body: JSON.stringify({
                                ma_lo_trinh: plan.ma_lo_trinh,
                                ngay: day.ngay,
                                nhiem_vu_index: idx,
                                id_toan_cuc: nv.id_toan_cuc,
                                hoan_thanh: cb.checked
                            })
                        });
                        row.classList.toggle("completed", cb.checked);
                        state.roadmapProgress[key] = { hoan_thanh: cb.checked };
                    } catch (err) {
                        cb.checked = !cb.checked;
                        setNotice(document.getElementById("roadmap-notice"), "Không thể lưu tiến độ: " + err.message, "error");
                    }
                });

                const infoDiv = document.createElement("div");
                infoDiv.innerHTML = `
                    <div class="task-title"><strong>${escapeHtml(nv.tieu_de)}</strong> (${nv.thoi_luong_phut} phút · ${escapeHtml(nv.loai_nhiem_vu)})</div>
                    <div class="k-card-meta">${escapeHtml(nv.mo_ta || "")}</div>
                    <div class="k-card-meta"><em>Lý do ưu tiên: ${escapeHtml(nv.giai_thich_uu_tien || "")}</em></div>
                `;
                row.appendChild(cb);
                row.appendChild(infoDiv);
                dayCard.appendChild(row);
            });
        }
        daysEl.appendChild(dayCard);
    });

    const prioEl = document.getElementById("roadmap-priority-list");
    prioEl.replaceChildren();
    (plan.danh_sach_uu_tien || []).forEach(item => {
        const card = document.createElement("div");
        card.className = "k-card";
        card.innerHTML = `
            <div class="k-card-header">
                <div class="k-card-title">${escapeHtml(item.ten_kien_thuc)}</div>
                ${badgeForStatus(item.muc_do_hien_tai)}
            </div>
            <div class="k-card-scores">
                <span class="badge badge-blue">Điểm ưu tiên: ${item.diem_uu_tien}</span>
                <span class="badge badge-gray">${escapeHtml([item.mon, item.phan_mon].filter(Boolean).join(" - "))}</span>
            </div>
            <div class="k-card-meta">${escapeHtml(item.phan_tich_uu_tien?.giai_thich_uu_tien || "")}</div>
        `;
        prioEl.appendChild(card);
    });

    const unBlock = document.getElementById("roadmap-unscheduled-block");
    const unList = document.getElementById("roadmap-unscheduled-list");
    const unItems = plan.kien_thuc_chua_xep_lich || [];
    unBlock.hidden = unItems.length === 0;
    unList.innerHTML = unItems.map(u => `
        <div class="history-item">
            <div><strong>${escapeHtml(u.ten_kien_thuc)}</strong><div class="k-card-meta">${escapeHtml(u.ly_do)}</div></div>
            <span class="badge badge-amber">Cần ${u.thoi_luong_can_phut} phút</span>
        </div>
    `).join("");

    const histEl = document.getElementById("roadmap-history-list");
    histEl.innerHTML = (plan.lich_su_lo_trinh || []).map(h => `
        <div class="history-item">
            <div><strong>Phiên bản v${h.phien_ban}</strong> (${escapeHtml(h.ly_do_tao || "")})<div class="k-card-meta">${escapeHtml(h.ngay_tao)} · Ngày thi ${escapeHtml(h.ngay_thi)}</div></div>
            <span class="badge ${h.trang_thai === "hien_tai" ? "badge-green" : "badge-gray"}">${escapeHtml(h.trang_thai)}</span>
        </div>
    `).join("");
}

async function loadCurrentRoadmap(showErrorIfNotFound = true) {
    const notice = document.getElementById("roadmap-notice");
    if (!state.user) {
        if (showErrorIfNotFound) setNotice(notice, "Vui lòng đăng nhập để xem lộ trình.", "error");
        return;
    }
    const mon = document.getElementById("roadmap-mon").value;
    const phanMon = document.getElementById("roadmap-phan-mon").value;
    const params = new URLSearchParams({ bao_gom_lich_su: "true" });
    if (mon) params.set("mon", mon);
    if (mon === "KHTN" && phanMon) params.set("phan_mon", phanMon);

    try {
        const plan = await apiFetch(`/lo-trinh/${encodeURIComponent(state.user.ma_hoc_sinh)}?${params.toString()}`);
        try {
            const prog = await apiFetch(`/lo-trinh/${encodeURIComponent(state.user.ma_hoc_sinh)}/tien-do?ma_lo_trinh=${encodeURIComponent(plan.ma_lo_trinh)}`);
            state.roadmapProgress = prog.tien_do || {};
        } catch (_) {
            state.roadmapProgress = {};
        }
        renderRoadmap(plan);
        setNotice(notice, `Đã tải lộ trình hiện tại (phiên bản v${plan.phien_ban}).`, "success");
    } catch (err) {
        document.getElementById("roadmap-empty").hidden = false;
        document.getElementById("roadmap-content").hidden = true;
        if (showErrorIfNotFound) setNotice(notice, err.message, "error");
    }
}

document.getElementById("btn-load-roadmap")?.addEventListener("click", () => loadCurrentRoadmap(true));

document.getElementById("roadmap-form")?.addEventListener("submit", async e => {
    e.preventDefault();
    const notice = document.getElementById("roadmap-notice");
    if (!state.user) {
        setNotice(notice, "Vui lòng đăng nhập trước khi tạo lộ trình.", "error");
        return;
    }
    const mon = document.getElementById("roadmap-mon").value;
    const phanMon = mon === "KHTN" ? (document.getElementById("roadmap-phan-mon").value || null) : null;
    const cacThu = Array.from(document.querySelectorAll("#roadmap-weekdays input:checked")).map(c => c.value);

    if (state.latestOutlineIds.length === 0) {
        setNotice(notice, "Chưa có kiến thức từ đề cương. Hãy phân tích đề cương trước khi tạo lộ trình.", "error");
        return;
    }
    if (cacThu.length === 0) {
        setNotice(notice, "Vui lòng chọn ít nhất một thứ học trong tuần.", "error");
        return;
    }

    setNotice(notice, "Đang tính điểm ưu tiên và xếp lịch ôn tập cá nhân hóa...", "loading");
    try {
        const plan = await apiFetch(`/lo-trinh/${encodeURIComponent(state.user.ma_hoc_sinh)}/tao`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ngay_thi: document.getElementById("roadmap-exam-date").value,
                so_phut_moi_ngay: parseInt(document.getElementById("roadmap-minutes").value, 10),
                thoi_luong_phien_phut: parseInt(document.getElementById("roadmap-session-minutes").value || "30", 10),
                cac_thu_hoc: cacThu,
                danh_sach_id_toan_cuc: state.latestOutlineIds,
                mon,
                phan_mon: phanMon,
                su_dung_ai: true
            })
        });
        state.roadmapProgress = {};
        renderRoadmap(plan);
        setNotice(notice, `Đã tạo lộ trình cá nhân hóa phiên bản v${plan.phien_ban}!`, "success");
    } catch (err) {
        setNotice(notice, "Không thể tạo lộ trình: " + err.message, "error");
    }
});

document.getElementById("btn-adjust-roadmap")?.addEventListener("click", async () => {
    const notice = document.getElementById("roadmap-notice");
    if (!state.user) {
        setNotice(notice, "Vui lòng đăng nhập trước khi điều chỉnh lộ trình.", "error");
        return;
    }
    const cacThu = Array.from(document.querySelectorAll("#roadmap-weekdays input:checked")).map(c => c.value);
    setNotice(notice, "Đang đọc lại hồ sơ kiến thức và điều chỉnh lộ trình...", "loading");
    try {
        const plan = await apiFetch(`/lo-trinh/${encodeURIComponent(state.user.ma_hoc_sinh)}/dieu-chinh`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                ngay_thi: document.getElementById("roadmap-exam-date").value || null,
                so_phut_moi_ngay: parseInt(document.getElementById("roadmap-minutes").value, 10),
                cac_thu_hoc: cacThu.length > 0 ? cacThu : null,
                su_dung_ai: true
            })
        });
        state.roadmapProgress = {};
        renderRoadmap(plan);
        setNotice(notice, `Đã điều chỉnh lộ trình thành công (phiên bản v${plan.phien_ban})!`, "success");
    } catch (err) {
        setNotice(notice, "Không thể điều chỉnh lộ trình: " + err.message, "error");
    }
});

// === Khởi tạo khi tải trang ===
restoreSession();
