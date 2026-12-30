# 06. Ươm mầm Thủy canh (Ebb & Flow) & Hướng dẫn Thủy canh từ Bước 0 (DWC)

Tài liệu này tích hợp đầy đủ quy trình từ **chuyển đổi Trạm ươm mầm Arduino sang chuẩn thủy canh**, **thực hành hệ thống thủy canh DWC từ Bước 0 đến khi thu hoạch**, và **lộ trình nâng cấp lên thủy canh tự động pH/EC & Giàn Robot Khí canh**.

---

## Lộ trình tổng thể khép kín

```mermaid
flowchart LR
    S1["Giai đoạn 1\nTrạm ươm mầm thủy canh\n(Rockwool/Mút xốp + Ebb & Flow + TDS)"]
    T["Đủ 2–3 lá thật\n& rễ trắng thò 3–5 cm\n(10–14 ngày)"]
    S2A["Giai đoạn 2A (Khởi đầu)\nTháp thủy canh đứng hoặc DWC\n(6–20+ cây ăn lá)"]
    S2B["Giai đoạn 2B (Nâng cấp)\nThủy canh hồi lưu (Ống PVC/Tháp)\nTự cân bằng pH / EC"]
    S2C["Giai đoạn 2C (Nâng cao)\nGiàn Robot Khí canh\n(Gantry Aeroponics + ExG)"]

    S1 --> T
    T --> S2A
    S2A --> S2B
    S2B --> S2C
```

---

## PHẦN 1: Chuyển đổi Trạm ươm mầm Arduino sang Ươm Thủy Canh

Mô hình phần cứng hiện tại (Arduino Uno, DHT22, đèn LED, tấm sưởi, servo mở mái, quạt hút, bơm, relay, ESP32-CAM) **hoàn toàn dùng được** để làm buồng ươm thủy canh chuẩn. Khi chuyển từ bầu đất sang giá thể thủy canh và nước dinh dưỡng, cần thực hiện **4 điều chỉnh kỹ thuật**:

1. **Khay ươm 2 lớp cho giá thể thủy canh:**
   - Đặt tấm **mút xốp** hoặc **bông khoáng nông nghiệp (Rockwool)** vào khay phẳng có rãnh thoát nước, lồng trên khay hứng bên dưới.
   - Tấm sưởi đặt dưới đáy khay giúp hạt nảy mầm nhanh ở **22–26°C**, nhưng **phải tắt sưởi khi cây đã lên lá thật** để tránh nóng nước gây thối rễ.
2. **Xử lý cảm biến độ ẩm:**
   - **KHÔNG** dùng cảm biến độ ẩm đất dạng điện trở (2 que kim loại) cắm vào giá thể ngậm nước dinh dưỡng vì ion muối khoáng gây điện phân, rỉ sét và đo sai.
   - **Giải pháp:** Bỏ cảm biến cắm giá thể, chuyển sang **tưới tự động theo lịch hẹn giờ (Timer)** và gắn **cảm biến TDS analog** thả trong bình chứa nước dinh dưỡng để theo dõi nồng độ PPM. *(Nếu vẫn muốn đo ẩm giá thể, dùng loại điện dung có bọc chống nước phần mạch.)*
3. **Chuyển từ "phun sương" sang "tưới ngấm đáy" (Ebb & Flow mini):**
   - **KHÔNG** phun sương nước dinh dưỡng từ trên xuống vì muối khoáng làm tắc béc, gây cháy lá/nấm mốc dưới đèn LED và trôi hạt hoặc đá Vermiculite.
   - **Giải pháp:** Dùng bơm và Relay 1 (`D4`) dẫn ống cấp nước vào đáy khay ươm. Mỗi ngày **1–2 lần**, bơm đẩy nước dinh dưỡng loãng (**200–400 ppm**) ngập **1/3–1/2 chiều cao giá thể** trong **1–2 phút** cho hút no ẩm rồi xả rút ngược về bình chứa.
