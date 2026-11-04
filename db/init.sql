-- =====================================================================
-- 甘谷云路 · 道路智慧运维平台  MySQL 8.0 初始化脚本
-- 10 张业务表 + 5 张支撑表（RAG / Agent / 幂等）
-- 使用：mysql -u root -h 127.0.0.1 -P 3307 < db/init.sql
-- 业务示例数据由 scripts/init_db.py 生成（1,200 条巡查、186 条工单等）
-- =====================================================================
CREATE DATABASE IF NOT EXISTS gangu_road DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE gangu_road;

-- 1. 用户
CREATE TABLE IF NOT EXISTS t_user (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  username VARCHAR(50) NOT NULL UNIQUE,
  password_hash VARCHAR(128) NOT NULL,
  real_name VARCHAR(50),
  role VARCHAR(20) NOT NULL DEFAULT 'viewer',
  station_code VARCHAR(50),
  phone VARCHAR(20),
  status TINYINT NOT NULL DEFAULT 1,
  is_deleted TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_user_username (username)
) ENGINE=InnoDB;

-- 2. 县道
CREATE TABLE IF NOT EXISTS t_route (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  route_code VARCHAR(10) NOT NULL UNIQUE,
  route_name VARCHAR(100) NOT NULL,
  start_stk VARCHAR(20) NOT NULL,
  end_stk VARCHAR(20) NOT NULL,
  length_km DECIMAL(8,3) NOT NULL,
  pavement_type VARCHAR(20),
  admin_unit VARCHAR(100),
  status TINYINT NOT NULL DEFAULT 0,
  is_deleted TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 3. 路段模型节点（428 路面 + 12 桥涵 + 3 边坡 = 443）
CREATE TABLE IF NOT EXISTS t_route_element (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  element_id VARCHAR(50) NOT NULL UNIQUE,
  route_code VARCHAR(10) NOT NULL,
  start_stk VARCHAR(20) NOT NULL,
  end_stk VARCHAR(20) NOT NULL,
  component_type VARCHAR(20) NOT NULL,
  seq INT NOT NULL,
  lrs_start DECIMAL(12,2) NOT NULL,
  lrs_end DECIMAL(12,2) NOT NULL,
  geom_type VARCHAR(20) DEFAULT 'LineString',
  geometry JSON,
  ifc_guid CHAR(36),
  pci_value DECIMAL(5,2),
  is_deleted TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_element_id (element_id),
  KEY idx_element_route (route_code, component_type)
) ENGINE=InnoDB;

-- 4. 巡查原始记录
CREATE TABLE IF NOT EXISTS t_inspection_record (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  record_id VARCHAR(32) NOT NULL UNIQUE,
  route_code VARCHAR(10) NOT NULL,
  raw_text TEXT NOT NULL,
  stk_raw VARCHAR(20),
  inspector VARCHAR(50),
  inspect_time DATETIME NOT NULL,
  photo_count TINYINT DEFAULT 0,
  track_file VARCHAR(200),
  status TINYINT NOT NULL DEFAULT 0 COMMENT '0待处理 1已抽取 2已确认 3已退回',
  confidence DECIMAL(4,3),
  need_manual TINYINT DEFAULT 0,
  created_by BIGINT,
  is_deleted TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_record_id (record_id),
  KEY idx_record_route (route_code, status),
  KEY idx_record_inspect_time (inspect_time)
) ENGINE=InnoDB;

-- 5. 病害明细（仅人工确认后写入）
CREATE TABLE IF NOT EXISTS t_inspection_item (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  item_id VARCHAR(32) NOT NULL UNIQUE,
  record_id VARCHAR(32) NOT NULL,
  element_id VARCHAR(50),
  attach_method VARCHAR(20),
  attach_confidence DECIMAL(4,3),
  stk VARCHAR(20) NOT NULL,
  distress_type VARCHAR(20) NOT NULL,
  severity VARCHAR(10) NOT NULL,
  quantity JSON,
  spec_ref JSON,
  confirmed_by BIGINT NOT NULL,
  confirmed_at DATETIME NOT NULL,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_item_record (record_id),
  KEY idx_item_element (element_id)
) ENGINE=InnoDB;

-- 6. 养护建议
CREATE TABLE IF NOT EXISTS t_maintenance_plan (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  plan_no VARCHAR(32) NOT NULL UNIQUE,
  route_code VARCHAR(10) NOT NULL,
  element_id VARCHAR(50) NOT NULL,
  plan_month CHAR(7) NOT NULL,
  pci_value DECIMAL(5,2),
  top_distress VARCHAR(20),
  suggestion VARCHAR(200) NOT NULL,
  spec_ref JSON,
  priority VARCHAR(10),
  status TINYINT NOT NULL DEFAULT 0 COMMENT '0待审核 1已发布 2已退回',
  reviewer_id BIGINT,
  review_comment VARCHAR(255),
  published_at DATETIME,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_plan_route_month (route_code, plan_month),
  KEY idx_plan_status (status),
  KEY idx_plan_element (element_id)
) ENGINE=InnoDB;

-- 7. 工单
CREATE TABLE IF NOT EXISTS t_work_order (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  order_no VARCHAR(32) NOT NULL UNIQUE,
  record_id VARCHAR(32) NOT NULL,
  element_id VARCHAR(50) NOT NULL,
  plan_id BIGINT,
  distress_type VARCHAR(20) NOT NULL,
  severity VARCHAR(10) NOT NULL,
  assignee VARCHAR(50),
  status TINYINT NOT NULL DEFAULT 0 COMMENT '0已派发 1已完工 2已作废',
  dispatched_at DATETIME NOT NULL,
  finished_at DATETIME,
  receipt_no VARCHAR(50),
  cost_yuan DECIMAL(10,2),
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  KEY idx_order_no (order_no),
  KEY idx_order_record (record_id),
  KEY idx_order_element (element_id),
  KEY idx_order_status (status),
  KEY idx_order_finished (finished_at)
) ENGINE=InnoDB;

-- 8. 规范条文
CREATE TABLE IF NOT EXISTS t_knowledge_doc (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  doc_code VARCHAR(50) NOT NULL,
  clause_no VARCHAR(30) NOT NULL,
  title VARCHAR(200),
  content TEXT NOT NULL,
  distress_types VARCHAR(200),
  effective_date DATE NOT NULL,
  expire_date DATE,
  version VARCHAR(20) NOT NULL,
  source_file VARCHAR(200),
  indexed_at DATETIME,
  is_deleted TINYINT NOT NULL DEFAULT 0,
  UNIQUE KEY uk_doc_clause (doc_code, clause_no, version)
) ENGINE=InnoDB;

-- 9. 人工审核记录
CREATE TABLE IF NOT EXISTS t_review_log (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  biz_type VARCHAR(20) NOT NULL,
  biz_id VARCHAR(32) NOT NULL,
  action VARCHAR(20) NOT NULL,
  from_status VARCHAR(20),
  to_status VARCHAR(20),
  operator_id BIGINT NOT NULL,
  comment VARCHAR(255),
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_review_biz (biz_type, biz_id)
) ENGINE=InnoDB;

-- 10. 操作审计日志
CREATE TABLE IF NOT EXISTS t_operation_log (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  trace_id VARCHAR(36) NOT NULL,
  actor_id BIGINT,
  action VARCHAR(50) NOT NULL,
  target VARCHAR(100),
  request JSON,
  response JSON,
  latency_ms INT,
  result TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_op_trace (trace_id),
  KEY idx_op_action (action)
) ENGINE=InnoDB;

-- ============ 支撑表（RAG / Agent / 幂等） ============
CREATE TABLE IF NOT EXISTS t_knowledge_file (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  file_no VARCHAR(32) NOT NULL UNIQUE,
  filename VARCHAR(200) NOT NULL,
  file_type VARCHAR(20) NOT NULL,
  size_bytes INT NOT NULL DEFAULT 0,
  checksum VARCHAR(64),
  storage_path VARCHAR(300),
  status TINYINT NOT NULL DEFAULT 1,
  chunk_count INT NOT NULL DEFAULT 0,
  char_count INT NOT NULL DEFAULT 0,
  doc_code VARCHAR(50),
  effective_date DATE,
  uploaded_by BIGINT,
  is_deleted TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS t_knowledge_chunk (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  chunk_no VARCHAR(48) NOT NULL UNIQUE,
  file_id BIGINT,
  doc_id BIGINT,
  source_name VARCHAR(200) NOT NULL,
  doc_code VARCHAR(50),
  clause_no VARCHAR(30),
  chunk_index INT NOT NULL DEFAULT 0,
  content TEXT NOT NULL,
  char_start INT,
  char_end INT,
  page_no INT,
  effective_date DATE,
  expire_date DATE,
  tokens JSON,
  embedding JSON,
  embedding_model VARCHAR(60),
  is_deleted TINYINT NOT NULL DEFAULT 0,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_chunk_file (file_id),
  KEY idx_chunk_doc (doc_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS t_agent_run (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  run_no VARCHAR(32) NOT NULL UNIQUE,
  query TEXT NOT NULL,
  planner VARCHAR(20) NOT NULL DEFAULT 'local',
  status TINYINT NOT NULL DEFAULT 9 COMMENT '0成功 1失败 2部分成功 9运行中',
  answer TEXT,
  citations JSON,
  steps_count INT NOT NULL DEFAULT 0,
  max_steps INT NOT NULL DEFAULT 5,
  started_at DATETIME NOT NULL,
  finished_at DATETIME,
  duration_ms INT,
  actor_id BIGINT,
  error_message VARCHAR(255),
  stop_reason VARCHAR(120) COMMENT '终止原因：正常结束/达到最大步数/预算用尽/模型失败',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS t_agent_step (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  run_id BIGINT NOT NULL,
  step_index INT NOT NULL,
  tool_name VARCHAR(50) NOT NULL,
  tool_input JSON,
  tool_output JSON,
  status TINYINT NOT NULL DEFAULT 0 COMMENT '0成功 1失败 2拒绝 3跳过',
  error_message VARCHAR(255),
  latency_ms INT,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  KEY idx_step_run (run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS t_idempotency (
  id BIGINT PRIMARY KEY AUTO_INCREMENT,
  idem_key VARCHAR(80) NOT NULL UNIQUE,
  scope VARCHAR(50) NOT NULL,
  response JSON NOT NULL,
  status_code INT NOT NULL DEFAULT 200,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 初始账号（bcrypt，脚本会再补全其他账号）
INSERT INTO t_user (username, password_hash, real_name, role, station_code, phone, status)
VALUES
  ('admin', '$2b$10$ZtozUKT9wSEMiSJi3KZm5eBScznU/InBQ0cp8yXFY3JRSysX5nsUW', '系统管理员', 'admin', '甘谷县公路养护管理站', '0938-5621001', 1),
  ('tech01', '$2b$10$r81W7MtLjFbumtCMtBl1duTU1t/XCm4TmMIETPpXgnpKkLfj2k01S', '张建军', 'technician', '甘谷县公路养护管理站', '0938-5621002', 1)
ON DUPLICATE KEY UPDATE username = username;
