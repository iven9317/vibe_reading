/**
 * 学习资料解析工具 - 前端应用
 */

// API 基础地址
const API_BASE = '/api';

// 任务状态映射
const STATUS_CLASSES = {
    'pending': 'status-pending',
    'processing': 'status-processing',
    'parsing': 'status-parsing',
    'chunking': 'status-chunking',
    'summarizing': 'status-summarizing',
    'generating': 'status-generating',
    'completed': 'status-completed',
    'failed': 'status-failed',
};

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initUpload();
    initYouTube();
    initModal();
    loadTasks();

    // 初始化 Mermaid
    mermaid.initialize({
        startOnLoad: false,
        theme: 'default',
        securityLevel: 'loose',
    });

    // 定时刷新任务列表
    setInterval(loadTasks, 3000);
});

/**
 * 初始化标签页切换
 */
function initTabs() {
    const tabBtns = document.querySelectorAll('.tab-btn');
    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tab = btn.dataset.tab;

            // 切换按钮状态
            tabBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');

            // 切换内容
            document.querySelectorAll('.tab-content').forEach(content => {
                content.classList.remove('active');
            });
            document.getElementById(`${tab}-tab`).classList.add('active');
        });
    });
}

/**
 * 初始化文件上传
 */
function initUpload() {
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');

    // 点击上传
    dropZone.addEventListener('click', () => fileInput.click());

    // 文件选择
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            uploadFile(e.target.files[0]);
        }
    });

    // 拖拽上传
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });

    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('dragover');
    });

    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropZone.classList.remove('dragover');

        if (e.dataTransfer.files.length > 0) {
            uploadFile(e.dataTransfer.files[0]);
        }
    });
}

/**
 * 上传文件
 */
async function uploadFile(file) {
    const formData = new FormData();
    formData.append('file', file);

    try {
        showToast(`正在上传「${file.name}」...`);

        const response = await fetch(`${API_BASE}/tasks/upload`, {
            method: 'POST',
            body: formData,
        });

        const data = await response.json();

        if (response.ok) {
            showToast(data.message, 'success');
            loadTasks();
        } else {
            showToast(data.detail || '上传失败', 'error');
        }
    } catch (error) {
        showToast('网络错误，请稍后重试', 'error');
        console.error('上传失败:', error);
    }

    // 清空文件输入
    document.getElementById('file-input').value = '';
}

/**
 * 初始化 YouTube 提交
 */
function initYouTube() {
    const urlInput = document.getElementById('youtube-url');
    const submitBtn = document.getElementById('youtube-submit');

    submitBtn.addEventListener('click', () => submitYouTube());

    urlInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            submitYouTube();
        }
    });
}

/**
 * 提交 YouTube 链接
 */
async function submitYouTube() {
    const urlInput = document.getElementById('youtube-url');
    const url = urlInput.value.trim();

    if (!url) {
        showToast('请输入 YouTube 链接', 'error');
        return;
    }

    const formData = new FormData();
    formData.append('youtube_url', url);

    try {
        showToast('正在提交任务...');

        const response = await fetch(`${API_BASE}/tasks/youtube`, {
            method: 'POST',
            body: formData,
        });

        const data = await response.json();

        if (response.ok) {
            showToast(data.message, 'success');
            urlInput.value = '';
            loadTasks();
        } else {
            showToast(data.detail || '提交失败', 'error');
        }
    } catch (error) {
        showToast('网络错误，请稍后重试', 'error');
        console.error('提交失败:', error);
    }
}

/**
 * 加载任务列表
 */
async function loadTasks() {
    try {
        const response = await fetch(`${API_BASE}/tasks`);
        const data = await response.json();

        if (data.success) {
            renderTasks(data.tasks);
        }
    } catch (error) {
        console.error('加载任务失败:', error);
    }
}

/**
 * 渲染任务列表
 */