4. **Chia lập trình Arduino thành 2 chế độ thủy canh** *(đã triển khai trong `firmware/arduino_uno_hydroponic/arduino_uno_hydroponic.ino`)*:
   - **Chế độ G1 — Ủ nảy mầm (Ngày 1–4):** Tắt đèn LED, bật tấm sưởi giữ **24–26°C**, đóng cửa mái (servo) giữ ẩm **80–90%**, chỉ cấp **nước sạch** (đã chỉnh `pH ≈ 5.5` nếu dùng Rockwool).
   - **Chế độ G2 — Nuôi cây con (Ngày 5–21):** Bật đèn LED **12–16 tiếng/ngày** (mặc định `14h/10h`, treo cách ngọn cây **10–15 cm** để cây không bị vống), **tắt hẳn tấm sưởi**, mở mái (servo) + bật quạt hút khi độ ẩm **> 75%** hoặc nhiệt độ **> 28°C**; chuyển sang cấp nước dinh dưỡng loãng **200–400 ppm**.

### Lưu ý an toàn & vật tư ươm hạt chuẩn

- **An toàn bố trí vật lý:** Đặt bình chứa dung dịch dinh dưỡng và dây ống ở **bên phải**, tách biệt hoàn toàn với bảng mạch Arduino và cụm relay ở **bên trái** để tránh chập cháy (dung dịch thủy canh dẫn điện mạnh).
- **Bông khoáng nông nghiệp (Agricultural Rockwool):** Dạng khay đục sẵn lỗ, giữ nước & khí tốt, sạch mầm bệnh, không bị rã khi đưa lên giàn/tháp. **Bắt buộc ngâm nước chỉnh `pH ≈ 5.5–6.0` trước khi gieo** để trung hòa tính kiềm tự nhiên.
- **Đá Vermiculite:** Khoáng chất nhẹ dạng vảy màu vàng nâu ánh kim, rắc một lớp mỏng lên trên hạt sau khi gieo để giữ ẩm ổn định mà vẫn thoáng khí, giúp hạt nảy mầm đều.
- **Nước tưới cây con (tuần 1–3):** Vì Rockwool và Vermiculite là giá thể trơ không có dinh dưỡng, sau khi nhú mầm cần tưới dung dịch loãng (bằng 1/4–1/2 nồng độ trên giàn, khoảng **200–400 ppm**, tức **EC ≈ 0.4–0.8 mS/cm**) mỗi ngày 1 lần.
- **Phương án đơn giản hơn:** Mút xốp ươm hạt có **`pH = 7`**, thấm nước dùng ngay không cần ngâm xử lý pH.

---

## PHẦN 2: Hướng dẫn làm Hệ thống Thủy canh từ Bước 0 (DWC)

### Bước 0: Chọn mô hình khởi đầu

Người mới nên bắt đầu bằng **Thủy canh tĩnh có sục khí (DWC)** — 1 thùng khoảng **6–12 cây xà lách/cải** — để nắm vững kỹ thuật trước khi nâng cấp lên giàn ống hồi lưu hay tháp đứng.

| Tiêu chí | Thủy canh tĩnh có sục khí (DWC) *(Khuyên bắt đầu)* | Thủy canh hồi lưu (Ống PVC / Tháp) |
| --- | --- | --- |
| Độ khó lắp đặt | Rất dễ, chỉ cần khoét lỗ nắp thùng | Trung bình – khó, cần khung và chống rò |
| Thiết bị tạo dòng | Máy sủi oxy bể cá chạy liên tục | Bơm chìm nước + ổ cắm hẹn giờ (Timer) |
| Rủi ro mất điện | Thấp (rễ vẫn ngâm nước nhiều giờ) | Cao hơn (ống cạn nước nhanh khi nắng) |
| Chi phí cơ bản | Thấp, phù hợp tập làm quy mô nhỏ | Cao hơn (khoảng 2 – 5 triệu đồng) |

### Bước 1: Chuẩn bị vật tư

