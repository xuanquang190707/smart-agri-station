# 02. Sơ đồ đấu nối chân & Cấp nguồn

## Nguyên tắc cấp nguồn an toàn

- **Adapter 12V–3A** cấp trực tiếp cho nhánh tải **12V DC** (bơm phun sương, quạt hút, tấm sưởi 12V, đèn LED 12V) thông qua tiếp điểm thường mở (**NO**) của Relay.
- **Mạch hạ áp LM2596** nhận đầu vào 12V, **chỉnh biến trở ra đúng `5.0V` (đo bằng đồng hồ VOM trước khi nối vào board)**, sau đó cấp cho:
  - Arduino Uno R3 (chân `5V`)
  - Module Relay 4 kênh (`VCC` / `JD-VCC`)
  - Động cơ Servo SG90/MG90S (dây đỏ) — kèm tụ lọc `470–1000µF`
  - ESP32-CAM (chân `5V`) — kèm tụ lọc `470–1000µF`
- **Nối chung toàn bộ GND** của nguồn 12V, đầu ra LM2596, Arduino Uno, Relay, Servo và ESP32-CAM.

> [!WARNING]
> **Không cắm cáp USB máy tính vào Arduino Uno khi đang cấp `5V` ngoài từ LM2596 vào chân `5V` của Uno.**
> Trước khi cắm USB nạp code, hãy **rút dây `5V` ngoài** ra khỏi chân `5V` của Arduino để tránh xung đột nguồn làm hỏng cổng USB hoặc IC nguồn.

---

## Bảng phân chân Arduino Uno R3

| Linh kiện | Chân linh kiện | Chân Arduino Uno | Ghi chú |
| --- | --- | :---: | --- |
| DHT22 | `DATA` | `D2` | Thêm trở kéo lên `10kΩ` lên `5V` nếu là cảm biến rời |
| Cảm biến trên `A0` | `AOUT` (`A0`) | `A0` | **Bản Thủy Canh:** module cảm biến TDS analog (thả đầu dò vào bình chứa). **Bản Bầu Đất:** cảm biến độ ẩm đất **điện dung** (không ngập phần mạch trên) |
| Nút nhấn chuyển giai đoạn G1/G2 | 1 chân nút | `D8` | Chân còn lại nối `GND` (dùng `INPUT_PULLUP` nội) |
| Servo mở mái | Tín hiệu (cam/vàng) | `D9` | Nguồn `5V` lấy từ LM2596, **không** lấy từ chân `5V` Uno |
| Relay 1 (Bơm) | `IN1` | `D4` | Kích mức `LOW` — **Bản Thủy Canh:** bơm tưới ngấm đáy Ebb & Flow; **Bản Bầu Đất:** bơm phun sương |
| Relay 2 (Tấm sưởi đáy) | `IN2` | `D5` | Kích mức `LOW` |
| Relay 3 (Quạt hút) | `IN3` | `D6` | Kích mức `LOW` |
| Relay 4 (Đèn LED quang hợp) | `IN4` | `D7` | Kích mức `LOW` |
| LCD 1602 I2C | `SDA` / `SCL` | `A4` / `A5` | Địa chỉ I2C thường là `0x27` (hoặc `0x3F`) |
| ESP32-CAM (`U0T` / TX) | TX (`3.3V`) | `D10` (`Soft-RX`) | Nối trực tiếp (Uno đọc tốt mức 3.3V) |
| ESP32-CAM (`U0R` / RX) | RX (`3.3V`) | `D11` (`Soft-TX`) | **BẮT BUỘC** qua cầu chia áp `1kΩ / 2kΩ` (xem sơ đồ dưới) |

---

## Sơ đồ cầu chia áp UART (`5V` → `3.3V`)

Chân `D11` của Arduino Uno xuất tín hiệu `5V`, còn chân `U0R` của ESP32-CAM chỉ chịu tối đa `3.3V`. Cần lắp cầu chia áp:

```text
Arduino Uno D11 (Soft-TX, 5V)
        │
     [ 1kΩ ]   (R1 nối tiếp)
        │
        ├──────────────────► ESP32-CAM U0R (RX, ~3.33V)
        │
     [ 2kΩ ]   (R2 kéo xuống GND)
        │
       GND     (nối chung GND Uno & ESP32-CAM)

ESP32-CAM U0T (TX, 3.3V) ──► Arduino Uno D10 (Soft-RX)  [nối trực tiếp]
```

Điện áp tại điểm giữa: $V_{out} = 5\text{V} \times \frac{2\text{k}\Omega}{1\text{k}\Omega + 2\text{k}\Omega} \approx 3.33\text{V}$ (an toàn cho ESP32-CAM).

---

## Đấu nối bảo vệ chống dòng ngược (Flyback Diode)

Với bơm phun sương 12V và quạt hút 12V (tải cảm kháng), mắc song song diode `1N4007` sát hai cực của tải:

```text
         ┌───|<|───┐   Diode 1N4007 (vạch bạc quay lên +12V)
         │         │
Relay NO ┴──(M)────┴── GND
  (+12V)   Bơm/Quạt
```

---

## Checklist đo kiểm trước khi cấp nguồn lần đầu

- [ ] Đo điện áp đầu ra LM2596 bằng VOM: nằm đúng trong khoảng `4.95V – 5.05V`.
- [ ] Kiểm tra thông mạch GND giữa tất cả board và nguồn.
- [ ] Kiểm tra không chạm chập giữa đường `12V`, `5V`, `3.3V` và `GND`.
- [ ] Kiểm tra đúng chiều cực của tụ hóa (`+` vào `5V`, `-` vào `GND`) và diode `1N4007` (vạch bạc vào `+12V`).
- [ ] Xác nhận đúng điện áp định mức của tấm sưởi và đèn LED trước khi đóng relay.
- [ ] **An toàn bố trí vật lý (đặc biệt với bản Thủy Canh):** Đặt bình chứa dung dịch dinh dưỡng và đường ống nước ở **bên phải**, tách biệt hoàn toàn với bảng mạch Arduino, ESP32-CAM, LM2596 và Relay ở **bên trái** (dung dịch dinh dưỡng dẫn điện mạnh, tránh rò rỉ gây chập cháy).
- [ ] **Không** cắm cảm biến độ ẩm đất dạng điện trở (2 que kim loại) vào giá thể ngậm nước dinh dưỡng vì ion muối khoáng gây điện phân, rỉ sét và đo sai.
