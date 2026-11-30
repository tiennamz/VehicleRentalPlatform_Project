(function () {
  var PAGE = "store-homepage.html";
  var QUERY = window.location.search;
  var KEYS = ["store-dashboard.html","sprint-review-report.html","customer-account.html","weekly-vehicle-schedule.html","customer-homepage.html","deposit-payment.html","electronic-receipt.html","complaint-handling.html","create-rental-order.html","faq.html","help-center.html","how-it-works.html","login-register.html","my-orders.html","login-register.html","rental-policy.html","customer-review.html","vehicle-detail.html","vehicle-search.html","store-dashboard.html","store-homepage.html","vehicle-inventory.html","store-rental-orders.html","revenue.html","store-rental-schedule.html","fleet-management.html","store-operations.html","layout-navigation.html","brand-login-register.html","store-registration.html","ui-kit.html","customer-info.html"];
  window.__VRP_PAGE = PAGE;
  window.__VRP_QUERY = QUERY;

  function norm(path) {
    if (!path) return "store-dashboard.html";
    if (path.slice(-1) === "/") path += "store-dashboard.html";
    return path.replace(/^\/+/, "");
  }

  function resolve(href) {
    var u;
    try { u = new URL(href, "https://vrp.local/" + PAGE); } catch (e) { return null; }
    if (u.host === "vrp.local") {
      return { key: norm(decodeURIComponent(u.pathname)), search: u.search, hash: u.hash };
    }
    if (u.protocol === "file:" || u.protocol === "about:") {
      var p = decodeURIComponent(u.pathname).replace(/\\/g, "/");
      for (var i = 0; i < KEYS.length; i++) {
        if (p.slice(-KEYS[i].length - 1) === "/" + KEYS[i]) {
          return { key: KEYS[i], search: u.search, hash: u.hash };
        }
      }
    }
    return { external: true, url: u.href };
  }

  window.__vrpGo = function (href, withLoader) {
    if (href == null) return;
    /* Standalone mode (no parent frame): navigate for real so the page loader
       never gets stuck. Keep the animation, just finish the navigation. */
    if (window.parent === window) {
      var __t = String(href), __b = __t.split(/[?#]/)[0];
      if (__b === "homepage.html") __t = "index.html" + __t.slice(__b.length);
      else if (__b === "receipt.html") __t = "electronic-receipt.html" + __t.slice(__b.length);
      else if (__b === "account.html") __t = "customer-account.html" + __t.slice(__b.length);
      else if (__b === "booking.html") __t = "create-rental-order.html" + __t.slice(__b.length);
      else if (__b === "vehicles.html") __t = "vehicle-search.html" + __t.slice(__b.length);
      else if (__b === "dashboard.html") __t = "store-dashboard.html" + __t.slice(__b.length);
      else if (__b === "inventory.html") __t = "vehicle-inventory.html" + __t.slice(__b.length);
      window.location.href = __t;
      return;
    }
    var r = resolve(String(href));
    if (!r || r.external) return;
    parent.postMessage({ vrp: "nav", page: r.key, search: r.search, hash: r.hash }, "*");
  };

  document.addEventListener("click", function (e) {
    var a = e.target && e.target.closest ? e.target.closest("a") : null;
    if (!a) return;
    if (a.target && a.target !== "_self") return;
    if (a.hasAttribute("download")) return;
    var href = a.getAttribute("href") || "";
    if (!href || href.charAt(0) === "#") return;
    if (/^(mailto:|tel:|javascript:)/i.test(href)) return;
    var r = resolve(href);
    if (!r) return;
    if (r.external) { a.target = "_blank"; a.rel = "noopener"; return; }
    if (KEYS.indexOf(r.key) === -1) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    if (window.parent === window) { window.__vrpGo(r.key + (r.search || "") + (r.hash || "")); return; }
    parent.postMessage({ vrp: "nav", page: r.key, search: r.search, hash: r.hash }, "*");
  }, true);

  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (!f || !f.tagName || f.tagName !== "FORM") return;
    var method = (f.getAttribute("method") || "get").toLowerCase();
    if (method !== "get") return;
    var r = resolve(f.getAttribute("action") || PAGE);
    if (!r || r.external || KEYS.indexOf(r.key) === -1) return;
    e.preventDefault();
    var qs = [];
    new FormData(f).forEach(function (value, key) {
      if (value !== "") qs.push(encodeURIComponent(key) + "=" + encodeURIComponent(value));
    });
    var __search = qs.length ? "?" + qs.join("&") : "";
    if (window.parent === window) { window.__vrpGo(r.key + __search + (r.hash || "")); return; }
    parent.postMessage({
      vrp: "nav",
      page: r.key,
      search: __search,
      hash: r.hash
    }, "*");
  }, true);

  document.addEventListener("DOMContentLoaded", function () {
    var target = "";
    if (!target) return;
    try {
      var el = document.querySelector(target);
      if (el) el.scrollIntoView();
    } catch (err) { /* no-op */ }
  });
})();

