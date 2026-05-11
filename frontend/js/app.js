const API_BASE = '/api';

const state = {
    taskId: null,
    eventSource: null,
    currentImage: null
};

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
    [elements.uploadSection, elements.processingSection,
     elements.resultSection, elements.errorSection].forEach(s => {
        s.style.display = 'none';
    });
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
    setProgressBar(0);
    elements.uploadProgressText.textContent = '上传中...';

    const formData = new FormData();
    formData.append('file', file);

    try {
        const xhr = new XMLHttpRequest();

        xhr.upload.addEventListener('progress', (e) => {
            if (e.lengthComputable) {
                const percent = (e.loaded / e.total) * 100;
                setProgressBar(percent);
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

        state.taskId = response.task_id;
        elements.fileName.textContent = response.filename;
        elements.filePages.textContent = `共 ${response.total_pages} 页`;
        setProgressBar(100);
        elements.uploadProgressText.textContent = '上传完成！';

        setTimeout(() => {
            startProcessing();
        }, 300);

    } catch (error) {
        showError(error.message);
    }
}

function setProgressBar(percent) {
    elements.uploadProgressFill.style.width = percent + '%';
}

function startProcessing() {
    showSection(elements.processingSection);
    resetSteps();
    startSSEConnection();
}

function startSSEConnection() {
    if (state.eventSource) {
        state.eventSource.close();
    }

    state.eventSource = new EventSource(`${API_BASE}/progress/${state.taskId}`);

    state.eventSource.onmessage = (event) => {
        try {
            const data = JSON.parse(event.data);
            handleProgress(data);
        } catch (e) {
            console.error('解析SSE数据失败:', e);
        }
    };

    state.eventSource.onerror = () => {
        console.error('SSE连接断开');
        if (state.eventSource) {
            state.eventSource.close();
            state.eventSource = null;
        }
    };
}

function handleProgress(data) {
    const eventType = data.event;

    if (eventType === 'error') {
        showError(data.message);
        return;
    }

    if (eventType === 'complete') {
        completeProcessing(data);
        return;
    }

    if (eventType === 'progress') {
        updateStep(data.step, data.step_name, data.status, data.progress, data.image);

        // 降噪步骤展示原始图像用于左右对比
        if (data.step === 2 && data.image && data.status === 'processing') {
            displayImage(data.image, elements.originalCanvas);
            elements.originalPlaceholder.classList.add('hidden');
        }
    }
}

function updateStep(step, stepName, status, progress, imageBase64) {
    const stepElement = document.querySelector(`.step-item[data-step="${step}"]`);

    if (stepElement) {
        stepElement.classList.remove('completed', 'processing', 'active');
        if (status === 'done') {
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

    if (imageBase64 && step >= 2) {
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

function completeProcessing(data) {
    if (state.eventSource) {
        state.eventSource.close();
        state.eventSource = null;
    }

    showSection(elements.resultSection);

    // 把最后一次处理后的图像复制到结果画布
    if (elements.processedCanvas.width > 0) {
        const ctx = elements.resultCanvas.getContext('2d');
        elements.resultCanvas.width = elements.processedCanvas.width;
        elements.resultCanvas.height = elements.processedCanvas.height;
        ctx.drawImage(elements.processedCanvas, 0, 0);
    }

    getTaskInfo().then(task => {
        if (task) {
            elements.resultPages.textContent = task.total_pages;
        }
    });

    if (data.total_pages) {
        elements.resultPages.textContent = data.total_pages;
    }
}

async function getTaskInfo() {
    try {
        const response = await fetch(`${API_BASE}/status/${state.taskId}`);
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
    if (state.eventSource) {
        state.eventSource.close();
        state.eventSource = null;
    }
}

function initEventListeners() {
    elements.cancelBtn.addEventListener('click', async () => {
        if (state.eventSource) {
            state.eventSource.close();
            state.eventSource = null;
        }
        if (state.taskId) {
            try {
                await fetch(`${API_BASE}/cleanup/${state.taskId}`, { method: 'DELETE' });
            } catch (e) {
                console.error('清理失败:', e);
            }
        }
        state.taskId = null;
        showSection(elements.uploadSection);
    });

    elements.downloadBtn.addEventListener('click', () => {
        if (state.taskId) {
            window.open(`${API_BASE}/download/${state.taskId}`, '_blank');
        }
    });

    elements.newFileBtn.addEventListener('click', () => {
        state.taskId = null;
        showSection(elements.uploadSection);
    });

    elements.retryBtn.addEventListener('click', () => {
        state.taskId = null;
        showSection(elements.uploadSection);
    });
}

document.addEventListener('DOMContentLoaded', () => {
    initUploadArea();
    initEventListeners();
    showSection(elements.uploadSection);
});
