// Global variables
let selectedFiles = [];
let isProcessing = false;
let currentTheme = 'dark';

// Utility function to format time in minutes and seconds
function formatTime(seconds) {
    if (!seconds || seconds < 0) return 'N/A';
    
    const totalSeconds = Math.round(seconds);
    const minutes = Math.floor(totalSeconds / 60);
    const remainingSeconds = totalSeconds % 60;
    
    if (minutes > 0) {
        return `${minutes}m ${remainingSeconds}s`;
    } else {
        return `${remainingSeconds}s`;
    }
}

// Format filename with structured format using dashes and labels
function formatFilename(filename) {
    // Extract file extension
    const extension = filename.split('.').pop().toLowerCase();
    
    // Try to extract date/time from WhatsApp format: "WhatsApp Ptt 2025-11-16 at 10.57.26.ogg"
    const whatsappMatch = filename.match(/(.+?)\s+(\d{4}-\d{2}-\d{2})\s+at\s+(\d{2})\.(\d{2})\.(\d{2})\.(\w+)$/);
    
    if (whatsappMatch) {
        const [, prefix, date, hours, minutes, seconds, ext] = whatsappMatch;
        
        // Convert date from YYYY-MM-DD to DD.MM.YYYY
        const [year, month, day] = date.split('-');
        const newDate = `${day}.${month}.${year}`;
        
        // Format time as HH:MM
        const newTime = `${hours}:${minutes}`;
        
        return `Source: ${prefix} | Time: ${newDate} ${newTime} | Format: ${ext}`;
    }
    
    // For non-WhatsApp files, try to extract any useful info
    const baseFilename = filename.replace(/\.[^/.]+$/, "");
    return `Source: ${baseFilename} | Format: ${extension}`;
}

// DOM elements
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const fileSelectBtn = document.getElementById('file-select-btn');
const fileList = document.getElementById('file-list');
const selectedFilesContainer = document.getElementById('selected-files');
const uploadBtn = document.getElementById('upload-btn');
const clearBtn = document.getElementById('clear-btn');
const progressSection = document.getElementById('progress-section');
const progressFill = document.getElementById('progress-fill');
const progressText = document.getElementById('progress-text');
const progressPercentage = document.getElementById('progress-percentage');
const progressDetails = document.getElementById('progress-details');
const resultsSection = document.getElementById('results-section');
const resultsContainer = document.getElementById('results-container');
const historyContainer = document.getElementById('history-container');
const deleteHistoryBtn = document.getElementById('delete-history-btn');
const modelSelect = document.getElementById('model-select');
const languageSelect = document.getElementById('language-select');
const refreshHistoryBtn = document.getElementById('refresh-history-btn');
const exportAllBtn = document.getElementById('export-all-btn');

// Initialize the application
document.addEventListener('DOMContentLoaded', function() {
    loadHistory();
    updateStats();
    setupEventListeners();
});


// Event listeners setup
function setupEventListeners() {
    // File input events
    fileSelectBtn.addEventListener('click', () => fileInput.click());
    fileInput.addEventListener('change', handleFileSelect);
    
    // Drag and drop events
    dropZone.addEventListener('dragover', handleDragOver);
    dropZone.addEventListener('dragleave', handleDragLeave);
    dropZone.addEventListener('drop', handleDrop);
    dropZone.addEventListener('click', () => fileInput.click());
    
    // Button events
    uploadBtn.addEventListener('click', startTranscription);
    clearBtn.addEventListener('click', clearFiles);
    refreshHistoryBtn.addEventListener('click', () => {
        loadHistory();
        updateStats();
    });
    exportAllBtn.addEventListener('click', exportAllResults);
    deleteHistoryBtn.addEventListener('click', deleteAllHistory);
    
    // Prevent default drag behaviors
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        document.addEventListener(eventName, preventDefaults, false);
    });
}

function preventDefaults(e) {
    e.preventDefault();
    e.stopPropagation();
}

// File handling
function handleFileSelect(e) {
    const files = Array.from(e.target.files);
    addFiles(files);
}

function handleDragOver(e) {
    dropZone.classList.add('dragover');
}

function handleDragLeave(e) {
    dropZone.classList.remove('dragover');
}

function handleDrop(e) {
    dropZone.classList.remove('dragover');
    const files = Array.from(e.dataTransfer.files);
    addFiles(files);
}