(function () {
  var KEY = 'vrp_logged_in';
  function logged() { try { return localStorage.getItem(KEY) === '1'; } catch (e) { return false; } }
  function openProfile() { var p='customer-info.html'; window.location.href = p+'?view=profile'; }
  function apply() {
    var actions = document.querySelector('.header-actions');
    if (actions && logged() && !actions.querySelector('.user-profile')) {
      actions.innerHTML = '<div class="user-profile" id="userProfileBtn" role="button" tabindex="0" title="Tài khoản Vũ Đức"><div class="user-avatar">VU</div><span class="user-name">Vũ Đức</span><span class="user-caret">▾</span></div>';
    }
    var p = document.querySelector('.user-profile');
    if (p && !p.dataset.vrpBound) {
      p.dataset.vrpBound = '1';
      p.addEventListener('click', openProfile);
      p.addEventListener('keydown', function (e) { if (e.key === 'Enter') openProfile(); });
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', apply);
  else apply();
})();

(function () {
  var btn = document.getElementById('shellNotifyBtn');
  var panel = document.getElementById('shellNotifyPanel');
  if (btn && panel) {
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      panel.hidden = !panel.hidden;
      btn.setAttribute('aria-expanded', String(!panel.hidden));
    });
    document.addEventListener('click', function (e) {
      if (!panel.hidden && !panel.contains(e.target) && e.target !== btn) {
        panel.hidden = true;
        btn.setAttribute('aria-expanded', 'false');
      }
    });
  }
})();


/* ===== DỮ LIỆU ĐƠN DÙNG CHUNG CHO ĐƠN THUÊ + LỊCH THUÊ ===== */
window.VRP_ORDERS = [{"id": "ORD-8921", "customer": "Nguyễn Văn Tuấn", "phone": "0901 222 333", "vehicle": "Air Blade 160", "range": "13–15/11", "status": "Chờ XN", "hour": "12:00", "note": ""}, {"id": "ORD-8922", "customer": "Trần Thị Mai", "phone": "0912 444 555", "vehicle": "Exciter 155", "range": "14–16/11", "status": "Chờ XN", "hour": "03:20", "note": ""}, {"id": "ORD-8935", "customer": "Lê Hoàng", "phone": "0987 111 000", "vehicle": "Janus 2023", "range": "15–17/11", "status": "Chờ XN", "hour": "08:45", "note": ""}, {"id": "ORD-8910", "customer": "Phạm Hương", "phone": "", "vehicle": "Air Blade 160", "range": "10–12/11", "status": "Đang thuê", "hour": "", "note": "Đã bàn giao xe"}, {"id": "ORD-8902", "customer": "Đỗ Minh", "phone": "", "vehicle": "Exciter 155", "range": "11–13/11", "status": "Đang thuê", "hour": "", "note": "Khách nhận xe lúc 9h"}, {"id": "ORD-8925", "customer": "Ngô Lan", "phone": "", "vehicle": "Vision 2024", "range": "13–14/11", "status": "Đang thuê", "hour": "", "note": "Giao tại sân bay"}, {"id": "ORD-8905", "customer": "Vũ Khoa", "phone": "", "vehicle": "Feliz S", "range": "10–11/11", "status": "Đang thuê", "hour": "", "note": "Đã xác nhận"}, {"id": "ORD-8899", "customer": "Trần Bình", "phone": "", "vehicle": "Vision 2024", "range": "07–09/11", "status": "Hoàn tất", "hour": "", "note": "Trả xe đúng hạn"}, {"id": "ORD-8880", "customer": "Lý An", "phone": "", "vehicle": "SH Mode", "range": "05–07/11", "status": "Hoàn tất", "hour": "", "note": "Trả xe đúng hạn"}, {"id": "ORD-8872", "customer": "Hoàng Yến", "phone": "", "vehicle": "Lead 125", "range": "03–05/11", "status": "Hoàn tất", "hour": "", "note": "Trả xe đúng hạn"}, {"id": "ORD-8865", "customer": "Phan Đức", "phone": "", "vehicle": "Winner X", "range": "01–03/11", "status": "Hoàn tất", "hour": "", "note": "Trả xe đúng hạn"}, {"id": "ORD-8850", "customer": "Mai Chi", "phone": "", "vehicle": "Grande", "range": "28–30/10", "status": "Từ chối", "hour": "", "note": "Khách không đóng cọc"}];
try {
  var savedOrders = sessionStorage.getItem("vrpOrders");
  if (savedOrders) window.VRP_ORDERS = JSON.parse(savedOrders);
} catch (err) { /* no-op */ }

