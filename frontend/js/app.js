const API_BASE = '/api';

let currentTaskId = null;
let eventSource = null;
let currentImage = null;

const elements = {
    uploadSection: document.getElementById('uploadSection'),
    processingSection: document.getElementById('processingSection'),
    resultSection: document.getElementById('resultSection'),
    errorSection: document.getElementById('errorSection'),
    uploadArea: document.getElementById('uploadArea'),
    fileInput: document.getElementById('fileInput'),
    selectBtn: document.getElementById('selectBtn'),
    uploadProgress: document.getElementById('uploadProgress'),
    uploadProgressFill: document.getElementById('uploadProgressFill'),
    uploadProgressText: document.getElementById('uploadProgressText'),
    fileName: document.getElementById('fileName'),
    filePages: document.getElementById('filePages'),
    originalCanvas: document.getElementById('originalCanvas'),
    processedCanvas: document.getElementById('processedCanvas'),
    resultCanvas: document.getElementById('resultCanvas'),
    originalPlaceholder: document.getElementById('originalPlaceholder'),
    processedPlaceholder: document.getElementById('processedPlaceholder'),
    pageIndicator: document.getElementById('pageIndicator'),
    stepsContainer: document.querySelector('.steps-container'),
    cancelBtn: document.getElementById('cancelBtn'),
    downloadBtn: document.getElementById('downloadBtn'),
    newFileBtn: document.getElementById('newFileBtn'),
    retryBtn: document.getElementById('retryBtn'),
    resultPages: document.getElementById('resultPages'),
    errorMessage: document.getElementById('errorMessage')
};

function showSection(section) {
    elements.uploadSection.style.display = 'none';
    elements.processingSection.style.display = 'none';
    elements.resultSection.style.display = 'none';
    elements.errorSection.style.display = 'none';
    section.style.display = 'block';
}

function initUploadArea() {
    elements.uploadArea.addEventListener('click', () => elements.fileInput.click());

    elements.uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        elements.uploadArea.classList.add('drag-over');
    });

    elements.uploadArea.addEventListener('dragleave', () => {
        elements.uploadArea.classList.remove('drag-over');
    });

    elements.uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        elements.uploadArea.classList.remove('drag-over');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFileUpload(files[0]);
        }
    });

    elements.fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFileUpload(e.target.files[0]);
        }
    });

    elements.selectBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        elements.fileInput.click();
    });
}

async function handleFileUpload(file) {
    if (!file.name.toLowerCase().endsWith('.pdf')) {
        showError('只支持PDF文件');
        return;
    }

    if (file.size > 100 * 1024 * 1024) {
        showError('文件大小超过限制(最大100MB)');
        return;
    }

    elements.uploadProgress.style.display = 'block';
    elements.uploadProgressFill.style.width = '0%';
    elements.uploadProgressText.textContent = '上传中...';

    const formData = new FormData();
    formData.append('file', file);

    try {
        const xhr = new XMLHttpRequest();

        xhr.upload.addEventListener('progress', (e) => {
            if (e.lengthComputable) {
                const percent = (e.loaded / e.total) * 100;
                elements.uploadProgressFill.style.width = percent + '%';
                elements.uploadProgressText.textContent = `上传中... ${Math.round(percent)}%`;
            }
        });

        const response = await new Promise((resolve, reject) => {
            xhr.onload = () => {
                if (xhr.status >= 200 && xhr.status < 300) {
                    resolve(JSON.parse(xhr.responseText));
                } else {
                    reject(new Error(JSON.parse(xhr.responseText).detail || '上传失败'));
                }
            };
            xhr.onerror = () => reject(new Error('网络错误'));
            xhr.open('POST', `${API_BASE}/upload`);
            xhr.send(formData);
        });

        currentTaskId = response.task_id;
        elements.fileName.textContent = response.filename;
        elements.filePages.textContent = `共 ${response.total_pages} 页`;
        elements.uploadProgressFill.style.width = '100%';
        elements.uploadProgressText.textContent = '上传完成！';

        setTimeout(() => {
            startProcessing();
        }, 500);

    } catch (error) {
        showError(error.message);
    }
}

function startProcessing() {
    showSection(elements.processingSection);
    resetSteps();
    startSSEConnection();
}

