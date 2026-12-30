# Hệ Thống Nông Nghiệp Thông Minh — 100% Thủy Canh Tự Động (v2.2 · Tưới Kép)

Kho lưu trữ hoàn chỉnh tài liệu thiết kế, BOM Excel, sơ đồ đấu nối SVG, firmware **1 mạch `ESP32-S3-CAM` (Cài đặt Web NVS + Telegram Bot 4G)** và mô hình 3D tương tác **tưới kép (Thủy triều Ebb & Flow + Tưới mưa nhẹ)** dùng cho lộ trình ươm **10–14 ngày** rồi chuyển lên **Tháp thủy canh / DWC**:

- **Giai đoạn 1 — Trạm ươm mầm 100% thủy canh (v2.2):** Nhà kính mini mica + **1 mạch `ESP32-S3-WROOM-1 (N16R8) CAM`** + **OLED 0.96" (`3.3V`)** + **`DHT22` + `TDS` + `DS18B20`** + **2 Bơm khóa chéo (`Thủy triều` + `Tưới mưa 4 béc`)** + **5 Relay (`4+1`)** + **Quạt đối lưu**.
- **Giai đoạn 2A — Tháp Thủy canh / Thùng DWC:** Ươm gối đầu **10–14 ngày** (2–3 lá thật, rễ thò `3–5 cm`) rồi chuyển lên tháp thủy canh hoặc thùng DWC 20–30L.
- **Giai đoạn 2B / 2C (Mở rộng sau):** Thủy canh hồi lưu tự cân bằng pH/EC & Giàn Robot Khí canh (**Gantry Aeroponics + ExG**).

---

## File mở nhanh (Mua hàng & Lắp mạch)

- **Tóm tắt hoạt động & công dụng các module (v2):** [Tom_Tat_Hoat_Dong_Va_Module.md](Tom_Tat_Hoat_Dong_Va_Module.md)
- **Bảng linh kiện & giá tiền (Excel `.xlsx` v2):** [BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx](BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx) · [bản CSV xem nhanh](BOM_Linh_Kien_Va_Gia_Tien.csv)
- **Sơ đồ kết nối v2 (`ESP32-S3-CAM`, lọc dây, in A4):** [So_Do_Ket_Noi.html](So_Do_Ket_Noi.html)
- **Trình xem 3D tương tác v2 (26 linh kiện tách rời, hộp điều khiển gắn hông + cửa sổ camera):** [cad/interactive_3d_viewer.html](cad/interactive_3d_viewer.html) · [file `.glb` mở nhanh](cad/station_modular.glb) · [file `.blend` gốc](cad/station_modular.blend)

### Hình ảnh mô hình 3D v2 (Hộp điều khiển gắn hông + `ESP32-S3-CAM`)

| Phối cảnh lắp ráp (`hero_iso`) | Cận cảnh hộp hông, OLED & cửa sổ CAM (`top_overview`) | Phân tách 26 linh kiện (`exploded_view`) |
| :---: | :---: | :---: |
| ![Phối cảnh v2](cad/renders/hero_iso.png) | ![Cận cảnh hộp hông v2](cad/renders/top_overview.png) | ![Phân tách 26 linh kiện v2](cad/renders/exploded_view.png) |

---

## Kiến trúc hệ thống v2 (1 mạch ESP32-S3-CAM)

```mermaid
flowchart LR
    subgraph SENSORS["Cảm biến 3.3V"]
        TDS["TDS Analog\n(GPIO 1 - ADC1)"]
        DHT["DHT22\n(GPIO 2)"]
        DS["DS18B20 chống nước\n(GPIO 14 + 4.7kΩ)"]
        BTN["Nút G1/G2\n(GPIO 47)"]
    end

    S3["ESP32-S3-WROOM-1 CAM\n(OV2640 · Wi-Fi · NTP · NVS)"]

    subgraph OUT["Hiển thị & Cơ cấu chấp hành"]
        OLED["OLED 0.96\" SSD1306\n(GPIO 41/42 - 3.3V)"]
        SERVO["Servo SG90\n(GPIO 21 - LEDC)"]
        R1["R1 (GPIO 38)\nBơm 1 Thủy triều 12V"]
        R5["R5 (GPIO 3)\nBơm 2 Tưới mưa 12V"]
        R2["R2 (GPIO 39)\nQuạt đối lưu 12V"]
        R3["R3 (GPIO 40)\nQuạt hút 12V"]
        R4["R4 (GPIO 48)\nLED trắng 5000-6500K"]
    end

    PHONE["Điện thoại\nWeb (NVS) · Telegram 4G"]

    TDS --> S3
    DHT --> S3
    DS --> S3
    BTN --> S3
    S3 --> OLED
    S3 --> SERVO
    S3 --> R1
    S3 --> R5
    S3 --> R2
    S3 --> R3
    S3 --> R4
    S3 <--> PHONE
```

### Thông số G1 / G2 (100% Thủy Canh v2.2 — Tưới Kép, chỉnh trên điện thoại)