function vrpSaveOrders() {
  try { sessionStorage.setItem("vrpOrders", JSON.stringify(window.VRP_ORDERS)); } catch (err) {}
}

/* Chuyển "13–15/11" thành {start,end} dạng YYYY-MM-DD */
function vrpOrderRange(order) {
  var m = /(\d{1,2})\s*[–-]\s*(\d{1,2})\/(\d{1,2})/.exec(order.range || "");
  if (!m) return null;
  var month = Number(m[3]);
  var year = 2026;
  function two(n) { return String(n).padStart(2, "0"); }
  function iso(day) {
    return year + "-" + two(month) + "-" + two(Number(day));
  }
  return { start: iso(m[1]), end: iso(m[2]) };
}

(function () {
  var params = new URLSearchParams(window.location.search || "");

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function pad(n) { return String(n).padStart(2, "0"); }

  function isoFromRange(text) {
    var m = /(\d{1,2})\s*[–-]\s*(\d{1,2})\/(\d{1,2})/.exec(String(text || ""));
    if (!m) return "";
    var d = new Date(2026, Number(m[3]) - 1, Number(m[1]));
    return d.getFullYear() + "-" + pad(d.getMonth() + 1) + "-" + pad(d.getDate());
  }

  /* --- Từ Lịch thuê sang: hiện ngữ cảnh đơn khi vào lịch từ Đơn thuê --- */
  var orderContext = document.getElementById("vrpOrderContext");
  if (orderContext && params.get("order")) {
    document.getElementById("vrpOrderContextTitle").textContent =
      "Đang xem lịch cho đơn " + params.get("order");
    var detail = [];
    if (params.get("xe")) detail.push("Xe: " + params.get("xe"));
    var d = params.get("date");
    if (d) detail.push("Ngày: " + d);
    document.getElementById("vrpOrderContextDetail").textContent = detail.join(" · ");
    orderContext.hidden = false;
  }

  /* --- Từ Đơn thuê sang: nhận xe/ngày/giờ đã chọn trong Lịch thuê --- */
  var req = document.getElementById("vrpCalendarRequest");
  var xe = params.get("xe");
  var date = params.get("date");
  if (req && xe) {
    var hour = params.get("hour") || "";
    var end = params.get("end") || "";
    var note = params.get("note") || "";
    var detail = "Xe: " + xe;
    if (date) detail += " · Ngày: " + date;
    if (hour) detail += " · " + hour + (end ? " → " + end : "");
    if (note) detail += ' · Ghi chú: "' + note + '"';
    document.getElementById("vrpCalendarRequestDetail").textContent = detail;
    req.hidden = false;

    document.getElementById("vrpCreateFromCalendar").addEventListener("click", function () {
      var tbody = document.querySelector(".order-table tbody");
      if (!tbody) return;
      var tr = document.createElement("tr");
      var id = "ORD-" + String(9000 + Math.floor(Math.random() * 900));
      var timeText = date ? date.split("-").reverse().join("/") : "—";
      tr.innerHTML =
        "<td><strong>" + esc(id) + "</strong></td>" +
        "<td>Khách mới<br><small style='color:var(--muted)'>Từ lịch thuê</small></td>" +
        "<td>" + esc(xe) + "</td>" +
        "<td>" + esc(timeText) + "</td>" +
        "<td><span class='badge badge-open'>Chờ XN · " + esc(hour || "--:--") + "</span></td>" +
        "<td><button class='btn btn-primary' style='padding:6px 12px;font-size:12px' " +
        "onclick=\"showToast('Đã xác nhận " + esc(id) + "')\">Xác nhận</button></td>";
      tbody.insertBefore(tr, tbody.firstChild);
      window.VRP_ORDERS.unshift({
        id: id, customer: "Khách mới", phone: "", vehicle: xe,
        range: timeText, status: "Chờ XN", hour: hour || "", note: note
      });
      vrpSaveOrders();
      req.querySelector(".vrp-link-text strong").textContent = "Đã tạo đơn từ lịch thuê";
      this.textContent = "Đã tạo ✓";
      this.disabled = true;
    });
  }

  /* --- Mỗi đơn có nút "Xem lịch" để quay sang lịch của đúng xe/ngày đó --- */
  document.querySelectorAll(".order-table tbody tr").forEach(function (tr) {
    var tds = tr.querySelectorAll("td");
    if (tds.length < 6 || tds[5].querySelector(".vrp-row-link")) return;
    var vehicle = tds[2].textContent.trim();
    var time = tds[3].textContent.trim();
    var idMatch = /ORD-\d+/.exec(tds[0].textContent);
    var href = "store-rental-schedule.html?xe=" + encodeURIComponent(vehicle);
    var iso = isoFromRange(time);
    if (iso) href += "&date=" + encodeURIComponent(iso);
    if (idMatch) href += "&order=" + encodeURIComponent(idMatch[0]);
    var link = document.createElement("a");
    link.className = "vrp-row-link";
    link.href = href;
    link.textContent = "Xem lịch";
    tds[5].appendChild(link);
  });
})();

