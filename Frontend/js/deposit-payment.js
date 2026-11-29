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
  var PAGE = "deposit-payment.html";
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

// Dữ liệu đơn thuê & xe lấy trực tiếp từ DB qua API (không dùng cache dư thừa ở sessionStorage)
let depositAmount = 0;
let totalValue = 0;
let deliveryFeeValue = 0;
let remainingSeconds = 30 * 60;
let activeOrder = null;
let activeVehicleName = "";

function formatMoney(amount) {
    return Math.round(Number(amount) || 0).toLocaleString("vi-VN") + "đ";
}

function formatOrderDateTime(isoStr) {
    if (!isoStr) return "—";
    const d = new Date(isoStr);
    if (isNaN(d.getTime())) return String(isoStr);
    const dd = String(d.getDate()).padStart(2, "0");
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const yyyy = d.getFullYear();
    const hh = String(d.getHours()).padStart(2, "0");
    const min = String(d.getMinutes()).padStart(2, "0");
    return dd + "/" + mm + "/" + yyyy + " · " + hh + ":" + min;
}

function computeHoursBetween(startIso, endIso) {
    const s = new Date(startIso);
    const e = new Date(endIso);
    if (!isNaN(s.getTime()) && !isNaN(e.getTime()) && e > s) {
        return Math.max(1, Math.ceil((e - s) / 3600000));
    }
    return 1;
}

function applyOrderToUI(order, vehicleDetail) {
    if (!order) return;
    activeOrder = order;
    try {
        if (order.order_id) sessionStorage.setItem("vrpActiveOrderId", String(order.order_id));
    } catch (e) {}

    const vObj = (vehicleDetail && vehicleDetail.vehicle) ? vehicleDetail.vehicle : vehicleDetail;
    const storeObj = vehicleDetail && vehicleDetail.store;
    const ratingObj = vehicleDetail && vehicleDetail.rating;

    if (vObj) {
        activeVehicleName = [vObj.brand, vObj.model].filter(Boolean).join(" ").trim();
        const h3 = document.querySelector(".vehicle-details h3");
        if (h3 && activeVehicleName) h3.textContent = activeVehicleName;
        const cat = document.querySelector(".vehicle-category");
        if (cat && vObj.type) cat.textContent = vObj.type;
        const img = document.getElementById("vehicleImage") || document.querySelector(".vehicle-summary img");
        const imgUrl = (vObj.images && vObj.images[0] && (vObj.images[0].img_url || vObj.images[0])) || vObj.image_url;
        if (img && imgUrl) img.src = imgUrl;
    }
    if (ratingObj) {
        const rv = document.getElementById("vehicleRatingValue");
        const rc = document.getElementById("vehicleTripCount");
        if (rv) rv.textContent = Number(ratingObj.average_rating || 0).toFixed(1).replace(/\.0$/, "");
        if (rc) rc.textContent = "(" + (ratingObj.total_reviews || 0) + " đánh giá)";
    }
    if (storeObj) {
        const loc = document.getElementById("vehicleLocation");
        if (loc) {
            const place = storeObj.city || storeObj.address || storeObj.store_name || "";
            loc.innerHTML = '<i class="fa-solid fa-location-dot"></i> ' + place;
        }
    }

    const startDisplay = formatOrderDateTime(order.start_time);
    const endDisplay = formatOrderDateTime(order.end_time);
    const orderHours = computeHoursBetween(order.start_time, order.end_time);

    const infoStrongs = document.querySelectorAll(".booking-info-grid .info-item strong");
    if (infoStrongs.length >= 4) {
        infoStrongs[0].textContent = startDisplay;
        infoStrongs[1].textContent = endDisplay;
        infoStrongs[2].textContent = orderHours + " giờ";
        infoStrongs[3].textContent = (order.delivery_method || "Nhận tại cửa hàng") +
            (order.delivery_address ? " · " + order.delivery_address : "");
    }

    const rentalTotalValue = Number(order.rental_amount || 0);
    deliveryFeeValue = Number(order.delivery_fee || 0);
    totalValue = Number(order.total_amount || 0);
    depositAmount = Number(order.deposit_amount || 0);
    const remainingValue = Number(order.remaining_amount != null ? order.remaining_amount : Math.max(0, totalValue - depositAmount));

    const durLabelEl = document.getElementById("rentalDurationLabel") || document.querySelector(".cost-panel .cost-row span");
    if (durLabelEl) durLabelEl.textContent = "Tiền thuê xe (" + orderHours + " giờ)";
    const durTextEl = document.getElementById("rentalDurationText");
    if (durTextEl) durTextEl.textContent = orderHours + " giờ";

    document.getElementById("rentalTotal").textContent = formatMoney(rentalTotalValue);
    document.getElementById("deliveryFee").textContent = formatMoney(deliveryFeeValue);
    document.getElementById("depositAmount").textContent = formatMoney(depositAmount);
    document.getElementById("remainingAmount").textContent = formatMoney(remainingValue);
    document.getElementById("totalAmount").textContent = formatMoney(totalValue);
    document.getElementById("payAmount").textContent = formatMoney(depositAmount);
    window.__vrpDepositAmount = depositAmount;
    window.__vrpTotalValue = totalValue;
    window.__vrpScheduleLabel = startDisplay + " → " + endDisplay;
}

