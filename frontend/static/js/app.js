// Video RAG Frontend JavaScript

// API base URL
const API_BASE = 'http://localhost:8000/api';

// Global state
let currentVideoId = null;
let currentVideoFile = null;
let currentTranscript = null;

// DOM Elements
const uploadArea = document.getElementById('upload-area');
const videoInput = document.getElementById('video-input');
const uploadStatus = document.getElementById('upload-status');
const videoInfo = document.getElementById('video-info');

const transcribeBtn = document.getElementById('transcribe-btn');
const transcribeStatus = document.getElementById('transcribe-status');
const transcriptPreview = document.getElementById('transcript-preview');

const videoContainer = document.getElementById('video-container');
const videoPlayer = document.getElementById('video-player');
const videoSource = document.getElementById('video-source');

const searchInput = document.getElementById('search-input');
const searchBtn = document.getElementById('search-btn');
const searchStatus = document.getElementById('search-status');
const resultsContainer = document.getElementById('results-container');
const resultsList = document.getElementById('results-list');

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    setupEventListeners();
});

function setupEventListeners() {
    // Upload area drag and drop
    uploadArea.addEventListener('click', () => videoInput.click());
    uploadArea.addEventListener('dragover', handleDragOver);
    uploadArea.addEventListener('dragleave', handleDragLeave);
    uploadArea.addEventListener('drop', handleDrop);

    // File input
    videoInput.addEventListener('change', handleFileSelect);

    // Transcribe button
    transcribeBtn.addEventListener('click', handleTranscribe);

    // Search
    searchBtn.addEventListener('click', handleSearch);
    searchInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') handleSearch();
    });
}

// Drag and drop handlers
function handleDragOver(e) {
    e.preventDefault();
    uploadArea.classList.add('drag-over');
}

function handleDragLeave(e) {
    e.preventDefault();
    uploadArea.classList.remove('drag-over');
}

function handleDrop(e) {
    e.preventDefault();
    uploadArea.classList.remove('drag-over');

    const files = e.dataTransfer.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
}

function handleFileSelect(e) {
    const files = e.target.files;
    if (files.length > 0) {
        handleFile(files[0]);
    }
}