/* ===== JS RIÊNG CỦA TRANG: ĐỒNG BỘ DỮ LIỆU THẬT TỪ DB ===== */
const DASH_API_BASE = (window.VRP_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "");

function getDashAccessToken() {
    const m = document.cookie.match(/(?:^|;\s*)access_token=([^;]+)/);
    if (m && m[1]) return decodeURIComponent(m[1]);
    try { return localStorage.getItem("access_token") || sessionStorage.getItem("access_token") || ""; } catch (e) { return ""; }
}

let orderStatusData = [
    { name: "Chờ xác nhận", count: 0, className: "pending" },
    { name: "Đã xác nhận", count: 0, className: "confirmed" },
    { name: "Đang thuê", count: 0, className: "renting" },
    { name: "Hoàn tất", count: 0, className: "done" },
    { name: "Đã hủy", count: 0, className: "cancelled" }
];

let weeklyRevenue = [
    { label: "Tuần 1", value: 0 },
    { label: "Tuần 2", value: 0 },
    { label: "Tuần 3", value: 0 },
    { label: "Tuần 4", value: 0 }
];

let monthlyRevenue = [];
let revenueRecords = [];
let currentRevenueMode = "week";

function formatMoney(value) {
    return new Intl.NumberFormat("vi-VN").format(Math.round(Number(value) || 0)) + " đ";
}

function formatShortRevenue(value) {
    const v = Number(value) || 0;
    if (v >= 1000000) {
        return (v / 1000000).toFixed(1).replace(".", ",") + " triệu";
    }
    return formatMoney(v);
}