async function loadOrderFromDatabase() {
    const params = new URLSearchParams(window.location.search || "");
    let orderId = params.get("order_id");
    if (!orderId) {
        try { orderId = sessionStorage.getItem("vrpActiveOrderId"); } catch (e) {}
    }
    const tokenMatch = document.cookie.match(/(?:^|;\s*)access_token=([^;]+)/);
    const accessToken = tokenMatch ? decodeURIComponent(tokenMatch[1]) : "";
    const apiBase = (window.VRP_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "");

    if (!orderId || !accessToken) return;

    try {
        const res = await fetch(apiBase + "/orders/" + encodeURIComponent(orderId), {
            headers: { "Authorization": "Bearer " + accessToken }
        });
        if (!res.ok) return;
        const json = await res.json().catch(() => ({}));
        const order = (json && json.data) ? json.data : json;
        if (!order || !order.order_id) return;

        let vehicleDetail = null;
        if (order.vehicle_id) {
            try {
                const vRes = await fetch(apiBase + "/vehicles/" + encodeURIComponent(order.vehicle_id));
                if (vRes.ok) {
                    const vJson = await vRes.json().catch(() => ({}));
                    vehicleDetail = (vJson && vJson.data) ? vJson.data : vJson;
                }
            } catch (e) {}
        }
        applyOrderToUI(order, vehicleDetail);
    } catch (e) {}
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", loadOrderFromDatabase);
} else {
    loadOrderFromDatabase();
}

const countdown = document.getElementById("countdown");
const payButton = document.getElementById("payButton");
const successButton = document.getElementById("successButton");
const failButton = document.getElementById("failButton");
const resultOverlay = document.getElementById("resultOverlay");
const resultIcon = document.getElementById("resultIcon");
const resultTitle = document.getElementById("resultTitle");
const resultMessage = document.getElementById("resultMessage");
const resultLabel = document.getElementById("resultLabel");
const receiptStatus = document.getElementById("receiptStatus");
const receiptAmount = document.getElementById("receiptAmount");
const receiptOrderCode = document.getElementById("receiptOrderCode");
const modalMainButton = document.getElementById("modalMainButton");
const viewReceiptButton = document.getElementById("viewReceiptButton");
const successActions = document.getElementById("successActions");
const retryButton = document.getElementById("retryButton");
const receiptNote = document.getElementById("receiptNote");

function formatTime(seconds) {
    const minutes = Math.floor(seconds / 60);
    const remain = seconds % 60;

    return String(minutes).padStart(2, "0") + ":" + String(remain).padStart(2, "0");
}

