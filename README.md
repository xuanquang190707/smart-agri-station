# Hệ Thống Nông Nghiệp Thông Minh — Trạm Ươm Mầm & Thủy Canh Tự Động

Kho lưu trữ tài liệu thiết kế, sơ đồ đấu nối, mã nguồn firmware đã tối ưu, hướng dẫn Thủy canh từ Bước 0 và nhật ký thử nghiệm cho lộ trình **từ gieo hạt đến khi thu hoạch**:

- **Giai đoạn 1 (Trạm ươm mầm tự động):** Nhà kính mini mica + **Arduino Uno R3** + **ESP32-CAM (AI-Thinker)** — hỗ trợ **2 chế độ firmware**:
  - **Bản Ươm Thủy Canh *(Khuyên dùng)*:** Khay 2 lớp (Rockwool/Vermiculite hoặc mút xốp), tưới ngấm đáy **Ebb & Flow mini**, cảm biến **TDS (`A0`)**.
  - **Bản Bầu Đất:** Phun sương nhịp ngắn 4s/3 phút, cảm biến độ ẩm đất điện dung (`A0`).
- **Giai đoạn 2A (Thủy canh khởi đầu — DWC):** Chuyển cây con đạt 2–3 lá thật sang thùng thủy canh tĩnh có sục khí (20–30L, 6–12 cây xà lách/cải).
- **Giai đoạn 2B / 2C (Mở rộng nâng cao):** Thủy canh hồi lưu tự cân bằng pH/EC và Giàn Robot Khí canh chính xác (**Gantry Aeroponics + chỉ số ExG**).

---

## File mở nhanh (Mua hàng & Lắp mạch)

- **Tóm tắt hoạt động & công dụng các module (dễ hiểu cho người mới):** [Tom_Tat_Hoat_Dong_Va_Module.md](Tom_Tat_Hoat_Dong_Va_Module.md)
- **Bảng linh kiện & giá tiền (mở trực tiếp bằng Excel / Google Sheets):** [BOM_Linh_Kien_Va_Gia_Tien.xlsx](BOM_Linh_Kien_Va_Gia_Tien.xlsx) *(file Excel `.xlsx` chuẩn, định dạng VNĐ, công thức `SUM` tự động)* · [bản CSV xem nhanh trên GitHub](BOM_Linh_Kien_Va_Gia_Tien.csv)
- **Sơ đồ kết nối trực quan (mở trình duyệt, có lọc nhóm dây & in PDF A4):** [So_Do_Ket_Noi.html](So_Do_Ket_Noi.html)
- **Trình xem 3D tương tác (không dây, kéo & phân tách 26 linh kiện):** [cad/interactive_3d_viewer.html](cad/interactive_3d_viewer.html)

---

## Mô hình 3D minh họa (Blender 4.5)

Bố trí 3 khu vực thực tế để đảm bảo **an toàn điện – nước** (Mạch điều khiển bên trái | Nhà kính mini mica ở giữa | Bình chứa dinh dưỡng & bơm Ebb & Flow bên phải):

![Phối cảnh 3D Trạm ươm mầm thủy canh](cad/renders/hero_iso.png)

![Phân tách 26 linh kiện chính (không dây)](cad/renders/exploded_view.png)

![Mặt trước bố trí 3 khu vực](cad/renders/front_layout.png)

- **Trình xem 3D tương tác (mở đúp chuột trên trình duyệt — chạy offline):** [cad/interactive_3d_viewer.html](cad/interactive_3d_viewer.html) *(kéo di chuyển từng linh kiện, thanh trượt phân tách 0–100%, phóng to/thu nhỏ, bấm chọn xem chân Arduino & chức năng, ẩn/hiện vách mica)*
- **Bản 3D phân tách không dây (26 linh kiện độc lập):** [cad/station_modular.blend](cad/station_modular.blend) · [cad/station_modular.glb](cad/station_modular.glb) · [cad/station_modular_exploded.glb](cad/station_modular_exploded.glb)
- **Bản 3D hoàn chỉnh có dây minh họa:** [cad/smart_seedling_hydroponic_station.glb](cad/smart_seedling_hydroponic_station.glb) · [cad/smart_seedling_hydroponic_station.blend](cad/smart_seedling_hydroponic_station.blend)
- **Script dựng hình tự động (Blender 4.5):** [cad/build_modular_3d.py](cad/build_modular_3d.py) · [cad/build_3d_station.py](cad/build_3d_station.py)
- **Ảnh render thêm (góc cao):** [cad/renders/top_overview.png](cad/renders/top_overview.png)

---

## Kiến trúc hệ thống (Giai đoạn 1 — Bản Ươm Thủy Canh & Bản Bầu Đất)