function renderStatusChart() {
    const chart = document.getElementById("statusChart");
    if (!chart) return;
    chart.innerHTML = "";
    const maxCount = Math.max(1, ...orderStatusData.map(item => item.count));

    orderStatusData.forEach(function (item) {
        const row = document.createElement("div");
        row.className = "status-row";
        row.innerHTML = `
            <span class="status-name">${item.name}</span>
            <div class="status-track">
                <div class="status-fill ${item.className}" style="width:${(item.count / maxCount) * 100}%"></div>
            </div>
            <span class="status-count">${item.count}</span>
        `;
        chart.appendChild(row);
    });
}

function renderRevenueChart(mode) {
    currentRevenueMode = mode === "month" ? "month" : "week";
    const chart = document.getElementById("revenueChart");
    const total = document.getElementById("revenueTotal");
    if (!chart || !total) return;
    chart.innerHTML = "";

    const data = currentRevenueMode === "month" ? monthlyRevenue : weeklyRevenue;
    const maxValue = Math.max(1, ...data.map(item => item.value));
    let sum = 0;

    data.forEach(function (item) {
        sum += item.value;
        const column = document.createElement("div");
        column.className = "revenue-column";
        const height = item.value > 0 ? Math.max(6, (item.value / maxValue) * 125) : 4;
        const labelVal = item.value >= 1000000
            ? (item.value / 1000000).toFixed(1) + "tr"
            : (item.value > 0 ? Math.round(item.value / 1000) + "k" : "0");

        column.innerHTML = `
            <span class="revenue-value">${labelVal}</span>
            <div class="revenue-bar" style="height:${height}px"></div>
            <span class="revenue-label">${item.label}</span>
        `;
        chart.appendChild(column);
    });

    total.textContent = formatMoney(sum);
}

function renderOccupancy(vehicles, orders) {
    const activeFleet = (vehicles || []).filter(v => v.status !== "Đã xóa");
    const total = activeFleet.length;
    const rentingVehicleIds = new Set(
        (orders || [])
            .filter(o => String(o.order_status || o.status || "").trim() === "Đang thuê")
            .map(o => Number(o.vehicle_id))
    );
    const renting = activeFleet.filter(v => v.status === "Đang thuê" || rentingVehicleIds.has(Number(v.vehicle_id))).length;
    const maintenance = activeFleet.filter(v => v.status === "Bảo trì").length;
    const available = Math.max(0, total - renting - maintenance);
    const pct = total > 0 ? Math.round((renting / total) * 100) : 0;

    const valEl = document.getElementById("occupancyValue");
    if (valEl) valEl.textContent = pct + "%";

    const circleEl = document.getElementById("occupancyCircle");
    if (circleEl) {
        circleEl.style.background = `conic-gradient(#079b70 ${pct * 3.6}deg, #e5efe9 0deg)`;
    }

    const infoStrong = document.querySelectorAll(".occupancy-info strong");
    if (infoStrong.length >= 3) {
        infoStrong[0].textContent = renting + " xe";
        infoStrong[1].textContent = available + " xe";
        infoStrong[2].textContent = maintenance + " xe";
    }
}