// Mô phỏng thời gian giữ chỗ 30 phút theo FR-17
const timer = setInterval(function () {
    if (remainingSeconds > 0) {
        remainingSeconds--;
        countdown.textContent = formatTime(remainingSeconds);
    } else {
        countdown.textContent = "00:00";
        countdown.parentElement.style.color = "#c2413b";
        clearInterval(timer);
    }
}, 1000);

// Dữ liệu giao dịch
let orderCode = "";
let transactionCode = "";

let transactionStatus = "";
let transactionDate = "";
let transactionMethod = "PayOS (VietQR)";

function openResult(status) {
    resultOverlay.classList.add("show");
    transactionStatus = status;

    successActions.style.display = "none";
    retryButton.classList.remove("show");
    receiptAmount.textContent = "0đ";

    if (status === "success") {
        orderCode = "VRP-" + Date.now();
        transactionCode = "TXN-" + Date.now();
        resultIcon.classList.remove("failed");
        resultIcon.innerHTML = '<i class="fa-solid fa-check"></i>';

        resultTitle.textContent = "Thanh toán thành công!";
        resultMessage.textContent = "VRP-Go đã ghi nhận khoản tiền cọc của bạn.";
        resultLabel.textContent = "GIAO DỊCH THÀNH CÔNG";

        receiptStatus.textContent = "Đã thanh toán cọc";
        receiptAmount.textContent = formatMoney(window.__vrpDepositAmount || depositAmount);
        receiptOrderCode.textContent = orderCode;

        const now = new Date();

        transactionDate = now.toLocaleDateString("vi-VN") + " · " +
            now.toLocaleTimeString("vi-VN", {
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit"
            });


        successActions.style.display = "flex";
        receiptNote.textContent = "Giao dịch đã thành công. Bạn có thể xem và in biên nhận điện tử.";
        var sum = document.getElementById('receiptSummary');
        var label = window.__vrpScheduleLabel || '';
        if (sum && label) {
            var row = sum.querySelector('[data-vrp-schedule]');
            if (!row) {
                row = document.createElement('div');
                row.setAttribute('data-vrp-schedule','1');
                row.innerHTML = '<span>Lịch tuần đã chọn</span><strong></strong>';
                sum.appendChild(row);
            }
            row.querySelector('strong').textContent = label;
        }
    } else if (status === "pending") {
        resultIcon.classList.remove("failed");
        resultIcon.innerHTML = '<i class="fa-solid fa-clock"></i>';

        resultTitle.textContent = "Giao dịch đang xử lý";
        resultMessage.textContent = "Chúng tôi chưa nhận được kết quả cuối cùng. Vui lòng kiểm tra lại sau.";
        resultLabel.textContent = "ĐANG CHỜ KẾT QUẢ";

        receiptStatus.textContent = "Đang xử lý";
        receiptNote.textContent = "Chưa thể tạo biên nhận khi giao dịch chưa có kết quả cuối cùng.";
    } else {
        resultIcon.classList.add("failed");
        resultIcon.innerHTML = '<i class="fa-solid fa-xmark"></i>';

        resultTitle.textContent = "Thanh toán thất bại";
        resultMessage.textContent = "Giao dịch không được ghi nhận. Bạn có thể thử thanh toán lại.";
        resultLabel.textContent = "GIAO DỊCH THẤT BẠI";

        receiptStatus.textContent = "Thất bại";
        receiptNote.textContent = "Giao dịch thất bại không làm mất thời gian giữ chỗ còn lại theo FR-23.";

        retryButton.classList.add("show");
    }
}

// Thanh toán tiền cọc qua PayOS (hiển thị mã QR, tải ảnh QR, chỉ hoàn tất đặt chỗ khi PayOS xác nhận PAID)
const payosQrOverlay = document.getElementById("payosQrOverlay");
const payosQrClose = document.getElementById("payosQrClose");
const payosQrImg = document.getElementById("payosQrImg");
const payosQrAmount = document.getElementById("payosQrAmount");
const payosQrDesc = document.getElementById("payosQrDesc");
const payosQrAccount = document.getElementById("payosQrAccount");
const payosQrStatusText = document.getElementById("payosQrStatusText");
const downloadQrBtn = document.getElementById("downloadQrBtn");
const checkPayosBtn = document.getElementById("checkPayosBtn");
const openPayosCheckoutBtn = document.getElementById("openPayosCheckoutBtn");
const simulatePayosPaidBtn = document.getElementById("simulatePayosPaidBtn");

