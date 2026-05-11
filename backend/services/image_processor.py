import cv2
import numpy as np
from PIL import Image
from typing import Optional


def detect_skew_angle(image: np.ndarray) -> float:
    """倾斜角度检测"""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image

    # 双边滤波保边去噪
    gray = cv2.bilateralFilter(gray, 5, 50, 50)

    # 自适应阈值增强文本线条
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, 15, 8)

    edges = cv2.Canny(binary, 30, 120, apertureSize=3)
    lines = cv2.HoughLines(edges, 1, np.pi / 180, 100)

    if lines is None or len(lines) == 0:
        return 0.0

    angles = []
    for line in lines[:100]:
        rho, theta = line[0]
        angle = np.degrees(theta) - 90
        if -30 <= angle <= 30:
            angles.append(angle)

    if not angles:
        return 0.0

    return float(np.median(angles))


def correct_skew(image: np.ndarray, angle: float) -> np.ndarray:
    """倾斜校正，仅校正>0.2度的偏移"""
    if abs(angle) < 0.2:
        return image
    h, w = image.shape[:2]
    center = (w // 2, h // 2)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(image, matrix, (w, h),
                             borderMode=cv2.BORDER_CONSTANT,
                             borderValue=(255, 255, 255))
    return rotated


def denoise_image(image: np.ndarray) -> np.ndarray:
    """轻度降噪"""
    if len(image.shape) == 2:
        return cv2.fastNlMeansDenoising(image, None, 7, 7, 21)
    else:
        return cv2.fastNlMeansDenoisingColored(image, None, 3, 3, 7, 21)


def enhance_contrast(image: np.ndarray) -> np.ndarray:
    """温和对比度增强"""
    if len(image.shape) == 3:
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        l, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.0, tileGridSize=(16, 16))
        l = clahe.apply(l)
        lab = cv2.merge((l, a, b))
        return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    else:
        clahe = cv2.createCLAHE(clipLimit=1.0, tileGridSize=(16, 16))
        return clahe.apply(image)


def pil_to_cv2(pil_image: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)


def cv2_to_pil(cv2_image: np.ndarray) -> Image.Image:
    if len(cv2_image.shape) == 2:
        return Image.fromarray(cv2_image)
    return Image.fromarray(cv2.cvtColor(cv2_image, cv2.COLOR_BGR2RGB))


def process_page_full(image: np.ndarray) -> np.ndarray:
    """页面处理管道: 降噪 → 倾斜校正 → 对比度增强"""
    result = image.copy()

    # 1. 先降噪
    result = denoise_image(result)

    # 2. 倾斜检测 + 校正
    skew_angle = detect_skew_angle(result)
    if abs(skew_angle) > 0.2:
        result = correct_skew(result, skew_angle)

    # 3. 对比度增强
    result = enhance_contrast(result)

    return result