function processOrdersForDashboard(orders) {
    const now = new Date();
    const curYear = now.getFullYear();
    const curMonth = now.getMonth();

    const dateLabelEl = document.querySelector(".date-label");
    if (dateLabelEl) dateLabelEl.textContent = "Tháng " + (curMonth + 1) + ", " + curYear;

    const demoEl = document.querySelector(".demo-label");
    if (demoEl) demoEl.textContent = "Dữ liệu từ hệ thống";

    let cPending = 0, cConfirmed = 0, cRenting = 0, cDone = 0, cCancelled = 0;
    let monthRev = 0;
    let activeDepositSum = 0;
    const weekBuckets = [0, 0, 0, 0];

    const monthLabels = [];
    const monthMap = {};
    for (let i = 4; i >= 0; i--) {
        const d = new Date(curYear, curMonth - i, 1);
        const key = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
        const lbl = "T" + (d.getMonth() + 1);
        monthLabels.push({ key, label: lbl });
        monthMap[key] = 0;
    }

    const dailyMap = {};

    (orders || []).forEach(function (o) {
        const st = String(o.order_status || o.status || "").trim();
        const isCancelled = st === "Đã hủy" || st === "Cửa hàng từ chối" || st === "Từ chối" || st === "Cancelled" || st === "Rejected";
        const isCompleted = st === "Hoàn thành" || st === "Hoàn tất" || st === "Completed";
        if (isCancelled) {
            cCancelled++;
        } else if (isCompleted) {
            cDone++;
        } else if (st === "Đang thuê") {
            cRenting++;
            activeDepositSum += Number(o.deposit_amount || 0);
        } else if (st === "Đã xác nhận" || st === "Đã duyệt") {
            cConfirmed++;
        } else {
            cPending++;
        }

        // Chỉ ghi nhận doanh thu từ các đơn đã hoàn thành (khớp với BR-09 / Doanh thu & Đối soát)
        if (!isCompleted) return;

        const dt = new Date(o.end_time || o.created_at || o.start_time || Date.now());
        if (isNaN(dt.getTime())) return;
        const amount = Number(o.total_amount || o.rental_amount || 0);

        if (dt.getFullYear() === curYear && dt.getMonth() === curMonth) {
            monthRev += amount;
            const wIdx = Math.min(3, Math.floor((dt.getDate() - 1) / 7));
            weekBuckets[wIdx] += amount;
        }

        const mKey = dt.getFullYear() + "-" + String(dt.getMonth() + 1).padStart(2, "0");
        if (Object.prototype.hasOwnProperty.call(monthMap, mKey)) {
            monthMap[mKey] += amount;
        }

        const dateKey = dt.getFullYear() + "-" + String(dt.getMonth() + 1).padStart(2, "0") + "-" + String(dt.getDate()).padStart(2, "0");
        if (!dailyMap[dateKey]) dailyMap[dateKey] = { date: dateKey, orders: 0, revenue: 0 };
        dailyMap[dateKey].orders += 1;
        dailyMap[dateKey].revenue += amount;
    });

    orderStatusData = [
        { name: "Chờ xác nhận", count: cPending, className: "pending" },
        { name: "Đã xác nhận", count: cConfirmed, className: "confirmed" },
        { name: "Đang thuê", count: cRenting, className: "renting" },
        { name: "Hoàn tất", count: cDone, className: "done" },
        { name: "Đã hủy", count: cCancelled, className: "cancelled" }
    ];

    weeklyRevenue = weekBuckets.map((val, idx) => ({ label: "Tuần " + (idx + 1), value: val }));
    monthlyRevenue = monthLabels.map(m => ({ label: m.label, value: monthMap[m.key] || 0 }));
    revenueRecords = Object.values(dailyMap).sort((a, b) => a.date.localeCompare(b.date));

    const totalOrdersEl = document.getElementById("totalOrders");
    const pendingEl = document.getElementById("pendingOrders");
    const activeEl = document.getElementById("activeOrders");
    const revEl = document.getElementById("monthlyRevenue");

    if (totalOrdersEl) totalOrdersEl.textContent = (orders || []).length;
    if (pendingEl) pendingEl.textContent = cPending;
    if (activeEl) activeEl.textContent = cRenting;
    if (revEl) {
        revEl.textContent = formatShortRevenue(monthRev);
        const revNoteEl = revEl.parentElement ? revEl.parentElement.querySelector("small") : null;
        if (revNoteEl && activeDepositSum > 0) {
            revNoteEl.textContent = "Hoàn tất · Cọc đang thuê: " + formatShortRevenue(activeDepositSum);
        }
    }

    renderStatusChart();
    renderRevenueChart(currentRevenueMode);
}

