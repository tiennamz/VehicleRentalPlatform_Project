(function () {
  var API_BASE = (window.VRP_API_BASE || 'http://127.0.0.1:8000').replace(/\/+$/, '');
  var currentUsers = [];
  var selectedUserForModal = null;

  function getToken() {
    var m = document.cookie.match(/(?:^|;\s*)access_token=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : '';
  }

  function esc(val) {
    return String(val == null ? '' : val)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function formatDate(iso) {
    if (!iso) return '—';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso);
    return d.toLocaleDateString('vi-VN');
  }

  function showToast(msg) {
    var el = document.getElementById('suToast');
    if (!el) return;
    el.textContent = msg;
    el.classList.add('show');
    clearTimeout(el._timer);
    el._timer = setTimeout(function () {
      el.classList.remove('show');
    }, 3200);
  }

  function renderAccountBadge(status) {
    if (status === 'Không hoạt động') {
      return '<span class="su-pill su-pill--locked">Đã khóa</span>';
    }
    return '<span class="su-pill su-pill--active">Hoạt động</span>';
  }

  function renderLicenseBadge(lic) {
    if (!lic) return '<span class="su-pill su-pill--none">Chưa nộp GPLX</span>';
    var st = lic.verification_status || 'Đang chờ';
    if (st === 'Đã xác thực') return '<span class="su-pill su-pill--active">Đã xác thực</span>';
    if (st === 'Bị từ chối') return '<span class="su-pill su-pill--rejected">Bị từ chối</span>';
    if (st === 'Đã hết hạn') return '<span class="su-pill su-pill--locked">Đã hết hạn</span>';
    return '<span class="su-pill su-pill--pending">Đang chờ duyệt</span>';
  }

  function renderUsersTable(users) {
    var tbody = document.getElementById('storeUsersTbody');
    if (!tbody) return;
    if (!users.length) {
      tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:28px;color:#64748b;">Không có người dùng nào phù hợp bộ lọc.</td></tr>';
      return;
    }

    tbody.innerHTML = users.map(function (u) {
      var isLocked = u.status === 'Không hoạt động';
      var lic = u.driver_license;
      var licMeta = lic
        ? '<div style="margin-top:4px;font-size:12px;color:#64748b;">Số: <strong>' + esc(lic.license_number) + '</strong> · Hạng ' + esc(lic.license_class || '—') + '</div>'
        : '';
      var rolesText = Array.isArray(u.role_names) && u.role_names.length ? u.role_names.join(', ') : 'Khách hàng';

      return (
        '<tr data-user-id="' + esc(u.user_id) + '">' +
          '<td>#' + esc(u.user_id) + '</td>' +
          '<td><strong>' + esc(u.fullname || 'Chưa cập nhật') + '</strong><br><small style="color:#64748b;">' + esc(rolesText) + '</small></td>' +
          '<td>' + esc(u.email || '—') + '<br><small style="color:#64748b;">' + esc(u.phone_number || '—') + '</small></td>' +
          '<td>' + renderAccountBadge(u.status) + '</td>' +
          '<td>' + renderLicenseBadge(lic) + licMeta + '</td>' +
          '<td><div class="su-actions">' +
            '<button type="button" class="su-btn su-btn--primary" data-action="view-license" data-user-id="' + esc(u.user_id) + '">Xem &amp; duyệt GPLX</button>' +
            (isLocked
              ? '<button type="button" class="su-btn su-btn--success" data-action="toggle-status" data-next-status="Hoạt động" data-user-id="' + esc(u.user_id) + '">Mở khóa</button>'
              : '<button type="button" class="su-btn su-btn--danger" data-action="toggle-status" data-next-status="Không hoạt động" data-user-id="' + esc(u.user_id) + '">Khóa TK</button>'
            ) +
          '</div></td>' +
        '</tr>'
      );
    }).join('');
  }

  function updateSummary(summary) {
    if (!summary) return;
    var map = {
      statTotalUsers: summary.total,
      statActiveUsers: summary.active,
      statLockedUsers: summary.locked,
      statPendingLicenses: summary.pending_license,
      statApprovedLicenses: summary.approved_license
    };
    Object.keys(map).forEach(function (id) {
      var el = document.getElementById(id);
      if (el) el.textContent = String(map[id] != null ? map[id] : 0);
    });
  }

  async function loadUsers() {
    var tbody = document.getElementById('storeUsersTbody');
    var token = getToken();
    if (!token) {
      if (tbody) tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:28px;color:#dc2626;">Vui lòng đăng nhập bằng tài khoản chủ cửa hàng hoặc quản trị viên.</td></tr>';
      return;
    }

    var q = (document.getElementById('userSearchInput') || {}).value || '';
    var acct = (document.getElementById('accountStatusFilter') || {}).value || '';
    var lic = (document.getElementById('licenseStatusFilter') || {}).value || '';

    var params = new URLSearchParams();
    if (q.trim()) params.set('q', q.trim());
    if (acct) params.set('account_status', acct);
    if (lic) params.set('license_status', lic);

    try {
      var res = await fetch(API_BASE + '/stores/users' + (params.toString() ? '?' + params.toString() : ''), {
        headers: { 'Authorization': 'Bearer ' + token },
        cache: 'no-store'
      });
      var json = await res.json().catch(function () { return {}; });
      if (!res.ok) {
        if (tbody) tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:28px;color:#dc2626;">' + esc(json.detail || json.error || 'Không thể tải danh sách người dùng.') + '</td></tr>';
        return;
      }
      var data = (json && json.data) ? json.data : json;
      currentUsers = Array.isArray(data.users) ? data.users : [];
      updateSummary(data.summary);
      renderUsersTable(currentUsers);
    } catch (err) {
      if (tbody) tbody.innerHTML = '<tr><td colspan="6" style="text-align:center;padding:28px;color:#dc2626;">Không thể kết nối máy chủ backend.</td></tr>';
    }
  }

  async function toggleUserStatus(userId, nextStatus) {
    var token = getToken();
    if (!token) return;
    var actionLabel = nextStatus === 'Không hoạt động' ? 'khóa' : 'mở khóa';
    if (!confirm('Bạn có chắc muốn ' + actionLabel + ' tài khoản #' + userId + '?')) return;

    try {
      var res = await fetch(API_BASE + '/stores/users/' + userId + '/status', {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer ' + token
        },
        body: JSON.stringify({ status: nextStatus })
      });
      var json = await res.json().catch(function () { return {}; });
      if (!res.ok) {
        alert(json.detail || json.error || 'Không thể cập nhật trạng thái tài khoản.');
        return;
      }
      showToast('Đã ' + actionLabel + ' tài khoản #' + userId);
      await loadUsers();
    } catch (err) {
      alert('Lỗi kết nối máy chủ khi cập nhật trạng thái tài khoản.');
    }
  }

  function closeLicenseModal() {
    var backdrop = document.getElementById('licenseModalBackdrop');
    if (backdrop) {
      backdrop.classList.remove('open');
      backdrop.setAttribute('aria-hidden', 'true');
    }
    selectedUserForModal = null;
  }

  function openLicenseModal(userId) {
    var user = currentUsers.find(function (u) { return String(u.user_id) === String(userId); });
    if (!user) return;
    selectedUserForModal = user;

    var body = document.getElementById('licenseModalBody');
    var backdrop = document.getElementById('licenseModalBackdrop');
    if (!body || !backdrop) return;

    var lic = user.driver_license;
    if (!lic) {
      body.innerHTML =
        '<p style="color:#475569;margin-bottom:12px;">Người dùng <strong>' + esc(user.fullname || user.email) + '</strong> chưa nộp hồ sơ giấy phép lái xe.</p>' +
        '<div class="su-modal-footer"><button type="button" class="su-btn" id="btnModalCancel">Đóng</button></div>';
    } else {
      var frontHtml = lic.img_license_front
        ? '<img src="' + esc(lic.img_license_front) + '" alt="Mặt trước GPLX">'
        : '<div style="padding:28px 8px;color:#94a3b8;font-size:12.5px;">Chưa có ảnh mặt trước</div>';

      body.innerHTML =
        '<div class="su-kyc-grid">' +
          '<div><strong>Khách hàng:</strong> ' + esc(user.fullname || '—') + '</div>' +
          '<div><strong>Email:</strong> ' + esc(user.email || '—') + '</div>' +
          '<div><strong>Số GPLX:</strong> ' + esc(lic.license_number || '—') + '</div>' +
          '<div><strong>Hạng GPLX:</strong> ' + esc(lic.license_class || '—') + '</div>' +
          '<div><strong>Trạng thái:</strong> ' + renderLicenseBadge(lic) + '</div>' +
          '<div><strong>Ngày duyệt:</strong> ' + esc(formatDate(lic.verified_at)) + '</div>' +
        '</div>' +
        (lic.rejected_reason ? '<p style="color:#be123c;font-size:13px;margin-bottom:8px;"><strong>Lý do từ chối trước đó:</strong> ' + esc(lic.rejected_reason) + '</p>' : '') +
        '<div class="su-kyc-imgs">' +
          '<div class="su-kyc-img-box"><div style="font-size:12px;font-weight:700;color:#475569;">Mặt trước GPLX</div>' + frontHtml + '</div>' +
        '</div>' +
        '<div>' +
          '<label for="licenseRejectReason" style="font-size:13px;font-weight:600;color:#334155;">Lý do từ chối (bắt buộc nếu chọn Từ chối):</label>' +
          '<textarea id="licenseRejectReason" class="su-reject-box" placeholder="Ví dụ: Ảnh GPLX bị mờ hoặc hết hạn..."></textarea>' +
        '</div>' +
        '<div class="su-modal-footer">' +
          '<button type="button" class="su-btn" id="btnModalCancel">Đóng</button>' +
          '<button type="button" class="su-btn su-btn--danger" id="btnRejectLicense">Từ chối GPLX</button>' +
          '<button type="button" class="su-btn su-btn--primary" id="btnApproveLicense">Duyệt GPLX</button>' +
        '</div>';
    }

    backdrop.classList.add('open');
    backdrop.setAttribute('aria-hidden', 'false');

    var btnCancel = document.getElementById('btnModalCancel');
    if (btnCancel) btnCancel.addEventListener('click', closeLicenseModal);

    var btnApprove = document.getElementById('btnApproveLicense');
    if (btnApprove && lic) {
      btnApprove.addEventListener('click', function () {
        reviewLicense(lic.drivers_license_id, 'APPROVE', null);
      });
    }

    var btnReject = document.getElementById('btnRejectLicense');
    if (btnReject && lic) {
      btnReject.addEventListener('click', function () {
        var reasonEl = document.getElementById('licenseRejectReason');
        var reason = reasonEl ? reasonEl.value.trim() : '';
        if (!reason) {
          alert('Vui lòng nhập lý do từ chối GPLX.');
          if (reasonEl) reasonEl.focus();
          return;
        }
        reviewLicense(lic.drivers_license_id, 'REJECT', reason);
      });
    }
  }

  async function reviewLicense(licenseId, action, rejectedReason) {
    var token = getToken();
    if (!token) return;
    try {
      var res = await fetch(API_BASE + '/stores/users/licenses/' + licenseId + '/review', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer ' + token
        },
        body: JSON.stringify({ action: action, rejected_reason: rejectedReason })
      });
      var json = await res.json().catch(function () { return {}; });
      if (!res.ok) {
        alert(json.detail || json.error || 'Không thể xét duyệt GPLX.');
        return;
      }
      showToast(action === 'APPROVE' ? 'Đã duyệt GPLX thành công!' : 'Đã từ chối GPLX.');
      closeLicenseModal();
      await loadUsers();
    } catch (err) {
      alert('Lỗi kết nối máy chủ khi xét duyệt GPLX.');
    }
  }

  function bindEvents() {
    var searchEl = document.getElementById('userSearchInput');
    var acctEl = document.getElementById('accountStatusFilter');
    var licEl = document.getElementById('licenseStatusFilter');
    var refreshBtn = document.getElementById('btnRefreshUsers');
    var tbody = document.getElementById('storeUsersTbody');
    var closeBtn = document.getElementById('btnCloseLicenseModal');
    var backdrop = document.getElementById('licenseModalBackdrop');

    var debounceTimer = null;
    if (searchEl) {
      searchEl.addEventListener('input', function () {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(loadUsers, 260);
      });
    }
    if (acctEl) acctEl.addEventListener('change', loadUsers);
    if (licEl) licEl.addEventListener('change', loadUsers);
    if (refreshBtn) refreshBtn.addEventListener('click', loadUsers);
    if (closeBtn) closeBtn.addEventListener('click', closeLicenseModal);
    if (backdrop) {
      backdrop.addEventListener('click', function (e) {
        if (e.target === backdrop) closeLicenseModal();
      });
    }

    if (tbody) {
      tbody.addEventListener('click', function (e) {
        var btn = e.target.closest('button[data-action]');
        if (!btn) return;
        var action = btn.dataset.action;
        var userId = btn.dataset.userId;
        if (action === 'view-license') {
          openLicenseModal(userId);
        } else if (action === 'toggle-status') {
          toggleUserStatus(userId, btn.dataset.nextStatus);
        }
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () {
      bindEvents();
      loadUsers();
    });
  } else {
    bindEvents();
    loadUsers();
  }
})();
