-- ============================================================
-- SQL Setup Script for Aether Space AI Chatbot
-- ============================================================

-- 1. Create the Database (Optional MySQL setup - SQLite is automatic)
CREATE DATABASE IF NOT EXISTS chatbot_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE chatbot_db;

-- 2. Create the Chat History Table
CREATE TABLE IF NOT EXISTS chat_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    role ENUM('user', 'assistant') NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Index for fast chronological queries
CREATE INDEX IF NOT EXISTS idx_chat_created ON chat_history(created_at);