let payosPollTimer = null;
let activePayosSession = null;
let activeQrDataUrl = "";

function getAccessToken() {
    var tokenMatch = document.cookie.match(/(?:^|;\s*)access_token=([^;]+)/);
    return tokenMatch ? decodeURIComponent(tokenMatch[1]) : "";
}

function getApiBase() {
    return (window.VRP_API_BASE || "http://127.0.0.1:8000").replace(/\/+$/, "");
}

function stopPayosPolling() {
    if (payosPollTimer) {
        clearInterval(payosPollTimer);
        payosPollTimer = null;
    }
}

function closePayosQrModal() {
    stopPayosPolling();
    if (payosQrOverlay) {
        payosQrOverlay.classList.remove("show");
        payosQrOverlay.setAttribute("aria-hidden", "true");
    }
}

async function generateQrImageSrc(qrString) {
    if (!qrString) return "";
    if (window.QRCode && typeof window.QRCode.toDataURL === "function") {
        try {
            return await window.QRCode.toDataURL(qrString, {
                width: 320,
                margin: 2,
                color: { dark: "#0f241c", light: "#ffffff" }
            });
        } catch (err) {
            // Fallback to external QR renderer below
        }
    }
    return "https://api.qrserver.com/v1/create-qr-code/?size=320x320&data=" + encodeURIComponent(qrString);
}

function finalizePaidOrder(orderData, txnCode) {
    closePayosQrModal();
    var paidDeposit = Number(
        orderData && orderData.deposit_amount != null
            ? orderData.deposit_amount
            : (window.__vrpDepositAmount || depositAmount)
    );
    window.__vrpDepositAmount = paidDeposit;
    depositAmount = paidDeposit;
    if (activeOrder) {
        activeOrder.order_status = (orderData && orderData.order_status) || "Đang thuê";
        activeOrder.transaction_code = txnCode || (orderData && orderData.transaction_code) || "";
    }

    openResult("success");
    var oid = (orderData && orderData.order_id) || (activeOrder && activeOrder.order_id) || "";
    orderCode = oid ? ("VRP-" + String(oid).padStart(6, "0")) : orderCode;
    if (txnCode || (orderData && orderData.transaction_code)) {
        transactionCode = txnCode || orderData.transaction_code;
    }
    receiptOrderCode.textContent = orderCode;
    receiptAmount.textContent = formatMoney(paidDeposit);
}

async function pollPayosOrderStatus(orderId, payosOrderCode, isManual) {
    var accessToken = getAccessToken();
    if (!accessToken || !orderId || !payosOrderCode) return;

    if (isManual && checkPayosBtn) {
        checkPayosBtn.disabled = true;
        checkPayosBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang kiểm tra...';
    }
    try {
        var res = await fetch(
            getApiBase() + "/orders/" + orderId + "/payos/status?order_code=" + encodeURIComponent(payosOrderCode),
            {
                method: "GET",
                headers: { "Authorization": "Bearer " + accessToken }
            }
        );
        var json = await res.json().catch(function () { return {}; });
        if (!res.ok) {
            if (isManual && payosQrStatusText) {
                payosQrStatusText.textContent = json.detail || "Chưa thể kiểm tra trạng thái thanh toán.";
            }
            return;
        }
        var data = (json && json.data) ? json.data : json;
        if (data && data.paid === true) {
            finalizePaidOrder(data.order || activeOrder, data.transaction_code);
            return;
        }
        var payosState = String((data && data.payos_status) || "PENDING").toUpperCase();
        if (payosState === "CANCELLED" || payosState === "EXPIRED") {
            closePayosQrModal();
            openResult("failed");
            resultMessage.textContent = "Giao dịch PayOS đã bị hủy hoặc hết hạn. Đơn thuê vẫn đang chờ thanh toán.";
            return;
        }
        if (payosQrStatusText) {
            payosQrStatusText.textContent = isManual
                ? "Chưa nhận được tiền từ PayOS. Vui lòng hoàn tất chuyển khoản trên ứng dụng ngân hàng."
                : "Đang chờ xác nhận thanh toán từ PayOS...";
        }
    } catch (err) {
        if (isManual && payosQrStatusText) {
            payosQrStatusText.textContent = "Lỗi kết nối khi kiểm tra PayOS. Hệ thống vẫn tiếp tục theo dõi.";
        }
    } finally {
        if (isManual && checkPayosBtn) {
            checkPayosBtn.disabled = false;
            checkPayosBtn.innerHTML = '<i class="fa-solid fa-rotate"></i> Kiểm tra ngay';
        }
    }
}

