"""
Hand Mouse - کنترل موس با حرکات دست از طریق وب‌کم (ویندوز)

- انگشت اشاره باز + بقیه انگشت‌ها بسته  -> حرکت موس
- باز کردن همه انگشت‌ها               -> کلیک
- دو بار باز کردن همه انگشت‌ها پشت هم  -> دابل‌کلیک
- خروج: کلید q یا ESC روی پنجره دوربین
"""
import ctypes
import math
import time

import cv2
import mediapipe as mp
import pyautogui

# ---------- تنظیمات (در صورت نیاز تغییر دهید) ----------
CAM_INDEX = 0          # شماره دوربین
FRAME_W, FRAME_H = 640, 480
MARGIN = 100           # حاشیه‌ی ناحیه فعال در تصویر (پیکسل)
SMOOTHING = 5          # بزرگ‌تر = نرم‌تر ولی کندتر
DOUBLE_WINDOW = 0.45   # ثانیه: فاصله مجاز بین دو باز شدن برای دابل‌کلیک
OPEN_FRAMES = 3        # تعداد فریم پایدار برای تشخیص «کف دست باز»
CLOSE_FRAMES = 3       # تعداد فریم پایدار برای تشخیص «دست بسته»
# -------------------------------------------------------

try:
    ctypes.windll.user32.SetProcessDPIAware()
except Exception:
    pass

pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils


def dist(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def finger_extended(lm, tip, pip):
    """انگشت باز است اگر نوک آن از مچ دورتر از مفصل میانی باشد."""
    return dist(lm[tip], lm[0]) > dist(lm[pip], lm[0]) * 1.05


def thumb_extended(lm):
    return dist(lm[4], lm[17]) > dist(lm[2], lm[17])


def get_state(lm):
    index = finger_extended(lm, 8, 6)
    middle = finger_extended(lm, 12, 10)
    ring = finger_extended(lm, 16, 14)
    pinky = finger_extended(lm, 20, 18)
    thumb = thumb_extended(lm)
    open_palm = index and middle and ring and pinky and thumb
    pointing = index and not (middle or ring or pinky)
    return open_palm, pointing


def interp(v, a, b, c, d):
    v = max(a, min(b, v))
    return c + (v - a) * (d - c) / (b - a)


def main():
    screen_w, screen_h = pyautogui.size()
    cap = cv2.VideoCapture(CAM_INDEX, cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)
    if not cap.isOpened():
        print("دوربین باز نشد. دسترسی دوربین را در تنظیمات ویندوز بررسی کنید.")
        return

    cur_x, cur_y = pyautogui.position()
    open_count = close_count = 0
    is_open = False
    pending_click = None  # زمان اولین کلیک در انتظار
    status = ""

    with mp_hands.Hands(
        max_num_hands=1,
        model_complexity=0,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.6,
    ) as hands:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)
            h, w = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = hands.process(rgb)
            now = time.time()

            cv2.rectangle(frame, (MARGIN, MARGIN), (w - MARGIN, h - MARGIN),
                          (255, 0, 255), 2)

            if result.multi_hand_landmarks:
                hand = result.multi_hand_landmarks[0]
                lm = hand.landmark
                mp_draw.draw_landmarks(frame, hand, mp_hands.HAND_CONNECTIONS)

                open_palm, pointing = get_state(lm)

                # پایدارسازی تشخیص باز/بسته (جلوگیری از کلیک اشتباه)
                if open_palm:
                    open_count += 1
                    close_count = 0
                else:
                    close_count += 1
                    open_count = 0

                if not is_open and open_count >= OPEN_FRAMES:
                    is_open = True
                    # رویداد «باز شدن کف دست»
                    if pending_click and now - pending_click <= DOUBLE_WINDOW:
                        pyautogui.doubleClick()
                        pending_click = None
                        status = "DOUBLE CLICK"
                    else:
                        pending_click = now
                        status = "CLICK"
                elif is_open and close_count >= CLOSE_FRAMES:
                    is_open = False

                # حرکت موس فقط در حالت اشاره (و نه هنگام باز بودن کف دست)
                if pointing and not is_open:
                    tip = lm[8]
                    px, py = tip.x * w, tip.y * h
                    tx = interp(px, MARGIN, w - MARGIN, 0, screen_w - 1)
                    ty = interp(py, MARGIN, h - MARGIN, 0, screen_h - 1)
                    cur_x += (tx - cur_x) / SMOOTHING
                    cur_y += (ty - cur_y) / SMOOTHING
                    pyautogui.moveTo(int(cur_x), int(cur_y), _pause=False)
                    cv2.circle(frame, (int(px), int(py)), 10, (0, 255, 0), -1)
                    status = "MOVE"
            else:
                open_count = close_count = 0
                is_open = False

            # اگر بعد از مهلت، باز شدن دوم نیامد، کلیک تکی بزن
            if pending_click and now - pending_click > DOUBLE_WINDOW:
                pyautogui.click()
                pending_click = None

            cv2.putText(frame, status, (10, 30), cv2.FONT_HERSHEY_SIMPLEX,
                        0.9, (0, 255, 255), 2)
            cv2.imshow("Hand Mouse (q / ESC = exit)", frame)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
