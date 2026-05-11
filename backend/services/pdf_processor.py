import os
import fitz
import io
import base64
import json
from typing import List, Tuple, AsyncGenerator, Optional
from PIL import Image
from backend.config import TEMP_DIR, OUTPUT_DIR
from backend.services.image_processor import (
    pil_to_cv2, cv2_to_pil, process_page_full
)
from backend.services.task_manager import task_manager, TaskStatus

class PDFProcessor:
    def __init__(self):
        pass

    def get_pdf_info(self, pdf_path: str) -> Tuple[int, str]:
        doc = fitz.open(pdf_path)
        page_count = len(doc)
        filename = os.path.basename(pdf_path)
        doc.close()
        return page_count, filename

    def pdf_to_images(self, pdf_path: str, dpi: int = 200) -> List[Image.Image]:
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

    async def process_pdf(
        self,
        task_id: str,
        pdf_path: str,
        detect_rotation: bool = True
    ) -> AsyncGenerator[str, None]:
        try:
            await task_manager.update_status(task_id, TaskStatus.PROCESSING)

            await task_manager.update_step(
                task_id, 1, "PDF拆分", "processing"
            )
            yield json.dumps({"step": 1, "step_name": "PDF拆分", "status": "processing"}) + "\n"

            images = self.pdf_to_images(pdf_path)
            total_pages = len(images)

            await task_manager.update_step(
                task_id, 1, "PDF拆分", "done", f"{total_pages}/{total_pages}"
            )
            yield json.dumps({
                "step": 1,
                "step_name": "PDF拆分",
                "status": "done",
                "progress": f"{total_pages}/{total_pages}",
                "total_pages": total_pages
            }) + "\n"

            processed_images = []
            for page_idx, img in enumerate(images, 1):
                await task_manager.update_step(
                    task_id, 2, "方向检测", "processing", f"{page_idx}/{total_pages}"
                )
                yield json.dumps({
                    "step": 2,
                    "step_name": "方向检测",
                    "status": "processing",
                    "progress": f"{page_idx}/{total_pages}"
                }) + "\n"

                rotation_angle = 0
                if detect_rotation:
                    try:
                        rotation_angle = self._detect_rotation_simple(img)
                    except Exception:
                        rotation_angle = 0

                await task_manager.update_step(
                    task_id, 3, "旋转转正", "processing", f"{page_idx}/{total_pages}",
                    image_base64=self._image_to_base64(img)
                )
                yield json.dumps({
                    "step": 3,
                    "step_name": "旋转转正",
                    "status": "processing",
                    "progress": f"{page_idx}/{total_pages}",
                    "rotation_angle": rotation_angle,
                    "image": self._image_to_base64(img)
                }) + "\n"

                await task_manager.update_step(
                    task_id, 4, "倾斜检测", "processing", f"{page_idx}/{total_pages}"
                )
                yield json.dumps({
                    "step": 4,
                    "step_name": "倾斜检测",
                    "status": "processing",
                    "progress": f"{page_idx}/{total_pages}"
                }) + "\n"

                await task_manager.update_step(
                    task_id, 5, "倾斜校正", "processing", f"{page_idx}/{total_pages}"
                )
                yield json.dumps({
                    "step": 5,
                    "step_name": "倾斜校正",
                    "status": "processing",
                    "progress": f"{page_idx}/{total_pages}"
                }) + "\n"

                await task_manager.update_step(
                    task_id, 6, "透视校正", "processing", f"{page_idx}/{total_pages}"
                )
                yield json.dumps({
                    "step": 6,
                    "step_name": "透视校正",
                    "status": "processing",
                    "progress": f"{page_idx}/{total_pages}"
                }) + "\n"

                cv2_image = pil_to_cv2(img)
            try:
                processed = process_page_full(cv2_image, rotation_angle)
            except Exception as e:
                import traceback
                print(f"图像处理错误: {str(e)}")
                print(traceback.format_exc())
                processed = cv2_image

                await task_manager.update_step(
                    task_id, 7, "对比度增强", "done", f"{page_idx}/{total_pages}",
                    image_base64=self._cv2_image_to_base64(processed)
                )
                yield json.dumps({
                    "step": 7,
                    "step_name": "对比度增强",
                    "status": "done",
                    "progress": f"{page_idx}/{total_pages}",
                    "image": self._cv2_image_to_base64(processed)
                }) + "\n"

                await task_manager.update_step(
                    task_id, 8, "降噪处理", "done", f"{page_idx}/{total_pages}",
                    image_base64=self._cv2_image_to_base64(processed)
                )
                yield json.dumps({
                    "step": 8,
                    "step_name": "降噪处理",
                    "status": "done",
                    "progress": f"{page_idx}/{total_pages}",
                    "image": self._cv2_image_to_base64(processed)
                }) + "\n"

                processed_images.append(processed)

            output_path = os.path.join(OUTPUT_DIR, f"{task_id}.pdf")
            self._images_to_pdf(processed_images, output_path)
            await task_manager.set_output_path(task_id, output_path)
            await task_manager.update_status(task_id, TaskStatus.COMPLETED)

            yield json.dumps({
                "step": "complete",
                "status": "completed",
                "download_url": f"/download/{task_id}",
                "total_pages": total_pages
            }) + "\n"

        except Exception as e:
            await task_manager.set_error(task_id, str(e))
            yield json.dumps({
                "step": "error",
                "status": "failed",
                "message": str(e)
            }) + "\n"

    def _detect_rotation_simple(self, image: Image.Image) -> int:
        import numpy as np
        img_array = np.array(image.convert('L'))
        h, w = img_array.shape

        left_density = np.mean(img_array[:, :w//4])
        right_density = np.mean(img_array[:, 3*w//4:])
        top_density = np.mean(img_array[:h//4, :])
        bottom_density = np.mean(img_array[3*h//4:, :])

        if left_density < right_density:
            return 90
        elif right_density < left_density:
            return 270
        elif top_density < bottom_density:
            return 180

        return 0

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

    def _images_to_pdf(self, images: List, output_path: str):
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
