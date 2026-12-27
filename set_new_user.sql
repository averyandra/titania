-- 1. Buat database titania_db (opsional jika belum ada)
CREATE DATABASE IF NOT EXISTS titania_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- 2. Buat user 'titania' dengan host '%' (artinya bisa diakses dari IP mana saja)
CREATE USER 'titania'@'%' IDENTIFIED BY '';

-- 3. Berikan semua hak akses ke database titania_db saja (lebih aman daripada *.*)
GRANT ALL PRIVILEGES ON titania_db.* TO 'titania'@'%';

-- 4. Terapkan perubahan hak akses
FLUSH PRIVILEGES;

-- 5. Cek apakah user sudah terdaftar dengan host '%'
SELECT User, Host FROM mysql.user WHERE User = 'titania';

EXIT;