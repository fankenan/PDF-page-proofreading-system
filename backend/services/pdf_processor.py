import os
import fitz
import io
import base64
import json
import cv2
import logging
from typing import List, AsyncGenerator, Optional
from PIL import Image
from backend.config import TEMP_DIR, OUTPUT_DIR
from backend.services.image_processor import (
    pil_to_cv2, denoise_image, detect_skew_angle, correct_skew,
    enhance_contrast
)
from backend.services.task_manager import task_manager, TaskStatus

logger = logging.getLogger(__name__)


class PDFProcessor:
    def __init__(self):
        pass

    def get_pdf_info(self, pdf_path: str) -> tuple:
        doc = fitz.open(pdf_path)
        page_count = len(doc)
        filename = os.path.basename(pdf_path)
        doc.close()
        return page_count, filename

    def pdf_to_images(self, pdf_path: str, dpi: int = 200) -> list:
        doc = fitz.open(pdf_path)
        images = []
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            zoom = dpi / 72
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat)
            img_data = pix.tobytes("png")
            img = Image.open(io.BytesIO(img_data))
            images.append(img)
        doc.close()
        return images

    def _yield_progress(self, step: int, step_name: str, status: str,
                        progress: str = "", image_base64: Optional[str] = None,
                        total_pages: Optional[int] = None) -> str:
        data = {
            "event": "progress",
            "step": step,
            "step_name": step_name,
            "status": status,
            "progress": progress,
        }
        if image_base64:
            data["image"] = image_base64
        if total_pages is not None:
            data["total_pages"] = total_pages
        return json.dumps(data, ensure_ascii=False) + "\n"

    async def process_pdf(
        self,
        task_id: str,
        pdf_path: str,
    ) -> AsyncGenerator[str, None]:
        try:
            await task_manager.update_status(task_id, TaskStatus.PROCESSING)
            logger.info(f"Task {task_id}: 开始处理 PDF: {pdf_path}")

            # Step 1: PDF拆分
            await task_manager.update_step(task_id, 1, "PDF拆分", "processing")
            yield self._yield_progress(1, "PDF拆分", "processing")

            images = self.pdf_to_images(pdf_path)
            total_pages = len(images)
            logger.info(f"Task {task_id}: 共 {total_pages} 页")

            await task_manager.update_step(task_id, 1, "PDF拆分", "done", f"{total_pages}/{total_pages}")
            yield self._yield_progress(1, "PDF拆分", "done", f"{total_pages}/{total_pages}",
                                       total_pages=total_pages)

            processed_images = []
            for page_idx, img in enumerate(images, 1):
                page_tag = f"{page_idx}/{total_pages}"
                logger.info(f"Task {task_id}: 处理第 {page_tag} 页")

                original_base64 = self._image_to_base64(img)
                cv2_image = pil_to_cv2(img)

                # 展示原始图像用于对比
                await task_manager.update_step(task_id, 2, "降噪处理", "processing", page_tag,
                                               image_base64=original_base64)
                yield self._yield_progress(2, "降噪处理", "processing", page_tag,
                                           image_base64=original_base64)

                # Step 2: 降噪
                cv2_image = denoise_image(cv2_image)

                denoised_base64 = self._cv2_image_to_base64(cv2_image)
                await task_manager.update_step(task_id, 2, "降噪处理", "done", page_tag,
                                               image_base64=denoised_base64)
                yield self._yield_progress(2, "降噪处理", "done", page_tag,
                                           image_base64=denoised_base64)

                # Step 3: 倾斜校正
                await task_manager.update_step(task_id, 3, "倾斜校正", "processing", page_tag)
                yield self._yield_progress(3, "倾斜校正", "processing", page_tag)

                skew_angle = detect_skew_angle(cv2_image)
                if abs(skew_angle) > 0.2:
                    cv2_image = correct_skew(cv2_image, skew_angle)
                    logger.debug(f"Task {task_id}: 第{page_idx}页倾斜 {skew_angle:.2f}° 已校正")

                await task_manager.update_step(task_id, 3, "倾斜校正", "done", page_tag)
                yield self._yield_progress(3, "倾斜校正", "done", page_tag)

                # Step 4: 对比度增强
                await task_manager.update_step(task_id, 4, "对比度增强", "processing", page_tag)
                yield self._yield_progress(4, "对比度增强", "processing", page_tag)

                cv2_image = enhance_contrast(cv2_image)

                processed_base64 = self._cv2_image_to_base64(cv2_image)
                await task_manager.update_step(task_id, 4, "对比度增强", "done", page_tag,
                                               image_base64=processed_base64)
                yield self._yield_progress(4, "对比度增强", "done", page_tag,
                                           image_base64=processed_base64)

                processed_images.append(cv2_image)

            output_path = os.path.join(OUTPUT_DIR, f"{task_id}.pdf")
            self._images_to_pdf(processed_images, output_path)
            await task_manager.set_output_path(task_id, output_path)
            await task_manager.update_status(task_id, TaskStatus.COMPLETED)
            logger.info(f"Task {task_id}: 处理完成, 输出: {output_path}")

            yield json.dumps({
                "event": "complete",
                "download_url": f"/api/download/{task_id}",
                "total_pages": total_pages
            }, ensure_ascii=False) + "\n"

        except Exception as e:
            logger.error(f"Task {task_id}: 处理失败: {e}", exc_info=True)
            await task_manager.set_error(task_id, str(e))
            yield json.dumps({
                "event": "error",
                "message": str(e)
            }, ensure_ascii=False) + "\n"

    def _image_to_base64(self, image: Image.Image) -> str:
        buffered = io.BytesIO()
        image.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode()

    def _cv2_image_to_base64(self, cv2_image) -> str:
        if len(cv2_image.shape) == 3:
            rgb_image = cv2.cvtColor(cv2_image, cv2.COLOR_BGR2RGB)
        else:
            rgb_image = cv2_image
        pil_image = Image.fromarray(rgb_image)
        return self._image_to_base64(pil_image)

    def _images_to_pdf(self, images: list, output_path: str):
        pil_images = []
        for img in images:
            if len(img.shape) == 3:
                rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            else:
                rgb_img = img
            pil_images.append(Image.fromarray(rgb_img))

        if pil_images:
            pil_images[0].save(
                output_path,
                save_all=True,
                append_images=pil_images[1:],
                resolution=200.0
            )


pdf_processor = PDFProcessor()
