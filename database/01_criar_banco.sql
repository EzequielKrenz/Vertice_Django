-- Execute como administrador do MySQL (8.4 recomendado).
-- Substitua a senha de exemplo ANTES de executar e repita-a no .env.
CREATE DATABASE IF NOT EXISTS vertice CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'vertice_app'@'localhost' IDENTIFIED BY 'SUBSTITUA_POR_SENHA_FORTE';
GRANT ALL PRIVILEGES ON vertice.* TO 'vertice_app'@'localhost';
-- As tabelas são criadas por python manage.py migrate.
