-- Скрипт инициализации базы данных для Smart City Traffic Monitoring

CREATE DATABASE IF NOT EXISTS smart_city_traffic
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE smart_city_traffic;

-- 1. Таблица показаний датчиков
CREATE TABLE IF NOT EXISTS readings (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id       VARCHAR(64) NOT NULL,
    topic           VARCHAR(128) NOT NULL,
    run_id          VARCHAR(64) NOT NULL,
    sequence        INT NOT NULL,
    timestamp       DATETIME(3) NOT NULL,

    -- Поля трафика и окружающей среды (уточним при необходимости по словарю группы 5)
    vehicle_count   INT DEFAULT NULL,
    avg_speed       FLOAT DEFAULT NULL,
    occupancy       FLOAT DEFAULT NULL,
    queue_length    INT DEFAULT NULL,
    visibility      FLOAT DEFAULT NULL,

    -- Полный исходный JSON на случай дополнительных полей
    payload         JSON DEFAULT NULL,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Уникальный ключ для защиты от дубликатов
    UNIQUE KEY uq_topic_run_seq (topic, run_id, sequence),
    INDEX idx_device_time (device_id, timestamp)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. Таблица событий (тревоги, перегрузки, ошибки датчиков)
CREATE TABLE IF NOT EXISTS events (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    device_id       VARCHAR(64) NOT NULL,
    event_type      VARCHAR(64) NOT NULL,
    severity        VARCHAR(16) NOT NULL DEFAULT 'info',
    message         TEXT NOT NULL,
    timestamp       DATETIME(3) NOT NULL,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_event_device_time (device_id, timestamp),
    INDEX idx_event_type (event_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;