function addFiles(files) {
    const allowedExtensions = ['.opus', '.m4a', '.ogg', '.mp3', '.wav'];
    const maxSize = 25 * 1024 * 1024; // 25MB
    
    files.forEach(file => {
        const extension = '.' + file.name.split('.').pop().toLowerCase();
        
        if (!allowedExtensions.includes(extension)) {
            showToast('Error', `${file.name}: Unsupported file format`, 'error');
            return;
        }
        
        if (file.size > maxSize) {
            showToast('Warning', `${file.name}: File size exceeds 25MB limit`, 'warning');
            return;
        }
        
        // Check if file already selected
        if (selectedFiles.some(f => f.name === file.name && f.size === file.size)) {
            showToast('Warning', `${file.name}: File already selected`, 'warning');
            return;
        }
        
        selectedFiles.push(file);
    });
    
    updateFileList();
    showToast('Success', `${files.length} file(s) added successfully`, 'success');
}

function removeFile(index) {
    selectedFiles.splice(index, 1);
    updateFileList();
}

function clearFiles() {
    selectedFiles = [];
    updateFileList();
    hideSection(fileList);
    hideSection(resultsSection);
}

function updateFileList() {
    if (selectedFiles.length === 0) {
        hideSection(fileList);
        return;
    }
    
    showSection(fileList);
    selectedFilesContainer.innerHTML = '';
    
    selectedFiles.forEach((file, index) => {
        const fileItem = createFileItem(file, index);
        selectedFilesContainer.appendChild(fileItem);
    });
    
    uploadBtn.disabled = isProcessing;
    if (!isProcessing) {
        uploadBtn.textContent = '🚀 Start Transcription';
    }
}

function createFileItem(file, index) {
    const div = document.createElement('div');
    div.className = 'file-item';
    
    const fileSize = formatFileSize(file.size);
    const fileIcon = getFileIcon(file.name);
    
    div.innerHTML = `
        <div class="file-info">
            <span class="file-icon">${fileIcon}</span>
            <div class="file-details">
                <div class="file-name">${file.name}</div>
                <div class="file-size">${fileSize}</div>
            </div>
        </div>
        <button class="remove-file" onclick="removeFile(${index})" title="Remove file">×</button>
    `;
    
    return div;
}

function getFileIcon(filename) {
    const extension = filename.split('.').pop().toLowerCase();
    const icons = {
        'opus': '🎵',
        'm4a': '🎵',
        'mp3': '🎵',
        'wav': '🎵',
        'ogg': '🎵'
    };
    return icons[extension] || '📄';
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.ceil(bytes / Math.pow(k, i)) + ' ' + sizes[i];
}

// Transcription process
async function startTranscription() {
    if (selectedFiles.length === 0) {
        showToast('Error', 'Please select files to transcribe', 'error');
        return;
    }
    
    if (isProcessing) return;
    
    isProcessing = true;
    uploadBtn.textContent = '⏳ Processing...';
    uploadBtn.disabled = true;
    showSection(progressSection);
    hideSection(resultsSection);
    updateProgress(0, 'Preparing files...');
    
    const formData = new FormData();
    selectedFiles.forEach(file => {
        formData.append('files', file);
    });
    
    formData.append('model_size', modelSelect.value);
    if (languageSelect.value) {
        formData.append('language', languageSelect.value);
    }
    
    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        
        // Start listening to real-time progress updates
        if (data.session_id) {
            connectToProgressStream(data.session_id);
        }
        
        // Display results when processing is complete
        setTimeout(() => {
            hideSection(progressSection);
            displayResults(data.results);
            clearFiles();
            loadHistory();
            updateStats();
        }, 1000);
        
    } catch (error) {
        console.error('Error:', error);
        showToast('Error', `Transcription failed: ${error.message}`, 'error');
        hideSection(progressSection);
        isProcessing = false;
        uploadBtn.textContent = '🚀 Start Transcription';
        uploadBtn.disabled = false;
    }
}

function connectToProgressStream(sessionId) {
    const eventSource = new EventSource(`/progress/${sessionId}`);
    
    eventSource.onmessage = function(event) {
        try {
            const data = JSON.parse(event.data);
            
            // Build detailed progress message
            let message = data.message;
            let details = '';
            
            if (data.total_files > 1) {
                details = `File ${data.current_file} of ${data.total_files}`;
                if (data.current_filename) {
                    details += `: ${data.current_filename}`;
                }
            } else if (data.current_filename) {
                details = `Processing: ${data.current_filename}`;
            }
            
            updateProgress(data.progress, message, details);
            
            // If complete, finish up
            if (data.progress >= 100) {
                setTimeout(() => {
                    isProcessing = false;
                    uploadBtn.textContent = '🚀 Start Transcription';
                    uploadBtn.disabled = false;
                }, 1000);
                eventSource.close();
            }
            
        } catch (e) {
            console.error('Error parsing progress data:', e);
        }
    };
    
    eventSource.onerror = function(error) {
        console.error('Progress stream error:', error);
        eventSource.close();
        
        // Fallback to basic completion
        setTimeout(() => {
            updateProgress(100, 'Processing completed');
            isProcessing = false;
            uploadBtn.textContent = '🚀 Start Transcription';
            uploadBtn.disabled = false;
        }, 2000);
    };
}

