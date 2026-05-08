#  Traffic Sentinel - Hệ Thống Giám Sát Giao Thông Thông Minh (ITS)


**Traffic Sentinel** là một hệ thống phân tích video giao thông thời gian thực sử dụng Trí tuệ nhân tạo (AI). Hệ thống có khả năng phát hiện phương tiện, ước lượng khoảng cách, cảnh báo va chạm và thống kê lưu lượng giao thông thông qua giao diện 


##  Tính Năng Nổi Bật

Phát hiện & Định danh (Detection & Tracking):** Sử dụng **YOLOv8** kết hợp thuật toán **ByteTrack** để nhận diện và theo dõi đa đối tượng (Multi-object tracking) với ID riêng biệt.
Ước lượng khoảng cách (Distance Estimation):** Sử dụng thuật toán ánh xạ phối cảnh ngược (**Inverse Perspective Mapping**) để tính khoảng cách thực tế từ pixel ảnh, thay vì phương pháp tuyến tính thông thường.
Cảnh báo 3 Cấp độ:
    *  **An toàn (Safe):Khoảng cách > 15m.
    *  **Cảnh báo (Warning):Khoảng cách 5m - 15m.
    *  **Nguy hiểm (Danger):Khoảng cách < 5m (Tự động chụp ảnh bằng chứng).
Dashboard Thống kê:
    * Biểu đồ lưu lượng xe theo thời gian thực (Real-time Flow).
    * Thống kê phân loại phương tiện (Xe máy, Ô tô, Xe tải...).
    * Đánh giá mức độ rủi ro chung của dòng xe.
Đa nguồn đầu vào:** Hỗ trợ cả **Upload Video** (MP4, AVI) và **Webcam** trực tiếp.
Quản lý Phiên (Session Management):** Tự động làm sạch dữ liệu cũ khi bắt đầu video mới, đảm bảo tính chính xác cho từng lần kiểm thử.

---

##  Cài Đặt & Chạy Dự Án

### 1. Yêu cầu hệ thống
* Python 3.8 trở lên
* Khuyên dùng GPU (NVIDIA) để đạt FPS cao, nhưng hệ thống đã được tối ưu để chạy mượt trên CPU.

### 2. Cài đặt thư viện
Mở Terminal tại thư mục dự án và chạy lệnh:

```bash
pip install -r requirements.txt