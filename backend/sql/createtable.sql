CREATE DATABASE IF NOT EXISTS vehicle_rental_platform_db;
USE vehicle_rental_platform_db;

CREATE TABLE users (
    user_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    fullname VARCHAR(255) DEFAULT NULL,
    email VARCHAR(255) UNIQUE,
    phone_number VARCHAR(15) UNIQUE,
    status ENUM('Hoạt động', 'Không hoạt động') NOT NULL DEFAULT 'Hoạt động',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    date_of_birth DATE DEFAULT NULL,
    address VARCHAR(255) DEFAULT NULL,
    avatar_url VARCHAR(500) DEFAULT NULL,
    gender VARCHAR(20) DEFAULT NULL
);

CREATE TABLE roles (
    role_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    role_name ENUM(
        'Admin',
        'Khách hàng',
        'Nhân viên',
        'Chủ cửa hàng'
    ) DEFAULT NULL,
    description TEXT NOT NULL
);

CREATE TABLE cities (
    city_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    city_name VARCHAR(255) UNIQUE
);

CREATE TABLE stores (
    store_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    owner_id BIGINT DEFAULT NULL,
    store_name VARCHAR(255) DEFAULT NULL,
    address VARCHAR(255) DEFAULT NULL,
    contact VARCHAR(255) DEFAULT NULL,
    status ENUM('Đang chờ duyệt', 'Đã duyệt', 'Bị từ chối') NOT NULL DEFAULT 'Đang chờ duyệt',
    city_id BIGINT DEFAULT NULL,
    business_license VARCHAR(255) DEFAULT NULL,
    bank_account_number VARCHAR(50) DEFAULT NULL,
    bank_name VARCHAR(100) DEFAULT NULL,
    account_holder VARCHAR(150) DEFAULT NULL,
    latitude DOUBLE DEFAULT NULL,
    longitude DOUBLE DEFAULT NULL,
    allow_store_pickup TINYINT(1) NOT NULL DEFAULT 1,
    allow_home_delivery TINYINT(1) NOT NULL DEFAULT 1,

    CONSTRAINT fk_stores_city FOREIGN KEY (city_id) REFERENCES cities(city_id),
    CONSTRAINT fk_stores_owner FOREIGN KEY (owner_id) REFERENCES users(user_id)
);

CREATE TABLE vehicles (
    vehicle_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    store_id BIGINT DEFAULT NULL,
    brand VARCHAR(255) DEFAULT NULL,
    license_plate VARCHAR(255) UNIQUE,
    type ENUM(
        'Xe tay ga',
        'Xe số',
        'Xe điện',
        'Ô tô 4 chỗ',
        'Ô tô 7 chỗ',
        'Ô tô 16 chỗ'
    ) DEFAULT NULL,
    status ENUM('Sẵn sàng', 'Đang thuê', 'Bảo trì', 'Đã xóa') NOT NULL DEFAULT 'Sẵn sàng',
    model VARCHAR(255) DEFAULT NULL,
    manufacture_year INT DEFAULT NULL,
    engine_capacity INT DEFAULT NULL,
    description TEXT DEFAULT NULL,

    CONSTRAINT fk_vehicles_store FOREIGN KEY (store_id) REFERENCES stores(store_id)
);

CREATE TABLE price_tables (
    price_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    vehicle_id BIGINT DEFAULT NULL,
    effective_from DATETIME DEFAULT NULL,
    effective_to DATETIME DEFAULT NULL,
    amount DECIMAL(12, 2) DEFAULT NULL,
    price_type VARCHAR(255) DEFAULT NULL,

    CONSTRAINT fk_price_tables_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    renter_id BIGINT DEFAULT NULL,
    vehicle_id BIGINT DEFAULT NULL,
    price_id BIGINT DEFAULT NULL,
    start_time DATETIME DEFAULT NULL,
    end_time DATETIME DEFAULT NULL,
    total_amount DECIMAL(12, 2) DEFAULT NULL,
    order_status VARCHAR(255) DEFAULT NULL,
    created_at DATETIME DEFAULT NULL,
    delivery_method VARCHAR(50) DEFAULT 'Nhận tại cửa hàng',
    delivery_address VARCHAR(255) DEFAULT NULL,
    delivery_distance_km DECIMAL(6, 2) DEFAULT 0.00,
    delivery_fee DECIMAL(12, 2) DEFAULT 0.00,
    rental_amount DECIMAL(12, 2) DEFAULT 0.00,
    deposit_amount DECIMAL(12, 2) DEFAULT 0.00,
    remaining_amount DECIMAL(12, 2) DEFAULT 0.00,
    note TEXT DEFAULT NULL,
    confirmation_deadline DATETIME DEFAULT NULL,
    store_responded_at DATETIME DEFAULT NULL,
    rejection_reason TEXT DEFAULT NULL,
    escalated_at DATETIME DEFAULT NULL,
    cancelled_at DATETIME DEFAULT NULL,
    cancel_reason TEXT DEFAULT NULL,
    refund_rate DECIMAL(5, 2) DEFAULT 0.00,
    refund_amount DECIMAL(12, 2) DEFAULT 0.00,
    commission_rate DECIMAL(5, 2) DEFAULT 12.00,
    commission_amount DECIMAL(12, 2) DEFAULT 0.00,

    CONSTRAINT fk_orders_price FOREIGN KEY (price_id) REFERENCES price_tables(price_id),
    CONSTRAINT fk_orders_renter FOREIGN KEY (renter_id) REFERENCES users(user_id),
    CONSTRAINT fk_orders_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id)
);

CREATE TABLE transactions (
    transaction_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    order_id BIGINT DEFAULT NULL,
    transaction_code VARCHAR(255) DEFAULT NULL,
    payment_method ENUM(
        'Tiền mặt',
        'Thẻ tín dụng',
        'Chuyển khoản ngân hàng'
    ) DEFAULT NULL,
    amount DECIMAL(12, 2) DEFAULT NULL,
    transaction_type VARCHAR(255) DEFAULT NULL,
    status VARCHAR(255) DEFAULT NULL,
    paid_at DATETIME DEFAULT NULL,

    CONSTRAINT fk_transactions_order FOREIGN KEY (order_id) REFERENCES orders(order_id)
);

CREATE TABLE receipts (
    receipt_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    order_id BIGINT NOT NULL,
    transaction_id BIGINT NOT NULL,
    receipt_number VARCHAR(50) NOT NULL UNIQUE,
    amount DECIMAL(12, 2) NOT NULL,
    payment_method VARCHAR(100) NOT NULL,
    issued_at DATETIME NOT NULL,

    CONSTRAINT uq_receipts_order_id UNIQUE (order_id),
    CONSTRAINT uq_receipts_transaction_id UNIQUE (transaction_id),
    CONSTRAINT fk_receipts_order FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CONSTRAINT fk_receipts_transaction FOREIGN KEY (transaction_id) REFERENCES transactions(transaction_id)
);

CREATE TABLE handover_records (
    handover_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    order_id BIGINT DEFAULT NULL,
    staff_id BIGINT DEFAULT NULL,
    handover_type VARCHAR(255) DEFAULT NULL,
    condition_note VARCHAR(255) DEFAULT NULL,
    handover_at DATETIME DEFAULT NULL,
    handover_in_out ENUM('OUT', 'IN') DEFAULT NULL,
    staff_confirmed TINYINT(1) NOT NULL DEFAULT 0,
    staff_confirmed_at DATETIME DEFAULT NULL,
    customer_confirmed TINYINT(1) NOT NULL DEFAULT 0,
    customer_confirmed_at DATETIME DEFAULT NULL,

    CONSTRAINT fk_handover_order FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CONSTRAINT fk_handover_staff FOREIGN KEY (staff_id) REFERENCES users(user_id)
);

CREATE TABLE user_role (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    assigned_at DATETIME DEFAULT NULL,

    PRIMARY KEY (user_id, role_id),
    CONSTRAINT fk_user_role_role FOREIGN KEY (role_id) REFERENCES roles(role_id),
    CONSTRAINT fk_user_role_user FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE reviews (
    review_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    order_id BIGINT UNIQUE,
    reviewer_id BIGINT DEFAULT NULL,
    rating INT DEFAULT NULL,
    comment VARCHAR(255) DEFAULT NULL,
    created_at DATETIME DEFAULT NULL,

    CONSTRAINT fk_reviews_order FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CONSTRAINT fk_reviews_reviewer FOREIGN KEY (reviewer_id) REFERENCES users(user_id)
);

CREATE TABLE complaints (
    complaint_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    order_id BIGINT DEFAULT NULL,
    user_id BIGINT DEFAULT NULL,
    complaint_type VARCHAR(255) DEFAULT NULL,
    content TEXT DEFAULT NULL,
    complaint_status VARCHAR(255) DEFAULT NULL,
    created_at DATETIME DEFAULT NULL,

    CONSTRAINT fk_complaints_order FOREIGN KEY (order_id) REFERENCES orders(order_id),
    CONSTRAINT fk_complaints_user FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE images (
    image_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    vehicle_id BIGINT DEFAULT NULL,
    handover_id BIGINT DEFAULT NULL,
    review_id BIGINT DEFAULT NULL,
    complaint_id BIGINT DEFAULT NULL,
    img_url TEXT DEFAULT NULL,
    img_type VARCHAR(255) DEFAULT NULL,
    upload_at DATETIME DEFAULT NULL,

    CONSTRAINT fk_images_complaint FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id),
    CONSTRAINT fk_images_handover FOREIGN KEY (handover_id) REFERENCES handover_records(handover_id),
    CONSTRAINT fk_images_review FOREIGN KEY (review_id) REFERENCES reviews(review_id),
    CONSTRAINT fk_images_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id)
);