```mermaid
flowchart LR
    subgraph SENSORS["Cảm biến & Đầu vào"]
        DHT["DHT22\n(Nhiệt & Ẩm KK - D2)"]
        A0["Cổng A0:\nTDS (Thủy canh)\nhoặc Ẩm đất điện dung"]
        BTN["Nút chuyển G1/G2\n(D8 - INPUT_PULLUP)"]
    end

    UNO["Arduino Uno R3\n(Logic điều khiển chính)"]

    subgraph ACTUATORS["Cơ cấu chấp hành & Hiển thị"]
        LCD["LCD 1602 I2C\n(A4/A5)"]
        SERVO["Servo SG90/MG90S\n(Mở mái 0°/70° - D9)"]
        R1["Relay 1 (D4)\nBơm Ebb & Flow / Phun sương"]
        R2["Relay 2 (D5)\nTấm sưởi đáy (chỉ G1 ở TC)"]
        R3["Relay 3 (D6)\nQuạt hút 12V"]
        R4["Relay 4 (D7)\nĐèn LED quang hợp"]
    end

    ESP["ESP32-CAM (AI-Thinker)\nWi-Fi WebServer tự đổi UI (H/S)"]
    PHONE["Điện thoại / Trình duyệt\n(http://uom-mam.local)"]

    DHT --> UNO
    A0 --> UNO
    BTN --> UNO

    UNO --> LCD
    UNO --> SERVO
    UNO --> R1
    UNO --> R2
    UNO --> R3
    UNO --> R4

    UNO <-->|"UART 9600 bps\n(Cầu chia áp 1kΩ/2kΩ)"| ESP
    ESP <-->|"Wi-Fi nội bộ"| PHONE
```

### So sánh nhanh thông số G1 / G2 (Bản Ươm Thủy Canh khuyên dùng)

| Thông số | G1 — Ủ nảy mầm (Ngày 1–4) | G2 — Nuôi cây con (Ngày 5–21) |
| --- | --- | --- |
| Tấm sưởi đáy | Bật giữ 24–26°C | **Tắt hẳn** *(tránh nóng nước gây thối rễ)* |
| Quạt hút & mở mái (70°) | Khi > 28.5°C hoặc ẩm > 92% *(giữ ẩm 80–90%)* | Khi > 28°C hoặc ẩm > 75% |
| Đèn LED quang hợp | Tắt | 14h sáng / 10h tối *(cách ngọn 10–15 cm)* |
| Tưới ngấm đáy (Ebb & Flow) | Nước sạch (`pH ≈ 5.5` nếu dùng Rockwool) | Dinh dưỡng loãng **200–400 ppm** (1–2 lần/ngày, 90s) |

*(Chi tiết bảng Bầu Đất & hướng dẫn DWC từ Bước 0 xem trong [docs/03-firmware-and-calibration.md](docs/03-firmware-and-calibration.md) và [docs/06-roadmap-stage2-hydroponics.md](docs/06-roadmap-stage2-hydroponics.md).)*

---

## Cấu trúc thư mục

```text
smart-agri-station/
├── README.md                                  # Tổng quan dự án & hướng dẫn bắt đầu nhanh
├── Tom_Tat_Hoat_Dong_Va_Module.md             # Tóm tắt nguyên lý hoạt động & công dụng từng module
├── BOM_Linh_Kien_Va_Gia_Tien.xlsx             # Danh sách linh kiện & giá tiền (Excel .xlsx chuẩn)
├── BOM_Linh_Kien_Va_Gia_Tien.csv              # Bản CSV số thuần (xem nhanh trên GitHub)
├── So_Do_Ket_Noi.html                         # Sơ đồ kết nối SVG tương tác (lọc dây, in A4)
├── .gitignore                                 # Bỏ qua secrets.h, file build, *.blend1 và file tạm
├── cad/
│   ├── interactive_3d_viewer.html             # Trình xem 3D offline (kéo, phân tách 0–100%, zoom)
│   ├── viewer_template.html                   # Giao diện WebGL mẫu (không dùng CDN ngoài)
│   ├── build_modular_3d.py                    # Script Blender tạo 26 linh kiện tách rời (không dây)
│   ├── station_modular.blend                  # File Blender gốc (26 cụm + hoạt ảnh phân tách 60 frame)
│   ├── station_modular.glb                    # File 3D động (kèm animation phân tách)
│   ├── station_modular_exploded.glb           # File 3D phân tách sẵn (không dây)
│   ├── build_3d_station.py                    # Script Blender bản hoàn chỉnh có dây minh họa
│   ├── smart_seedling_hydroponic_station.blend# File Blender bản hoàn chỉnh
│   ├── smart_seedling_hydroponic_station.glb  # File 3D bản hoàn chỉnh
│   └── renders/                               # Ảnh render studio (hero_iso, exploded_view, front_layout, top_overview)
├── docs/
│   ├── 01-bom-and-budget.md                   # BOM Trạm ươm (Đất & Thủy canh) + BOM DWC + cảnh báo
│   ├── 02-wiring-and-power.md                 # Sơ đồ phân chân, nguồn 12V/5V, cầu chia áp & an toàn
│   ├── 03-firmware-and-calibration.md         # Thư viện, nạp code, tìm IP, hiệu chuẩn TDS & độ ẩm
│   ├── 04-hardware-software-fixes.md          # Các lỗi đã khắc phục & nâng cấp kỹ thuật
│   ├── 05-ab-experiment-log.md                # Lưu ý thực tế & mẫu nhật ký thử nghiệm A/B
│   ├── 06-roadmap-stage2-hydroponics.md       # Ươm thủy canh Ebb & Flow + DWC Bước 0 + Giai đoạn 2B/2C
│   └── prompts/
│       ├── context-prompt.md                  # Prompt tóm tắt để tiếp tục hỏi AI sau này
│       └── poster-prompt.md                   # Prompt chỉnh sửa ảnh / poster dự án
└── firmware/
    ├── arduino_uno_hydroponic/
    │   └── arduino_uno_hydroponic.ino         # Firmware Ươm Thủy Canh (Ebb & Flow + TDS) [Khuyên dùng]
    ├── arduino_uno_soil/
    │   └── arduino_uno_soil.ino               # Firmware Bầu Đất (Phun sương + Độ ẩm đất)
    └── esp32_cam_monitor/
        ├── esp32_cam_monitor.ino              # Firmware ESP32-CAM WebServer (tự nhận diện H/S)
        └── secrets.example.h                  # Mẫu cấu hình Wi-Fi (sao chép thành secrets.h)
```

