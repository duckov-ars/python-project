import os

os.environ['KMP_DUPLICATE_LIB_OK'] = 'TRUE'
import cv2
import numpy as np
import easyocr
import customtkinter as ctk
from PIL import Image, ImageTk
import re


class LicensePlateApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("HỆ THỐNG NHẬN DIỆN BIỂN SỐ XE - AUTOMATION K25")
        self.geometry("1400x850")
        ctk.set_appearance_mode("dark")

        # --- Cấu hình Logic & Camera ---
        self.reader = easyocr.Reader(['en'], gpu=False)
        self.cap = cv2.VideoCapture(1)

        # Lấy kích thước camera
        self.cam_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.cam_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if self.cam_width == 0 or self.cam_height == 0:
            self.cam_width, self.cam_height = 640, 480

        # Biến trạng thái ổn định
        self.stable_text = ""
        self.stable_line1 = ""
        self.stable_line2 = ""
        self.last_reading = ""
        self.counter = 0
        self.no_text_counter = 0
        self.CONFIDENCE_THRESHOLD = 3  # Tăng lên để ổn định hơn

        # Tính toán ROI ở chính giữa - MỞ RỘNG HƠN
        roi_width = 600  # Tăng từ 500
        roi_height = 250  # Tăng từ 200
        self.roi_x = (self.cam_width - roi_width) // 2
        self.roi_y = (self.cam_height - roi_height) // 2
        self.roi_w = roi_width
        self.roi_h = roi_height

        # --- Thiết lập Layout Giao diện ---
        self.grid_columnconfigure(1, weight=2)
        self.grid_columnconfigure(2, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # 1. Sidebar bên trái (Điều khiển)
        self.sidebar = ctk.CTkFrame(self, width=200, corner_radius=0)
        self.sidebar.grid(row=0, column=0, rowspan=2, sticky="nsew")

        self.logo_label = ctk.CTkLabel(self.sidebar, text="AUTOMATION\nPROJECT",
                                       font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.pack(pady=30)

        self.btn_start = ctk.CTkButton(self.sidebar, text="BẮT ĐẦU", command=self.start_cam,
                                       fg_color="#27ae60", hover_color="#2ecc71", height=40)
        self.btn_start.pack(pady=10, padx=20)

        self.btn_stop = ctk.CTkButton(self.sidebar, text="DỪNG", command=self.stop_cam,
                                      fg_color="#c0392b", hover_color="#e74c3c", height=40)
        self.btn_stop.pack(pady=10, padx=20)

        # Thông tin camera
        info_frame = ctk.CTkFrame(self.sidebar, fg_color="#1e1e1e")
        info_frame.pack(pady=20, padx=10, fill="x")

        ctk.CTkLabel(info_frame, text="📹 THÔNG SỐ",
                     font=ctk.CTkFont(weight="bold")).pack(pady=5)
        ctk.CTkLabel(info_frame, text=f"Camera: {self.cam_width}x{self.cam_height}",
                     font=ctk.CTkFont(size=10)).pack()
        ctk.CTkLabel(info_frame, text=f"ROI: {roi_width}x{roi_height}",
                     font=ctk.CTkFont(size=10)).pack(pady=(0, 5))

        self.status_label = ctk.CTkLabel(self.sidebar, text="Trạng thái: Sẵn sàng",
                                         text_color="yellow", font=ctk.CTkFont(size=12, weight="bold"))
        self.status_label.pack(side="bottom", pady=20)

        # 2. Khu vực Video chính (Ở giữa)
        self.video_frame = ctk.CTkFrame(self)
        self.video_frame.grid(row=0, column=1, padx=10, pady=20, sticky="nsew")

        self.video_label = ctk.CTkLabel(self.video_frame, text="Nhấn Start để mở Camera")
        self.video_label.pack(expand=True, fill="both")

        # 3. Khu vực XỬ LÝ & PHÁT HIỆN (Bên phải)
        self.right_panel = ctk.CTkFrame(self, width=320)
        self.right_panel.grid(row=0, column=2, padx=10, pady=20, sticky="nsew")

        # === PHẦN XỬ LÝ ẢNH ===
        process_frame = ctk.CTkFrame(self.right_panel, fg_color="#1a1a1a")
        process_frame.pack(pady=10, padx=10, fill="x")

        ctk.CTkLabel(process_frame, text="⚙️ XỬ LÝ ẢNH",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(pady=10)

        # Canny Edge
        ctk.CTkLabel(process_frame, text="Canny Edge Detection",
                     font=ctk.CTkFont(size=11)).pack(pady=(5, 0))
        self.canny_label = ctk.CTkLabel(process_frame, text="")
        self.canny_label.pack(pady=5)

        # Threshold
        ctk.CTkLabel(process_frame, text="Binary Threshold",
                     font=ctk.CTkFont(size=11)).pack(pady=(10, 0))
        self.thresh_label = ctk.CTkLabel(process_frame, text="")
        self.thresh_label.pack(pady=5)

        # === PHẦN BIỂN SỐ PHÁT HIỆN ===
        detection_frame = ctk.CTkFrame(self.right_panel, fg_color="#1a1a1a")
        detection_frame.pack(pady=10, padx=10, fill="both", expand=True)

        ctk.CTkLabel(detection_frame, text="🎯 BIỂN SỐ PHÁT HIỆN",
                     font=ctk.CTkFont(size=14, weight="bold")).pack(pady=10)

        # Ảnh biển số crop - MỞ RỘNG
        self.plate_crop_label = ctk.CTkLabel(detection_frame, text="Chưa phát hiện")
        self.plate_crop_label.pack(pady=10)

        # Chi tiết nhận diện
        detail_box = ctk.CTkFrame(detection_frame, fg_color="#2d2d2d")
        detail_box.pack(pady=10, padx=10, fill="x")

        # Dòng 1
        ctk.CTkLabel(detail_box, text="📝 DÒNG 1:",
                     font=ctk.CTkFont(size=11, weight="bold")).pack(pady=(10, 0))
        self.line1_label = ctk.CTkLabel(detail_box, text="---",
                                        font=ctk.CTkFont(size=18, weight="bold"),
                                        text_color="#3498db")
        self.line1_label.pack(pady=5)

        # Dòng 2
        ctk.CTkLabel(detail_box, text="📝 DÒNG 2:",
                     font=ctk.CTkFont(size=11, weight="bold")).pack(pady=(10, 0))
        self.line2_label = ctk.CTkLabel(detail_box, text="---",
                                        font=ctk.CTkFont(size=18, weight="bold"),
                                        text_color="#e74c3c")
        self.line2_label.pack(pady=5)

        # Độ tin cậy
        ctk.CTkLabel(detail_box, text="💯 ĐỘ TIN CẬY:",
                     font=ctk.CTkFont(size=11, weight="bold")).pack(pady=(10, 0))
        self.confidence_label = ctk.CTkLabel(detail_box, text="0%",
                                             font=ctk.CTkFont(size=16, weight="bold"),
                                             text_color="#95a5a6")
        self.confidence_label.pack(pady=(5, 10))

        # 4. Khu vực kết quả CUỐI CÙNG (Dưới cùng)
        self.result_frame = ctk.CTkFrame(self, height=140, fg_color="#1a472a")
        self.result_frame.grid(row=1, column=1, columnspan=2, padx=10, pady=10, sticky="ew")

        self.res_title = ctk.CTkLabel(self.result_frame, text="🚗 BIỂN SỐ HOÀN CHỈNH:",
                                      font=ctk.CTkFont(size=20, weight="bold"),
                                      text_color="#ecf0f1")
        self.res_title.pack(pady=15)

        self.plate_label = ctk.CTkLabel(self.result_frame, text="--- --- ---",
                                        font=ctk.CTkFont(size=50, weight="bold"),
                                        text_color="#2ECC71")
        self.plate_label.pack(pady=10)

        self.is_running = False
        self.update_frame()

    def clean_license_plate_text(self, text):
        """Làm sạch và chuẩn hóa text biển số"""
        # Loại bỏ khoảng trắng thừa
        text = text.strip().upper()
        # Loại bỏ ký tự đặc biệt (chỉ giữ chữ, số, dấu gạch ngang và dấu chấm)
        text = re.sub(r'[^A-Z0-9\-\.]', '', text)
        return text

    def parse_two_line_plate(self, results):
        """Phân tích biển số 2 dòng từ kết quả OCR"""
        if not results:
            return "", "", 0.0

        # Sắp xếp theo tọa độ Y (từ trên xuống dưới)
        sorted_results = sorted(results, key=lambda x: x[0][0][1])

        line1_text = ""
        line2_text = ""
        total_conf = 0.0

        # Nếu có ít nhất 2 dòng
        if len(sorted_results) >= 2:
            # Dòng 1 (trên cùng)
            line1_text = self.clean_license_plate_text(sorted_results[0][1])
            conf1 = sorted_results[0][2]

            # Dòng 2 (dưới)
            line2_text = self.clean_license_plate_text(sorted_results[1][1])
            conf2 = sorted_results[1][2]

            total_conf = (conf1 + conf2) / 2

        elif len(sorted_results) == 1:
            # Chỉ có 1 dòng - cố gắng tách nếu có dấu gạch ngang hoặc khoảng trắng
            full_text = self.clean_license_plate_text(sorted_results[0][1])
            conf = sorted_results[0][2]

            # Thử tách theo pattern biển số Việt Nam
            # VD: "29A12345" -> "29A" và "12345"
            match = re.match(r'^(\d{2}[A-Z]{1,2})[\-\.]?(\d{4,5})$', full_text)
            if match:
                line1_text = match.group(1)
                line2_text = match.group(2)
            else:
                # Không tách được, gán vào dòng 1
                line1_text = full_text
                line2_text = ""

            total_conf = conf

        return line1_text, line2_text, total_conf

    def process_frame_logic(self, img):
        """Xử lý ảnh và trả về thông tin biển số"""
        # Tiền xử lý ảnh
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        h, s, v = cv2.split(hsv)
        img_clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(v)

        matna1 = np.ones((7, 7), np.uint8)
        img_TopHat = cv2.morphologyEx(img_clahe, cv2.MORPH_TOPHAT, matna1, iterations=10)
        img_BlackHat = cv2.morphologyEx(img_clahe, cv2.MORPH_BLACKHAT, matna1, iterations=10)
        gray_sau_khi_chinh = cv2.subtract(cv2.add(img_clahe, img_TopHat), img_BlackHat)

        # Làm mịn và threshold
        img_lam_min = cv2.GaussianBlur(gray_sau_khi_chinh, (5, 5), 0)
        img_BW = cv2.adaptiveThreshold(img_lam_min, 255.0, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                       cv2.THRESH_BINARY_INV, 15, 5)

        # Canny edge detection
        img_canny = cv2.Canny(img_BW, 250, 255)
        img_dilated = cv2.dilate(img_canny, np.ones((3, 3), np.uint8), iterations=1)

        # Tìm contour
        contours, _ = cv2.findContours(img_dilated, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:15]  # Tăng lên 15

        screenCnt = None
        for c in contours:
            chuvi = cv2.arcLength(c, True)
            goc = cv2.approxPolyDP(c, 0.06 * chuvi, True)
            if len(goc) == 4:
                x, y, w, h = cv2.boundingRect(c)
                # Thêm điều kiện tỷ lệ của biển số (thường rộng hơn cao)
                aspect_ratio = w / float(h)
                if 1.5 < aspect_ratio < 5.0:  # Tỷ lệ điển hình của biển số
                    dientich = cv2.contourArea(c)
                    if screenCnt is None or dientich > screenCnt[0]:
                        screenCnt = [dientich, c, goc]

        line1 = ""
        line2 = ""
        bbox = None
        plate_crop = None
        confidence = 0.0

        if screenCnt is not None:
            x, y, w, h = cv2.boundingRect(screenCnt[1])

            # Mở rộng bbox một chút để capture đầy đủ
            padding = 5
            x = max(0, x - padding)
            y = max(0, y - padding)
            w = min(img.shape[1] - x, w + 2 * padding)
            h = min(img.shape[0] - y, h + 2 * padding)

            bbox = (x, y, w, h)

            # Crop ảnh biển số
            plate_crop = img[y:y + h, x:x + w].copy()

            # Tiền xử lý ảnh crop để OCR tốt hơn
            plate_gray = cv2.cvtColor(plate_crop, cv2.COLOR_BGR2GRAY)
            plate_gray = cv2.bilateralFilter(plate_gray, 11, 17, 17)

            # Thực hiện OCR với nhiều allowlist khác nhau
            try:
                # Thử OCR với allowlist chỉ chữ và số
                results = self.reader.readtext(
                    plate_gray,
                    allowlist='0123456789ABCDEFGHKLMNPRSTUVXYZ-.',
                    paragraph=False,
                    min_size=10
                )

                if results:
                    # Phân tích 2 dòng
                    line1, line2, confidence = self.parse_two_line_plate(results)

                    # Tạo text kết hợp
                    combined_text = f"{line1} {line2}" if line2 else line1

                    # Xử lý ổn định
                    if combined_text == self.last_reading and confidence > 0.4:
                        self.counter += 1
                        if self.counter >= self.CONFIDENCE_THRESHOLD:
                            self.stable_text = combined_text
                            self.stable_line1 = line1
                            self.stable_line2 = line2
                            self.no_text_counter = 0
                    else:
                        self.counter = 0
                        self.last_reading = combined_text
                else:
                    # Không phát hiện được text
                    self.no_text_counter += 1
                    if self.no_text_counter > 30:  # Reset sau 30 frames không có kết quả
                        self.stable_text = ""
                        self.stable_line1 = ""
                        self.stable_line2 = ""

            except Exception as e:
                print(f"OCR Error: {e}")

        return img_canny, img_BW, bbox, plate_crop, self.stable_line1, self.stable_line2, confidence

    def update_frame(self):
        if self.is_running:
            ret, frame = self.cap.read()
            if ret:
                # Cắt ROI ở giữa
                roi_frame = frame[self.roi_y:self.roi_y + self.roi_h,
                self.roi_x:self.roi_x + self.roi_w]

                # Xử lý logic
                img_canny, img_bw, bbox, plate_crop, line1, line2, confidence = self.process_frame_logic(roi_frame)

                # Vẽ khung ROI với hiệu ứng đẹp
                cv2.rectangle(frame, (self.roi_x, self.roi_y),
                              (self.roi_x + self.roi_w, self.roi_y + self.roi_h),
                              (0, 0, 255), 3)

                # Vẽ góc trang trí
                corner_length = 40
                corner_thickness = 6
                corners_data = [
                    # Góc trên trái
                    [(self.roi_x, self.roi_y), (self.roi_x + corner_length, self.roi_y),
                     (self.roi_x, self.roi_y), (self.roi_x, self.roi_y + corner_length)],
                    # Góc trên phải
                    [(self.roi_x + self.roi_w, self.roi_y), (self.roi_x + self.roi_w - corner_length, self.roi_y),
                     (self.roi_x + self.roi_w, self.roi_y), (self.roi_x + self.roi_w, self.roi_y + corner_length)],
                    # Góc dưới trái
                    [(self.roi_x, self.roi_y + self.roi_h), (self.roi_x + corner_length, self.roi_y + self.roi_h),
                     (self.roi_x, self.roi_y + self.roi_h), (self.roi_x, self.roi_y + self.roi_h - corner_length)],
                    # Góc dưới phải
                    [(self.roi_x + self.roi_w, self.roi_y + self.roi_h),
                     (self.roi_x + self.roi_w - corner_length, self.roi_y + self.roi_h),
                     (self.roi_x + self.roi_w, self.roi_y + self.roi_h),
                     (self.roi_x + self.roi_w, self.roi_y + self.roi_h - corner_length)]
                ]

                for corner in corners_data:
                    cv2.line(frame, corner[0], corner[1], (0, 255, 0), corner_thickness)
                    cv2.line(frame, corner[2], corner[3], (0, 255, 0), corner_thickness)

                # Text hướng dẫn
                cv2.putText(frame, "VUNG NHAN DIEN BIEN SO",
                            (self.roi_x + 15, self.roi_y - 15),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                # Vẽ bounding box của biển số
                if bbox is not None:
                    bx, by, bw, bh = bbox
                    # Vẽ viền vàng cho biển số
                    cv2.rectangle(frame,
                                  (self.roi_x + bx, self.roi_y + by),
                                  (self.roi_x + bx + bw, self.roi_y + by + bh),
                                  (0, 255, 255), 3)

                    # Vẽ text "DETECTED" với background
                    text = "DETECTED!"
                    text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
                    text_x = self.roi_x + bx
                    text_y = self.roi_y + by - 15

                    # Background cho text
                    cv2.rectangle(frame,
                                  (text_x - 5, text_y - text_size[1] - 5),
                                  (text_x + text_size[0] + 5, text_y + 5),
                                  (0, 255, 255), -1)

                    cv2.putText(frame, text,
                                (text_x, text_y),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)

                # Hiển thị Canny & Threshold
                self.show_image(img_canny, self.canny_label, size=(280, 100))
                self.show_image(img_bw, self.thresh_label, size=(280, 100))

                # Cập nhật ảnh crop biển số - MỞ RỘNG HƠN
                if plate_crop is not None and plate_crop.size > 0:
                    self.show_image(plate_crop, self.plate_crop_label, size=(280, 120))

                # Cập nhật thông tin text
                if line1 != "" or line2 != "":
                    # Cập nhật dòng 1
                    self.line1_label.configure(text=line1 if line1 else "---")
                    # Cập nhật dòng 2
                    self.line2_label.configure(text=line2 if line2 else "---")

                    # Cập nhật biển số đầy đủ
                    full_plate = f"{line1} {line2}" if line2 else line1
                    self.plate_label.configure(text=full_plate)

                    # Cập nhật độ tin cậy với màu sắc
                    conf_percent = confidence * 100
                    self.confidence_label.configure(
                        text=f"{conf_percent:.1f}%",
                        text_color="#2ecc71" if confidence > 0.7 else
                        "#f39c12" if confidence > 0.4 else "#e74c3c"
                    )
                else:
                    self.line1_label.configure(text="Đang quét...")
                    self.line2_label.configure(text="---")
                    self.confidence_label.configure(text="0%", text_color="#95a5a6")

                # Hiển thị video chính
                self.show_image(frame, self.video_label, size=(800, 480))

        self.after(15, self.update_frame)

    def show_image(self, cv_img, label, size):
        """Chuyển đổi OpenCV sang CTkImage"""
        if cv_img is None or cv_img.size == 0:
            return

        try:
            if len(cv_img.shape) == 2:
                img_rgb = cv2.cvtColor(cv_img, cv2.COLOR_GRAY2RGB)
            else:
                img_rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)

            img_pil = Image.fromarray(img_rgb)
            img_tk = ctk.CTkImage(light_image=img_pil, dark_image=img_pil, size=size)
            label.configure(image=img_tk, text="")
            label.image = img_tk
        except Exception as e:
            print(f"Error displaying image: {e}")

    def start_cam(self):
        self.is_running = True
        self.status_label.configure(text="Trạng thái: Đang chạy", text_color="#2ECC71")

    def stop_cam(self):
        self.is_running = False
        self.status_label.configure(text="Trạng thái: Đã dừng", text_color="#c0392b")

    def __del__(self):
        """Cleanup khi đóng app"""
        if hasattr(self, 'cap'):
            self.cap.release()


if __name__ == "__main__":
    app = LicensePlateApp()
    app.mainloop()