function startSSEConnection() {
    if (eventSource) {
        eventSource.close();
    }

    eventSource = new EventSource(`${API_BASE}/progress/${currentTaskId}`);

    eventSource.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            handleProgress(data);
        } catch (e) {
            console.error('解析SSE数据失败:', e);
        }
    };

    eventSource.onerror = () => {
        console.log('SSE连接断开');
    };
}

function handleProgress(data) {
    if (data.event === 'error') {
        showError(data.message);
        return;
    }

    if (data.event === 'complete') {
        completeProcessing();
        return;
    }

    if (data.event === 'progress') {
        updateStep(data.step, data.step_name, data.status, data.progress, data.image);
    }
}

function updateStep(step, stepName, status, progress, imageBase64) {
    const stepElement = document.querySelector(`.step-item[data-step="${step}"]`);

    if (stepElement) {
        stepElement.classList.remove('completed', 'processing');
        if (status === 'done' || status === 'completed') {
            stepElement.classList.add('completed');
        } else if (status === 'processing') {
            stepElement.classList.add('active', 'processing');
        }

        const detailElement = stepElement.querySelector('.step-detail');
        if (detailElement) {
            detailElement.textContent = progress || (status === 'done' ? '完成' : '处理中');
        }
    }

    if (progress && progress.includes('/')) {
        const [current, total] = progress.split('/');
        elements.pageIndicator.textContent = `第 ${current}/${total} 页`;
    }

    if (imageBase64) {
        displayImage(imageBase64, elements.processedCanvas);
        elements.processedPlaceholder.classList.add('hidden');
    }
}

function resetSteps() {
    const stepItems = elements.stepsContainer.querySelectorAll('.step-item');
    stepItems.forEach(item => {
        item.classList.remove('completed', 'active', 'processing');
        const detail = item.querySelector('.step-detail');
        if (detail) detail.textContent = '';
    });
    elements.pageIndicator.textContent = '准备中...';
    clearCanvas(elements.originalCanvas);
    clearCanvas(elements.processedCanvas);
    elements.originalPlaceholder.classList.remove('hidden');
    elements.processedPlaceholder.classList.remove('hidden');
}

function completeProcessing() {
    if (eventSource) {
        eventSource.close();
        eventSource = null;
    }

    showSection(elements.resultSection);

    const task = getTaskInfo();
    if (task) {
        elements.resultPages.textContent = task.total_pages;
    }
}

async function getTaskInfo() {
    try {
        const response = await fetch(`${API_BASE}/status/${currentTaskId}`);
        return await response.json();
    } catch {
        return null;
    }
}

function displayImage(base64, canvas) {
    const img = new Image();
    img.onload = () => {
        const ctx = canvas.getContext('2d');
        const maxWidth = canvas.parentElement.clientWidth - 32;
        const maxHeight = 400;

        let width = img.width;
        let height = img.height;

        if (width > maxWidth) {
            height = (maxWidth / width) * height;
            width = maxWidth;
        }
        if (height > maxHeight) {
            width = (maxHeight / height) * width;
            height = maxHeight;
        }

        canvas.width = width;
        canvas.height = height;
        ctx.drawImage(img, 0, 0, width, height);
    };
    img.src = 'data:image/png;base64,' + base64;
}

function clearCanvas(canvas) {
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);
}

function showError(message) {
    elements.errorMessage.textContent = message;
    showSection(elements.errorSection);
    if (eventSource) {
        eventSource.close();
        eventSource = null;
    }
}

function initEventListeners() {
    elements.cancelBtn.addEventListener('click', async () => {
        if (eventSource) {
            eventSource.close();
            eventSource = null;
        }
        if (currentTaskId) {
            try {
                await fetch(`${API_BASE}/cleanup/${currentTaskId}`, { method: 'DELETE' });
            } catch (e) {
                console.error('清理失败:', e);
            }
        }
        currentTaskId = null;
        showSection(elements.uploadSection);
    });

    elements.downloadBtn.addEventListener('click', () => {
        if (currentTaskId) {
            window.open(`${API_BASE}/download/${currentTaskId}`, '_blank');
        }
    });

    elements.newFileBtn.addEventListener('click', () => {
        currentTaskId = null;
        showSection(elements.uploadSection);
    });

    elements.retryBtn.addEventListener('click', () => {
        currentTaskId = null;
        showSection(elements.uploadSection);
    });
}

document.addEventListener('DOMContentLoaded', () => {
    initUploadArea();
    initEventListeners();
    showSection(elements.uploadSection);
});