---

## Tổng quan 7 ý tưởng nông nghiệp thông minh đã thảo luận

| Dự án | Độ khó | Chi phí ước tính | Điểm nổi bật |
| --- | --- | --- | --- |
| Tưới tự động ESP32 | Dễ | ~250k – 500k | Rẻ, lắp nhanh, chống cạn bơm |
| **Nhà kính mini / Trạm ươm mầm** *(Giai đoạn 1)* | Dễ – TB | ~750k – 1,35tr *(BOM chi tiết: ~850k – 1,55tr)* | Trực quan, kiểm soát nhiệt – ẩm – sưởi – sáng – thông gió (hỗ trợ cả Thủy canh & Đất) |
| Trạm thời tiết mặt trời | Trung bình | ~800k – 1,8tr | Tối ưu nguồn Deep Sleep, chống nước IP65 |
| **Thủy canh DWC → tự cân bằng pH/EC** *(Giai đoạn 2A/2B)* | Dễ → Khá | Thấp (DWC) / ~1,2tr – 3,5tr | Quy trình pha A+B chuẩn, hiệu chuẩn 2 điểm, bơm định lượng vòng kín |
| Mạng cảm biến LoRa | Khá | ~900k – 2,2tr | Truyền xa ngoài ruộng, chuẩn công nghiệp RS485 |
| Bẫy côn trùng Camera AI | Khó | ~1,2tr – 3tr | Xử lý ảnh nhận diện & đếm sâu bệnh sớm |
| **Giàn Robot Khí canh (Gantry Aeroponics)** *(Giai đoạn 2C)* | Khó | ~2,8tr – 4,5tr | Kết hợp Cơ khí trượt + Phun sương rễ + Thị giác máy tính (ExG) |

---

## Checklist bắt đầu nhanh

- [ ] **Bước 1:** Chọn vật tư theo [docs/01-bom-and-budget.md](docs/01-bom-and-budget.md) (kiểm tra điện áp 12V DC vs 220V AC của tấm sưởi & đèn LED; mua thêm diode `1N4007`, tụ lọc `470–1000µF`).
- [ ] **Bước 2:** Đấu nối nguồn LM2596 (`5.0V`), cầu chia áp UART `1kΩ/2kΩ` và đặt bình chứa nước tách biệt mạch theo [docs/02-wiring-and-power.md](docs/02-wiring-and-power.md).
- [ ] **Bước 3:** Nạp `arduino_uno_hydroponic.ino` *(khuyên dùng)* hoặc `arduino_uno_soil.ino` (rút dây `5V` ngoài khi cắm USB nạp).
- [ ] **Bước 4:** Sao chép `secrets.example.h` → `secrets.h`, điền Wi-Fi 2.4 GHz, rút 2 dây UART và nạp `esp32_cam_monitor.ino`.
- [ ] **Bước 5:** Hiệu chuẩn `TDS_K_FACTOR` (hoặc `SOIL_DRY_VAL`/`SOIL_WET_VAL`) và mở `http://uom-mam.local` (hoặc IP hiện 5s trên LCD).
- [ ] **Bước 6:** Chạy lô ươm thử nghiệm (ghi vào [docs/05-ab-experiment-log.md](docs/05-ab-experiment-log.md)); khi cây đủ 2–3 lá thật, chuyển sang thùng DWC theo [docs/06-roadmap-stage2-hydroponics.md](docs/06-roadmap-stage2-hydroponics.md).

---

## Đưa dự án lên GitHub

```bash
git add .
git commit -m "Initial commit: Smart agriculture seedling station & DWC hydroponics guide"
git branch -M main
git remote add origin https://github.com/<tai-khoan-cua-ban>/<ten-repo>.git
git push -u origin main
```