async function openPayosQrModal(payosData) {
    activePayosSession = payosData;
    activeQrDataUrl = await generateQrImageSrc(payosData.qr_code);

    if (payosQrImg) payosQrImg.src = activeQrDataUrl;
    if (payosQrAmount) payosQrAmount.textContent = formatMoney(payosData.amount || depositAmount);
    if (payosQrDesc) payosQrDesc.textContent = payosData.description || ("COC DON " + payosData.order_id);
    if (payosQrAccount) {
        var accParts = [];
        if (payosData.account_number) accParts.push(payosData.account_number);
        if (payosData.account_name) accParts.push(payosData.account_name);
        payosQrAccount.textContent = accParts.length ? accParts.join(" · ") : "PayOS VietQR";
    }
    if (openPayosCheckoutBtn) {
        if (payosData.checkout_url) {
            openPayosCheckoutBtn.href = payosData.checkout_url;
            openPayosCheckoutBtn.style.display = "inline-flex";
        } else {
            openPayosCheckoutBtn.style.display = "none";
        }
    }
    if (payosQrStatusText) {
        payosQrStatusText.textContent = "Đang chờ xác nhận thanh toán từ PayOS...";
    }
    if (payosQrOverlay) {
        payosQrOverlay.classList.add("show");
        payosQrOverlay.setAttribute("aria-hidden", "false");
    }

    stopPayosPolling();
    payosPollTimer = setInterval(function () {
        if (activePayosSession) {
            pollPayosOrderStatus(activePayosSession.order_id, activePayosSession.payos_order_code, false);
        }
    }, 3000);
}

if (downloadQrBtn) {
    downloadQrBtn.addEventListener("click", async function () {
        var imgSrc = activeQrDataUrl || (payosQrImg && payosQrImg.src) || "";
        if (!imgSrc) return;
        var fileName = "QR-Dat-Coc-VRP-" + ((activePayosSession && activePayosSession.order_id) || "order") + ".png";
        try {
            if (imgSrc.indexOf("data:image/") === 0) {
                var a = document.createElement("a");
                a.href = imgSrc;
                a.download = fileName;
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                return;
            }
            var resp = await fetch(imgSrc);
            var blob = await resp.blob();
            var blobUrl = URL.createObjectURL(blob);
            var link = document.createElement("a");
            link.href = blobUrl;
            link.download = fileName;
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link);
            setTimeout(function () { URL.revokeObjectURL(blobUrl); }, 1000);
        } catch (err) {
            window.open(imgSrc, "_blank", "noopener");
        }
    });
}

if (checkPayosBtn) {
    checkPayosBtn.addEventListener("click", function () {
        if (activePayosSession) {
            pollPayosOrderStatus(activePayosSession.order_id, activePayosSession.payos_order_code, true);
        }
    });
}

if (payosQrClose) {
    payosQrClose.addEventListener("click", closePayosQrModal);
}
if (payosQrOverlay) {
    payosQrOverlay.addEventListener("click", function (event) {
        if (event.target === payosQrOverlay) {
            closePayosQrModal();
        }
    });
}