function updateProgress(percentage, text, details = '') {
    progressFill.style.width = percentage + '%';
    progressText.textContent = text;
    progressPercentage.textContent = Math.round(percentage) + '%';
    progressDetails.textContent = details;
}

// Results display
function displayResults(results) {
    showSection(resultsSection);
    resultsContainer.innerHTML = '';
    
    results.forEach((result, index) => {
        const resultCard = createResultCard(result, index);
        resultsContainer.appendChild(resultCard);
    });
}

function createResultCard(result, index) {
    const div = document.createElement('div');
    div.className = 'result-card';
    
    if (result.error) {
        div.innerHTML = `
            <div class="result-header">
                <div class="result-info">
                    <h4>❌ ${result.filename}</h4>
                    <div class="error-message">${result.error}</div>
                </div>
            </div>
        `;
        return div;
    }
    
    const confidence = result.confidence ? Math.round(result.confidence * 100) : null;
    const confidenceClass = confidence ? 
        (confidence >= 80 ? 'confidence-high' : 
         confidence >= 60 ? 'confidence-medium' : 'confidence-low') : '';
    
    const processingTime = formatTime(result.processing_time);
    const formattedFilename = formatFilename(result.filename);
    
    div.innerHTML = `
        <div class="result-header">
            <div class="result-info">
                <h4>✅ ${formattedFilename}</h4>
                <div class="result-meta">
                    <span>Language: ${result.language || 'Unknown'}</span>
                    ${confidence ? `<span>Confidence: <span class="confidence-indicator ${confidenceClass}">${confidence}%</span></span>` : ''}
                    <span>Audio Duration: ${processingTime}</span>
                </div>
            </div>
            <div class="result-actions">
                <button class="btn btn-small btn-secondary copy-btn" title="Copy to clipboard">📋 Copy</button>
                <button class="btn btn-small btn-secondary" onclick="exportTranscription(${result.id}, 'txt')" title="Download as TXT file">📄 TXT</button>
                <button class="btn btn-small btn-secondary" onclick="exportTranscription(${result.id}, 'json')" title="Download as JSON file">📊 JSON</button>
                <button class="btn btn-small btn-secondary" onclick="exportTranscription(${result.id}, 'srt')" title="Download as SRT subtitle file">🎬 SRT</button>
            </div>
        </div>
        <div class="transcription-text">${result.text}</div>
    `;
    
    // Add copy functionality using addEventListener (safer than onclick)
    const copyBtn = div.querySelector('.copy-btn');
    copyBtn.addEventListener('click', () => {
        copyToClipboard(result.text);
    });
    
    return div;
}

// History management
async function loadHistory() {
    try {
        historyContainer.innerHTML = '<div class="loading">Loading history...</div>';
        
        const response = await fetch('/history');
        const data = await response.json();
        
        historyContainer.innerHTML = '';
        
        if (data.history.length === 0) {
            historyContainer.innerHTML = `
                <div class="empty-state">
                    <div class="empty-state-icon">📭</div>
                    <p>No transcriptions yet. Upload some audio files to get started!</p>
                </div>
            `;
            return;
        }
        
        data.history.forEach(item => {
            const historyItem = createHistoryItem(item);
            historyContainer.appendChild(historyItem);
        });
        
    } catch (error) {
        console.error('Error loading history:', error);
        historyContainer.innerHTML = '<div class="error-message">Failed to load history</div>';
    }
}

function createHistoryItem(item) {
    const div = document.createElement('div');
    div.className = 'history-item';
    
    const confidence = item.confidence ? Math.round(item.confidence * 100) : null;
    const confidenceClass = confidence ? 
        (confidence >= 80 ? 'confidence-high' : 
         confidence >= 60 ? 'confidence-medium' : 'confidence-low') : '';
    
    const date = new Date(item.timestamp).toLocaleDateString();
    const time = new Date(item.timestamp).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
    const processingTime = formatTime(item.processing_time);
    const fileSize = formatFileSize(item.file_size);
    const formattedFilename = formatFilename(item.filename);
    
    div.innerHTML = `
        <div class="history-content">
            <div class="history-filename">${formattedFilename}</div>
            <div class="history-text">${item.text}</div>
            <div class="history-meta">
                <span>${date} ${time}</span>
                <span>Model: ${item.model_used}</span>
                ${confidence ? `<span>Confidence: <span class="confidence-indicator ${confidenceClass}">${confidence}%</span></span>` : ''}
                <span>Audio Duration: ${processingTime}</span>
                <span>Size: ${fileSize}</span>
            </div>
        </div>
        <div class="history-actions">
            <button class="btn btn-small btn-secondary history-copy-btn" title="Copy to clipboard">📋</button>
            <button class="btn btn-small btn-secondary" onclick="exportTranscription(${item.id}, 'txt')" title="Download as TXT file">📄</button>
            <button class="btn btn-small" style="background-color: var(--error-color); color: white;" onclick="deleteIndividualHistory(${item.id})" title="Delete transcription">🗑️</button>
        </div>
    `;
    
    // Add copy functionality using addEventListener (safer than onclick)
    const copyBtn = div.querySelector('.history-copy-btn');
    copyBtn.addEventListener('click', () => {
        copyToClipboard(item.text);
    });
    
    return div;
}

