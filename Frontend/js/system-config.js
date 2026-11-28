/* =========================================================
   VRP-Go - FR-37 Form cấu hình tham số hệ thống (trang độc lập)
   Không điều hướng tới trang nào khác. Lưu tạm bằng localStorage.
   ========================================================= */
(function () {
    'use strict';

    var STORAGE_KEY = 'vrp_system_config_v1';
    var $ = function (id) { return document.getElementById(id); };

    var DEFAULTS = {
        sysName: 'VRP-Go',
        storeName: 'Cửa hàng Minh Thư',
        contactEmail: 'support@vrpgo.vn',
        hotline: '1900 1234',
        timezone: 'Asia/Ho_Chi_Minh',
        language: 'vi',
        depositPercent: 30,
        holdMinutes: 30,
        minDeposit: 200000,
        maxDeposit: 1000000,
        maxRentalDays: 30,
        deliveryFee: 30000,
        lateFeePerDay: 50000,
        allowMultiVehicle: true,
        requireDeposit: true,
        freeCancelHours: 24,
        halfRefundHours: 6,
        autoRefund: true,
        notifyCancel: true,
        sessionTimeout: 30,
        maxLoginAttempts: 5,
        minPasswordLength: 8,
        ipWhitelist: '',
        requireEmailVerify: true,
        enable2fa: false,
        fromEmail: 'noreply@vrpgo.vn',
        reminderHours: 24,
        notifyEmail: true,
        notifySms: false,
        notifyZalo: false,
        reminderBeforePickup: true,
        defaultGateway: 'local',
        vatPercent: 10,
        invoicePrefix: 'VRP',
        allowCod: true,
        vatEnabled: true,
        eInvoice: true,
        maxUploadMb: 2,
        logLevel: 'info',
        maintenanceMessage: 'Hệ thống đang bảo trì, vui lòng thử lại sau 30 phút.',
        maintenanceMode: false,
        autoBackup: true
    };

    var FIELDS = Object.keys(DEFAULTS);
    var savedFields = {};
    var savedTime = '';

    function isCheckbox(id) { return typeof DEFAULTS[id] === 'boolean'; }
    function isNumber(id) { return typeof DEFAULTS[id] === 'number'; }

    function load() {
        var result = {};
        FIELDS.forEach(function (id) { result[id] = DEFAULTS[id]; });
        try {
            var raw = localStorage.getItem(STORAGE_KEY);
            if (!raw) return result;
            var parsed = JSON.parse(raw);
            FIELDS.forEach(function (id) {
                if (typeof parsed[id] === typeof DEFAULTS[id]) result[id] = parsed[id];
            });
            savedTime = typeof parsed.savedAt === 'string' ? parsed.savedAt : '';
        } catch (e) { /* localStorage có thể bị chặn ở file:// */ }
        return result;
    }

    function collect() {
        var out = {};
        FIELDS.forEach(function (id) {
            var el = $(id);
            if (!el) return;
            out[id] = isCheckbox(id) ? el.checked : (isNumber(id) ? Number(el.value) : el.value);
        });
        return out;
    }

    function setForm(cfg) {
        FIELDS.forEach(function (id) {
            var el = $(id);
            if (!el) return;
            if (isCheckbox(id)) el.checked = !!cfg[id];
            else el.value = cfg[id];
        });
    }

    function formatNow() {
        var d = new Date();
        var p = function (n) { return String(n).padStart(2, '0'); };
        return p(d.getHours()) + ':' + p(d.getMinutes()) + ' ' + p(d.getDate()) + '/' + p(d.getMonth() + 1);
    }

    function toast(message) {
        var el = document.createElement('div');
        el.className = 'cfg-toast';
        el.textContent = message;
        document.body.appendChild(el);
        requestAnimationFrame(function () { el.classList.add('show'); });
        setTimeout(function () {
            el.classList.remove('show');
            setTimeout(function () { el.remove(); }, 300);
        }, 2600);
    }

    function notify(title, text, icon) {
        if (window.Swal) {
            window.Swal.fire({ title: title, text: text, icon: icon, confirmButtonColor: '#079b70' });
        } else {
            toast(title + (text ? ' — ' + text : ''));
        }
    }

    function fieldValue(id) {
        var el = $(id);
        return isCheckbox(id) ? el.checked : (el.value || '').trim();
    }

    /* ---------------- VALIDATE ---------------- */
    var RULES = {
        sysName: function (v) { return !v ? 'Vui lòng nhập tên hệ thống.' : ''; },
        storeName: function (v) { return !v ? 'Vui lòng nhập tên cửa hàng.' : ''; },
        contactEmail: function (v) { return !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v) ? 'Email liên hệ không hợp lệ.' : ''; },
        hotline: function (v) { return !v ? 'Vui lòng nhập hotline.' : ''; },
        depositPercent: function (v) { return (v < 0 || v > 100 || isNaN(v)) ? 'Tỷ lệ cọc phải từ 0 đến 100.' : ''; },
        holdMinutes: function (v) { return (v < 1 || v > 1440 || isNaN(v)) ? 'Thời gian giữ xe phải từ 1 đến 1440 phút.' : ''; },
        minDeposit: function (v) { return (v < 0 || isNaN(v)) ? 'Tiền cọc tối thiểu không được âm.' : ''; },
        maxDeposit: function (v) {
            if (v < 0 || isNaN(v)) return 'Tiền cọc tối đa không được âm.';
            if (Number(v) < Number(fieldValue('minDeposit'))) return 'Tiền cọc tối đa phải lớn hơn hoặc bằng tối thiểu.';
            return '';
        },
        maxRentalDays: function (v) { return (v < 1 || v > 365 || isNaN(v)) ? 'Số ngày thuê tối đa phải từ 1 đến 365.' : ''; },
        deliveryFee: function (v) { return (v < 0 || isNaN(v)) ? 'Phí giao xe không được âm.' : ''; },
        lateFeePerDay: function (v) { return (v < 0 || isNaN(v)) ? 'Phí trả trễ không được âm.' : ''; },
        freeCancelHours: function (v) { return (v < 0 || v > 720 || isNaN(v)) ? 'Mốc hủy miễn phí phải từ 0 đến 720 giờ.' : ''; },
        halfRefundHours: function (v) {
            if (v < 0 || v > 720 || isNaN(v)) return 'Mốc hoàn 50% phải từ 0 đến 720 giờ.';
            if (Number(v) >= Number(fieldValue('freeCancelHours'))) return 'Mốc hoàn 50% phải nhỏ hơn mốc hủy miễn phí.';
            return '';
        },
        sessionTimeout: function (v) { return (v < 1 || v > 480 || isNaN(v)) ? 'Phiên đăng nhập phải từ 1 đến 480 phút.' : ''; },
        maxLoginAttempts: function (v) { return (v < 1 || v > 20 || isNaN(v)) ? 'Số lần đăng nhập sai phải từ 1 đến 20.' : ''; },
        minPasswordLength: function (v) { return (v < 6 || v > 64 || isNaN(v)) ? 'Độ dài mật khẩu phải từ 6 đến 64 ký tự.' : ''; },
        fromEmail: function (v) { return !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v) ? 'Email gửi thông báo không hợp lệ.' : ''; },
        reminderHours: function (v) { return (v < 1 || v > 168 || isNaN(v)) ? 'Thời gian nhắc trước phải từ 1 đến 168 giờ.' : ''; },
        vatPercent: function (v) { return (v < 0 || v > 100 || isNaN(v)) ? 'Thuế VAT phải từ 0 đến 100.' : ''; },
        invoicePrefix: function (v) { return !v ? 'Vui lòng nhập tiền tố hóa đơn.' : ''; },
        maxUploadMb: function (v) { return (v < 1 || v > 50 || isNaN(v)) ? 'Giới hạn tải ảnh phải từ 1 đến 50 MB.' : ''; }
    };

    function validate() {
        var firstInvalid = null;
        FIELDS.forEach(function (id) { $(id).closest('.cfg-field').classList.remove('invalid'); });
        Object.keys(RULES).forEach(function (id) {
            var msg = RULES[id](fieldValue(id));
            if (!msg) return;
            var field = $(id).closest('.cfg-field');
            field.classList.add('invalid');
            var err = field.querySelector('.cfg-error');
            if (err) err.textContent = msg;
            if (!firstInvalid) firstInvalid = $(id);
        });
        if (firstInvalid) {
            firstInvalid.scrollIntoView({ behavior: 'smooth', block: 'center' });
            firstInvalid.focus({ preventScroll: true });
            notify('Cấu hình chưa hợp lệ', 'Vui lòng kiểm tra các trường được đánh dấu đỏ.', 'warning');
            return false;
        }
        return true;
    }

    /* ---------------- LƯU / THAY ĐỔI ---------------- */
    function applyDirty() {
        var dirty = JSON.stringify(collect()) !== JSON.stringify(savedFields);
        var badge = $('saveState');
        badge.classList.toggle('unsaved', dirty);
        badge.classList.toggle('saved', !dirty);
        $('saveStateText').textContent = dirty ? 'Chưa lưu thay đổi' : (savedTime ? 'Đã lưu lúc ' + savedTime : 'Đã lưu cấu hình');
        $('cfgChangeInfo').textContent = dirty ? 'Có thay đổi chưa được lưu' : 'Chưa có thay đổi';
        $('cfgChangeInfo').parentNode.classList.toggle('dirty', dirty);
        $('saveBtn').disabled = !dirty;
    }

    function saveConfig() {
        if (!validate()) return;
        var cfg = collect();
        var savedAt = formatNow();
        cfg.savedAt = savedAt;
        try { localStorage.setItem(STORAGE_KEY, JSON.stringify(cfg)); } catch (e) { /* bỏ qua */ }
        savedFields = JSON.parse(JSON.stringify(cfg));
        delete savedFields.savedAt;
        savedTime = savedAt;
        applyDirty();
        notify('Đã lưu cấu hình', 'Các tham số mới đã được lưu trên trình duyệt.', 'success');
    }

    function resetConfig() {
        function doReset() {
            setForm(DEFAULTS);
            FIELDS.forEach(function (id) { $(id).closest('.cfg-field').classList.remove('invalid'); });
            applyDirty();
            toast('Đã khôi phục giá trị mặc định. Nhấn Lưu cấu hình để áp dụng.');
        }
        if (window.Swal) {
            window.Swal.fire({
                title: 'Khôi phục mặc định?',
                text: 'Mọi thay đổi chưa lưu sẽ bị ghi đè.',
                icon: 'warning',
                showCancelButton: true,
                confirmButtonText: 'Khôi phục',
                cancelButtonText: 'Hủy',
                confirmButtonColor: '#079b70'
            }).then(function (r) { if (r.isConfirmed) doReset(); });
        } else if (window.confirm('Khôi phục tất cả tham số về mặc định?')) {
            doReset();
        }
    }

    function exportConfig() {
        var data = collect();
        data.savedAt = savedTime || formatNow();
        var blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = 'vrp-system-config.json';
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        toast('Đã xuất file cấu hình JSON.');
    }

    function initSections() {
        var buttons = Array.prototype.slice.call(document.querySelectorAll('.cfg-section-btn'));
        buttons.forEach(function (btn) {
            btn.addEventListener('click', function () {
                var target = $(btn.dataset.target);
                if (!target) return;
                buttons.forEach(function (b) { b.classList.remove('active'); });
                btn.classList.add('active');
                target.scrollIntoView({ behavior: 'smooth', block: 'start' });
            });
        });
        if (!('IntersectionObserver' in window)) return;
        var observer = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (!entry.isIntersecting) return;
                buttons.forEach(function (b) { b.classList.toggle('active', b.dataset.target === entry.target.id); });
            });
        }, { rootMargin: '-100px 0px -65% 0px', threshold: 0 });
        buttons.forEach(function (b) { var el = $(b.dataset.target); if (el) observer.observe(el); });
    }

    document.addEventListener('DOMContentLoaded', function () {
        var loaded = load();
        savedFields = {};
        FIELDS.forEach(function (id) { savedFields[id] = loaded[id]; });
        setForm(loaded);

        var form = $('systemConfigForm');
        form.addEventListener('input', applyDirty);
        form.addEventListener('change', applyDirty);
        form.addEventListener('submit', function (e) { e.preventDefault(); saveConfig(); });

        $('validateBtn').addEventListener('click', function () {
            if (validate()) notify('Cấu hình hợp lệ', 'Tất cả tham số đã thỏa yêu cầu.', 'success');
        });
        $('resetBtn').addEventListener('click', resetConfig);
        $('exportBtn').addEventListener('click', exportConfig);

        initSections();
        applyDirty();
    });
})();
