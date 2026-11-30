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