// Statistics
async function updateStats() {
    try {
        const response = await fetch('/history');
        const data = await response.json();
        
        const totalFiles = data.history.length;
        const totalTime = data.history.reduce((sum, item) => sum + (item.processing_time || 0), 0);
        const confidenceValues = data.history.filter(item => item.confidence).map(item => item.confidence);
        const avgConfidence = confidenceValues.length > 0 ? 
            Math.round((confidenceValues.reduce((sum, conf) => sum + conf, 0) / confidenceValues.length) * 100) : null;
        
        document.getElementById('total-files').textContent = totalFiles;
        document.getElementById('total-time').textContent = totalTime.toFixed(1) + 's';
        document.getElementById('avg-accuracy').textContent = avgConfidence ? avgConfidence + '%' : '--';
        
    } catch (error) {
        console.error('Error updating stats:', error);
    }
}

// Utility functions
function copyToClipboard(text) {
    navigator.clipboard.writeText(text).then(() => {
        showToast('Success', 'Text copied to clipboard!', 'success');
    }).catch(err => {
        console.error('Failed to copy text:', err);
        showToast('Error', 'Failed to copy text', 'error');
    });
}

async function exportTranscription(id, format) {
    try {
        const response = await fetch(`/export/${id}/${format}`);
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.style.display = 'none';
        a.href = url;
        a.download = `transcription_${id}.${format}`;
        document.body.appendChild(a);
        a.click();
        window.URL.revokeObjectURL(url);
        document.body.removeChild(a);
        
        showToast('Success', `Transcription exported as ${format.toUpperCase()}`, 'success');
        
    } catch (error) {
        console.error('Export error:', error);
        showToast('Error', `Failed to export transcription: ${error.message}`, 'error');
    }
}

function exportAllResults() {
    // This would export all visible results - implementation depends on requirements
    showToast('Info', 'Bulk export feature coming soon!', 'warning');
}

function showSection(element) {
    element.style.display = 'block';
}

function hideSection(element) {
    element.style.display = 'none';
}

function showToast(title, message, type = 'info') {
    const toastContainer = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    const icons = {
        success: '✅',
        error: '❌',
        warning: '⚠️',
        info: 'ℹ️'
    };
    
    toast.innerHTML = `
        <span class="toast-icon">${icons[type] || icons.info}</span>
        <div class="toast-content">
            <div class="toast-title">${title}</div>
            <div class="toast-message">${message}</div>
        </div>
        <button class="toast-close" onclick="this.parentElement.remove()">×</button>
    `;
    
    toastContainer.appendChild(toast);
    
    // Auto-remove after 5 seconds
    setTimeout(() => {
        if (toast.parentElement) {
            toast.remove();
        }
    }, 5000);
}

// Delete all history function
async function deleteAllHistory() {
    if (!confirm('Are you sure you want to delete all transcription history? This action cannot be undone.')) {
        return;
    }
    
    try {
        const response = await fetch('/delete-history', {
            method: 'DELETE'
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        showToast('Success', 'All transcription history deleted!', 'success');
        loadHistory();
        updateStats();
        
    } catch (error) {
        console.error('Error deleting history:', error);
        showToast('Error', `Failed to delete history: ${error.message}`, 'error');
    }
}

// Delete individual history function
async function deleteIndividualHistory(id) {
    if (!confirm('Are you sure you want to delete this transcription?')) {
        return;
    }
    
    try {
        const response = await fetch(`/delete-history/${id}`, {
            method: 'DELETE'
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        showToast('Success', 'Transcription deleted!', 'success');
        loadHistory();
        updateStats();
        
    } catch (error) {
        console.error('Error deleting transcription:', error);
        showToast('Error', `Failed to delete transcription: ${error.message}`, 'error');
    }
}


// Global functions for onclick handlers
window.removeFile = removeFile;
window.copyToClipboard = copyToClipboard;
window.exportTranscription = exportTranscription;
window.deleteAllHistory = deleteAllHistory;
window.deleteIndividualHistory = deleteIndividualHistory;