// Xử lý khi người dùng quay lại từ trang checkout PayOS
(function handlePayosReturnRedirect() {
    try {
        var params = new URLSearchParams(window.location.search);
        var payosFlag = params.get("payos");
        var orderIdParam = params.get("order_id") || (activeOrder && activeOrder.order_id);
        var payosCodeParam = params.get("orderCode");
        if (!payosFlag || !orderIdParam) return;
        if (payosFlag === "cancel") {
            openResult("failed");
            resultMessage.textContent = "Bạn đã hủy thanh toán trên PayOS. Đơn thuê vẫn đang ở trạng thái Chờ thanh toán.";
            return;
        }
        if (payosFlag === "success" && payosCodeParam) {
            pollPayosOrderStatus(orderIdParam, payosCodeParam, true);
        }
    } catch (e) {}
})();

// Nút thanh toán chính: tạo mã QR PayOS để khách quét, chỉ hoàn tất đặt chỗ khi PayOS xác nhận PAID
payButton.addEventListener("click", async function () {
    var label = window.__vrpScheduleLabel || '';
    if (!label && !(activeOrder && activeOrder.order_id)) {
        openResult("failed");
        resultTitle.textContent = "Chưa có lịch thuê";
        resultMessage.textContent = "Bạn cần chọn lịch thuê trước khi thanh toán đặt cọc.";
        resultLabel.textContent = "THIẾU THÔNG TIN";
        receiptStatus.textContent = "Chưa xác nhận";
        receiptNote.textContent = "Vui lòng quay lại trang Thuê xe / Lịch tuần để chọn khung giờ.";
        return;
    }

    var accessToken = getAccessToken();
    var apiBase = getApiBase();

    payButton.disabled = true;
    payButton.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang tạo mã QR PayOS...';

    try {
        if (activeOrder && activeOrder.order_id && accessToken) {
            var currentPageUrl = window.location.origin + window.location.pathname;
            var res = await fetch(apiBase + "/orders/" + activeOrder.order_id + "/payos/create", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + accessToken
                },
                body: JSON.stringify({
                    return_url: currentPageUrl + "?payos=success&order_id=" + activeOrder.order_id,
                    cancel_url: currentPageUrl + "?payos=cancel&order_id=" + activeOrder.order_id
                })
            });
            var json = await res.json().catch(function () { return {}; });
            if (!res.ok) {
                throw new Error(json.detail || json.error || "Không thể tạo mã thanh toán PayOS.");
            }
            var payosData = (json && json.data) ? json.data : json;
            if (payosData && payosData.already_paid) {
                finalizePaidOrder(payosData, payosData.transaction_code);
                return;
            }
            await openPayosQrModal(payosData);
            return;
        }
        throw new Error("Đơn thuê chưa được lưu trên máy chủ hoặc phiên đăng nhập đã hết hạn. Vui lòng tạo lại đơn thuê.");
    } catch (err) {
        openResult("failed");
        resultMessage.textContent = err.message || "Không thể khởi tạo thanh toán PayOS. Bạn có thể thử lại.";
    } finally {
        payButton.disabled = false;
        var depFinal = window.__vrpDepositAmount || depositAmount;
        payButton.innerHTML = '<i class="fa-solid fa-lock"></i> Thanh toán ' + formatMoney(depFinal);
    }
});

