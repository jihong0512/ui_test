-- MySQL初始化脚本
-- 创建数据库和用户，设置字符集

-- 设置字符集
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- 创建用户表
CREATE TABLE IF NOT EXISTS `users` (
    `id` int NOT NULL AUTO_INCREMENT,
    `username` varchar(50) NOT NULL,
    `email` varchar(100) DEFAULT NULL,
    `password_hash` varchar(255) NOT NULL,
    `full_name` varchar(100) DEFAULT NULL,
    `is_active` tinyint(1) DEFAULT '1',
    `is_superuser` tinyint(1) DEFAULT '0',
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `ix_users_username` (`username`),
    UNIQUE KEY `ix_users_email` (`email`),
    KEY `ix_users_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建项目表
CREATE TABLE IF NOT EXISTS `projects` (
    `id` int NOT NULL AUTO_INCREMENT,
    `name` varchar(200) NOT NULL,
    `description` text,
    `platform` enum('web','android','ios') NOT NULL,
    `base_url` varchar(500) DEFAULT NULL,
    `app_package` varchar(200) DEFAULT NULL,
    `app_activity` varchar(200) DEFAULT NULL,
    `config` json DEFAULT NULL,
    `created_by` int DEFAULT NULL,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_projects_platform` (`platform`),
    KEY `ix_projects_created_by` (`created_by`),
    KEY `fk_projects_created_by` (`created_by`),
    CONSTRAINT `fk_projects_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建测试任务表
CREATE TABLE IF NOT EXISTS `test_tasks` (
    `id` int NOT NULL AUTO_INCREMENT,
    `name` varchar(200) NOT NULL,
    `project_id` int DEFAULT NULL,
    `platform` enum('web','android','ios') NOT NULL,
    `test_case_ids` json DEFAULT NULL,
    `execution_type` enum('immediate','scheduled') DEFAULT 'immediate',
    `scheduled_time` datetime DEFAULT NULL,
    `device_id` varchar(200) DEFAULT NULL,
    `device_type` varchar(50) DEFAULT NULL,
    `execution_log` text,
    `status` enum('pending','running','paused','completed','failed','cancelled') DEFAULT 'pending',
    `progress` int DEFAULT '0',
    `result` json DEFAULT NULL,
    `error_message` text,
    `started_at` datetime DEFAULT NULL,
    `completed_at` datetime DEFAULT NULL,
    `created_by` int DEFAULT NULL,
    `task_type` varchar(50) DEFAULT 'test',
    `crawl_config` json DEFAULT NULL,
    `screenshot_count` int DEFAULT '0',
    `total_screenshots` int DEFAULT '0',
    `resume_data` json DEFAULT NULL,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_test_tasks_project_id` (`project_id`),
    KEY `ix_test_tasks_platform` (`platform`),
    KEY `ix_test_tasks_execution_type` (`execution_type`),
    KEY `ix_test_tasks_status` (`status`),
    KEY `ix_test_tasks_created_by` (`created_by`),
    KEY `fk_test_tasks_project_id` (`project_id`),
    KEY `fk_test_tasks_created_by` (`created_by`),
    CONSTRAINT `fk_test_tasks_project_id` FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_test_tasks_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建脚本生成任务表
CREATE TABLE IF NOT EXISTS `script_generation_tasks` (
    `id` int NOT NULL AUTO_INCREMENT,
    `project_id` int NOT NULL,
    `task_name` varchar(200) NOT NULL,
    `status` enum('pending','running','paused','completed','failed','cancelled') NOT NULL,
    `total_scenarios` int DEFAULT 0,
    `completed_scenarios` int DEFAULT 0,
    `current_scenario` varchar(200) DEFAULT NULL,
    `progress_percentage` float DEFAULT 0.0,
    `scenarios` json DEFAULT NULL,
    `screenshot_ids` json DEFAULT NULL,
    `platform` varchar(20) NOT NULL,
    `generation_config` json DEFAULT NULL,
    `generated_test_case_ids` json DEFAULT NULL,
    `generation_log` text,
    `error_message` text,
    `celery_task_id` varchar(100) DEFAULT NULL,
    `pause_data` json DEFAULT NULL,
    `pause_time` datetime DEFAULT NULL,
    `resume_time` datetime DEFAULT NULL,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    `started_at` datetime DEFAULT NULL,
    `completed_at` datetime DEFAULT NULL,
    `total_tokens_used` int DEFAULT 0,
    `total_cost` float DEFAULT 0.0,
    PRIMARY KEY (`id`),
    KEY `idx_project_id` (`project_id`),
    KEY `idx_status` (`status`),
    KEY `idx_created_at` (`created_at`),
    KEY `idx_celery_task_id` (`celery_task_id`),
    CONSTRAINT `fk_script_generation_tasks_project_id` FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建测试用例表
CREATE TABLE IF NOT EXISTS `test_cases` (
    `id` int NOT NULL AUTO_INCREMENT,
    `project_id` int NOT NULL,
    `name` varchar(200) NOT NULL,
    `description` text,
    `test_steps` json NOT NULL DEFAULT ('[]'),
    `expected_result` text,
    `priority` varchar(20) DEFAULT 'medium',
    `tags` json DEFAULT NULL,
    `platform` enum('web','android','ios') NOT NULL,
    `test_type` varchar(50) DEFAULT NULL,
    `script_content` text,
    `script_language` varchar(20) DEFAULT 'python',
    `status` enum('draft','active','archived') DEFAULT 'draft',
    `created_by` int DEFAULT NULL,
    `script_generation_task_id` int DEFAULT NULL,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_test_cases_project_id` (`project_id`),
    KEY `ix_test_cases_priority` (`priority`),
    KEY `ix_test_cases_created_by` (`created_by`),
    KEY `ix_test_cases_platform` (`platform`),
    KEY `ix_test_cases_status` (`status`),
    KEY `ix_test_cases_script_generation_task_id` (`script_generation_task_id`)
    -- 外键约束将在所有表创建后单独添加
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建测试报告表
CREATE TABLE IF NOT EXISTS `test_reports` (
    `id` int NOT NULL AUTO_INCREMENT,
    `task_id` int NOT NULL,
    `project_id` int DEFAULT NULL,
    `title` varchar(200) NOT NULL,
    `summary` text,
    `total_cases` int DEFAULT '0',
    `passed_cases` int DEFAULT '0',
    `failed_cases` int DEFAULT '0',
    `skipped_cases` int DEFAULT '0',
    `pass_rate` decimal(5,2) DEFAULT '0.00',
    `execution_time` int DEFAULT '0',
    `start_time` datetime DEFAULT NULL,
    `end_time` datetime DEFAULT NULL,
    `test_results` json DEFAULT NULL,
    `screenshots` json DEFAULT NULL,
    `logs` text,
    `created_by` int DEFAULT NULL,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_test_reports_task_id` (`task_id`),
    KEY `ix_test_reports_project_id` (`project_id`),
    KEY `ix_test_reports_created_by` (`created_by`),
    KEY `fk_test_reports_task_id` (`task_id`),
    KEY `fk_test_reports_project_id` (`project_id`),
    KEY `fk_test_reports_created_by` (`created_by`),
    CONSTRAINT `fk_test_reports_task_id` FOREIGN KEY (`task_id`) REFERENCES `test_tasks` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_test_reports_project_id` FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_test_reports_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建元素表
CREATE TABLE IF NOT EXISTS `elements` (
    `id` int NOT NULL AUTO_INCREMENT,
    `name` varchar(200) NOT NULL,
    `project_id` int NOT NULL,
    `platform` enum('web','android','ios') NOT NULL,
    `element_type` varchar(50) NOT NULL,
    `locator_strategy` enum('id','name','class','tag','xpath','css_selector','accessibility_id','ios_predicate','ios_class_chain') NOT NULL,
    `locator_value` varchar(500) NOT NULL,
    `description` text,
    `page_name` varchar(100) DEFAULT NULL,
    `is_required` tinyint(1) DEFAULT '0',
    `attributes` json DEFAULT NULL,
    `screenshot_path` varchar(500) DEFAULT NULL,
    `confidence_score` decimal(3,2) DEFAULT '0.00',
    `created_by` int DEFAULT NULL,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_elements_project_id` (`project_id`),
    KEY `ix_elements_platform` (`platform`),
    KEY `ix_elements_element_type` (`element_type`),
    KEY `ix_elements_locator_strategy` (`locator_strategy`),
    KEY `ix_elements_page_name` (`page_name`),
    KEY `ix_elements_created_by` (`created_by`),
    KEY `fk_elements_project_id` (`project_id`),
    KEY `fk_elements_created_by` (`created_by`),
    CONSTRAINT `fk_elements_project_id` FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_elements_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 创建截图表
CREATE TABLE IF NOT EXISTS `screenshots` (
    `id` int NOT NULL AUTO_INCREMENT,
    `project_id` int DEFAULT NULL,
    `task_id` int DEFAULT NULL,
    `test_case_id` int DEFAULT NULL,
    `file_name` varchar(255) DEFAULT NULL,
    `file_path` varchar(500) DEFAULT NULL,
    `minio_path` varchar(500) DEFAULT NULL,
    `file_size` int DEFAULT '0',
    `width` int DEFAULT '0',
    `height` int DEFAULT '0',
    `platform` enum('web','android','ios') NOT NULL,
    `device_info` json DEFAULT NULL,
    `page_url` varchar(500) DEFAULT NULL,
    `page_title` varchar(500) DEFAULT NULL,
    `app_package` varchar(200) DEFAULT NULL,
    `app_activity` varchar(200) DEFAULT NULL,
    `description` text,
    `tags` json DEFAULT NULL,
    `embedding_vector` json DEFAULT NULL,
    `meta_data` json DEFAULT NULL,
    `created_by` int DEFAULT NULL,
    `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
    `updated_at` datetime DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_screenshots_project_id` (`project_id`),
    KEY `ix_screenshots_task_id` (`task_id`),
    KEY `ix_screenshots_test_case_id` (`test_case_id`),
    KEY `ix_screenshots_platform` (`platform`),
    KEY `ix_screenshots_created_by` (`created_by`),
    KEY `ix_screenshots_created_at` (`created_at`),
    KEY `fk_screenshots_project_id` (`project_id`),
    KEY `fk_screenshots_task_id` (`task_id`),
    KEY `fk_screenshots_test_case_id` (`test_case_id`),
    KEY `fk_screenshots_created_by` (`created_by`),
    CONSTRAINT `fk_screenshots_project_id` FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_screenshots_task_id` FOREIGN KEY (`task_id`) REFERENCES `test_tasks` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_screenshots_test_case_id` FOREIGN KEY (`test_case_id`) REFERENCES `test_cases` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_screenshots_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 插入初始数据
INSERT INTO `users` (`username`, `email`, `password_hash`, `full_name`, `is_superuser`) VALUES
('admin', 'admin@uitest.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj3bp.Gm.F5e', '系统管理员', 1),
('demo', 'demo@uitest.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewdBPj3bp.Gm.F5e', '演示用户', 0);

INSERT INTO `projects` (`name`, `description`, `platform`, `created_by`) VALUES
('Web测试项目', 'Web应用自动化测试项目', 'web', 1),
('Android测试项目', 'Android应用自动化测试项目', 'android', 1),
('iOS测试项目', 'iOS应用自动化测试项目', 'ios', 1);

-- 添加外键约束
ALTER TABLE `test_cases`
ADD CONSTRAINT `fk_test_cases_project_id` FOREIGN KEY (`project_id`) REFERENCES `projects` (`id`) ON DELETE CASCADE,
ADD CONSTRAINT `fk_test_cases_created_by` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL,
ADD CONSTRAINT `fk_test_cases_script_generation_task_id` FOREIGN KEY (`script_generation_task_id`) REFERENCES `script_generation_tasks` (`id`) ON DELETE SET NULL;

SET FOREIGN_KEY_CHECKS = 1;