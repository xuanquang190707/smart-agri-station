// Sao chép file này thành "secrets.h" cùng thư mục rồi điền Wi-Fi nhà bạn (2.4 GHz).
// File "secrets.h" đã nằm trong .gitignore để không bị lộ khi đẩy lên GitHub.

#pragma once

#define WIFI_SSID     "TEN_WIFI_NHA_BAN"
#define WIFI_PASSWORD "MAT_KHAU_WIFI"
#define MDNS_HOST     "uom-mam"       // Truy cập nội bộ tại: http://uom-mam.local
#define TZ_OFFSET_SEC (7 * 3600)      // Múi giờ Việt Nam (UTC+7)

// --- CẤU HÌNH TELEGRAM BOT (TÙY CHỌN — ĐIỀU KHIỂN & XEM ẢNH QUA 4G/5G) ---
// Để trống "" nếu chỉ muốn dùng Web nội bộ cùng Wi-Fi nhà.
// 1. Nhắn @BotFather -> /newbot -> copy HTTP API token dán vào TG_BOT_TOKEN.
// 2. Nhắn @userinfobot -> copy Id dán vào TG_CHAT_ID (dạng chuỗi, ví dụ "123456789").
#define TG_BOT_TOKEN  ""
#define TG_CHAT_ID    ""