async function simulateDepositPaymentSuccess(triggerBtn) {
    var orderId = (activePayosSession && activePayosSession.order_id) || (activeOrder && activeOrder.order_id);
    var accessToken = getAccessToken();

    if (!orderId || !accessToken) {
        closePayosQrModal();
        openResult("success");
        return;
    }

    var prevHtml = triggerBtn ? triggerBtn.innerHTML : "";
    if (triggerBtn) {
        triggerBtn.disabled = true;
        triggerBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Đang ghi nhận giao dịch test...';
    }
    try {
        var res = await fetch(getApiBase() + "/orders/" + orderId + "/pay-deposit", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + accessToken
            },
            body: JSON.stringify({ payment_method: "Chuyển khoản ngân hàng" })
        });
        var json = await res.json().catch(function () { return {}; });
        if (!res.ok) {
            throw new Error(json.detail || json.error || "Không thể ghi nhận thanh toán test.");
        }
        var paidData = (json && json.data) ? json.data : json;
        finalizePaidOrder(paidData, paidData.transaction_code);
    } catch (err) {
        closePayosQrModal();
        openResult("failed");
        resultMessage.textContent = err.message || "Không thể ghi nhận giao dịch test.";
    } finally {
        if (triggerBtn) {
            triggerBtn.disabled = false;
            triggerBtn.innerHTML = prevHtml;
        }
    }
}

if (simulatePayosPaidBtn) {
    simulatePayosPaidBtn.addEventListener("click", function () {
        simulateDepositPaymentSuccess(simulatePayosPaidBtn);
    });
}

// Giả lập thanh toán thành công (ghi nhận vào DB nếu đã có đơn thuê)
successButton.addEventListener("click", function () {
    simulateDepositPaymentSuccess(successButton);
});

// Giả lập thanh toán thất bại
failButton.addEventListener("click", function () {
    openResult("failed");
});

// Thử thanh toán lại
retryButton.addEventListener("click", function () {
    resultOverlay.classList.remove("show");
    payButton.focus();
});

// Nút xem biên nhận
viewReceiptButton.addEventListener("click", function () {
    if (transactionStatus !== "success") {
        return;
    }

    sessionStorage.setItem("receiptData", JSON.stringify({
        orderCode: orderCode,
        transactionCode: transactionCode,
        amount: totalValue,
        depositAmount: depositAmount,
        vehicleName: activeVehicleName || "Chưa xác định",
        date: transactionDate,
        method: transactionMethod,
        type: "Thanh toán tiền cọc",
        status: "Thành công"
    }));

    if (window.__vrpGo) { window.__vrpGo("electronic-receipt.html"); } else { window.location.href = "electronic-receipt.html"; }
});

// Nút xem đơn thuê của tôi
modalMainButton.addEventListener("click", function () {
    if (transactionStatus !== "success") {
        return;
    }

    sessionStorage.setItem("openMyOrders", "true");
    if (window.__vrpGo) { window.__vrpGo("customer-account.html"); } else { window.location.href = "customer-account.html"; }
});

// Đóng popup bằng nút X
document.getElementById("modalClose").addEventListener("click", function () {
    resultOverlay.classList.remove("show");
});

// Đóng popup khi bấm ra ngoài
resultOverlay.addEventListener("click", function (event) {
    if (event.target === resultOverlay) {
        resultOverlay.classList.remove("show");
    }
});

// Menu 3 gạch trên điện thoại
const hamburgerBtn = document.getElementById("hamburgerBtn");
const navPopup = document.getElementById("navPopup");
const navPopupOverlay = document.getElementById("navPopupOverlay");
const popupCloseBtn = document.getElementById("popupCloseBtn");

function openNavPopup() {
    navPopup.classList.add("show");
    navPopupOverlay.classList.add("show");
    document.body.style.overflow = "hidden";
}

function closeNavPopup() {
    navPopup.classList.remove("show");
    navPopupOverlay.classList.remove("show");
    document.body.style.overflow = "";
}

hamburgerBtn.addEventListener("click", openNavPopup);
popupCloseBtn.addEventListener("click", closeNavPopup);
navPopupOverlay.addEventListener("click", closeNavPopup);

// Đóng popup bằng phím Escape
document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") {
        closeNavPopup();
        closePayosQrModal();
        resultOverlay.classList.remove("show");
    }
});

// (Đã gỡ bỏ hàm applySchedule() giả lập — dữ liệu được tải trực tiếp từ DB qua loadOrderFromDatabase)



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
    var PAGE = "deposit-payment.html";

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