function renderTasks(tasks) {
    const container = document.getElementById('tasks-list');

    if (tasks.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>暂无任务，请上传学习资料开始</p>
            </div>
        `;
        return;
    }

    container.innerHTML = tasks.map(task => renderTaskCard(task)).join('');

    // 绑定事件
    tasks.forEach(task => {
        if (task.status === 'completed') {
            const previewBtn = document.querySelector(`[data-preview="${task.id}"]`);
            if (previewBtn) {
                previewBtn.addEventListener('click', () => showPreview(task.id));
            }
        }

        const deleteBtn = document.querySelector(`[data-delete="${task.id}"]`);
        if (deleteBtn) {
            deleteBtn.addEventListener('click', () => deleteTask(task.id));
        }
    });
}

/**
 * 渲染任务卡片
 */
function renderTaskCard(task) {
    const statusClass = STATUS_CLASSES[task.status] || 'status-pending';
    const progress = task.progress;
    const progressPercent = progress ? (progress.current_step_index / progress.total_steps) * 100 : 0;

    // 获取显示名称
    let displayName = task.source_name;
    if (task.source_type === 'file') {
        // 从路径中提取文件名
        const parts = task.source_name.split('/');
        const filename = parts[parts.length - 1];
        // 移除任务ID前缀
        displayName = filename.replace(/^[a-f0-9-]+_/, '');
    }

    let progressHtml = '';
    if (task.status !== 'completed' && task.status !== 'failed' && task.status !== 'pending') {
        progressHtml = `
            <div class="task-progress">
                <div class="progress-bar">
                    <div class="progress-fill" style="width: ${progressPercent}%"></div>
                </div>
                <div class="progress-text">${progress?.current_step || '处理中'} ${progress?.detail || ''}</div>
            </div>
        `;
    }

    let errorHtml = '';
    if (task.status === 'failed' && task.error) {
        errorHtml = `
            <div class="task-error">
                <div class="error-message">${task.error}</div>
                ${task.suggestion ? `<div class="error-suggestion">建议：${task.suggestion}</div>` : ''}
            </div>
        `;
    }

    let actionsHtml = '';
    if (task.status === 'completed') {
        actionsHtml = `
            <div class="task-actions">
                <button class="btn btn-primary btn-small" data-preview="${task.id}">查看结果</button>
                <button class="btn btn-small" data-delete="${task.id}">删除</button>
            </div>
        `;
    } else if (task.status === 'failed') {
        actionsHtml = `
            <div class="task-actions">
                <button class="btn btn-small" data-delete="${task.id}">删除</button>
            </div>
        `;
    }

    return `
        <div class="task-card">
            <div class="task-header">
                <div class="task-name">${escapeHtml(displayName)}</div>
                <span class="task-status ${statusClass}">${task.status_name}</span>
            </div>
            ${progressHtml}
            ${errorHtml}
            ${actionsHtml}
        </div>
    `;
}

/**
 * 显示预览弹窗
 */
async function showPreview(taskId) {
    const modal = document.getElementById('preview-modal');
    currentTaskId = taskId;

    try {
        // 加载学习笔记
        const summaryResponse = await fetch(`${API_BASE}/tasks/${taskId}/summary`);
        const summaryData = await summaryResponse.json();

        if (summaryData.success) {
            const summaryPreview = document.getElementById('summary-preview');
            summaryPreview.innerHTML = marked.parse(summaryData.content);
        }

        // 加载思维导图
        const mindmapResponse = await fetch(`${API_BASE}/tasks/${taskId}/mindmap`);
        const mindmapData = await mindmapResponse.json();

        if (mindmapData.success) {
            currentMindmapCode = mindmapData.content;
            renderMindmap(mindmapData.content);
        }

        // 显示弹窗
        modal.classList.add('active');

        // 默认显示学习笔记
        switchModalTab('summary');

    } catch (error) {
        showToast('加载预览失败', 'error');
        console.error('加载预览失败:', error);
    }
}

let currentTaskId = null;
let currentMindmapCode = '';

/**
 * 渲染思维导图
 */
async function renderMindmap(code) {
    const container = document.getElementById('mindmap-preview');

    try {
        // 清空容器
        container.innerHTML = '';

        // 创建唯一ID
        const id = 'mindmap-' + Date.now();

        // 渲染 Mermaid
        const { svg } = await mermaid.render(id, code);
        container.innerHTML = svg;

    } catch (error) {
        console.error('思维导图渲染失败:', error);
        container.innerHTML = `
            <div style="padding: 2rem; color: #666;">
                <p>思维导图渲染失败，以下为原始代码：</p>
                <pre style="background: #f5f5f5; padding: 1rem; border-radius: 4px; overflow: auto;">
${escapeHtml(code)}
                </pre>
            </div>
        `;
    }
}

/**
 * 初始化弹窗
 */
function initModal() {
    const modal = document.getElementById('preview-modal');
    const closeBtn = document.getElementById('close-modal');

    // 关闭弹窗
    closeBtn.addEventListener('click', () => {
        modal.classList.remove('active');
    });

    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            modal.classList.remove('active');
        }
    });

    // 切换标签页
    document.querySelectorAll('.modal-tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            switchModalTab(btn.dataset.content);
        });
    });

    // 复制学习笔记
    document.getElementById('copy-summary').addEventListener('click', async () => {
        try {
            const response = await fetch(`${API_BASE}/tasks/${currentTaskId}/summary`);
            const data = await response.json();
            if (data.success) {
                await navigator.clipboard.writeText(data.content);
                showToast('已复制到剪贴板', 'success');
            }
        } catch (error) {
            showToast('复制失败', 'error');
        }
    });

    // 下载学习笔记
    document.getElementById('download-summary').addEventListener('click', () => {
        window.open(`${API_BASE}/tasks/${currentTaskId}/download/summary`, '_blank');
    });

    // 复制思维导图代码
    document.getElementById('copy-mindmap').addEventListener('click', async () => {
        try {
            await navigator.clipboard.writeText(currentMindmapCode);
            showToast('已复制到剪贴板', 'success');
        } catch (error) {
            showToast('复制失败', 'error');
        }
    });

    // 下载思维导图
    document.getElementById('download-mindmap').addEventListener('click', () => {
        window.open(`${API_BASE}/tasks/${currentTaskId}/download/mindmap`, '_blank');
    });
}

/**
 * 切换弹窗标签页
 */
function switchModalTab(tab) {
    // 切换按钮状态
    document.querySelectorAll('.modal-tab-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.content === tab);
    });

    // 切换内容
    document.querySelectorAll('.modal-tab-content').forEach(content => {
        content.classList.remove('active');
    });
    document.getElementById(`${tab}-content`).classList.add('active');
}

/**
 * 删除任务
 */
async function deleteTask(taskId) {
    if (!confirm('确定要删除此任务吗？')) {
        return;
    }

    try {
        const response = await fetch(`${API_BASE}/tasks/${taskId}`, {
            method: 'DELETE',
        });

        const data = await response.json();

        if (data.success) {
            showToast('任务已删除', 'success');
            loadTasks();
        } else {
            showToast(data.detail || '删除失败', 'error');
        }
    } catch (error) {
        showToast('网络错误', 'error');
        console.error('删除失败:', error);
    }
}

/**
 * 显示提示消息
 */
function showToast(message, type = '') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = 'toast show';

    if (type) {
        toast.classList.add(type);
    }

    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}

/**
 * HTML 转义
 */
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