async function loadStoreDashboardFromDb() {
    const token = getDashAccessToken();
    if (!token) return;
    const headers = { "Authorization": "Bearer " + token };

    try {
        const [storeRes, ordersRes, vehiclesRes] = await Promise.all([
            fetch(DASH_API_BASE + "/stores/my-store", { headers, cache: "no-store" }).catch(() => null),
            fetch(DASH_API_BASE + "/stores/orders", { headers, cache: "no-store" }).catch(() => null),
            fetch(DASH_API_BASE + "/vehicles/my-store", { headers, cache: "no-store" }).catch(() => null)
        ]);

        if (storeRes && storeRes.ok) {
            const sJson = await storeRes.json().catch(() => null);
            const store = (sJson && sJson.data) ? sJson.data : sJson;
            if (store && store.store_name) {
                const subEl = document.querySelector(".subheading");
                if (subEl) subEl.textContent = store.store_name + " · Theo dõi đơn thuê, doanh thu và tình trạng khai thác kho xe.";
            }
        }

        let loadedOrders = [];
        if (ordersRes && ordersRes.ok) {
            const oJson = await ordersRes.json().catch(() => ({}));
            loadedOrders = (oJson && oJson.data) ? oJson.data : (Array.isArray(oJson) ? oJson : []);
            processOrdersForDashboard(loadedOrders);
        }

        if (vehiclesRes && vehiclesRes.ok) {
            const vJson = await vehiclesRes.json().catch(() => ({}));
            const vehicles = (vJson && vJson.data) ? vJson.data : (Array.isArray(vJson) ? vJson : []);
            renderOccupancy(vehicles, loadedOrders);
        }
    } catch (e) { /* no-op */ }
}

renderStatusChart();
renderRevenueChart("week");
loadStoreDashboardFromDb();

// Chuyển giữa biểu đồ doanh thu tuần và tháng
const tabButtons = document.getElementsByClassName("tab-button");
Array.from(tabButtons).forEach(function (button) {
    button.addEventListener("click", function () {
        Array.from(tabButtons).forEach(item => item.classList.remove("active"));
        button.classList.add("active");
        renderRevenueChart(button.dataset.mode);
    });
});

// FR-35: Xuất báo cáo doanh thu theo khoảng ngày đã chọn
document.getElementById("exportRevenue").addEventListener("click", function () {
    const startDate = document.getElementById("exportStart").value;
    const endDate = document.getElementById("exportEnd").value;
    const hint = document.getElementById("exportHint");

    if (!startDate || !endDate) {
        alert("Vui lòng chọn đầy đủ ngày bắt đầu và ngày kết thúc.");
        return;
    }

    if (startDate > endDate) {
        alert("Ngày bắt đầu không được lớn hơn ngày kết thúc.");
        return;
    }

    const selectedRecords = revenueRecords.filter(function (item) {
        return item.date >= startDate && item.date <= endDate;
    });

    if (selectedRecords.length === 0) {
        alert("Không có dữ liệu doanh thu trong khoảng thời gian đã chọn.");
        return;
    }

    const rows = [["Ngày", "Số đơn hoàn tất", "Doanh thu (VND)"]];
    selectedRecords.forEach(function (item) {
        rows.push([item.date, item.orders, item.revenue]);
    });

    const totalOrders = selectedRecords.reduce((sum, item) => sum + item.orders, 0);
    const totalRevenue = selectedRecords.reduce((sum, item) => sum + item.revenue, 0);
    rows.push(["TỔNG CỘNG", totalOrders, totalRevenue]);

    const csv = "\uFEFF" + rows.map(row => row.join(",")).join("\n");
    const file = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = "bao-cao-doanh-thu-cua-hang.csv";
    link.click();
    URL.revokeObjectURL(url);

    hint.textContent = "Đã tạo báo cáo gồm " + selectedRecords.length + " dòng dữ liệu. File CSV có thể mở bằng Excel.";
});