// File upload handler
async function handleFile(file) {
    // Validate file type
    const validTypes = ['video/mp4', 'video/mov', 'video/avi', 'video/mkv', 'video/quicktime'];
    if (!validTypes.includes(file.type) && !file.name.match(/\.(mp4|mov|avi|mkv)$/i)) {
        showStatus(uploadStatus, 'Please select a valid video file (MP4, MOV, AVI, MKV)', 'error');
        return;
    }

    currentVideoFile = file;

    // Show loading status
    showStatus(uploadStatus, 'Uploading video...', 'loading');

    try {
        const formData = new FormData();
        formData.append('video', file);

        const response = await fetch(`${API_BASE}/upload`, {
            method: 'POST',
            body: formData
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Upload failed');
        }

        const data = await response.json();
        currentVideoId = data.video_id;

        // Show success
        showStatus(uploadStatus, 'Video uploaded successfully!', 'success');

        // Display video info
        displayVideoInfo(data);

        // Enable transcribe button
        transcribeBtn.disabled = false;

        // Load video in player
        const videoURL = URL.createObjectURL(file);
        videoSource.src = videoURL;
        videoPlayer.load();
        videoContainer.classList.remove('hidden');

    } catch (error) {
        showStatus(uploadStatus, `Upload failed: ${error.message}`, 'error');
    }
}

function displayVideoInfo(data) {
    const duration = data.duration ? formatDuration(data.duration) : 'Unknown';
    const size = formatFileSize(data.size);

    videoInfo.innerHTML = `
        <p><strong>Video ID:</strong> ${data.video_id}</p>
        <p><strong>Filename:</strong> ${data.filename}</p>
        <p><strong>Duration:</strong> ${duration}</p>
        <p><strong>Size:</strong> ${size}</p>
    `;
    videoInfo.classList.remove('hidden');
}

// Transcribe handler
async function handleTranscribe() {
    if (!currentVideoId) {
        showStatus(transcribeStatus, 'Please upload a video first', 'error');
        return;
    }

    // Show loading
    showStatus(transcribeStatus, 'Transcribing video... This may take a few minutes.', 'loading');
    transcribeBtn.disabled = true;

    try {
        const response = await fetch(`${API_BASE}/transcribe`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                video_id: currentVideoId,
                language: 'en'
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Transcription failed');
        }

        const data = await response.json();
        currentTranscript = data.transcript;

        // Show success
        showStatus(transcribeStatus, 'Transcription completed successfully!', 'success');

        // Display transcript preview
        displayTranscriptPreview(data.transcript);

        // Enable search
        searchInput.disabled = false;
        searchBtn.disabled = false;

    } catch (error) {
        showStatus(transcribeStatus, `Transcription failed: ${error.message}`, 'error');
        transcribeBtn.disabled = false;
    }
}

function displayTranscriptPreview(transcript) {
    const preview = transcript.text.substring(0, 500);
    const wordCount = transcript.words ? transcript.words.length : 0;

    transcriptPreview.innerHTML = `
        <p><strong>Transcript Preview:</strong> (${wordCount} words)</p>
        <p>${preview}${transcript.text.length > 500 ? '...' : ''}</p>
    `;
    transcriptPreview.classList.remove('hidden');
}

// Search handler
async function handleSearch() {
    const query = searchInput.value.trim();

    if (!query) {
        showStatus(searchStatus, 'Please enter a search query', 'error');
        return;
    }

    if (!currentVideoId) {
        showStatus(searchStatus, 'Please upload and transcribe a video first', 'error');
        return;
    }

    // Show loading
    showStatus(searchStatus, 'Searching...', 'loading');
    searchBtn.disabled = true;

    try {
        const response = await fetch(`${API_BASE}/query`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                video_id: currentVideoId,
                query: query,
                max_results: 10
            })
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Search failed');
        }

        const data = await response.json();

        // Show success
        const message = `Found ${data.total_matches} matching segment${data.total_matches !== 1 ? 's' : ''}`;
        showStatus(searchStatus, message, 'success');

        // Display results
        displayResults(data.segments);

        searchBtn.disabled = false;

    } catch (error) {
        showStatus(searchStatus, `Search failed: ${error.message}`, 'error');
        searchBtn.disabled = false;
    }
}

function displayResults(segments) {
    if (segments.length === 0) {
        resultsList.innerHTML = '<p style="color: var(--text-secondary);">No matching segments found.</p>';
        resultsContainer.classList.remove('hidden');
        return;
    }

    resultsList.innerHTML = segments.map((segment, index) => {
        const scoreClass = segment.relevance_score >= 0.9 ? 'high' :
                          segment.relevance_score >= 0.8 ? 'medium' : 'low';
        const scorePercent = (segment.relevance_score * 100).toFixed(0);

        return `
            <div class="result-item" onclick="jumpToTimestamp(${segment.start_time})">
                <div class="result-header">
                    <span class="result-timestamp">
                        ${formatTimestamp(segment.start_time)} - ${formatTimestamp(segment.end_time)}
                    </span>
                    <span class="result-score ${scoreClass}">
                        ${scorePercent}% match
                    </span>
                </div>
                <div class="result-text">${segment.text}</div>
                <div class="result-reason">💡 ${segment.reason}</div>
            </div>
        `;
    }).join('');

    resultsContainer.classList.remove('hidden');
}

function jumpToTimestamp(timestamp) {
    videoPlayer.currentTime = timestamp;
    videoPlayer.play();

    // Scroll to video player
    videoContainer.scrollIntoView({ behavior: 'smooth', block: 'center' });
}

// Utility functions
function showStatus(element, message, type) {
    element.textContent = message;
    element.className = `status-message show ${type}`;
}

function formatDuration(seconds) {
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);

    if (hours > 0) {
        return `${hours}:${minutes.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
    }
    return `${minutes}:${secs.toString().padStart(2, '0')}`;
}

function formatTimestamp(seconds) {
    const minutes = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${minutes}:${secs.toString().padStart(2, '0')}`;
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(2) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB';
}
