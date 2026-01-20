-- 优化迁移脚本
-- 用于实现8个优化点的数据库结构变更

USE uitest;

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
ALTER TABLE test_tasks 
ADD COLUMN IF NOT EXISTS sub_status VARCHAR(50) COMMENT '子状态：preparing, initializing, running_tests, generating_report',
ADD COLUMN IF NOT EXISTS current_step VARCHAR(200) COMMENT '当前步骤描述',
ADD COLUMN IF NOT EXISTS estimated_time_remaining INT COMMENT '预计剩余时间（秒）',
ADD COLUMN IF NOT EXISTS last_progress_update TIMESTAMP NULL COMMENT '最后进度更新时间';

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

