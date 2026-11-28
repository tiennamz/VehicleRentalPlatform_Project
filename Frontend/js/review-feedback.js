/* =========================================================
   VRP-Go - FR-30 / FR-31 Đánh giá & Phản hồi (trang độc lập)
   Không điều hướng tới trang nào khác. Lưu tạm bằng localStorage.
   ========================================================= */
(function () {
    'use strict';

    var STORAGE_KEY = 'vrp_review_feedback_v1';
    var $ = function (id) { return document.getElementById(id); };

    var RATING_TEXT = ['Chưa chọn đánh giá', 'Rất tệ', 'Tệ', 'Bình thường', 'Tốt', 'Rất tốt'];

    var SEED_REVIEWS = [
        {
            id: 'seed-1',
            name: 'Trần Minh K.',
            rating: 5,
            tags: ['Xe sạch sẽ', 'Nhân viên thân thiện'],
            text: 'Xe giao đúng hẹn, rất sạch và đầy đủ mũ bảo hiểm. Nhân viên hỗ trợ thủ tục nhanh chóng, sẽ thuê lại lần sau.',
            date: '25/11/2026',
            reply: 'Cảm ơn anh đã tin dùng VRP-Go! Chúng tôi sẽ tiếp tục giữ xe luôn sạch sẽ và sẵn sàng phục vụ anh ở lần thuê tiếp theo.',
            repliedAt: '26/11/2026',
            photos: []
        },
        {
            id: 'seed-2',
            name: 'Khách ẩn danh',
            rating: 3,
            tags: ['Giá hợp lý'],
            text: 'Giá thuê hợp lý nhưng xe giao trễ khoảng 20 phút. Mong cửa hàng cải thiện thời gian giao xe trong giờ cao điểm.',
            date: '27/11/2026',
            reply: '',
            repliedAt: '',
            photos: []
        }
    ];

    var reviews = [];
    var selectedTags = [];
    var photos = [];
    var activeFilter = 'all';
    var activeReviewId = null;

    /* ---------------- TIỆN ÍCH ---------------- */
    function formatNow() {
        var d = new Date();
        var p = function (n) { return String(n).padStart(2, '0'); };
        return p(d.getDate()) + '/' + p(d.getMonth() + 1) + '/' + d.getFullYear();
    }

    function initials(name) {
        var parts = String(name || 'Khách').trim().split(/\s+/);
        var s = (parts[0] || 'K').charAt(0) + (parts.length > 1 ? parts[parts.length - 1].charAt(0) : '');
        return s.toUpperCase();
    }

    function toast(message) {
        var el = document.createElement('div');
        el.className = 'rf-toast';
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

    /* ---------------- LƯU / TẢI ---------------- */
    // Ảnh không ghi vào localStorage để tránh vượt hạn mức; chỉ giữ trong phiên hiện tại.
    function serialize() {
        return {
            reviews: reviews.map(function (r) {
                return {
                    id: r.id, name: r.name, rating: r.rating, tags: r.tags.slice(),
                    text: r.text, date: r.date, reply: r.reply, repliedAt: r.repliedAt, photos: []
                };
            })
        };
    }

    function save() {
        try { localStorage.setItem(STORAGE_KEY, JSON.stringify(serialize())); } catch (e) { /* bỏ qua */ }
    }

    function load() {
        try {
            var raw = localStorage.getItem(STORAGE_KEY);
            if (!raw) return SEED_REVIEWS.map(function (r) { return JSON.parse(JSON.stringify(r)); });
            var parsed = JSON.parse(raw);
            if (parsed && Array.isArray(parsed.reviews)) return parsed.reviews;
        } catch (e) { /* bỏ qua */ }
        return SEED_REVIEWS.map(function (r) { return JSON.parse(JSON.stringify(r)); });
    }

    /* ---------------- CHẤM SAO ---------------- */
    function getRating() {
        var checked = document.querySelector('input[name="rating"]:checked');
        return checked ? Number(checked.value) : 0;
    }

    function paintStars(value, isPreview) {
        var labels = Array.prototype.slice.call(document.querySelectorAll('.rf-star'));
        labels.forEach(function (label) {
            var v = Number(label.dataset.value);
            label.classList.toggle('active', !isPreview && v <= value);
            label.classList.toggle('preview', !!isPreview && v <= value);
        });
        $('ratingText').textContent = RATING_TEXT[value] || RATING_TEXT[0];
    }

    function clearError(id) {
        var el = $(id);
        if (el) el.textContent = '';
        var field = el && el.closest('.rf-field');
        if (field) field.classList.remove('invalid');
    }

    function setError(id, message) {
        var el = $(id);
        el.textContent = message;
        var field = el.closest('.rf-field');
        if (field) field.classList.add('invalid');
    }

    function initStars() {
        var labels = Array.prototype.slice.call(document.querySelectorAll('.rf-star'));
        labels.forEach(function (label) {
            var input = label.querySelector('input');
            input.addEventListener('change', function () {
                paintStars(Number(input.value), false);
                clearError('ratingError');
            });
            label.addEventListener('mouseenter', function () { paintStars(Number(label.dataset.value), true); });
            label.addEventListener('focusin', function () { paintStars(Number(label.dataset.value), true); });
            label.addEventListener('focusout', function () { paintStars(getRating(), false); });
        });
        document.getElementById('starRating').addEventListener('mouseleave', function () { paintStars(getRating(), false); });
    }

    /* ---------------- CHIPS / ẢNH / COUNTER ---------------- */
    function initExtras() {
        $('tagChips').addEventListener('click', function (e) {
            var chip = e.target.closest('.rf-chip');
            if (!chip) return;
            var tag = chip.dataset.tag;
            var idx = selectedTags.indexOf(tag);
            if (idx === -1) {
                selectedTags.push(tag);
                chip.classList.add('selected');
                chip.setAttribute('aria-pressed', 'true');
            } else {
                selectedTags.splice(idx, 1);
                chip.classList.remove('selected');
                chip.setAttribute('aria-pressed', 'false');
            }
        });

        $('reviewText').addEventListener('input', function () {
            $('charCounter').textContent = this.value.length + ' / 500';
            if (this.value.trim().length >= 10) clearError('reviewTextError');
        });
        $('reviewerName').addEventListener('input', function () {
            if (this.value.trim().length >= 2) clearError('reviewerNameError');
        });
        $('replyText').addEventListener('input', function () {
            $('replyCounter').textContent = this.value.length + ' / 300';
            if (this.value.trim().length >= 5) clearError('replyError');
        });

        $('photoAddBtn').addEventListener('click', function () { $('photoInput').click(); });
        $('photoInput').addEventListener('change', function (e) {
            var files = Array.prototype.slice.call(e.target.files || []);
            files.forEach(function (file) {
                if (photos.length >= 3) { toast('Tối đa 3 ảnh cho mỗi đánh giá.'); return; }
                if (!/^image\/(jpeg|png|webp|gif)$/i.test(file.type)) { toast('Chỉ hỗ trợ ảnh JPEG, PNG, WebP hoặc GIF.'); return; }
                if (file.size > 2 * 1024 * 1024) { toast('Mỗi ảnh tối đa 2MB: ' + file.name); return; }
                var reader = new FileReader();
                reader.onload = function (ev) {
                    if (photos.length >= 3) return;
                    photos.push(ev.target.result);
                    renderPhotos();
                };
                reader.readAsDataURL(file);
            });
            e.target.value = '';
        });
    }

    function renderPhotos() {
        var list = $('photoList');
        list.innerHTML = '';
        photos.forEach(function (src, index) {
            var thumb = document.createElement('div');
            thumb.className = 'rf-photo-thumb';
            var img = document.createElement('img');
            img.src = src;
            img.alt = 'Ảnh minh họa ' + (index + 1);
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'rf-photo-remove';
            btn.setAttribute('aria-label', 'Xóa ảnh ' + (index + 1));
            btn.innerHTML = '<i class="fa-solid fa-xmark"></i>';
            btn.addEventListener('click', function () {
                photos.splice(index, 1);
                renderPhotos();
            });
            thumb.appendChild(img);
            thumb.appendChild(btn);
            list.appendChild(thumb);
        });
        var add = document.createElement('button');
        add.type = 'button';
        add.className = 'rf-photo-add';
        add.id = 'photoAddBtn';
        add.innerHTML = '<i class="fa-solid fa-plus"></i> Thêm ảnh';
        add.addEventListener('click', function () { $('photoInput').click(); });
        list.appendChild(add);
    }

    /* ---------------- GỬI ĐÁNH GIÁ ---------------- */
    function validateReview() {
        ['ratingError', 'reviewerNameError', 'reviewTextError'].forEach(clearError);
        var rating = getRating();
        var name = $('reviewerName').value.trim();
        var text = $('reviewText').value.trim();
        var ok = true;
        var first = null;

        if (!rating) {
            setError('ratingError', 'Vui lòng chọn số sao đánh giá.');
            first = first || document.querySelector('.rf-star input');
            ok = false;
        }
        if (name.length < 2) {
            setError('reviewerNameError', 'Vui lòng nhập tên hiển thị (tối thiểu 2 ký tự).');
            first = first || $('reviewerName');
            ok = false;
        }
        if (text.length < 10) {
            setError('reviewTextError', 'Nhận xét cần tối thiểu 10 ký tự.');
            first = first || $('reviewText');
            ok = false;
        }
        if (!ok) {
            if (first) first.focus({ preventScroll: true });
            notify('Chưa thể gửi đánh giá', 'Vui lòng kiểm tra các mục được đánh dấu đỏ.', 'warning');
        }
        return ok;
    }

    function resetForm() {
        $('reviewForm').reset();
        selectedTags = [];
        photos = [];
        Array.prototype.slice.call(document.querySelectorAll('.rf-chip')).forEach(function (chip) {
            chip.classList.remove('selected');
            chip.setAttribute('aria-pressed', 'false');
        });
        paintStars(0, false);
        $('charCounter').textContent = '0 / 500';
        ['ratingError', 'reviewerNameError', 'reviewTextError'].forEach(clearError);
        renderPhotos();
    }

    function submitReview(e) {
        e.preventDefault();
        if (!validateReview()) return;
        var rawName = $('reviewerName').value.trim();
        var review = {
            id: 'review-' + Date.now(),
            name: $('showName').checked ? rawName : 'Khách ẩn danh',
            rating: getRating(),
            tags: selectedTags.slice(),
            text: $('reviewText').value.trim(),
            date: formatNow(),
            reply: '',
            repliedAt: '',
            photos: photos.slice()
        };
        reviews.unshift(review);
        save();
        resetForm();
        activeFilter = 'all';
        Array.prototype.slice.call(document.querySelectorAll('.rf-filter')).forEach(function (b) {
            b.classList.toggle('active', b.dataset.filter === 'all');
        });
        render();
        notify('Gửi đánh giá thành công', 'Cảm ơn bạn đã chia sẻ trải nghiệm với VRP-Go!', 'success');
        $('feedbackCard').scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    /* ---------------- RENDER DANH SÁCH ---------------- */
    function buildStars(rating) {
        var wrap = makeElement('div', 'rf-review-stars');
        for (var i = 1; i <= 5; i++) {
            wrap.appendChild(makeElement('span', i <= rating ? '' : 'empty', '★'));
        }
        return wrap;
    }

    function makeElement(tag, className, text) {
        var el = document.createElement(tag);
        if (className) el.className = className;
        if (text != null) el.textContent = text;
        return el;
    }

    function buildReviewCard(r) {
        var card = makeElement('article', 'rf-review');
        card.dataset.id = r.id;

        var top = makeElement('div', 'rf-review-top');
        var who = makeElement('div', 'rf-reviewer');
        var avatar = makeElement('div', 'rf-reviewer-avatar', initials(r.name));
        var meta = document.createElement('div');
        meta.appendChild(makeElement('strong', '', r.name));
        meta.appendChild(makeElement('small', '', 'Đánh giá ngày ' + r.date));
        who.appendChild(avatar);
        who.appendChild(meta);
        top.appendChild(who);
        top.appendChild(buildStars(r.rating || 0));
        card.appendChild(top);

        if (r.tags && r.tags.length) {
            var tags = makeElement('div', 'rf-review-tags');
            r.tags.forEach(function (tag) { tags.appendChild(makeElement('span', 'rf-review-tag', tag)); });
            card.appendChild(tags);
        }

        card.appendChild(makeElement('p', 'rf-review-text', r.text));

        if (r.photos && r.photos.length) {
            var photoWrap = makeElement('div', 'rf-review-photos');
            r.photos.forEach(function (src, i) {
                var img = document.createElement('img');
                img.src = src;
                img.alt = 'Ảnh đánh giá ' + (i + 1);
                photoWrap.appendChild(img);
            });
            card.appendChild(photoWrap);
        }

        if (r.reply) {
            var reply = makeElement('div', 'rf-store-reply');
            reply.appendChild(makeElement('strong', '', '🏪 Phản hồi từ cửa hàng · ' + (r.repliedAt || '')));
            reply.appendChild(makeElement('p', '', r.reply));
            card.appendChild(reply);
            card.appendChild(makeElement('span', 'rf-replied-label', '✓ Đã phản hồi'));
        } else {
            var btn = makeElement('button', 'rf-reply-trigger', '💬 Phản hồi đánh giá này');
            btn.type = 'button';
            btn.dataset.id = r.id;
            btn.addEventListener('click', function () { openReply(r.id); });
            card.appendChild(btn);
        }
        return card;
    }

    function visibleReviews() {
        if (activeFilter === 'pending') return reviews.filter(function (r) { return !r.reply; });
        if (activeFilter === 'replied') return reviews.filter(function (r) { return !!r.reply; });
        return reviews;
    }

    function render() {
        var list = $('reviewList');
        list.innerHTML = '';
        var items = visibleReviews();
        if (!items.length) {
            list.appendChild(makeElement('div', 'rf-empty', 'Không có đánh giá nào trong nhóm này.'));
        } else {
            items.forEach(function (r) { list.appendChild(buildReviewCard(r)); });
        }
        $('reviewCount').textContent = reviews.length + ' đánh giá';
        var total = reviews.reduce(function (sum, r) { return sum + (Number(r.rating) || 0); }, 0);
        $('summaryScore').textContent = reviews.length ? (total / reviews.length).toFixed(1) : '0.0';
        $('summaryCount').textContent = String(reviews.length);
    }

    /* ---------------- PHẢN HỒI CỦA CỬA HÀNG ---------------- */
    function openReply(id) {
        var r = reviews.find(function (item) { return item.id === id; });
        if (!r) return;
        activeReviewId = id;
        $('replyTarget').textContent = 'Phản hồi cho: ' + r.name + ' (' + r.rating + '★)';
        $('replyText').value = r.reply || '';
        $('replyCounter').textContent = $('replyText').value.length + ' / 300';
        clearError('replyError');
        $('replyBox').hidden = false;
        $('replyText').focus();
        $('replyBox').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    function closeReply() {
        $('replyBox').hidden = true;
        activeReviewId = null;
        clearError('replyError');
    }

    function sendReply() {
        var text = $('replyText').value.trim();
        if (text.length < 5) {
            setError('replyError', 'Phản hồi cần tối thiểu 5 ký tự.');
            $('replyText').focus();
            return;
        }
        var r = reviews.find(function (item) { return item.id === activeReviewId; });
        if (!r) return;
        r.reply = text;
        r.repliedAt = formatNow();
        save();
        closeReply();
        render();
        toast('Đã gửi phản hồi tới khách hàng.');
    }

    /* ---------------- KHỞI TẠO ---------------- */
    document.addEventListener('DOMContentLoaded', function () {
        reviews = load();
        paintStars(0, false);
        renderPhotos();
        initStars();
        initExtras();
        render();

        $('reviewForm').addEventListener('submit', submitReview);
        $('clearBtn').addEventListener('click', function () {
            if (window.Swal) {
                window.Swal.fire({
                    title: 'Xóa form đánh giá?', text: 'Mọi nội dung bạn vừa nhập sẽ bị xóa.', icon: 'warning',
                    showCancelButton: true, confirmButtonText: 'Xóa', cancelButtonText: 'Hủy', confirmButtonColor: '#079b70'
                }).then(function (res) { if (res.isConfirmed) resetForm(); });
            } else if (window.confirm('Xóa toàn bộ nội dung đã nhập?')) {
                resetForm();
            }
        });

        $('filterBar').addEventListener('click', function (e) {
            var btn = e.target.closest('.rf-filter');
            if (!btn) return;
            activeFilter = btn.dataset.filter;
            Array.prototype.slice.call(document.querySelectorAll('.rf-filter')).forEach(function (b) {
                b.classList.toggle('active', b === btn);
            });
            closeReply();
            render();
        });

        $('replyClose').addEventListener('click', closeReply);
        $('sendReplyBtn').addEventListener('click', sendReply);
    });
})();
