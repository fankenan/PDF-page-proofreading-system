import cv2
import numpy as np
from PIL import Image, ImageEnhance
from typing import Tuple, Optional

def correct_rotation_pil(image: Image.Image, angle: int) -> Image.Image:
    if angle == 0:
        return image
    rotation_map = {90: 270, 180: 180, 270: 90}
    actual_angle = rotation_map.get(angle, 0)
    return image.rotate(actual_angle, expand=True, fillcolor='white')

def detect_skew_angle(image: np.ndarray) -> float:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    lines = cv2.HoughLines(edges, 1, np.pi / 180, 200)

    if lines is None or len(lines) == 0:
        return 0.0

    angles = []
    for line in lines[:50]:
        rho, theta = line[0]
        angle = np.degrees(theta) - 90
        if -45 <= angle <= 45:
            angles.append(angle)

    if not angles:
        return 0.0

    median_angle = np.median(angles)
    return float(median_angle)

def correct_skew(image: np.ndarray, angle: float) -> np.ndarray:
    if abs(angle) < 0.5:
        return image
    height, width = image.shape[:2]
    center = (width // 2, height // 2)
    rotation_matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(image, rotation_matrix, (width, height),
                            borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
    return rotated

def perspective_correction(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 50, 150)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return image

    largest_contour = max(contours, key=cv2.contourArea)
    peri = cv2.arcLength(largest_contour, True)
    approx = cv2.approxPolyDP(largest_contour, 0.02 * peri, True)

    if len(approx) == 4:
        pts = approx.reshape(4, 2)
        pts_sorted = np.zeros((4, 2), dtype=np.float32)
        s = pts.sum(axis=1)
        pts_sorted[0] = pts[np.argmin(s)]
        pts_sorted[2] = pts[np.argmax(s)]
        diff = np.diff(pts, axis=1)
        pts_sorted[1] = pts[np.argmin(diff)]
        pts_sorted[3] = pts[np.argmax(diff)]

        (tl, tr, br, bl) = pts_sorted
        width_a = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
        width_b = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
        max_width = max(int(width_a), int(width_b))
        height_a = np.sqrt(((tr[0] - br[0]) ** 2) + ((tr[1] - br[1]) ** 2))
        height_b = np.sqrt(((tl[0] - bl[0]) ** 2) + ((tl[1] - bl[1]) ** 2))
        max_height = max(int(height_a), int(height_b))

        dst = np.array([[0, 0], [max_width - 1, 0], [max_width - 1, max_height - 1], [0, max_height - 1]], dtype=np.float32)
        matrix = cv2.getPerspectiveTransform(pts_sorted, dst)
        corrected = cv2.warpPerspective(image, matrix, (max_width, max_height),
                                        borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
        return corrected

    return image

def enhance_contrast(image: np.ndarray) -> np.ndarray:
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image

    clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    if len(image.shape) == 3:
        result = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2BGR)
        return result
    return enhanced

def denoise_image(image: np.ndarray) -> np.ndarray:
    if len(image.shape) == 2:
        denoised = cv2.medianBlur(image, 3)
    else:
        denoised = cv2.fastNlMeansDenoisingColored(image, None, 10, 10, 7, 21)
    return denoised

def crop_and_center(image: np.ndarray, margin: int = 50) -> np.ndarray:
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image

    _, binary = cv2.threshold(gray, 250, 255, cv2.THRESH_BINARY_INV)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        return image

    largest = max(contours, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(largest)

    x = max(0, x - margin)
    y = max(0, y - margin)
    w = min(image.shape[1] - x, w + 2 * margin)
    h = min(image.shape[0] - y, h + 2 * margin)

    cropped = image[y:y+h, x:x+w]
    return cropped

def pil_to_cv2(pil_image: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)

def cv2_to_pil(cv2_image: np.ndarray) -> Image.Image:
    if len(cv2_image.shape) == 2:
        return Image.fromarray(cv2_image)
    return Image.fromarray(cv2.cvtColor(cv2_image, cv2.COLOR_BGR2RGB))

def process_page_full(image: np.ndarray, rotation_angle: int = 0) -> np.ndarray:
    pil_image = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB) if len(image.shape) == 3 else image)

    if rotation_angle != 0:
        rotation_map = {90: 270, 180: 180, 270: 90}
        actual_angle = rotation_map.get(rotation_angle, 0)
        pil_image = pil_image.rotate(actual_angle, expand=True, fillcolor='white')

    processed = np.array(pil_image)
    if len(processed.shape) == 3:
        processed = cv2.cvtColor(processed, cv2.COLOR_RGB2BGR)

    skew_angle = detect_skew_angle(processed)
    processed = correct_skew(processed, skew_angle)

    processed = perspective_correction(processed)

    processed = enhance_contrast(processed)

    processed = denoise_image(processed)

    processed = crop_and_center(processed)

    return processed
