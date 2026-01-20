-- 创建数据库
CREATE DATABASE IF NOT EXISTS uitest CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE uitest;

-- 用户表
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    is_superuser BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_username (username),
    INDEX idx_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 项目表
CREATE TABLE IF NOT EXISTS projects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    platform ENUM('web', 'android', 'ios') NOT NULL,
    base_url VARCHAR(500) DEFAULT NULL,
    app_package VARCHAR(200) DEFAULT NULL,
    app_activity VARCHAR(200) DEFAULT NULL,
    config JSON,
    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_platform (platform),
    INDEX idx_created_by (created_by)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 截图表
CREATE TABLE IF NOT EXISTS screenshots (
    id INT AUTO_INCREMENT PRIMARY KEY,
    project_id INT NOT NULL,
    task_id INT NULL,
    file_name VARCHAR(255) NOT NULL DEFAULT '' COMMENT '文件名',
    file_path VARCHAR(500) NOT NULL,
    minio_path VARCHAR(500) NOT NULL DEFAULT '' COMMENT 'MinIO存储路径',
    file_size INT DEFAULT 0,
    width INT DEFAULT 0,
    height INT DEFAULT 0,
    page_title VARCHAR(200),
    page_url VARCHAR(500),
    platform ENUM('web', 'android', 'ios') NOT NULL,
    device_info JSON,
    app_package VARCHAR(200),
    app_activity VARCHAR(200),
    description TEXT,
    tags JSON,
    embedding_vector JSON,
    meta_data JSON,
    test_case_id INT NULL,
    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES test_tasks(id) ON DELETE SET NULL,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE NULL,
    INDEX idx_project_id (project_id),
    INDEX idx_task_id (task_id),
    INDEX idx_test_case_id (test_case_id),
    INDEX idx_platform (platform),
    INDEX idx_created_by (created_by),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 元素表（统一AI识别和手工维护的元素）
CREATE TABLE IF NOT EXISTS elements (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    project_id INT NOT NULL,
    platform ENUM('web','android','ios') NOT NULL,
    element_type VARCHAR(50) NOT NULL,
    locator_strategy ENUM('id','name','class','tag','xpath','css_selector','accessibility_id','ios_predicate','ios_class_chain') NOT NULL,
    locator_value VARCHAR(500) NOT NULL,
    description TEXT,
    page_name VARCHAR(100) DEFAULT NULL,
    is_required BOOLEAN DEFAULT FALSE,
    attributes JSON,
    screenshot_path VARCHAR(500) DEFAULT NULL,
    confidence_score DECIMAL(3,2) DEFAULT 0.00,

    -- AI识别相关字段
    screenshot_id INT NULL COMMENT '关联的截图ID（AI识别时使用）',
    element_text TEXT COMMENT 'AI识别的元素文本',
    element_position JSON COMMENT 'AI识别的元素位置',
    element_attributes JSON COMMENT 'AI识别的元素属性',
    confidence FLOAT COMMENT 'AI识别置信度',

    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE NULL,
    FOREIGN KEY (screenshot_id) REFERENCES screenshots(id) ON DELETE CASCADE,
    INDEX idx_project_id (project_id),
    INDEX idx_platform (platform),
    INDEX idx_element_type (element_type),
    INDEX idx_locator_strategy (locator_strategy),
    INDEX idx_page_name (page_name),
    INDEX idx_created_by (created_by),
    INDEX idx_screenshot_id (screenshot_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- 脚本生成任务表（需要在 test_cases 之前创建，因为 test_cases 有外键引用）
CREATE TABLE IF NOT EXISTS script_generation_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    project_id INT NOT NULL,
    task_name VARCHAR(200) NOT NULL,
    status ENUM('pending', 'running', 'paused', 'completed', 'failed', 'cancelled') DEFAULT 'pending',
    total_scenarios INT DEFAULT 0,
    completed_scenarios INT DEFAULT 0,
    current_scenario VARCHAR(200),
    progress_percentage FLOAT DEFAULT 0.0,
    scenarios JSON,
    screenshot_ids JSON,
    platform VARCHAR(20) NOT NULL,
    generation_config JSON,
    generated_test_case_ids JSON,
    generation_log TEXT,
    error_message TEXT,
    celery_task_id VARCHAR(100) UNIQUE,
    pause_data JSON,
    pause_time TIMESTAMP NULL,
    resume_time TIMESTAMP NULL,
    started_at TIMESTAMP NULL,
    completed_at TIMESTAMP NULL,
    total_tokens_used INT DEFAULT 0,
    total_cost FLOAT DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    INDEX idx_project_id (project_id),
    INDEX idx_status (status),
    INDEX idx_celery_task_id (celery_task_id),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 测试用例表（统一手工创建和AI生成的测试用例）
CREATE TABLE IF NOT EXISTS test_cases (
    id INT AUTO_INCREMENT PRIMARY KEY,
    project_id INT NOT NULL,
    name VARCHAR(200) NOT NULL,
    description TEXT,
    platform ENUM('web', 'android', 'ios') NOT NULL,

    -- 手工测试用例字段
    test_steps JSON COMMENT '测试步骤',
    expected_result TEXT COMMENT '预期结果',
    priority ENUM('low', 'medium', 'high', 'critical') DEFAULT 'medium' COMMENT '优先级',
    tags JSON COMMENT '标签',

    -- AI生成测试用例字段
    test_type VARCHAR(50) COMMENT '测试类型',
    script_content TEXT COMMENT '脚本内容',
    script_language VARCHAR(20) DEFAULT 'python' COMMENT '脚本语言',
    script_generation_task_id INT NULL COMMENT '脚本生成任务ID',

    -- 统一状态字段
    status ENUM('draft', 'active', 'failed', 'fixed', 'deprecated', 'archived') DEFAULT 'draft' COMMENT '测试用例状态',

    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (script_generation_task_id) REFERENCES script_generation_tasks(id) ON DELETE SET NULL,
    INDEX idx_project_id (project_id),
    INDEX idx_platform (platform),
    INDEX idx_priority (priority),
    INDEX idx_status (status),
    INDEX idx_created_by (created_by),
    INDEX idx_script_generation_task_id (script_generation_task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 测试任务表
CREATE TABLE IF NOT EXISTS test_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    project_id INT NOT NULL,
    platform ENUM('web', 'android', 'ios') NOT NULL,
    test_case_ids JSON,
    execution_type ENUM('immediate', 'scheduled') DEFAULT 'immediate',
    scheduled_time TIMESTAMP NULL,
    status ENUM('pending', 'running', 'paused', 'completed', 'failed', 'cancelled') DEFAULT 'pending',
    progress INT DEFAULT 0,
    result JSON,
    error_message TEXT,
    started_at TIMESTAMP NULL,
    completed_at TIMESTAMP NULL,
    created_by INT,

    -- 设备信息
    device_id VARCHAR(200) DEFAULT NULL,
    device_type VARCHAR(50) DEFAULT NULL,
    execution_log TEXT COMMENT '执行日志',

    task_type VARCHAR(50) DEFAULT 'test',
    crawl_config JSON,
    screenshot_count INT DEFAULT 0,
    total_screenshots INT DEFAULT 0,
    resume_data JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_project_id (project_id),
    INDEX idx_platform (platform),
    INDEX idx_status (status),
    INDEX idx_execution_type (execution_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 测试报告表
CREATE TABLE IF NOT EXISTS test_reports (
    id INT AUTO_INCREMENT PRIMARY KEY,
    task_id INT NOT NULL,
    project_id INT NULL,
    title VARCHAR(200) NOT NULL,
    report_type VARCHAR(50) DEFAULT 'allure',
    report_path VARCHAR(500),
    summary TEXT,
    total_cases INT DEFAULT 0,
    passed_cases INT DEFAULT 0,
    failed_cases INT DEFAULT 0,
    skipped_cases INT DEFAULT 0,
    total_tests INT DEFAULT 0,
    passed_tests INT DEFAULT 0,
    failed_tests INT DEFAULT 0,
    skipped_tests INT DEFAULT 0,
    pass_rate DECIMAL(5,2) DEFAULT 0.00,
    execution_time INT DEFAULT 0,
    duration FLOAT,
    start_time TIMESTAMP NULL,
    end_time TIMESTAMP NULL,
    test_results JSON,
    screenshots JSON,
    logs TEXT,
    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (task_id) REFERENCES test_tasks(id) ON DELETE CASCADE,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE SET NULL,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_task_id (task_id),
    INDEX idx_project_id (project_id),
    INDEX idx_created_by (created_by)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 插入初始管理员用户 (密码: admin123)
INSERT INTO users (username, email, hashed_password, full_name, is_superuser)
VALUES ('admin', 'admin@uitest.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj3bp.Gm.F5e', '系统管理员', TRUE)
ON DUPLICATE KEY UPDATE username=username;

INSERT INTO users (username, email, hashed_password, full_name, is_superuser)
VALUES ('demo', 'demo@uitest.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj3bp.Gm.F5e', '演示用户', FALSE)
ON DUPLICATE KEY UPDATE username=username;

-- 插入示例项目
INSERT INTO projects (name, description, platform, created_by) VALUES
('Web测试项目', 'Web应用自动化测试项目', 'web', 1),
('Android测试项目', 'Android应用自动化测试项目', 'android', 1),
('iOS测试项目', 'iOS应用自动化测试项目', 'ios', 1)
ON DUPLICATE KEY UPDATE name=name;

-- ============================================
-- 优化迁移脚本（8个优化点的数据库结构变更）
-- ============================================

-- 1. 数据一致性相关表
-- 数据同步记录表
CREATE TABLE IF NOT EXISTS data_sync_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    entity_type VARCHAR(50) NOT NULL COMMENT '实体类型：test_task, test_case, test_report',
    entity_id INT NOT NULL COMMENT '实体ID',
    sync_type ENUM('redis_to_db', 'db_to_redis', 'verify') NOT NULL COMMENT '同步类型',
    sync_status ENUM('success', 'failed', 'pending') DEFAULT 'pending',
    sync_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP COMMENT '同步时间',
    error_message TEXT COMMENT '错误信息',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_entity (entity_type, entity_id),
    INDEX idx_sync_time (sync_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. 测试用例版本管理表
CREATE TABLE IF NOT EXISTS test_case_versions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    test_case_id INT NOT NULL,
    version INT NOT NULL COMMENT '版本号',
    script_content TEXT COMMENT '脚本内容快照',
    change_reason VARCHAR(500) COMMENT '变更原因',
    changed_by INT COMMENT '变更人',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (test_case_id) REFERENCES test_cases(id) ON DELETE CASCADE,
    FOREIGN KEY (changed_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_test_case_id (test_case_id),
    INDEX idx_version (test_case_id, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. 测试用例与截图关联表
CREATE TABLE IF NOT EXISTS test_case_screenshots (
    id INT AUTO_INCREMENT PRIMARY KEY,
    test_case_id INT NOT NULL,
    screenshot_id INT NOT NULL,
    relationship_type ENUM('primary', 'reference', 'dependency') DEFAULT 'primary' COMMENT '关联类型',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (test_case_id) REFERENCES test_cases(id) ON DELETE CASCADE,
    FOREIGN KEY (screenshot_id) REFERENCES screenshots(id) ON DELETE CASCADE,
    UNIQUE KEY uk_test_case_screenshot (test_case_id, screenshot_id),
    INDEX idx_test_case_id (test_case_id),
    INDEX idx_screenshot_id (screenshot_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. 扩展测试用例状态
ALTER TABLE test_cases 
MODIFY COLUMN status ENUM('draft', 'active', 'failed', 'fixed', 'deprecated', 'archived') 
DEFAULT 'draft' COMMENT '测试用例状态';

-- 5. 扩展测试任务表，添加子状态和当前步骤
-- 使用存储过程来检查列是否存在（兼容 MySQL 8.0.19 之前的版本）
SET @dbname = DATABASE();
SET @tablename = 'test_tasks';
SET @preparedStatement = (SELECT IF(
  (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE
      (TABLE_SCHEMA = @dbname)
      AND (TABLE_NAME = @tablename)
      AND (COLUMN_NAME = 'sub_status')
  ) > 0,
  'SELECT 1',
  CONCAT('ALTER TABLE ', @tablename, ' ADD COLUMN sub_status VARCHAR(50) COMMENT ''子状态：preparing, initializing, running_tests, generating_report''')
));
PREPARE alterIfNotExists FROM @preparedStatement;
EXECUTE alterIfNotExists;
DEALLOCATE PREPARE alterIfNotExists;

SET @preparedStatement = (SELECT IF(
  (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE
      (TABLE_SCHEMA = @dbname)
      AND (TABLE_NAME = @tablename)
      AND (COLUMN_NAME = 'current_step')
  ) > 0,
  'SELECT 1',
  CONCAT('ALTER TABLE ', @tablename, ' ADD COLUMN current_step VARCHAR(200) COMMENT ''当前步骤描述''')
));
PREPARE alterIfNotExists FROM @preparedStatement;
EXECUTE alterIfNotExists;
DEALLOCATE PREPARE alterIfNotExists;

SET @preparedStatement = (SELECT IF(
  (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE
      (TABLE_SCHEMA = @dbname)
      AND (TABLE_NAME = @tablename)
      AND (COLUMN_NAME = 'estimated_time_remaining')
  ) > 0,
  'SELECT 1',
  CONCAT('ALTER TABLE ', @tablename, ' ADD COLUMN estimated_time_remaining INT COMMENT ''预计剩余时间（秒）''')
));
PREPARE alterIfNotExists FROM @preparedStatement;
EXECUTE alterIfNotExists;
DEALLOCATE PREPARE alterIfNotExists;

SET @preparedStatement = (SELECT IF(
  (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
    WHERE
      (TABLE_SCHEMA = @dbname)
      AND (TABLE_NAME = @tablename)
      AND (COLUMN_NAME = 'last_progress_update')
  ) > 0,
  'SELECT 1',
  CONCAT('ALTER TABLE ', @tablename, ' ADD COLUMN last_progress_update TIMESTAMP NULL COMMENT ''最后进度更新时间''')
));
PREPARE alterIfNotExists FROM @preparedStatement;
EXECUTE alterIfNotExists;
DEALLOCATE PREPARE alterIfNotExists;

-- 6. 测试执行历史表（用于趋势分析）
CREATE TABLE IF NOT EXISTS test_execution_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    test_case_id INT NOT NULL,
    task_id INT NOT NULL,
    execution_status ENUM('passed', 'failed', 'skipped', 'error') NOT NULL,
    execution_time FLOAT COMMENT '执行时间（秒）',
    error_message TEXT COMMENT '错误信息',
    error_category VARCHAR(50) COMMENT '错误分类',
    execution_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (test_case_id) REFERENCES test_cases(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES test_tasks(id) ON DELETE CASCADE,
    INDEX idx_test_case_id (test_case_id),
    INDEX idx_task_id (task_id),
    INDEX idx_execution_date (execution_date),
    INDEX idx_status (execution_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. 测试用例稳定性评分表
CREATE TABLE IF NOT EXISTS test_case_stability_scores (
    id INT AUTO_INCREMENT PRIMARY KEY,
    test_case_id INT NOT NULL,
    stability_score DECIMAL(5,2) COMMENT '稳定性评分（0-100）',
    pass_rate DECIMAL(5,2) COMMENT '通过率（0-100）',
    avg_execution_time FLOAT COMMENT '平均执行时间（秒）',
    failure_count INT DEFAULT 0 COMMENT '失败次数',
    total_executions INT DEFAULT 0 COMMENT '总执行次数',
    last_calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (test_case_id) REFERENCES test_cases(id) ON DELETE CASCADE,
    UNIQUE KEY uk_test_case_id (test_case_id),
    INDEX idx_stability_score (stability_score)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. 批量操作记录表
CREATE TABLE IF NOT EXISTS batch_operations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    operation_type VARCHAR(50) NOT NULL COMMENT '操作类型：delete, execute, update',
    entity_type VARCHAR(50) NOT NULL COMMENT '实体类型：test_case, test_task',
    total_count INT NOT NULL COMMENT '总数',
    success_count INT DEFAULT 0 COMMENT '成功数',
    failed_count INT DEFAULT 0 COMMENT '失败数',
    status ENUM('pending', 'running', 'completed', 'failed') DEFAULT 'pending',
    result JSON COMMENT '操作结果详情',
    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP NULL,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_status (status),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. 敏感信息加密配置表
CREATE TABLE IF NOT EXISTS encrypted_data (
    id INT AUTO_INCREMENT PRIMARY KEY,
    entity_type VARCHAR(50) NOT NULL,
    entity_id INT NOT NULL,
    field_name VARCHAR(50) NOT NULL,
    encrypted_value TEXT NOT NULL COMMENT '加密后的值',
    encryption_method VARCHAR(50) DEFAULT 'AES256',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_entity (entity_type, entity_id, field_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. WebSocket连接管理表
CREATE TABLE IF NOT EXISTS websocket_connections (
    id INT AUTO_INCREMENT PRIMARY KEY,
    connection_id VARCHAR(100) NOT NULL UNIQUE COMMENT '连接ID',
    user_id INT,
    task_id INT COMMENT '关联的任务ID',
    status ENUM('connected', 'disconnected') DEFAULT 'connected',
    connected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    disconnected_at TIMESTAMP NULL,
    last_heartbeat TIMESTAMP NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (task_id) REFERENCES test_tasks(id) ON DELETE SET NULL,
    INDEX idx_connection_id (connection_id),
    INDEX idx_user_id (user_id),
    INDEX idx_task_id (task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. 错误分类统计表
CREATE TABLE IF NOT EXISTS error_classification_stats (
    id INT AUTO_INCREMENT PRIMARY KEY,
    error_category VARCHAR(50) NOT NULL,
    error_count INT DEFAULT 0,
    last_occurrence TIMESTAMP NULL,
    resolution_count INT DEFAULT 0 COMMENT '已解决次数',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uk_error_category (error_category),
    INDEX idx_error_count (error_count)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- 后续添加的外键约束（需要等待所有表创建完成）
-- ============================================

-- 为 screenshots 表添加 test_case_id 外键约束
SET @dbname = DATABASE();
SET @preparedStatement = (SELECT IF(
  (
    SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS
    WHERE TABLE_SCHEMA = @dbname
    AND TABLE_NAME = 'screenshots'
    AND CONSTRAINT_NAME = 'fk_screenshots_test_case_id'
  ) = 0,
  'ALTER TABLE screenshots ADD CONSTRAINT fk_screenshots_test_case_id FOREIGN KEY (test_case_id) REFERENCES test_cases(id) ON DELETE SET NULL',
  'SELECT 1'
));
PREPARE addForeignKeyIfNotExists FROM @preparedStatement;
EXECUTE addForeignKeyIfNotExists;
DEALLOCATE PREPARE addForeignKeyIfNotExists;