CREATE TABLE notifications (
    notification_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT DEFAULT NULL,
    title VARCHAR(255) DEFAULT NULL,
    content TEXT DEFAULT NULL,
    notification_type VARCHAR(255) DEFAULT NULL,
    send_at DATETIME DEFAULT NULL,

    CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE system_config (
    config_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    config_key VARCHAR(255) UNIQUE,
    config_value VARCHAR(255) DEFAULT NULL,
    description TEXT DEFAULT NULL,
    created_at DATETIME DEFAULT NULL
);

CREATE TABLE verifiable_information (
    information_id BIGINT PRIMARY KEY,
    img_id_card_before VARCHAR(255) UNIQUE,
    img_id_card_after VARCHAR(255) UNIQUE,
    status ENUM('Đang chờ', 'Bị từ chối', 'Đã xác thực') DEFAULT NULL,
    rejected_reason VARCHAR(255) DEFAULT NULL,
    verified_at DATETIME DEFAULT NULL,
    verified_by BIGINT DEFAULT NULL,

    CONSTRAINT fk_verifiable_information_user FOREIGN KEY (information_id) REFERENCES users(user_id)
);

CREATE TABLE favorite_vehicles (
    favorite_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT DEFAULT NULL,
    vehicle_id BIGINT DEFAULT NULL,
    created_at DATETIME DEFAULT NULL,

    CONSTRAINT fk_favorite_user FOREIGN KEY (user_id) REFERENCES users(user_id),
    CONSTRAINT fk_favorite_vehicle FOREIGN KEY (vehicle_id) REFERENCES vehicles(vehicle_id)
);

CREATE TABLE `driver's_license` (
    drivers_license_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    user_id BIGINT UNIQUE,
    license_number VARCHAR(255) UNIQUE,
    license_class ENUM('A', 'A1', 'B1', 'C') DEFAULT NULL,
    issue_date DATETIME DEFAULT NULL,
    expiry_date DATETIME DEFAULT NULL,
    rejected_reason VARCHAR(255) DEFAULT NULL,
    verified_at DATETIME DEFAULT NULL,
    verification_status VARCHAR(50) DEFAULT 'Đang chờ',
    verified_by BIGINT DEFAULT NULL,
    img_license_front VARCHAR(255) DEFAULT NULL,
    img_license_back VARCHAR(255) DEFAULT NULL,

    CONSTRAINT fk_driver_license_user FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE personal_data_access_logs (
    log_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    accessor_id BIGINT NOT NULL,
    target_user_id BIGINT NOT NULL,
    data_type VARCHAR(50) NOT NULL,
    action VARCHAR(50) NOT NULL,
    reason VARCHAR(255) DEFAULT NULL,
    ip_address VARCHAR(45) DEFAULT NULL,
    user_agent VARCHAR(255) DEFAULT NULL,
    accessed_at DATETIME NOT NULL,

    CONSTRAINT fk_audit_accessor_user FOREIGN KEY (accessor_id) REFERENCES users(user_id),
    CONSTRAINT fk_audit_target_user FOREIGN KEY (target_user_id) REFERENCES users(user_id)
);

CREATE TABLE weekly_reconciliations (
    reconciliation_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    store_id BIGINT NOT NULL,
    week_start DATE NOT NULL,
    week_end DATE NOT NULL,
    order_count INT NOT NULL DEFAULT 0,
    total_rental_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    total_delivery_fee DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    gross_revenue DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    commission_rate DECIMAL(5, 2) NOT NULL DEFAULT 12.00,
    commission_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    net_payout DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    status VARCHAR(50) NOT NULL DEFAULT 'Đã chốt',
    generated_at DATETIME DEFAULT NULL,

    CONSTRAINT fk_weekly_reconciliations_store FOREIGN KEY (store_id) REFERENCES stores(store_id)
);

-- =============================================================================
-- DỮ LIỆU HIỆN CÓ TRONG DATABASE (EXPORTED FROM TiDB)
-- =============================================================================

-- Table: cities (1 rows)
INSERT INTO `cities` (`city_id`, `city_name`) VALUES
(2, 'Đà Nẵng');

-- Table: roles (4 rows)
INSERT INTO `roles` (`role_id`, `role_name`, `description`) VALUES
(1, 'Admin', ''),
(2, 'Khách hàng', ''),
(3, 'Nhân viên', ''),
(4, 'Chủ cửa hàng', '');

-- Table: users (17 rows)
INSERT INTO `users` (`user_id`, `fullname`, `email`, `phone_number`, `status`, `created_at`, `date_of_birth`, `address`, `avatar_url`, `gender`) VALUES
(3, 'Nam Tiến', 'ghastnam001@gmail.com', '0963920762', 'Hoạt động', '2026-11-25 16:40:04', '2007-03-04', 'Thái Bình', 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795706693/avatars/u_3/avatar_bb182ca2b19f47c0.png', 'nam'),
(4, 'Hải Dương', 'dfg.hd.2035@gmail.com', NULL, 'Hoạt động', '2026-11-25 16:41:55', NULL, NULL, NULL, NULL),
(5, 'Nam Tiến', 'ghastnam002@gmail.com', NULL, 'Hoạt động', '2026-11-25 16:43:53', NULL, NULL, NULL, NULL),
(60001, 'Nguyễn Minh Hoàng', 'owner@gmail.com', '0775926877', 'Hoạt động', '2026-11-26 00:57:14', '1990-01-15', NULL, NULL, NULL),
(60002, 'Nguyễn Văn An', 'nguyenvanan@gmail.com', '0837243716', 'Hoạt động', '2026-11-26 00:57:15', '1995-01-15', NULL, NULL, NULL),
(60003, 'Trần Minh Đức', 'tranminhduc@gmail.com', '0978535263', 'Hoạt động', '2026-11-26 00:57:16', '1996-01-15', NULL, NULL, NULL),
(60004, 'Lê Hoàng Nam', 'lehoangnam@gmail.com', '0884253824', 'Hoạt động', '2026-11-26 00:57:18', '1997-01-15', NULL, NULL, NULL),
(60005, 'Phạm Quốc Bảo', 'phamquocbao@gmail.com', '0820648128', 'Hoạt động', '2026-11-26 00:57:19', '1998-01-15', NULL, NULL, NULL),
(60006, 'Hoàng Minh Tuấn', 'hoangminhtuan@gmail.com', '0814396351', 'Hoạt động', '2026-11-26 00:57:20', '1999-01-15', NULL, NULL, NULL),
(60007, 'Võ Thành Đạt', 'vothanhdat@gmail.com', '0931460042', 'Hoạt động', '2026-11-26 00:57:21', '1995-01-15', NULL, NULL, NULL),
(60008, 'Đặng Anh Khoa', 'danganhkhoa@gmail.com', '0356080338', 'Hoạt động', '2026-11-26 00:57:23', '1996-01-15', NULL, NULL, NULL),
(60009, 'Bùi Gia Huy', 'buigiahuy@gmail.com', '0944020132', 'Hoạt động', '2026-11-26 00:57:24', '1997-01-15', NULL, NULL, NULL),
(60010, 'Đỗ Minh Khánh', 'dominhkhanh@gmail.com', '0814107787', 'Hoạt động', '2026-11-26 00:57:25', '1998-01-15', NULL, NULL, NULL),
(60011, 'Ngô Đức Anh', 'ngoducanh@gmail.com', '0914099455', 'Hoạt động', '2026-11-26 00:57:26', '1999-01-15', NULL, NULL, NULL),
(90001, 'Hoang', 'vuduchoang316@gmail.com', '0904421628', 'Hoạt động', '2026-11-30 22:43:31', '2007-05-05', 'xuân trạch quỳnh hải quỳnh phụ thái bình', NULL, 'nam'),
(90002, 'Dathihi', 'phdat369@gmail.com', '013234235423', 'Hoạt động', '2026-11-30 23:10:00', '1999-10-18', 'hfhfhfhhf', NULL, 'nam'),
(90003, 'Trùm Tft Cntt3', 'hta85055@gmail.com', NULL, 'Hoạt động', '2026-11-30 23:24:41', NULL, NULL, NULL, NULL);

-- Table: user_role (17 rows)
INSERT INTO `user_role` (`user_id`, `role_id`, `assigned_at`) VALUES
(3, 2, '2026-11-25 16:40:05'),
(4, 2, '2026-11-25 16:41:55'),
(5, 4, '2026-11-25 16:43:53'),
(60001, 4, NULL),
(60002, 2, NULL),
(60003, 2, NULL),
(60004, 2, NULL),
(60005, 2, NULL),
(60006, 2, NULL),
(60007, 2, NULL),
(60008, 2, NULL),
(60009, 2, NULL),
(60010, 2, NULL),
(60011, 2, NULL),
(90001, 2, '2026-11-30 22:43:31'),
(90002, 2, '2026-11-30 23:10:01'),
(90003, 2, '2026-11-30 23:24:41');

-- Table: stores (2 rows)
INSERT INTO `stores` (`store_id`, `owner_id`, `store_name`, `address`, `contact`, `status`, `city_id`, `business_license`, `bank_account_number`, `bank_name`, `account_holder`, `latitude`, `longitude`, `allow_store_pickup`, `allow_home_delivery`) VALUES
(1, 5, 'Cửa hàng Nam Tiến', 'Đà Nẵng', 'ghastnam002@gmail.com', 'Đã duyệt', NULL, NULL, NULL, NULL, NULL, NULL, NULL, 1, 1),
(30001, 60001, 'MotoGo Performance Test Store', '123 Nguyễn Văn Linh, Hải Châu, Đà Nẵng', '0775926877', 'Đã duyệt', 2, NULL, NULL, NULL, NULL, NULL, NULL, 1, 1);

-- Table: vehicles (13 rows)
INSERT INTO `vehicles` (`vehicle_id`, `store_id`, `brand`, `license_plate`, `type`, `status`, `model`, `manufacture_year`, `engine_capacity`, `description`) VALUES
(1, 1, 'ww', '29E2 - 668.99', 'Xe tay ga', 'Đã xóa', 'ww', 2025, 125, 'ư'),
(30001, 1, 'Honda', '43A-123.45', 'Xe tay ga', 'Sẵn sàng', 'Vision', 2023, 110, 'Honda Vision - Xe dữ liệu kiểm thử performance'),
(30002, 1, 'Honda', '43A-124.56', 'Xe tay ga', 'Sẵn sàng', 'Air Blade', 2024, 160, 'Honda Air Blade - Xe dữ liệu kiểm thử performance'),
(30003, 1, 'Yamaha', '43A-125.67', 'Xe tay ga', 'Sẵn sàng', 'Grande', 2023, 125, 'Yamaha Grande - Xe dữ liệu kiểm thử performance'),
(30004, 1, 'Honda', '43A-126.78', 'Xe tay ga', 'Sẵn sàng', 'SH Mode', 2024, 125, 'Honda SH Mode - Xe dữ liệu kiểm thử performance'),
(30005, 1, 'Honda', '43A-127.89', 'Xe tay ga', 'Sẵn sàng', 'Lead', 2022, 125, 'Honda Lead - Xe dữ liệu kiểm thử performance'),
(30006, 1, 'Yamaha', '43A-128.90', 'Xe tay ga', 'Sẵn sàng', 'Janus', 2023, 125, 'Yamaha Janus - Xe dữ liệu kiểm thử performance'),
(30007, 1, 'Yamaha', '43A-129.01', 'Xe số', 'Sẵn sàng', 'Exciter 155', 2024, 155, 'Yamaha Exciter 155 - Xe dữ liệu kiểm thử performance'),
(30008, 1, 'Honda', '43A-130.12', 'Xe số', 'Sẵn sàng', 'Wave Alpha', 2023, 110, 'Honda Wave Alpha - Xe dữ liệu kiểm thử performance'),
(30009, 1, 'Honda', '43A-131.23', 'Xe số', 'Sẵn sàng', 'Future', 2024, 125, 'Honda Future - Xe dữ liệu kiểm thử performance'),
(30010, 1, 'Yamaha', '43A-132.34', 'Xe số', 'Sẵn sàng', 'Sirius', 2022, 110, 'Yamaha Sirius - Xe dữ liệu kiểm thử performance'),
(30011, 1, 'Honda', '43A-135.79', 'Xe số', 'Sẵn sàng', 'Winner X', 2024, 150, 'Honda Winner X - Xe dữ liệu kiểm thử performance'),
(30012, 1, 'Toyota', '43A-246.80', 'Ô tô 4 chỗ', 'Sẵn sàng', 'Vios', 2023, 1500, 'Toyota Vios - Xe dữ liệu kiểm thử performance');

-- Table: price_tables (13 rows)
INSERT INTO `price_tables` (`price_id`, `vehicle_id`, `effective_from`, `effective_to`, `amount`, `price_type`) VALUES
(1, 1, '2026-11-26 00:20:31', NULL, 20000.00, 'HOURLY'),
(30001, 30001, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 180000.00, 'HOURLY'),
(30002, 30002, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 220000.00, 'HOURLY'),
(30003, 30003, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 200000.00, 'HOURLY'),
(30004, 30004, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 280000.00, 'HOURLY'),
(30005, 30005, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 190000.00, 'HOURLY'),
(30006, 30006, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 170000.00, 'HOURLY'),
(30007, 30007, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 250000.00, 'HOURLY'),
(30008, 30008, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 130000.00, 'HOURLY'),
(30009, 30009, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 160000.00, 'HOURLY'),
(30010, 30010, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 140000.00, 'HOURLY'),
(30011, 30011, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 250000.00, 'HOURLY'),
(30012, 30012, '2025-11-26 00:57:09', '2027-11-26 00:57:09', 850000.00, 'HOURLY');

-- Table: orders (83 rows)
INSERT INTO `orders` (`order_id`, `renter_id`, `vehicle_id`, `price_id`, `start_time`, `end_time`, `total_amount`, `order_status`, `created_at`, `delivery_method`, `delivery_address`, `delivery_distance_km`, `delivery_fee`, `rental_amount`, `deposit_amount`, `remaining_amount`, `note`, `confirmation_deadline`, `store_responded_at`, `rejection_reason`, `escalated_at`, `cancelled_at`, `cancel_reason`, `refund_rate`, `refund_amount`, `commission_rate`, `commission_amount`) VALUES
(30001, 3, 30001, 30001, '2026-12-01 13:00:00', '2026-12-01 18:00:00', 900000.00, 'Đang thuê', '2026-11-28 14:57:53', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 900000.00, 360000.00, 540000.00, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30002, 3, 30001, 30001, '2026-12-02 14:00:00', '2026-12-02 19:00:00', 900000.00, 'Đã hủy', '2026-11-28 15:01:12', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 900000.00, 360000.00, 540000.00, NULL, '2026-11-28 15:31:19', NULL, NULL, NULL, '2026-11-28 15:08:33', 'Khách hàng chủ động hủy đơn', 100.00, 360000.00, 12.00, 0.00),
(30003, 3, 30010, 30010, '2026-12-05 14:00:00', '2026-12-05 21:00:00', 980000.00, 'Đang thuê', '2026-11-28 15:28:56', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 980000.00, 392000.00, 588000.00, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30004, 60002, 30001, 30001, '2026-10-01 08:00:00', '2026-10-02 08:00:00', 180000.00, 'Hoàn thành', '2026-09-30 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 180000.00, 72000.00, 108000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-09-30 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30005, 60003, 30001, 30001, '2026-10-05 08:00:00', '2026-10-06 08:00:00', 180000.00, 'Hoàn thành', '2026-10-04 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 180000.00, 72000.00, 108000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-04 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30006, 60004, 30001, 30001, '2026-10-09 08:00:00', '2026-10-10 08:00:00', 180000.00, 'Hoàn thành', '2026-10-08 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 180000.00, 72000.00, 108000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-08 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30007, 60005, 30001, 30001, '2026-10-13 08:00:00', '2026-10-14 08:00:00', 180000.00, 'Hoàn thành', '2026-10-12 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 180000.00, 72000.00, 108000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-12 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30008, 60005, 30002, 30002, '2026-10-02 08:00:00', '2026-10-03 08:00:00', 220000.00, 'Hoàn thành', '2026-10-01 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 220000.00, 88000.00, 132000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-01 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30009, 60006, 30002, 30002, '2026-10-06 08:00:00', '2026-10-07 08:00:00', 220000.00, 'Hoàn thành', '2026-10-05 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 220000.00, 88000.00, 132000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-05 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30010, 60007, 30002, 30002, '2026-10-10 08:00:00', '2026-10-11 08:00:00', 220000.00, 'Hoàn thành', '2026-10-09 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 220000.00, 88000.00, 132000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-09 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30011, 60008, 30003, 30003, '2026-10-03 08:00:00', '2026-10-04 08:00:00', 200000.00, 'Hoàn thành', '2026-10-02 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 200000.00, 80000.00, 120000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-02 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30012, 60009, 30003, 30003, '2026-10-07 08:00:00', '2026-10-08 08:00:00', 200000.00, 'Hoàn thành', '2026-10-06 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 200000.00, 80000.00, 120000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-06 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30013, 60010, 30003, 30003, '2026-10-11 08:00:00', '2026-10-12 08:00:00', 200000.00, 'Hoàn thành', '2026-10-10 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 200000.00, 80000.00, 120000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-10 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30014, 60011, 30003, 30003, '2026-10-15 08:00:00', '2026-10-16 08:00:00', 200000.00, 'Hoàn thành', '2026-10-14 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 200000.00, 80000.00, 120000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-14 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30015, 60011, 30004, 30004, '2026-10-01 08:00:00', '2026-10-02 08:00:00', 280000.00, 'Hoàn thành', '2026-09-30 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 280000.00, 112000.00, 168000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-09-30 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30016, 60002, 30004, 30004, '2026-10-05 08:00:00', '2026-10-06 08:00:00', 280000.00, 'Hoàn thành', '2026-10-04 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 280000.00, 112000.00, 168000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-04 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30017, 60003, 30004, 30004, '2026-10-09 08:00:00', '2026-10-10 08:00:00', 280000.00, 'Hoàn thành', '2026-10-08 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 280000.00, 112000.00, 168000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-08 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30018, 60004, 30004, 30004, '2026-10-13 08:00:00', '2026-10-14 08:00:00', 280000.00, 'Hoàn thành', '2026-10-12 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 280000.00, 112000.00, 168000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-12 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30019, 60004, 30005, 30005, '2026-10-02 08:00:00', '2026-10-03 08:00:00', 190000.00, 'Hoàn thành', '2026-10-01 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 190000.00, 76000.00, 114000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-01 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30020, 60005, 30005, 30005, '2026-10-06 08:00:00', '2026-10-07 08:00:00', 190000.00, 'Hoàn thành', '2026-10-05 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 190000.00, 76000.00, 114000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-05 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30021, 60006, 30005, 30005, '2026-10-10 08:00:00', '2026-10-11 08:00:00', 190000.00, 'Hoàn thành', '2026-10-09 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 190000.00, 76000.00, 114000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-09 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30022, 60007, 30005, 30005, '2026-10-14 08:00:00', '2026-10-15 08:00:00', 190000.00, 'Hoàn thành', '2026-10-13 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 190000.00, 76000.00, 114000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-13 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30023, 60008, 30005, 30005, '2026-10-18 08:00:00', '2026-10-19 08:00:00', 190000.00, 'Hoàn thành', '2026-10-17 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 190000.00, 76000.00, 114000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-17 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30024, 60007, 30006, 30006, '2026-10-03 08:00:00', '2026-10-04 08:00:00', 170000.00, 'Hoàn thành', '2026-10-02 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 170000.00, 68000.00, 102000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-02 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30025, 60008, 30006, 30006, '2026-10-07 08:00:00', '2026-10-08 08:00:00', 170000.00, 'Hoàn thành', '2026-10-06 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 170000.00, 68000.00, 102000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-06 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30026, 60009, 30006, 30006, '2026-10-11 08:00:00', '2026-10-12 08:00:00', 170000.00, 'Hoàn thành', '2026-10-10 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 170000.00, 68000.00, 102000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-10 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30027, 60010, 30006, 30006, '2026-10-15 08:00:00', '2026-10-16 08:00:00', 170000.00, 'Hoàn thành', '2026-10-14 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 170000.00, 68000.00, 102000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-14 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30028, 60010, 30007, 30007, '2026-10-01 08:00:00', '2026-10-02 08:00:00', 250000.00, 'Hoàn thành', '2026-09-30 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-09-30 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30029, 60011, 30007, 30007, '2026-10-05 08:00:00', '2026-10-06 08:00:00', 250000.00, 'Hoàn thành', '2026-10-04 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-04 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30030, 60002, 30007, 30007, '2026-10-09 08:00:00', '2026-10-10 08:00:00', 250000.00, 'Hoàn thành', '2026-10-08 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-08 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30031, 60003, 30007, 30007, '2026-10-13 08:00:00', '2026-10-14 08:00:00', 250000.00, 'Hoàn thành', '2026-10-12 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-12 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30032, 60004, 30007, 30007, '2026-10-17 08:00:00', '2026-10-18 08:00:00', 250000.00, 'Hoàn thành', '2026-10-16 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-16 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30033, 60003, 30008, 30008, '2026-10-02 08:00:00', '2026-10-03 08:00:00', 130000.00, 'Hoàn thành', '2026-10-01 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 130000.00, 52000.00, 78000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-01 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30034, 60004, 30008, 30008, '2026-10-06 08:00:00', '2026-10-07 08:00:00', 130000.00, 'Hoàn thành', '2026-10-05 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 130000.00, 52000.00, 78000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-05 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30035, 60005, 30008, 30008, '2026-10-10 08:00:00', '2026-10-11 08:00:00', 130000.00, 'Hoàn thành', '2026-10-09 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 130000.00, 52000.00, 78000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-09 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30036, 60006, 30009, 30009, '2026-10-03 08:00:00', '2026-10-04 08:00:00', 160000.00, 'Hoàn thành', '2026-10-02 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 160000.00, 64000.00, 96000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-02 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30037, 60007, 30009, 30009, '2026-10-07 08:00:00', '2026-10-08 08:00:00', 160000.00, 'Hoàn thành', '2026-10-06 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 160000.00, 64000.00, 96000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-06 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30038, 60008, 30009, 30009, '2026-10-11 08:00:00', '2026-10-12 08:00:00', 160000.00, 'Hoàn thành', '2026-10-10 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 160000.00, 64000.00, 96000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-10 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30039, 60009, 30009, 30009, '2026-10-15 08:00:00', '2026-10-16 08:00:00', 160000.00, 'Hoàn thành', '2026-10-14 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 160000.00, 64000.00, 96000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-14 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30040, 60010, 30009, 30009, '2026-10-19 08:00:00', '2026-10-20 08:00:00', 160000.00, 'Hoàn thành', '2026-10-18 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 160000.00, 64000.00, 96000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-18 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30041, 60009, 30010, 30010, '2026-10-01 08:00:00', '2026-10-02 08:00:00', 140000.00, 'Hoàn thành', '2026-09-30 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 140000.00, 56000.00, 84000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-09-30 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30042, 60010, 30010, 30010, '2026-10-05 08:00:00', '2026-10-06 08:00:00', 140000.00, 'Hoàn thành', '2026-10-04 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 140000.00, 56000.00, 84000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-04 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30043, 60011, 30010, 30010, '2026-10-09 08:00:00', '2026-10-10 08:00:00', 140000.00, 'Hoàn thành', '2026-10-08 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 140000.00, 56000.00, 84000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-08 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30044, 60002, 30010, 30010, '2026-10-13 08:00:00', '2026-10-14 08:00:00', 140000.00, 'Hoàn thành', '2026-10-12 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 140000.00, 56000.00, 84000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-12 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30045, 60002, 30011, 30011, '2026-10-02 08:00:00', '2026-10-03 08:00:00', 250000.00, 'Hoàn thành', '2026-10-01 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-01 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30046, 60003, 30011, 30011, '2026-10-06 08:00:00', '2026-10-07 08:00:00', 250000.00, 'Hoàn thành', '2026-10-05 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-05 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30047, 60004, 30011, 30011, '2026-10-10 08:00:00', '2026-10-11 08:00:00', 250000.00, 'Hoàn thành', '2026-10-09 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-09 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30048, 60005, 30011, 30011, '2026-10-14 08:00:00', '2026-10-15 08:00:00', 250000.00, 'Hoàn thành', '2026-10-13 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 250000.00, 100000.00, 150000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-13 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30049, 60005, 30012, 30012, '2026-10-03 08:00:00', '2026-10-04 08:00:00', 850000.00, 'Hoàn thành', '2026-10-02 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 850000.00, 340000.00, 510000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-02 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30050, 60006, 30012, 30012, '2026-10-07 08:00:00', '2026-10-08 08:00:00', 850000.00, 'Hoàn thành', '2026-10-06 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 850000.00, 340000.00, 510000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-06 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30051, 60007, 30012, 30012, '2026-10-11 08:00:00', '2026-10-12 08:00:00', 850000.00, 'Hoàn thành', '2026-10-10 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 850000.00, 340000.00, 510000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-10 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(30052, 60008, 30012, 30012, '2026-10-15 08:00:00', '2026-10-16 08:00:00', 850000.00, 'Hoàn thành', '2026-10-14 08:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 850000.00, 340000.00, 510000.00, 'Đơn hàng mẫu đã hoàn thành', NULL, '2026-10-14 20:00:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(60001, 3, 30001, 30001, '2026-12-02 11:00:00', '2026-12-02 18:00:00', 1260000.00, 'Đã hủy', '2026-11-28 18:23:50', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 1260000.00, 504000.00, 756000.00, NULL, '2026-11-28 18:53:50', NULL, NULL, NULL, '2026-11-28 18:53:59', 'Hết thời gian giữ chỗ nhưng chưa thanh toán', 0.00, 0.00, 12.00, 0.00),
(60002, 3, 30003, 30003, '2026-12-02 16:00:00', '2026-12-02 21:00:00', 1000000.00, 'Đã hủy', '2026-11-28 18:24:27', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 1000000.00, 400000.00, 600000.00, NULL, '2026-11-28 18:54:27', NULL, NULL, NULL, '2026-11-28 18:54:31', 'Hết thời gian giữ chỗ nhưng chưa thanh toán', 0.00, 0.00, 12.00, 0.00),
(60003, 3, 30005, 30005, '2026-12-02 16:00:00', '2026-12-02 18:00:00', 380000.00, 'Đã hủy', '2026-11-28 18:35:56', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 380000.00, 152000.00, 228000.00, NULL, '2026-11-28 19:05:56', NULL, NULL, NULL, '2026-11-28 19:00:44', 'Khách hàng chủ động hủy đơn', 0.00, 0.00, 12.00, 0.00),
(60004, 3, 30003, 30003, '2026-11-30 10:00:00', '2026-11-30 15:00:00', 1000000.00, 'Đang thuê', '2026-11-28 18:59:27', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 1000000.00, 400000.00, 600000.00, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(90001, 3, 30007, 30007, '2026-12-01 16:00:00', '2026-12-01 18:00:00', 562200.00, 'Đã hủy', '2026-11-29 17:27:30', 'Giao tận nơi', 'Cầu Rồng, Đường Võ Văn Kiệt, An Hải, Đà Nẵng, Việt Nam', 3.22, 62200.00, 500000.00, 224880.00, 337320.00, NULL, '2026-11-29 17:57:30', NULL, NULL, NULL, '2026-11-29 17:57:30', 'Hết thời gian giữ chỗ nhưng chưa thanh toán', 0.00, 0.00, 12.00, 0.00),
(90002, 3, 30001, 30001, '2026-12-02 10:00:00', '2026-12-02 15:00:00', 962200.00, 'Đã hủy', '2026-11-29 17:39:03', 'Giao tận nơi', 'Cầu Rồng, Đường Võ Văn Kiệt, An Hải, Đà Nẵng, Việt Nam', 3.22, 62200.00, 900000.00, 384880.00, 577320.00, NULL, '2026-11-29 18:09:03', NULL, NULL, NULL, '2026-11-29 18:09:18', 'Hết thời gian giữ chỗ nhưng chưa thanh toán', 0.00, 0.00, 12.00, 0.00),
(90003, 60002, 30001, 30001, '2026-11-03 08:00:00', '2026-11-03 12:00:00', 720000.00, 'Hoàn thành', '2026-11-03 05:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 720000.00, 288000.00, 432000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-03 05:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 86400.00),
(90004, 60003, 30002, 30002, '2026-11-05 09:00:00', '2026-11-05 15:00:00', 1370000.00, 'Hoàn thành', '2026-11-05 06:00:00', 'Giao tận nơi', 'Quận Hải Châu, Đà Nẵng', 2.00, 50000.00, 1320000.00, 548000.00, 822000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-05 06:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 158400.00),
(90005, 60004, 30003, 30003, '2026-11-07 10:00:00', '2026-11-07 15:00:00', 1000000.00, 'Hoàn thành', '2026-11-07 07:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 1000000.00, 400000.00, 600000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-07 07:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 120000.00),
(90006, 60005, 30004, 30004, '2026-11-08 08:00:00', '2026-11-08 16:00:00', 2300000.00, 'Hoàn thành', '2026-11-08 05:00:00', 'Giao tận nơi', 'Quận Hải Châu, Đà Nẵng', 2.00, 60000.00, 2240000.00, 920000.00, 1380000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-08 05:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 268800.00),
(90007, 60006, 30005, 30005, '2026-11-10 09:00:00', '2026-11-10 13:00:00', 760000.00, 'Hoàn thành', '2026-11-10 06:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 760000.00, 304000.00, 456000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-10 06:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 91200.00),
(90008, 60007, 30006, 30006, '2026-11-12 10:00:00', '2026-11-12 15:00:00', 895000.00, 'Hoàn thành', '2026-11-12 07:00:00', 'Giao tận nơi', 'Quận Hải Châu, Đà Nẵng', 2.00, 45000.00, 850000.00, 358000.00, 537000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-12 07:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 102000.00),
(90009, 60008, 30007, 30007, '2026-11-14 08:00:00', '2026-11-14 14:00:00', 1500000.00, 'Hoàn thành', '2026-11-14 05:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 1500000.00, 600000.00, 900000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-14 05:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 180000.00),
(90010, 60009, 30008, 30008, '2026-11-15 09:00:00', '2026-11-15 12:00:00', 440000.00, 'Hoàn thành', '2026-11-15 06:00:00', 'Giao tận nơi', 'Quận Hải Châu, Đà Nẵng', 2.00, 50000.00, 390000.00, 176000.00, 264000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-15 06:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 46800.00),
(90011, 60010, 30009, 30009, '2026-11-17 10:00:00', '2026-11-17 15:00:00', 800000.00, 'Hoàn thành', '2026-11-17 07:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 800000.00, 320000.00, 480000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-17 07:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 96000.00),
(90012, 60011, 30010, 30010, '2026-11-19 08:00:00', '2026-11-19 12:00:00', 615000.00, 'Hoàn thành', '2026-11-19 05:00:00', 'Giao tận nơi', 'Quận Hải Châu, Đà Nẵng', 2.00, 55000.00, 560000.00, 246000.00, 369000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-19 05:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 67200.00),
(90013, 60002, 30011, 30011, '2026-11-21 09:00:00', '2026-11-21 16:00:00', 1750000.00, 'Hoàn thành', '2026-11-21 06:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 1750000.00, 700000.00, 1050000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-21 06:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 210000.00),
(90014, 60003, 30012, 30012, '2026-11-22 10:00:00', '2026-11-22 16:00:00', 5140000.00, 'Hoàn thành', '2026-11-22 07:00:00', 'Giao tận nơi', 'Quận Hải Châu, Đà Nẵng', 2.00, 40000.00, 5100000.00, 2056000.00, 3084000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-22 07:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 612000.00),
(90015, 60004, 30001, 30001, '2026-11-24 08:00:00', '2026-11-24 13:00:00', 900000.00, 'Hoàn thành', '2026-11-24 05:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 900000.00, 360000.00, 540000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-24 05:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 108000.00),
(90016, 60005, 30002, 30002, '2026-11-26 09:00:00', '2026-11-26 13:00:00', 930000.00, 'Hoàn thành', '2026-11-26 06:00:00', 'Giao tận nơi', 'Quận Hải Châu, Đà Nẵng', 2.00, 50000.00, 880000.00, 372000.00, 558000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-26 06:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 105600.00),
(90017, 60006, 30003, 30003, '2026-11-28 10:00:00', '2026-11-28 16:00:00', 1200000.00, 'Hoàn thành', '2026-11-28 07:00:00', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 1200000.00, 480000.00, 720000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-28 07:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 144000.00),
(90018, 60007, 30004, 30004, '2026-11-29 08:00:00', '2026-11-29 16:00:00', 2305000.00, 'Hoàn thành', '2026-11-29 05:00:00', 'Giao tận nơi', 'Quận Hải Châu, Đà Nẵng', 2.00, 65000.00, 2240000.00, 922000.00, 1383000.00, '[SEED_NOV_2026_REPORT]', NULL, '2026-11-29 05:15:00', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 268800.00),
(120001, 3, 30001, 30001, '2026-12-02 14:00:00', '2026-12-02 18:00:00', 720000.00, 'Đang thuê', '2026-11-30 05:10:14', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 720000.00, 288000.00, 432000.00, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(150001, 3, 30001, 30001, '2026-12-05 13:00:00', '2026-12-05 17:00:00', 720000.00, 'Đang thuê', '2026-11-30 14:19:28', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 720000.00, 288000.00, 432000.00, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(150002, 3, 30005, 30005, '2026-12-02 13:00:00', '2026-12-02 20:00:00', 1330000.00, 'Đang thuê', '2026-11-30 14:38:10', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 1330000.00, 532000.00, 798000.00, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(180001, 3, 30001, 30001, '2026-11-29 14:00:00', '2026-11-29 19:00:00', 900000.00, 'Đã xác nhận', '2026-11-30 15:31:18', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 900000.00, 360000.00, 540000.00, NULL, '2026-11-30 16:01:18', '2026-11-30 16:01:16', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(180002, 3, 30001, 30001, '2026-11-30 15:00:00', '2026-11-30 20:00:00', 900000.00, 'Cửa hàng từ chối', '2026-11-30 15:34:09', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 900000.00, 360000.00, 540000.00, NULL, '2026-11-30 16:04:09', '2026-11-30 16:01:20', 'qfw', NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(180003, 90001, 30001, 30001, '2026-12-06 13:00:00', '2026-12-06 16:00:00', 540000.00, 'Đang thuê', '2026-11-30 15:50:56', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 540000.00, 216000.00, 324000.00, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(180004, 90002, 30011, 30011, '2026-12-02 10:00:00', '2026-12-02 13:00:00', 793500.00, 'Đã hủy', '2026-11-30 16:17:06', 'Giao tận nơi', 'Cầu Rồng, Đường Võ Văn Kiệt, An Hải, Đà Nẵng, Việt Nam', 1.35, 43500.00, 750000.00, 317400.00, 476100.00, 'SSSSSS', '2026-11-30 16:47:06', NULL, NULL, NULL, '2026-11-30 16:19:06', 'Khách hàng chủ động hủy đơn', 0.00, 0.00, 12.00, 0.00),
(180005, 90002, 30004, 30004, '2026-12-02 09:00:00', '2026-12-02 10:00:00', 280000.00, 'Đã xác nhận', '2026-11-30 16:23:42', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 280000.00, 112000.00, 168000.00, NULL, '2026-11-30 16:53:42', '2026-11-30 16:47:28', NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00),
(180006, 90001, 30004, 30004, '2026-12-09 10:00:00', '2026-12-09 21:00:00', 3080000.00, 'Đang thuê', '2026-11-30 16:39:53', 'Nhận tại cửa hàng', NULL, 0.00, 0.00, 3080000.00, 1232000.00, 1848000.00, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.00, 0.00, 12.00, 0.00);

-- Table: transactions (53 rows)
INSERT INTO `transactions` (`transaction_id`, `order_id`, `transaction_code`, `payment_method`, `amount`, `transaction_type`, `status`, `paid_at`) VALUES
(1, 30001, 'TXN-30001-1795852683', 'Chuyển khoản ngân hàng', 360000.00, 'Đặt cọc', 'Thành công', '2026-11-28 14:58:04'),
(2, 30002, 'TXN-30002-1795852878', 'Chuyển khoản ngân hàng', 360000.00, 'Đặt cọc', 'Thành công', '2026-11-28 15:01:19'),
(3, 30002, 'RF-30002-1795853313', 'Chuyển khoản ngân hàng', 360000.00, 'Hoàn cọc BR-04', 'Đã hoàn tiền', '2026-11-28 15:08:33'),
(4, 30003, 'TXN-30003-1795854582', 'Chuyển khoản ngân hàng', 392000.00, 'Đặt cọc', 'Thành công', '2026-11-28 15:29:42'),
(30001, 60002, 'PAYOS-6000290273', 'Chuyển khoản ngân hàng', 400000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(30002, 60002, 'PAYOS-6000290695', 'Chuyển khoản ngân hàng', 400000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(30003, 60003, 'PAYOS-6000390962', 'Chuyển khoản ngân hàng', 152000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(30004, 60004, 'PAYOS-6000492383', 'Chuyển khoản ngân hàng', 400000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(30005, 60004, 'TXN-60004-1795867195', 'Chuyển khoản ngân hàng', 400000.00, 'Đặt cọc', 'Thành công', '2026-11-28 18:59:56'),
(60001, 90002, 'PAYOS-9000274134', 'Chuyển khoản ngân hàng', 384880.00, 'Đặt cọc', 'Đang xử lý', NULL),
(60002, 90003, 'PAYOS-NOV-90003-DEP', 'Chuyển khoản ngân hàng', 288000.00, 'Đặt cọc', 'Thành công', '2026-11-03 05:05:00'),
(60003, 90003, 'TXN-NOV-90003-REM', 'Tiền mặt', 432000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-03 12:00:00'),
(60004, 90004, 'PAYOS-NOV-90004-DEP', 'Chuyển khoản ngân hàng', 548000.00, 'Đặt cọc', 'Thành công', '2026-11-05 06:05:00'),
(60005, 90004, 'TXN-NOV-90004-REM', 'Tiền mặt', 822000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-05 15:00:00'),
(60006, 90005, 'PAYOS-NOV-90005-DEP', 'Chuyển khoản ngân hàng', 400000.00, 'Đặt cọc', 'Thành công', '2026-11-07 07:05:00'),
(60007, 90005, 'TXN-NOV-90005-REM', 'Tiền mặt', 600000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-07 15:00:00'),
(60008, 90006, 'PAYOS-NOV-90006-DEP', 'Chuyển khoản ngân hàng', 920000.00, 'Đặt cọc', 'Thành công', '2026-11-08 05:05:00'),
(60009, 90006, 'TXN-NOV-90006-REM', 'Tiền mặt', 1380000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-08 16:00:00'),
(60010, 90007, 'PAYOS-NOV-90007-DEP', 'Chuyển khoản ngân hàng', 304000.00, 'Đặt cọc', 'Thành công', '2026-11-10 06:05:00'),
(60011, 90007, 'TXN-NOV-90007-REM', 'Tiền mặt', 456000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-10 13:00:00'),
(60012, 90008, 'PAYOS-NOV-90008-DEP', 'Chuyển khoản ngân hàng', 358000.00, 'Đặt cọc', 'Thành công', '2026-11-12 07:05:00'),
(60013, 90008, 'TXN-NOV-90008-REM', 'Tiền mặt', 537000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-12 15:00:00'),
(60014, 90009, 'PAYOS-NOV-90009-DEP', 'Chuyển khoản ngân hàng', 600000.00, 'Đặt cọc', 'Thành công', '2026-11-14 05:05:00'),
(60015, 90009, 'TXN-NOV-90009-REM', 'Tiền mặt', 900000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-14 14:00:00'),
(60016, 90010, 'PAYOS-NOV-90010-DEP', 'Chuyển khoản ngân hàng', 176000.00, 'Đặt cọc', 'Thành công', '2026-11-15 06:05:00'),
(60017, 90010, 'TXN-NOV-90010-REM', 'Tiền mặt', 264000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-15 12:00:00'),
(60018, 90011, 'PAYOS-NOV-90011-DEP', 'Chuyển khoản ngân hàng', 320000.00, 'Đặt cọc', 'Thành công', '2026-11-17 07:05:00'),
(60019, 90011, 'TXN-NOV-90011-REM', 'Tiền mặt', 480000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-17 15:00:00'),
(60020, 90012, 'PAYOS-NOV-90012-DEP', 'Chuyển khoản ngân hàng', 246000.00, 'Đặt cọc', 'Thành công', '2026-11-19 05:05:00'),
(60021, 90012, 'TXN-NOV-90012-REM', 'Tiền mặt', 369000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-19 12:00:00'),
(60022, 90013, 'PAYOS-NOV-90013-DEP', 'Chuyển khoản ngân hàng', 700000.00, 'Đặt cọc', 'Thành công', '2026-11-21 06:05:00'),
(60023, 90013, 'TXN-NOV-90013-REM', 'Tiền mặt', 1050000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-21 16:00:00'),
(60024, 90014, 'PAYOS-NOV-90014-DEP', 'Chuyển khoản ngân hàng', 2056000.00, 'Đặt cọc', 'Thành công', '2026-11-22 07:05:00'),
(60025, 90014, 'TXN-NOV-90014-REM', 'Tiền mặt', 3084000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-22 16:00:00'),
(60026, 90015, 'PAYOS-NOV-90015-DEP', 'Chuyển khoản ngân hàng', 360000.00, 'Đặt cọc', 'Thành công', '2026-11-24 05:05:00'),
(60027, 90015, 'TXN-NOV-90015-REM', 'Tiền mặt', 540000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-24 13:00:00'),
(60028, 90016, 'PAYOS-NOV-90016-DEP', 'Chuyển khoản ngân hàng', 372000.00, 'Đặt cọc', 'Thành công', '2026-11-26 06:05:00'),
(60029, 90016, 'TXN-NOV-90016-REM', 'Tiền mặt', 558000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-26 13:00:00'),
(60030, 90017, 'PAYOS-NOV-90017-DEP', 'Chuyển khoản ngân hàng', 480000.00, 'Đặt cọc', 'Thành công', '2026-11-28 07:05:00'),
(60031, 90017, 'TXN-NOV-90017-REM', 'Tiền mặt', 720000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-28 16:00:00'),
(60032, 90018, 'PAYOS-NOV-90018-DEP', 'Chuyển khoản ngân hàng', 922000.00, 'Đặt cọc', 'Thành công', '2026-11-29 05:05:00'),
(60033, 90018, 'TXN-NOV-90018-REM', 'Tiền mặt', 1383000.00, 'Thanh toán phần còn lại', 'Thành công', '2026-11-29 16:00:00'),
(90001, 120001, 'PAYOS-12000115421', 'Chuyển khoản ngân hàng', 288000.00, 'Đặt cọc', 'Thành công', '2026-11-30 05:12:17'),
(120001, 150001, 'PAYOS-15000148380', 'Chuyển khoản ngân hàng', 288000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(120002, 150001, 'TXN-150001-1796023185', 'Chuyển khoản ngân hàng', 288000.00, 'Đặt cọc', 'Thành công', '2026-11-30 14:19:45'),
(120003, 150002, 'PAYOS-15000249499', 'Chuyển khoản ngân hàng', 532000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(120004, 150002, 'TXN-150002-1796024303', 'Chuyển khoản ngân hàng', 532000.00, 'Đặt cọc', 'Thành công', '2026-11-30 14:38:23'),
(150001, 180002, 'PAYOS-18000252863', 'Chuyển khoản ngân hàng', 360000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(150002, 180003, 'PAYOS-18000354011', 'Chuyển khoản ngân hàng', 216000.00, 'Đặt cọc', 'Thành công', '2026-11-30 15:58:28'),
(150003, 180004, 'PAYOS-18000455458', 'Chuyển khoản ngân hàng', 317400.00, 'Đặt cọc', 'Đang xử lý', NULL),
(150004, 180005, 'PAYOS-18000555832', 'Chuyển khoản ngân hàng', 112000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(150005, 180006, 'PAYOS-18000656809', 'Chuyển khoản ngân hàng', 1232000.00, 'Đặt cọc', 'Đang xử lý', NULL),
(150006, 180006, 'TXN-180006-1796031613', 'Chuyển khoản ngân hàng', 1232000.00, 'Đặt cọc', 'Thành công', '2026-11-30 16:40:13');

-- Table: reviews (49 rows)
INSERT INTO `reviews` (`review_id`, `order_id`, `reviewer_id`, `rating`, `comment`, `created_at`) VALUES
(1, 30004, 60002, 5, 'Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.', '2026-10-02 10:00:00'),
(2, 30005, 60003, 5, 'Xe chạy rất êm, sạch sẽ và tiết kiệm xăng. Chủ xe hỗ trợ nhiệt tình!', '2026-10-06 10:00:00'),
(3, 30006, 60004, 4, 'Xe chạy ổn định, tiết kiệm nhiên liệu, thủ tục nhận xe nhanh.', '2026-10-10 10:00:00'),
(4, 30007, 60005, 5, 'Xe chạy rất êm, sạch sẽ và tiết kiệm xăng. Chủ xe hỗ trợ nhiệt tình!', '2026-10-14 10:00:00'),
(5, 30008, 60005, 5, 'Rất hài lòng với chất lượng xe, sẽ tiếp tục ủng hộ lần sau!', '2026-10-03 10:00:00'),
(6, 30009, 60006, 4, 'Xe đi êm, phù hợp di chuyển trong thành phố, khá hài lòng.', '2026-10-07 10:00:00'),
(7, 30010, 60007, 5, 'Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.', '2026-10-11 10:00:00'),
(8, 30011, 60008, 5, 'Động cơ khỏe, phanh và đèn hoạt động tốt, đi đường dài rất yên tâm.', '2026-10-04 10:00:00'),
(9, 30012, 60009, 5, 'Chủ cửa hàng thân thiện, thủ tục đơn giản, xe vận hành mượt mà.', '2026-10-08 10:00:00'),
(10, 30013, 60010, 5, 'Rất hài lòng với chất lượng xe, sẽ tiếp tục ủng hộ lần sau!', '2026-10-12 10:00:00'),
(11, 30014, 60011, 5, 'Xe chạy rất êm, sạch sẽ và tiết kiệm xăng. Chủ xe hỗ trợ nhiệt tình!', '2026-10-16 10:00:00'),
(12, 30015, 60011, 4, 'Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.', '2026-10-02 10:00:00'),
(13, 30016, 60002, 5, 'Rất hài lòng với chất lượng xe, sẽ tiếp tục ủng hộ lần sau!', '2026-10-06 10:00:00'),
(14, 30017, 60003, 4, 'Chất lượng xe tốt trong tầm giá, giao xe đúng hẹn.', '2026-10-10 10:00:00'),
(15, 30018, 60004, 5, 'Xe chạy rất êm, sạch sẽ và tiết kiệm xăng. Chủ xe hỗ trợ nhiệt tình!', '2026-10-14 10:00:00'),
(16, 30019, 60004, 5, 'Rất hài lòng với chất lượng xe, sẽ tiếp tục ủng hộ lần sau!', '2026-10-03 10:00:00'),
(17, 30020, 60005, 5, 'Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.', '2026-10-07 10:00:00'),
(18, 30021, 60006, 4, 'Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.', '2026-10-11 10:00:00'),
(19, 30022, 60007, 5, 'Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.', '2026-10-15 10:00:00'),
(20, 30023, 60008, 5, 'Động cơ khỏe, phanh và đèn hoạt động tốt, đi đường dài rất yên tâm.', '2026-10-19 10:00:00'),
(21, 30024, 60007, 4, 'Chất lượng xe tốt trong tầm giá, giao xe đúng hẹn.', '2026-10-04 10:00:00'),
(22, 30025, 60008, 4, 'Xe chạy ổn định, tiết kiệm nhiên liệu, thủ tục nhận xe nhanh.', '2026-10-08 10:00:00'),
(23, 30026, 60009, 5, 'Chủ cửa hàng thân thiện, thủ tục đơn giản, xe vận hành mượt mà.', '2026-10-12 10:00:00'),
(24, 30027, 60010, 4, 'Xe chạy ổn định, tiết kiệm nhiên liệu, thủ tục nhận xe nhanh.', '2026-10-16 10:00:00'),
(25, 30028, 60010, 5, 'Xe mới, nhận trả xe nhanh gọn, đúng giờ. Rất đáng trải nghiệm.', '2026-10-02 10:00:00'),
(26, 30029, 60011, 4, 'Xe đi êm, phù hợp di chuyển trong thành phố, khá hài lòng.', '2026-10-06 10:00:00'),
(27, 30030, 60002, 5, 'Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.', '2026-10-10 10:00:00'),
(28, 30031, 60003, 4, 'Xe đi êm, phù hợp di chuyển trong thành phố, khá hài lòng.', '2026-10-14 10:00:00'),
(29, 30032, 60004, 5, 'Chủ cửa hàng thân thiện, thủ tục đơn giản, xe vận hành mượt mà.', '2026-10-18 10:00:00'),
(30, 30033, 60003, 4, 'Chất lượng xe tốt trong tầm giá, giao xe đúng hẹn.', '2026-10-03 10:00:00'),
(31, 30034, 60004, 5, 'Xe mới, nhận trả xe nhanh gọn, đúng giờ. Rất đáng trải nghiệm.', '2026-10-07 10:00:00'),
(32, 30035, 60005, 4, 'Xe chạy ổn định, tiết kiệm nhiên liệu, thủ tục nhận xe nhanh.', '2026-10-11 10:00:00'),
(33, 30036, 60006, 5, 'Rất hài lòng với chất lượng xe, sẽ tiếp tục ủng hộ lần sau!', '2026-10-04 10:00:00'),
(34, 30037, 60007, 5, 'Động cơ khỏe, phanh và đèn hoạt động tốt, đi đường dài rất yên tâm.', '2026-10-08 10:00:00'),
(35, 30038, 60008, 4, 'Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.', '2026-10-12 10:00:00'),
(36, 30039, 60009, 4, 'Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.', '2026-10-16 10:00:00'),
(37, 30040, 60010, 5, 'Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.', '2026-10-20 10:00:00'),
(38, 30041, 60009, 4, 'Xe chạy ổn định, tiết kiệm nhiên liệu, thủ tục nhận xe nhanh.', '2026-10-02 10:00:00'),
(39, 30042, 60010, 4, 'Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.', '2026-10-06 10:00:00'),
(40, 30043, 60011, 4, 'Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.', '2026-10-10 10:00:00'),
(41, 30044, 60002, 5, 'Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.', '2026-10-14 10:00:00'),
(42, 30045, 60002, 5, 'Dịch vụ tuyệt vời, xe đẹp như hình, giá cả hợp lý.', '2026-10-03 10:00:00'),
(43, 30046, 60003, 5, 'Động cơ khỏe, phanh và đèn hoạt động tốt, đi đường dài rất yên tâm.', '2026-10-07 10:00:00'),
(44, 30047, 60004, 5, 'Động cơ khỏe, phanh và đèn hoạt động tốt, đi đường dài rất yên tâm.', '2026-10-11 10:00:00'),
(45, 30048, 60005, 4, 'Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.', '2026-10-15 10:00:00'),
(46, 30049, 60005, 5, 'Rất hài lòng với chất lượng xe, sẽ tiếp tục ủng hộ lần sau!', '2026-10-04 10:00:00'),
(47, 30050, 60006, 4, 'Xe sạch đẹp, vận hành tốt, nhân viên tư vấn nhiệt tình.', '2026-10-08 10:00:00'),
(48, 30051, 60007, 5, 'Chủ cửa hàng thân thiện, thủ tục đơn giản, xe vận hành mượt mà.', '2026-10-12 10:00:00'),
(49, 30052, 60008, 5, 'Chủ cửa hàng thân thiện, thủ tục đơn giản, xe vận hành mượt mà.', '2026-10-16 10:00:00');

-- Table: images (13 rows)
INSERT INTO `images` (`image_id`, `vehicle_id`, `handover_id`, `review_id`, `complaint_id`, `img_url`, `img_type`, `upload_at`) VALUES
(1, 1, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795627233/vehicles/store_1/6c6ea22f3f7746f7a73658ecc9ca53b7.jpg', 'vehicle', '2026-11-26 00:20:34'),
(30001, 30001, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795665785/vehicles/store_1/8ea76e42953d453f8d0554aa748081c7.jpg', 'vehicle', '2026-11-26 11:03:06'),
(30002, 30002, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795665855/vehicles/store_1/4ab80d1163a441ab83e4cd75d50a7061.jpg', 'vehicle', '2026-11-26 11:04:17'),
(30003, 30003, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795665907/vehicles/store_1/255f5ce68a73422eb55ac91cc54d4241.jpg', 'vehicle', '2026-11-26 11:05:09'),
(30004, 30004, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666101/vehicles/store_1/5bfe4b93f1ca4ac78e339c708089667c.jpg', 'vehicle', '2026-11-26 11:08:23'),
(30005, 30005, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666190/vehicles/store_1/9d0f28eb0e9e454db91160124792164c.jpg', 'vehicle', '2026-11-26 11:09:53'),
(30006, 30006, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666241/vehicles/store_1/47e785754929476896dae98a31ca7474.jpg', 'vehicle', '2026-11-26 11:10:43'),
(30007, 30007, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666277/vehicles/store_1/3e9e3d2bd7e14116a97def1ce4f8e7c9.jpg', 'vehicle', '2026-11-26 11:11:19'),
(30008, 30008, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666316/vehicles/store_1/80c29bcbfbcf4a208f1d3ad469fd139c.jpg', 'vehicle', '2026-11-26 11:11:58'),
(30009, 30009, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666371/vehicles/store_1/ab7d77f92f5e451e9111e6762594f4dc.jpg', 'vehicle', '2026-11-26 11:12:52'),
(30010, 30010, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666409/vehicles/store_1/fd7d6435d5a745b585d950373e2c9cf8.jpg', 'vehicle', '2026-11-26 11:13:31'),
(30011, 30011, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666452/vehicles/store_1/53706593f76743738f872f0b46a26df1.jpg', 'vehicle', '2026-11-26 11:14:14'),
(30012, 30012, NULL, NULL, NULL, 'https://res.cloudinary.com/g1pkyb87/image/upload/v1795666490/vehicles/store_1/bd5e28e40bc84239a135bf1036362786.jpg', 'vehicle', '2026-11-26 11:14:52');

-- Table: verifiable_information (2 rows)
INSERT INTO `verifiable_information` (`information_id`, `img_id_card_before`, `img_id_card_after`, `status`, `rejected_reason`, `verified_at`, `verified_by`) VALUES
(90001, 'https://res.cloudinary.com/g1pkyb87/image/private/s--2XkOD1C3--/v1796053758/kyc/u_90001/cccd_front_8b7dc7efa6174813bfbec56bba645a6f.png', 'https://res.cloudinary.com/g1pkyb87/image/private/s--P2Pszeyu--/v1796053761/kyc/u_90001/cccd_back_b9e2d683c0684f6b9f3b3a862f5464d2.png', 'Đang chờ', NULL, NULL, NULL),
(90002, 'https://res.cloudinary.com/g1pkyb87/image/private/s--J_xdp192--/v1796055178/kyc/u_90002/cccd_front_bcd1701af21949c88bee7bbcff1493d6.png', 'https://res.cloudinary.com/g1pkyb87/image/private/s--PdFKo91h--/v1796055181/kyc/u_90002/cccd_back_59ce4c0971524c39adfb021f7d403006.png', 'Đang chờ', NULL, NULL, NULL);

-- Table: favorite_vehicles (2 rows)
INSERT INTO `favorite_vehicles` (`favorite_id`, `user_id`, `vehicle_id`, `created_at`) VALUES
(4, 3, 30001, '2026-11-28 22:59:43'),
(5, 3, 30002, '2026-11-28 22:59:45');

-- Table: driver's_license (3 rows)
INSERT INTO `driver's_license` (`drivers_license_id`, `user_id`, `license_number`, `license_class`, `issue_date`, `expiry_date`, `rejected_reason`, `verified_at`, `verification_status`, `verified_by`, `img_license_front`, `img_license_back`) VALUES
(1, 3, '11111', 'A1', '2022-01-01 00:00:00', '2032-01-01 00:00:00', NULL, '2026-11-28 14:57:22', 'Đã xác thực', 5, 'https://res.cloudinary.com/g1pkyb87/image/private/s--oHaUtnPe--/v1795877797/kyc/u_3/gplx_front_fa9c4b69623c47758b9c9adc98620fc0.png', NULL),
(30001, 90001, '5131165135', 'A1', '2022-01-01 00:00:00', '2032-01-01 00:00:00', NULL, '2026-11-30 15:50:09', 'Đã xác thực', 5, 'https://res.cloudinary.com/g1pkyb87/image/private/s--gUFb0dC9--/v1796053772/kyc/u_90001/gplx_front_7676fb093403437b9042f95222799ce4.png', NULL),
(30002, 90002, '5427345263542734', 'A1', '2022-01-01 00:00:00', '2032-01-01 00:00:00', NULL, '2026-11-30 16:14:56', 'Đã xác thực', 5, 'https://res.cloudinary.com/g1pkyb87/image/private/s--gI1TSoiO--/v1796055276/kyc/u_90002/gplx_front_fd44d5a4d63f403bab27d6bb57b9f05f.png', NULL);

-- Table: personal_data_access_logs (29 rows)
INSERT INTO `personal_data_access_logs` (`log_id`, `accessor_id`, `target_user_id`, `data_type`, `action`, `reason`, `ip_address`, `user_agent`, `accessed_at`) VALUES
(1, 3, 3, 'USER_PROFILE', 'UPDATE', 'Người dùng cập nhật họ tên, ngày sinh, địa chỉ hồ sơ cá nhân', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-27 15:56:05'),
(30001, 5, 3, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:51:54'),
(30002, 5, 3, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:51:56'),
(30003, 5, 3, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:51:58'),
(30004, 5, 3, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:52:00'),
(30005, 5, 3, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:52:00'),
(30006, 3, 3, 'DRIVER_LICENSE_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh và thông tin giấy phép lái xe lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:56:32'),
(30007, 3, 3, 'DRIVER_LICENSE_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh và thông tin giấy phép lái xe lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:56:41'),
(30008, 3, 3, 'USER_PROFILE', 'UPDATE', 'Người dùng cập nhật họ tên, ngày sinh, địa chỉ hồ sơ cá nhân', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:56:46'),
(30009, 5, 3, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-28 14:57:22'),
(60001, 90001, 90001, 'DRIVER_LICENSE_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh và thông tin giấy phép lái xe lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:48:12'),
(60002, 90001, 90001, 'ID_CARD_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh CCCD lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:48:35'),
(60003, 90001, 90001, 'ID_CARD_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh CCCD lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:48:44'),
(60004, 90001, 90001, 'ID_CARD_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh CCCD lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:48:53'),
(60005, 90001, 90001, 'ID_CARD_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh CCCD lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:49:47'),
(60006, 90001, 90001, 'DRIVER_LICENSE_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh và thông tin giấy phép lái xe lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:49:54'),
(60007, 90001, 90001, 'USER_PROFILE', 'UPDATE', 'Người dùng cập nhật họ tên, ngày sinh, địa chỉ hồ sơ cá nhân', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:49:58'),
(60008, 5, 90001, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:50:06'),
(60009, 5, 90001, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 15:50:09'),
(60010, 90002, 90002, 'DRIVER_LICENSE_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh và thông tin giấy phép lái xe lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0', '2026-11-30 16:12:24'),
(60011, 90002, 90002, 'ID_CARD_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh CCCD lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0', '2026-11-30 16:12:49'),
(60012, 90002, 90002, 'ID_CARD_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh CCCD lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0', '2026-11-30 16:12:56'),
(60013, 90002, 90002, 'ID_CARD_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh CCCD lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0', '2026-11-30 16:13:07'),
(60014, 90002, 90002, 'DRIVER_LICENSE_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh và thông tin giấy phép lái xe lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0', '2026-11-30 16:13:18'),
(60015, 90002, 90002, 'DRIVER_LICENSE_DOCUMENT', 'UPDATE', 'Người dùng tải ảnh và thông tin giấy phép lái xe lên Cloudinary', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0', '2026-11-30 16:14:40'),
(60016, 90002, 90002, 'USER_PROFILE', 'UPDATE', 'Người dùng cập nhật họ tên, ngày sinh, địa chỉ hồ sơ cá nhân', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36 Edg/158.0.0.0', '2026-11-30 16:14:44'),
(60017, 5, 90002, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 16:14:53'),
(60018, 5, 90002, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 16:14:55'),
(60019, 5, 90002, 'DRIVERS_LICENSE', 'APPROVE', 'Duyệt hồ sơ giấy phép lái xe', '127.0.0.1', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36', '2026-11-30 16:14:56');

-- Table: weekly_reconciliations (4 rows)
INSERT INTO `weekly_reconciliations` (`reconciliation_id`, `store_id`, `week_start`, `week_end`, `order_count`, `total_rental_amount`, `total_delivery_fee`, `gross_revenue`, `commission_rate`, `commission_amount`, `net_payout`, `status`, `generated_at`) VALUES
(1, 1, '2026-11-02', '2026-11-08', 4, 5280000.00, 110000.00, 5390000.00, 12.00, 633600.00, 4756400.00, 'Đã chốt', '2026-11-29 18:12:18'),
(2, 1, '2026-11-09', '2026-11-15', 4, 3500000.00, 95000.00, 3595000.00, 12.00, 420000.00, 3175000.00, 'Đã chốt', '2026-11-29 18:12:22'),
(3, 1, '2026-11-16', '2026-11-22', 4, 8210000.00, 95000.00, 8305000.00, 12.00, 985200.00, 7319800.00, 'Đã chốt', '2026-11-29 18:12:26'),
(4, 1, '2026-11-23', '2026-11-29', 4, 5220000.00, 115000.00, 5335000.00, 12.00, 626400.00, 4708600.00, 'Đã chốt', '2026-11-29 18:12:30');