Xem danh sách đầy đủ trong [01-bom-and-budget.md](01-bom-and-budget.md#3-bảng-vật-tư-hệ-thống-thủy-canh-dwc-khởi-đầu-giai-đoạn-2a) (thùng 20–30L, rọ 65×65 mm, máy sủi oxy + dây hơi + đá sủi, hạt giống, mút xốp hoặc Rockwool + Vermiculite, dinh dưỡng Part A + Part B, bút TDS, bộ test pH và chai pH Down).

### Bước 2: Chế thùng trồng DWC

- Rửa sạch thùng xốp/nhựa sâu **20–30 cm** (dung tích **20–30 lít**).
- Nếu thùng sáng màu, **bọc giấy bạc hoặc dán băng dính đen** quanh thành thùng để chặn tuyệt đối ánh nắng (tránh mọc rêu tảo hút hết dinh dưỡng và oxy).
- Khoét các lỗ tròn trên nắp vừa vành rọ nhựa `65×65 mm`, **tâm các lỗ cách nhau 15–20 cm**.
- Khoét 1 lỗ nhỏ bên mép nắp để luồn dây sủi oxy và thả đá sủi xuống đáy thùng.

### Bước 3: Ươm hạt thành cây con (7–14 ngày)

- Thấm đẫm nước vào mút xốp (hoặc ngâm Rockwool trong nước `pH ≈ 5.5`), tra **1–2 hạt vào mỗi lỗ** (có thể rắc thêm lớp mỏng Vermiculite).
- Ủ nơi thoáng mát **2–3 ngày** cho nứt mầm. Khi vừa nhú mầm xanh, **đưa ngay ra nơi có nắng nhẹ hoặc dưới đèn LED** để cây không bị vống thân.
- Khi bung lá mầm, giữ ẩm bằng nước dinh dưỡng loãng (**200–400 ppm**) cho đến khi cây đạt **2–3 cặp lá thật** và rễ trắng đâm xuyên đáy giá thể *(hoặc chạy trực tiếp trong Trạm ươm mầm thủy canh G1 → G2)*.

### Bước 4: Pha dung dịch dinh dưỡng chuẩn

> [!CAUTION]
> **Quy tắc vàng khi pha dinh dưỡng A + B:**
> **Tuyệt đối không đổ trực tiếp dung dịch Part A và Part B đậm đặc vào nhau** trước khi hòa vào nước, vì ion `Ca` gặp `SO₄` sẽ tạo **kết tủa trắng (`CaSO₄`)** làm hỏng phân và khóa dưỡng chất.

Thứ tự pha 5 bước:

1. Đổ nước sạch vào thùng *(nước máy nên mở nắp để qua đêm cho bay hết Clo)*.
2. Đong **Part A** theo tỷ lệ nhà sản xuất đổ vào thùng, **khuấy tan hoàn toàn**.
3. Đong **Part B** với lượng tương đương đổ vào thùng, **khuấy đều lần nữa**.
4. Dùng **bút đo TDS** kiểm tra nồng độ *(cao thì châm thêm nước lã; thấp thì bổ sung lần lượt A rồi B)*.
5. Đo **pH cuối cùng**, giữ chuẩn **5.5 – 6.5** cho rau ăn lá *(dùng `pH Down` hạ nếu pH cao)*.

**Bảng mức nồng độ PPM tham khảo cho rau ăn lá:**

| Giai đoạn sinh trưởng | Xà lách | Các loại cải | Ghi chú |
| --- | :---: | :---: | --- |
| Cây con mới lên thùng | **400 – 600 ppm** | **600 – 800 ppm** | Giúp rễ làm quen dung dịch |
| Cây đang lớn mạnh | **800 – 1.000 ppm** | **900 – 1.200 ppm** | Theo dõi đầu rễ, tránh cháy rễ |
| 7–10 ngày trước thu hoạch | **500 – 700 ppm** | **500 – 700 ppm** | Chỉ châm thêm nước lã để giảm tồn dư Nitrat, rau ngọt & giòn hơn |
| Mùa nắng nóng | *(giảm 10–20%)* | *(giảm 10–20%)* | Pha loãng hơn mức tối đa để tránh cháy đầu rễ |

### Bước 5: Đưa cây lên thùng, chăm sóc & thu hoạch

- **Mực nước (tạo khoảng thở oxy):**
  - Lúc mới lên thùng: để đáy rọ **chạm mặt nước 1–2 cm**.
  - Khi rễ đã mọc dài: **hạ mực nước thấp hơn đáy rọ 2–3 cm** để tạo khoảng thở oxy cho phần rễ trên, tránh thối gốc.
- **Ánh sáng & oxy:** Đặt nơi có nắng trực tiếp **4–6 tiếng/ngày** (hoặc dùng đèn LED nông nghiệp) và **bật máy sủi oxy liên tục 24/7**.
- **Kiểm tra định kỳ:** Mỗi **5–7 ngày** đo lại TDS, pH và châm bổ sung; **thay mới toàn bộ nước mỗi 10–14 ngày** hoặc sau mỗi vụ.
- **Thu hoạch & vệ sinh:** Thu hoạch sau **25–40 ngày** kể từ lúc gieo. Cọ rửa sạch thùng, rọ, đá sủi và phơi khô trước khi trồng lứa mới.

### Bước 5B: Mẹo chuyển cây con sang **Tháp thủy canh** (lứa gối đầu 10–14 ngày)

- **Chờ đúng thời điểm:** Không cắm cây vừa mới nhú rễ (ngày 4–5) lên tháp đang chạy `600–900 ppm` vì dễ cháy đầu rễ non và dòng nước chưa tạt tới rễ. Giữ trong lồng ươm **10–14 ngày** (tới khi **2–3 lá thật** & rễ trắng đâm xuyên đáy xốp **`3–5 cm`**) rồi cắm gối đầu ngay khi thu hoạch lứa cũ trên tháp.
- **Tưới lồng ươm chuẩn v2.2 (Tưới kép):** Tích hợp cả **Tưới mưa nhẹ (`GPIO 3`, 4 béc thấp)** lẫn **Thủy triều Ebb & Flow (`GPIO 38`, dâng đáy & xả cạn qua ống chống tràn)**. Mặc định `G1 = Tưới mưa nhẹ 10s/12h` để giữ ẩm mặt hạt, `G2 = Thủy triều 75s/12h` để dụ rễ đâm thẳng xuống đáy `3–5 cm` (có thể đổi qua lại bất kỳ lúc nào trên Web/Telegram).
- **Thuận lợi trên tháp:** Rễ thò `3–5 cm` chạm ngay dòng nước chảy qua lõi tháp, thân đã được quạt đối lưu tôi cứng (*hardening-off*) nên gần như không sốc nắng gió.

---

## PHẦN 3: Lộ trình nâng cấp (Giai đoạn 2B & 2C)

### Giai đoạn 2B: Thủy canh tự cân bằng pH / EC
- **Độ khó:** Khá | **Chi phí ước tính:** ~1,2tr – 3,5tr₫
- **Nâng cấp chính:**
  - Đầu dò pH & EC công nghiệp có hiệu chuẩn 2 điểm.
  - Bơm định lượng (peristaltic dosing pumps) điều khiển vòng kín tự châm Part A, Part B và pH Down.

### Giai đoạn 2C: Giàn Robot Khí canh chính xác (Gantry Aeroponics)
- **Độ khó:** Khó | **Chi phí ước tính:** ~2,8tr – 4,5tr₫
- **Nâng cấp chính:**
  - Cơ khí ray trượt (Gantry) mang camera quét từng rọ cây.
  - Thị giác máy tính đo diện tích lá & chỉ số màu xanh thực vật Excess Green: `ExG = 2G - R - B`.
  - Phun sương trực tiếp vùng rễ kết hợp bồn hồi lưu tự cân bằng pH / EC.
