# 05. Lưu ý thực tế & Nhật ký thử nghiệm đối chứng A/B

## Lưu ý để tăng tỷ lệ nảy mầm

1. **Nhiệt độ đất khác nhiệt độ không khí:** Nếu muốn điều khiển tấm sưởi chính xác hơn nữa, gắn thêm 1 đầu dò **DS18B20 chống nước** cắm trực tiếp vào giá thể thay vì chỉ dựa vào DHT22 trong không khí.
2. **Ngưỡng nhiệt theo đúng loại hạt:**
   - Cà chua / ớt / dưa leo / rau muống (ưa ấm): `25 – 29°C`
   - Xà lách và các loại cải (ưa mát): `18 – 22°C`
3. **Thử nghiệm đối chứng A/B:** Gieo song song **1 khay trong trạm ươm tự động (A)** và **1 khay để ngoài trời tưới tay (B)** với cùng loại hạt, cùng giá thể, cùng số hạt để đánh giá khách quan hiệu quả của hệ thống.

---

## Mẫu nhật ký lô thử nghiệm A/B

### Thông tin lô gieo

- **Mã lô:** `BATCH-01`
- **Loại hạt giống:** *(ví dụ: Xà lách / Cà chua / Rau muống)*
- **Ngày gieo:** `YYYY-MM-DD`
- **Giá thể:** *(ví dụ: Mụn dừa + trấu hun / viên nén xơ dừa)*
- **Số hạt mỗi khay:** Khay A (Tự động): `___` hạt | Khay B (Đối chứng): `___` hạt
- **Ngưỡng cài đặt:** G1: `___–___°C`, Ẩm KK `___%`, Ẩm đất `___%` | G2: `___–___°C`, LED `14h/10h`

### Theo dõi hằng ngày

| Ngày | Giai đoạn | Nhiệt TB (°C) | Ẩm KK TB (%) | Ẩm đất TB (%) | Số hạt nảy mầm (A) | Số hạt nảy mầm (B) | Ghi chú (nấm, sâu, vóng thân...) |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| D+1 | G1 | | | | | | |
| D+2 | G1 | | | | | | |
| D+3 | G1 | | | | | | |
| D+4 | G1/G2 | | | | | | |
| D+5 | G2 | | | | | | |
| D+6 | G2 | | | | | | |
| D+7 | G2 | | | | | | |
| D+10 | G2 | | | | | | |
| D+14 | G2 | | | | | | *(Đủ 2–3 lá thật → sẵn sàng chuyển lên giàn)* |

### Tổng kết so sánh

| Chỉ số | Khay A (Trạm tự động) | Khay B (Đối chứng tưới tay) | Chênh lệch |
| --- | :---: | :---: | :---: |
| Tỷ lệ nảy mầm (%) | `___%` | `___%` | |
| Thời gian nhú mầm trung bình (ngày) | `___` | `___` | |
| Tỷ lệ cây sống đạt 2–3 lá thật (%) | `___%` | `___%` | |
| Độ đồng đều chiều cao / thân mập | | | |
| Đánh giá chung & điều chỉnh cho lô sau | | | |
