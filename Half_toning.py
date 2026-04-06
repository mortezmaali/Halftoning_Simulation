import cv2
import numpy as np
import math
import tkinter as tk


# ============================================================
# USER SETTINGS
# ============================================================
IMAGE_PATH = "Downloads\IMG_7112.jpg"   # <-- change this to your image
FPS = 60

HALFTONE_STAGE_SECONDS = 14.0
FINAL_HOLD_SECONDS = 3.0

START_CELL = 42.0
END_CELL = 2.0

MAX_IMAGE_FRACTION = 0.92
WINDOW_NAME = "Halftone To Digital"
LOOP_VIDEO = True


# ============================================================
# HELPERS
# ============================================================
def get_screen_size(default=(1600, 900)):
    try:
        root = tk.Tk()
        root.withdraw()
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
        root.destroy()
        return sw, sh
    except Exception:
        return default


def smootherstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * t * (t * (t * 6 - 15) + 10)


def fit_to_screen(img, sw, sh, frac=0.92):
    h, w = img.shape[:2]
    scale = min((sw * frac) / w, (sh * frac) / h)
    new_w = max(1, int(round(w * scale)))
    new_h = max(1, int(round(h * scale)))
    return cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)


def centered_canvas(img, sw, sh):
    canvas = np.zeros((sh, sw, 3), dtype=np.uint8)
    h, w = img.shape[:2]
    x0 = (sw - w) // 2
    y0 = (sh - h) // 2
    canvas[y0:y0 + h, x0:x0 + w] = img
    return canvas


def add_big_top_text(img, text, y=78, scale=1.6, color=(0, 255, 255), thickness=4):
    """
    Yellow text with black outline.
    OpenCV uses BGR, so yellow = (0, 255, 255).
    """
    out = img.copy()
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), _ = cv2.getTextSize(text, font, scale, thickness)
    x = (out.shape[1] - tw) // 2

    # Black outline
    cv2.putText(out, text, (x, y), font, scale, (0, 0, 0), thickness + 4, cv2.LINE_AA)

    # Yellow fill
    cv2.putText(out, text, (x, y), font, scale, color, thickness, cv2.LINE_AA)

    return out


def blend_images(a, b, alpha):
    a_f = a.astype(np.float32)
    b_f = b.astype(np.float32)
    out = (1.0 - alpha) * a_f + alpha * b_f
    return np.clip(out, 0, 255).astype(np.uint8)


# ============================================================
# HALFTONE
# ============================================================
def halftone_dots(gray_img, cell_size):
    """
    Black dots on white background.
    Darker regions get larger dots.
    """
    h, w = gray_img.shape
    out = np.full((h, w, 3), 255, dtype=np.uint8)

    cell = max(2, int(round(cell_size)))

    for y in range(0, h, cell):
        for x in range(0, w, cell):
            block = gray_img[y:min(y + cell, h), x:min(x + cell, w)]
            mean_val = float(block.mean())
            darkness = 1.0 - (mean_val / 255.0)

            radius = int(round((darkness ** 0.92) * (cell * 0.5)))

            cx = x + block.shape[1] // 2
            cy = y + block.shape[0] // 2

            if radius > 0:
                cv2.circle(out, (cx, cy), radius, (0, 0, 0), -1, lineType=cv2.LINE_AA)

    return out


def smooth_halftone_frame(gray_img, cell_float):
    """
    Blend neighboring halftone levels for smoother transition.
    """
    c1 = max(2, int(math.floor(cell_float)))
    c2 = max(2, int(math.ceil(cell_float)))

    if c1 == c2:
        return halftone_dots(gray_img, c1)

    img1 = halftone_dots(gray_img, c1)
    img2 = halftone_dots(gray_img, c2)

    alpha = cell_float - c1
    return blend_images(img1, img2, 1.0 - alpha)


# ============================================================
# FRAME BUILDER
# ============================================================
def build_animation_frame(t, gray_img, original_bgr):
    total_halftone = HALFTONE_STAGE_SECONDS

    if t <= total_halftone:
        p = smootherstep(t / total_halftone)
        q = smootherstep(p)

        cell = START_CELL + (END_CELL - START_CELL) * q
        halftone = smooth_halftone_frame(gray_img, cell)

        blend_start = 0.58
        if q < blend_start:
            frame = halftone
        else:
            alpha = (q - blend_start) / (1.0 - blend_start)
            alpha = smootherstep(alpha)
            frame = blend_images(halftone, original_bgr, alpha)

        frame = add_big_top_text(frame, "WAIT FOR THE FINAL REVEAL", scale=1.6)
        return frame

    else:
        frame = original_bgr.copy()
        frame = add_big_top_text(frame, "WAIT FOR THE FINAL REVEAL", scale=1.6)
        return frame


# ============================================================
# PLAYER
# ============================================================
def play_animation(original_bgr):
    sw, sh = get_screen_size()

    display_base = fit_to_screen(original_bgr, sw, sh, frac=MAX_IMAGE_FRACTION)
    gray_img = cv2.cvtColor(display_base, cv2.COLOR_BGR2GRAY)
    original_bgr_small = display_base.copy()

    total_duration = HALFTONE_STAGE_SECONDS + FINAL_HOLD_SECONDS

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)

    try:
        cv2.setWindowProperty(WINDOW_NAME, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    except Exception:
        pass

    try:
        cv2.resizeWindow(WINDOW_NAME, sw, sh)
        cv2.moveWindow(WINDOW_NAME, 0, 0)
    except Exception:
        pass

    t = 0.0
    dt = 1.0 / FPS

    while True:
        frame = build_animation_frame(t, gray_img, original_bgr_small)
        canvas = centered_canvas(frame, sw, sh)
        cv2.imshow(WINDOW_NAME, canvas)

        key = cv2.waitKey(int(1000 / FPS)) & 0xFF
        if key in (27, ord("q")):
            break

        t += dt

        if t > total_duration:
            if LOOP_VIDEO:
                t = 0.0
            else:
                t = total_duration - FINAL_HOLD_SECONDS

    cv2.destroyAllWindows()


# ============================================================
# RUN
# ============================================================
def main():
    img = cv2.imread(IMAGE_PATH, cv2.IMREAD_COLOR)
    if img is None:
        raise FileNotFoundError(
            f"Could not read image at: {IMAGE_PATH}\n"
            f"Please change IMAGE_PATH to a valid image file."
        )

    play_animation(img)


if __name__ == "__main__":
    main()