/* Liên kết giữa các giao diện đã tách */
(function () {
    var MAP = {
        "index.html": "index.html",
        "sprint-review-report.html": "sprint-review-report.html",
        "customer-account.html": "customer-account.html",
        "weekly-vehicle-schedule.html": "weekly-vehicle-schedule.html",
        "customer-homepage.html": "customer-homepage.html",
        "deposit-payment.html": "deposit-payment.html",
        "electronic-receipt.html": "electronic-receipt.html",
        "complaint-handling.html": "complaint-handling.html",
        "create-rental-order.html": "create-rental-order.html",
        "faq.html": "faq.html",
        "help-center.html": "help-center.html",
        "how-it-works.html": "how-it-works.html",
        "login-register.html": "login-register.html",
        "my-orders.html": "my-orders.html",
        "login-register.html": "login-register.html",
        "rental-policy.html": "rental-policy.html",
        "customer-review.html": "customer-review.html",
        "vehicle-detail.html": "vehicle-detail.html",
        "vehicle-search.html": "vehicle-search.html",
        "store-dashboard.html": "store-dashboard.html",
        "store-homepage.html": "store-homepage.html",
        "vehicle-inventory.html": "vehicle-inventory.html",
        "store-rental-orders.html": "store-rental-orders.html",
        "revenue.html": "revenue.html",
        "store-rental-schedule.html": "store-rental-schedule.html",
        "fleet-management.html": "fleet-management.html",
        "store-operations.html": "store-operations.html",
        "layout-navigation.html": "layout-navigation.html",
        "brand-login-register.html": "brand-login-register.html",
        "store-registration.html": "store-registration.html",
        "ui-kit.html": "ui-kit.html",
        "customer-info.html": "customer-info.html"
    };
    var ALIAS = {
    "store-homepage.html": "store-homepage.html",
    "how-it-works.html": "how-it-works.html"
};
    var PAGE = "store-homepage.html";

    function go(key, search, hash) {
        var target = MAP[key];
        if (!target) return false;
        location.href = target + (search || "") + (hash || "");
        return true;
    }

    window.addEventListener("message", function (e) {
        var m = e.data || {};
        if (m.vrp !== "nav" || !m.page) return;
        go(m.page, m.search, m.hash);
    });

    function norm(path) {
        if (!path) return "store-dashboard.html";
        if (path.slice(-1) === "/") path += "store-dashboard.html";
        return path.replace(/^\/+/, "");
    }

    function resolveKey(href) {
        var u;
        try { u = new URL(href, "https://vrp.local/" + PAGE); } catch (e) { return null; }
        if (u.host !== "vrp.local") return null;
        return norm(decodeURIComponent(u.pathname));
    }

    /* Script gốc đã xử lý hầu hết link. Đoạn này chỉ bắt mấy link trỏ tới
       tên file cũ/sai trong bản gốc mà script gốc bỏ qua. */
    document.addEventListener("click", function (e) {
        var a = e.target && e.target.closest ? e.target.closest("a") : null;
        if (!a) return;
        if (a.target && a.target !== "_self") return;
        if (a.hasAttribute("download")) return;
        var href = a.getAttribute("href") || "";
        if (!href || href.charAt(0) === "#") return;
        if (/^(mailto:|tel:|javascript:|https?:)/i.test(href)) return;
        var key = resolveKey(href);
        if (!key || MAP[key]) return;
        var alias = ALIAS[key];
        if (!alias) return;
        var u;
        try { u = new URL(href, location.href); } catch (err) { u = null; }
        e.preventDefault();
        e.stopImmediatePropagation();
        go(alias, u && u.search, u && u.hash);
    }, true);
})();

/* ---- Nút đăng xuất trong sidebar ---- */
(function () {
  var btn = document.getElementById('sidebarLogoutBtn');
  if (!btn || btn.dataset.logoutBound) return;
  btn.dataset.logoutBound = '1';
  btn.addEventListener('click', function (e) {
    e.preventDefault();
    e.stopPropagation();
    try {
      localStorage.removeItem('vrp_logged_in');
      localStorage.removeItem('vrp_role');
      document.cookie = 'vrp_logged_in=; Max-Age=0; path=/';
      document.cookie = 'vrp_role=; Max-Age=0; path=/';
    } catch (err) {}
    window.location.href = encodeURI('login-register.html');
  });
})();