| Thông số | G1 — Ủ nảy mầm (Ngày 1–3) | G2 — Nuôi cây con lên tháp (Ngày 4–14) |
| --- | --- | --- |
| Tấm sưởi đáy | **Đã bỏ** | **Đã bỏ** |
| Đèn LED trắng `5000K–6500K` | Tắt | **NTP `06:00–20:00`** (`14h/ngày`) |
| Quạt đối lưu nhẹ | Tắt | `15p bật / 15p nghỉ` **+ `5p` sau tưới mưa** |
| Quạt hút & mở mái `70°` | Khi `>26.5°C`, ẩm `>90%`, hoặc nước `>26°C` | Khi `>26.5°C`, ẩm `>72%`, hoặc nước `>26°C` |
| Tưới kép *(khóa chéo 2 bơm)* | Mặc định: **Tưới mưa** (`10s / 12h`, nước sạch) | Mặc định: **Thủy triều** (`75s / 12h`, `200–400 ppm`) |

---

## Cấu trúc thư mục

```text
smart-agri-station/
├── README.md                                  # Tổng quan dự án v2
├── Tom_Tat_Hoat_Dong_Va_Module.md             # Tóm tắt nguyên lý & công dụng các module
├── BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx          # Danh sách linh kiện & giá tiền v2 (Excel chuẩn)
├── BOM_Linh_Kien_Va_Gia_Tien.csv              # Bản CSV số thuần (xem nhanh trên GitHub)
├── So_Do_Ket_Noi.html                         # Sơ đồ kết nối v2 (ESP32-S3-CAM, in A4)
├── .gitignore                                 # Bỏ qua **/secrets.h, build, ~$*, *.blend1
├── firmware/
│   └── esp32_s3_hydroponic_station/
│       ├── esp32_s3_hydroponic_station.ino    # Firmware hợp nhất duy nhất (v2)
│       └── secrets.example.h                  # Mẫu cấu hình Wi-Fi 2.4 GHz & múi giờ
├── docs/
│   ├── 01-bom-and-budget.md                   # BOM v2 (100% Thủy Canh + DWC)
│   ├── 02-wiring-and-power.md                 # Phân chân ESP32-S3-CAM & bảo vệ mạch
│   ├── 03-firmware-and-calibration.md         # Cài Arduino IDE, nạp code & hiệu chuẩn TDS
│   ├── 04-hardware-software-fixes.md          # Nhật ký nâng cấp v1 → v2
│   ├── 05-ab-experiment-log.md                # Mẫu nhật ký thử nghiệm đối chứng A/B
│   ├── 06-roadmap-stage2-hydroponics.md       # Hướng dẫn Thủy canh DWC từ Bước 0
│   └── prompts/
│       ├── context-prompt.md                  # Prompt tổng hợp v2 dùng lại với AI
│       └── poster-prompt.md                   # Prompt chỉnh sửa poster dự án
└── cad/                                       # Mô hình 3D v2 (26 linh kiện tách rời, 0 dây rối)
    ├── interactive_3d_viewer.html             # Trình xem WebGL offline (xoay, tách, kéo, ẩn vách)
    ├── station_modular.blend                  # File Blender 4.5 gốc (đóng gói sẵn texture OLED)
    ├── station_modular.glb                    # Mô hình GLB có animation phân tách (Frame 1–60)
    ├── station_modular_exploded.glb           # Mô hình GLB trạng thái phân tách tĩnh
    ├── build_modular_3d.py                    # Script Python dựng tự động 26 linh kiện v2
    ├── viewer_template.html                   # Giao diện WebGL offline mẫu
    └── renders/                               # 4 ảnh Cycles 1280×960 (hero, front, close-up, exploded)
```

---

## Checklist bắt đầu nhanh

- [ ] **Bước 1:** Mua linh kiện theo [BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx](BOM_Linh_Kien_Va_Gia_Tien_v2.xlsx) *(nhớ chọn đúng `ESP32-S3-WROOM-1 N16R8 CAM`, `OLED 3.3V`, Relay hỗ trợ kích `HIGH 3.3V`, bình tối màu & ống đen)*.
- [ ] **Bước 2:** Chỉnh LM2596 đúng `5.0V` bằng VOM, đấu nối theo [So_Do_Ket_Noi.html](So_Do_Ket_Noi.html) *(tách bình nước bên phải xa mạch bên trái)*.
- [ ] **Bước 3:** Sao chép `secrets.example.h` → `secrets.h`, điền Wi-Fi `2.4 GHz` *(và `TG_BOT_TOKEN` + `TG_CHAT_ID` nếu muốn dùng Telegram Bot 4G)*, rút `5V` ngoài rồi nạp `esp32_s3_hydroponic_station.ino` qua USB-C.
- [ ] **Bước 4:** Mở `http://uom-mam.local`, hiệu chuẩn `tdsK` trực tiếp trong mục **`⚙ Cài đặt tham số`** (không cần nạp lại code) và thử `/photo` trên Telegram.
- [ ] **Bước 5:** Nhúng ẩm giá thể 1 lần, phủ Vermiculite, chạy tưới mưa nhẹ G1 → G2 trong **10–14 ngày** rồi chuyển lên **Tháp thủy canh / DWC** theo [docs/06-roadmap-stage2-hydroponics.md](docs/06-roadmap-stage2-hydroponics.md).
