// WebRTC Multi-Object Detection Demo - Main Application
class WebRTCDetectionApp {
    constructor() {
        this.pc = null;
        this.localStream = null;
        this.socket = null;
        this.isConnected = false;
        this.isDetectionActive = false;
        this.detectionThreshold = 0.5;
        this.metrics = {
            fps: 0,
            latency: 0,
            bandwidth: 0,
            detectionCount: 0
        };
        this.detections = [];
        this.startTime = null;
        this.frameCount = 0;
        this.lastFrameTime = 0;
        
        this.init();
    }

    async init() {
        this.setupEventListeners();
        this.updateUI();
        
        // Initialize WebSocket connection
        await this.connectWebSocket();
        
        // Load QR code if on home page
        if (window.location.pathname === '/' || window.location.pathname === '/index.html') {
            this.loadQRCode();
        }
        
        // Start metrics update interval
        setInterval(() => this.updateMetrics(), 1000);
    }

    setupEventListeners() {
        // Stream controls
        const startBtn = document.getElementById('startStream');
        const stopBtn = document.getElementById('stopStream');
        const thresholdSlider = document.getElementById('detectionThreshold');
        const thresholdValue = document.getElementById('thresholdValue');
        
        if (startBtn) {
            startBtn.addEventListener('click', () => this.startStream());
        }
        
        if (stopBtn) {
            stopBtn.addEventListener('click', () => this.stopStream());
        }
        
        if (thresholdSlider) {
            thresholdSlider.addEventListener('input', (e) => {
                this.detectionThreshold = parseFloat(e.target.value);
                if (thresholdValue) {
                    thresholdValue.textContent = this.detectionThreshold.toFixed(1);
                }
            });
        }
        
        // Detection filters
        const classFilter = document.getElementById('classFilter');
        const confidenceFilter = document.getElementById('confidenceFilter');
        
        if (classFilter) {
            classFilter.addEventListener('change', () => this.filterDetections());
        }
        
        if (confidenceFilter) {
            confidenceFilter.addEventListener('change', () => this.filterDetections());
        }
        
        // Benchmark controls
        const startBenchmarkBtn = document.getElementById('startBenchmark');
        const stopBenchmarkBtn = document.getElementById('stopBenchmark');
        
        if (startBenchmarkBtn) {
            startBenchmarkBtn.addEventListener('click', () => this.startBenchmark());
        }
        
        if (stopBenchmarkBtn) {
            stopBenchmarkBtn.addEventListener('click', () => this.stopBenchmark());
        }
        
        // Modal controls
        const setupModal = document.getElementById('setupModal');
        const showSetupBtn = document.getElementById('showSetup');
        const closeModalBtns = document.querySelectorAll('.modal-close');
        
        if (showSetupBtn && setupModal) {
            showSetupBtn.addEventListener('click', () => {
                setupModal.classList.add('show');
            });
        }
        
        closeModalBtns.forEach(btn => {
            btn.addEventListener('click', (e) => {
                const modal = e.target.closest('.modal');
                if (modal) {
                    modal.classList.remove('show');
                }
            });
        });
        
        // Close modal on backdrop click
        document.addEventListener('click', (e) => {
            if (e.target.classList.contains('modal')) {
                e.target.classList.remove('show');
            }
        });
    }

    async connectWebSocket() {
        try {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const wsUrl = `${protocol}//${window.location.host}/ws/signaling`;
            
            this.socket = new WebSocket(wsUrl);
            
            this.socket.onopen = () => {
            this.isConnected = true;
            this.updateConnectionStatus('online');
        };
            
            this.socket.onmessage = async (event) => {
                const message = JSON.parse(event.data);
                await this.handleWebSocketMessage(message);
            };
            
            this.socket.onclose = () => {
                this.isConnected = false;
                this.updateConnectionStatus('offline');
                // Attempt to reconnect after 3 seconds
                setTimeout(() => this.connectWebSocket(), 3000);
            };
            
            this.socket.onerror = (error) => {
                console.error('WebSocket error:', error);
                this.updateConnectionStatus('offline');
            };
            
        } catch (error) {
            console.error('Failed to connect WebSocket:', error);
            this.updateConnectionStatus('offline');
        }
    }

    async handleWebSocketMessage(message) {
        switch (message.type) {
            case 'offer':
                await this.handleOffer(message.sdp);
                break;
            case 'answer':
                await this.handleAnswer(message.sdp);
                break;
            case 'ice-candidate':
                await this.handleIceCandidate(message.candidate);
                break;
            case 'detection':
                this.handleDetection(message.data);
                break;
            case 'metrics':
                this.handleMetricsUpdate(message.data);
                break;
            case 'error':
                console.error('Server error:', message.message);
                this.showError(message.message);
                break;
        }
    }

    async startStream() {
        try {
            this.updateConnectionStatus('connecting');
            
            // Get user media
            this.localStream = await navigator.mediaDevices.getUserMedia({
                video: {
                    width: { ideal: 1280 },
                    height: { ideal: 720 },
                    frameRate: { ideal: 30 }
                },
                audio: false
            });
            
            // Display local video
            const videoElement = document.getElementById('streamVideo');
            if (videoElement) {
                videoElement.srcObject = this.localStream;
                videoElement.play();
            }
            
            // Create peer connection
            await this.createPeerConnection();
            
            // Add local stream to peer connection
            this.localStream.getTracks().forEach(track => {
                this.pc.addTrack(track, this.localStream);
            });
            
            // Create and send offer
            const offer = await this.pc.createOffer();
            await this.pc.setLocalDescription(offer);
            
            this.sendWebSocketMessage({
                type: 'offer',
                sdp: offer.sdp
            });
            
            this.startTime = Date.now();
            this.isDetectionActive = true;
            this.updateUI();
            
        } catch (error) {
            console.error('Failed to start stream:', error);
            this.showError('Failed to access camera. Please check permissions.');
            this.updateConnectionStatus('offline');
        }
    }

    async stopStream() {
        try {
            if (this.localStream) {
                this.localStream.getTracks().forEach(track => track.stop());
                this.localStream = null;
            }
            
            if (this.pc) {
                this.pc.close();
                this.pc = null;
            }
            
            const videoElement = document.getElementById('streamVideo');
            if (videoElement) {
                videoElement.srcObject = null;
            }
            
            this.isDetectionActive = false;
            this.startTime = null;
            this.frameCount = 0;
            this.detections = [];
            
            this.updateUI();
            this.updateConnectionStatus('offline');
            
        } catch (error) {
            console.error('Failed to stop stream:', error);
        }
    }

    async createPeerConnection() {
        const configuration = {
            iceServers: [
                { urls: 'stun:stun.l.google.com:19302' }
            ]
        };
        
        this.pc = new RTCPeerConnection(configuration);
        
        this.pc.onicecandidate = (event) => {
            if (event.candidate) {
                this.sendWebSocketMessage({
                    type: 'ice-candidate',
                    candidate: event.candidate
                });
            }
        };
        
        this.pc.onconnectionstatechange = () => {
            // Connection state monitoring
            
            switch (this.pc.connectionState) {
                case 'connected':
                    this.updateConnectionStatus('online');
                    break;
                case 'disconnected':
                case 'failed':
                case 'closed':
                    this.updateConnectionStatus('offline');
                    break;
                case 'connecting':
                    this.updateConnectionStatus('connecting');
                    break;
            }
        };
        
        this.pc.ontrack = (event) => {
            // Remote track received
        };
    }

    async handleOffer(sdp) {
        if (!this.pc) {
            await this.createPeerConnection();
        }
        
        await this.pc.setRemoteDescription({ type: 'offer', sdp });
        const answer = await this.pc.createAnswer();
        await this.pc.setLocalDescription(answer);
        
        this.sendWebSocketMessage({
            type: 'answer',
            sdp: answer.sdp
        });
    }

    async handleAnswer(sdp) {
        if (this.pc) {
            await this.pc.setRemoteDescription({ type: 'answer', sdp });
        }
    }

    async handleIceCandidate(candidate) {
        if (this.pc) {
            await this.pc.addIceCandidate(candidate);
        }
    }

    handleDetection(detectionData) {
        this.frameCount++;
        
        // Update detections list
        if (detectionData.detections && detectionData.detections.length > 0) {
            detectionData.detections.forEach(detection => {
                this.detections.unshift({
                    ...detection,
                    timestamp: new Date().toISOString(),
                    id: Date.now() + Math.random()
                });
            });
            
            // Keep only last 100 detections
            this.detections = this.detections.slice(0, 100);
            
            this.metrics.detectionCount = this.detections.length;
        }
        
        // Draw detection overlays
        this.drawDetectionOverlays(detectionData.detections || []);
        
        // Update detection list UI
        this.updateDetectionsList();
    }

    drawDetectionOverlays(detections) {
        const canvas = document.getElementById('detectionOverlay');
        const video = document.getElementById('streamVideo');
        
        if (!canvas || !video) return;
        
        const ctx = canvas.getContext('2d');
        
        // Set canvas size to match video
        canvas.width = video.videoWidth || video.clientWidth;
        canvas.height = video.videoHeight || video.clientHeight;
        
        // Clear previous drawings
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        
        // Draw detection boxes
        detections.forEach(detection => {
            if (detection.confidence >= this.detectionThreshold) {
                this.drawDetectionBox(ctx, detection, canvas.width, canvas.height);
            }
        });
    }

    drawDetectionBox(ctx, detection, canvasWidth, canvasHeight) {
        const { bbox, class_name, confidence } = detection;
        
        // Convert normalized coordinates to canvas coordinates
        const x = bbox.x * canvasWidth;
        const y = bbox.y * canvasHeight;
        const width = bbox.width * canvasWidth;
        const height = bbox.height * canvasHeight;
        
        // Set style
        ctx.strokeStyle = '#3b82f6';
        ctx.lineWidth = 2;
        ctx.fillStyle = 'rgba(59, 130, 246, 0.1)';
        
        // Draw bounding box
        ctx.fillRect(x, y, width, height);
        ctx.strokeRect(x, y, width, height);
        
        // Draw label background
        const label = `${class_name} ${(confidence * 100).toFixed(0)}%`;
        ctx.font = '14px Inter, sans-serif';
        const textMetrics = ctx.measureText(label);
        const textWidth = textMetrics.width + 8;
        const textHeight = 20;
        
        ctx.fillStyle = 'rgba(59, 130, 246, 0.9)';
        ctx.fillRect(x, y - textHeight, textWidth, textHeight);
        
        // Draw label text
        ctx.fillStyle = 'white';
        ctx.fillText(label, x + 4, y - 6);
    }

    handleMetricsUpdate(metricsData) {
        this.metrics = { ...this.metrics, ...metricsData };
        this.updateMetricsDisplay();
    }

    updateMetrics() {
        if (this.isDetectionActive && this.startTime) {
            const elapsed = (Date.now() - this.startTime) / 1000;
            this.metrics.fps = this.frameCount / elapsed;
        }
        
        this.updateMetricsDisplay();
    }

    updateMetricsDisplay() {
        const elements = {
            fps: document.getElementById('fpsValue'),
            latency: document.getElementById('latencyValue'),
            bandwidth: document.getElementById('bandwidthValue'),
            detectionCount: document.getElementById('detectionCountValue')
        };
        
        if (elements.fps) {
            elements.fps.textContent = this.metrics.fps.toFixed(1);
        }
        
        if (elements.latency) {
            elements.latency.textContent = `${this.metrics.latency.toFixed(0)}ms`;
        }
        
        if (elements.bandwidth) {
            elements.bandwidth.textContent = `${(this.metrics.bandwidth / 1024).toFixed(1)}KB/s`;
        }
        
        if (elements.detectionCount) {
            elements.detectionCount.textContent = this.metrics.detectionCount;
        }
        
        // Update stream timer
        const timerElement = document.getElementById('streamTimer');
        if (timerElement && this.startTime) {
            const elapsed = Math.floor((Date.now() - this.startTime) / 1000);
            const minutes = Math.floor(elapsed / 60);
            const seconds = elapsed % 60;
            timerElement.textContent = `${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
        }
    }

    updateDetectionsList() {
        const listElement = document.getElementById('detectionsList');
        if (!listElement) return;
        
        const filteredDetections = this.getFilteredDetections();
        
        if (filteredDetections.length === 0) {
            listElement.innerHTML = `
                <div class="no-detections">
                    <p>No detections found</p>
                </div>
            `;
            return;
        }
        
        listElement.innerHTML = filteredDetections.map(detection => `
            <div class="detection-item">
                <div class="detection-info">
                    <span class="detection-class">${detection.class_name}</span>
                    <span class="detection-confidence">${(detection.confidence * 100).toFixed(0)}%</span>
                </div>
                <div class="detection-time">${new Date(detection.timestamp).toLocaleTimeString()}</div>
            </div>
        `).join('');
    }

    getFilteredDetections() {
        const classFilter = document.getElementById('classFilter')?.value || 'all';
        const confidenceFilter = parseFloat(document.getElementById('confidenceFilter')?.value || '0');
        
        return this.detections.filter(detection => {
            const classMatch = classFilter === 'all' || detection.class_name === classFilter;
            const confidenceMatch = detection.confidence >= confidenceFilter;
            return classMatch && confidenceMatch;
        });
    }

    filterDetections() {
        this.updateDetectionsList();
    }

    updateConnectionStatus(status) {
        const statusDot = document.querySelector('.status-dot');
        const statusText = document.querySelector('.status-text');
        
        if (statusDot) {
            statusDot.className = `status-dot ${status}`;
        }
        
        if (statusText) {
            const statusTexts = {
                online: 'Connected',
                offline: 'Disconnected',
                connecting: 'Connecting...'
            };
            statusText.textContent = statusTexts[status] || 'Unknown';
        }
    }

    updateUI() {
        const startBtn = document.getElementById('startStream');
        const stopBtn = document.getElementById('stopStream');
        const videoPlaceholder = document.querySelector('.video-placeholder');
        const videoLoading = document.querySelector('.video-loading');
        
        if (startBtn && stopBtn) {
            startBtn.disabled = this.isDetectionActive;
            stopBtn.disabled = !this.isDetectionActive;
        }
        
        if (videoPlaceholder) {
            videoPlaceholder.style.display = this.isDetectionActive ? 'none' : 'flex';
        }
        
        if (videoLoading) {
            videoLoading.style.display = 'none';
        }
    }

    async loadQRCode() {
        try {
            const response = await fetch('/api/qr-code');
            const data = await response.json();
            
            const qrImage = document.getElementById('qrImage');
            const qrUrl = document.getElementById('qrUrl');
            
            if (qrImage && data.qr_code) {
                qrImage.src = data.qr_code;
            }
            
            if (qrUrl && data.url) {
                qrUrl.textContent = data.url;
            }
            
        } catch (error) {
            console.error('Failed to load QR code:', error);
        }
    }

    async startBenchmark() {
        try {
            const config = this.getBenchmarkConfig();
            
            const response = await fetch('/api/benchmark/start', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify(config)
            });
            
            if (response.ok) {
                const result = await response.json();
                // Benchmark started
                this.updateBenchmarkUI(true);
                this.pollBenchmarkStatus();
            } else {
                throw new Error('Failed to start benchmark');
            }
            
        } catch (error) {
            console.error('Failed to start benchmark:', error);
            this.showError('Failed to start benchmark');
        }
    }

    async stopBenchmark() {
        try {
            const response = await fetch('/api/benchmark/stop', {
                method: 'POST'
            });
            
            if (response.ok) {
                // Benchmark stopped
                this.updateBenchmarkUI(false);
            }
            
        } catch (error) {
            console.error('Failed to stop benchmark:', error);
        }
    }

    getBenchmarkConfig() {
        return {
            duration: parseInt(document.getElementById('benchmarkDuration')?.value || '60'),
            detection_threshold: parseFloat(document.getElementById('benchmarkThreshold')?.value || '0.5'),
            video_quality: document.getElementById('videoQuality')?.value || 'medium',
            frame_rate: parseInt(document.getElementById('frameRate')?.value || '30'),
            save_frames: document.getElementById('saveFrames')?.checked || false,
            detailed_metrics: document.getElementById('detailedMetrics')?.checked || false
        };
    }

    updateBenchmarkUI(isRunning) {
        const startBtn = document.getElementById('startBenchmark');
        const stopBtn = document.getElementById('stopBenchmark');
        const statusCard = document.querySelector('.status-card');
        
        if (startBtn && stopBtn) {
            startBtn.disabled = isRunning;
            stopBtn.disabled = !isRunning;
        }
        
        if (statusCard) {
            statusCard.style.display = isRunning ? 'block' : 'none';
        }
    }

    async pollBenchmarkStatus() {
        const pollInterval = setInterval(async () => {
            try {
                const response = await fetch('/api/benchmark/status');
                const status = await response.json();
                
                this.updateBenchmarkStatus(status);
                
                if (status.status === 'completed' || status.status === 'failed') {
                    clearInterval(pollInterval);
                    this.updateBenchmarkUI(false);
                    
                    if (status.status === 'completed') {
                        this.loadBenchmarkResults();
                    }
                }
                
            } catch (error) {
                console.error('Failed to poll benchmark status:', error);
                clearInterval(pollInterval);
            }
        }, 1000);
    }

    updateBenchmarkStatus(status) {
        const progressBar = document.querySelector('.progress-fill');
        const progressText = document.querySelector('.progress-text');
        const statusMetrics = document.querySelectorAll('.status-metric .metric-value');
        
        if (progressBar && status.progress !== undefined) {
            progressBar.style.width = `${status.progress}%`;
        }
        
        if (progressText) {
            progressText.textContent = `${Math.round(status.progress || 0)}%`;
        }
        
        if (statusMetrics.length >= 4 && status.metrics) {
            statusMetrics[0].textContent = (status.metrics.fps || 0).toFixed(1);
            statusMetrics[1].textContent = `${(status.metrics.latency || 0).toFixed(0)}ms`;
            statusMetrics[2].textContent = status.metrics.detections || 0;
            statusMetrics[3].textContent = `${Math.round(status.elapsed || 0)}s`;
        }
    }

    async loadBenchmarkResults() {
        try {
            const response = await fetch('/api/benchmark/results');
            const results = await response.json();
            
            this.displayBenchmarkResults(results);
            
        } catch (error) {
            console.error('Failed to load benchmark results:', error);
        }
    }

    displayBenchmarkResults(results) {
        // Update the results section with charts and statistics
        
        // Update overview metrics
        const overviewMetrics = document.querySelectorAll('.overview-metric .metric-value');
        if (overviewMetrics.length >= 4 && results.summary) {
            overviewMetrics[0].textContent = (results.summary.avg_fps || 0).toFixed(1);
            overviewMetrics[1].textContent = `${(results.summary.avg_latency || 0).toFixed(0)}ms`;
            overviewMetrics[2].textContent = results.summary.total_detections || 0;
            overviewMetrics[3].textContent = `${(results.summary.accuracy || 0).toFixed(1)}%`;
        }
    }

    sendWebSocketMessage(message) {
        if (this.socket && this.socket.readyState === WebSocket.OPEN) {
            this.socket.send(JSON.stringify(message));
        } else {
            console.warn('WebSocket not connected, message not sent:', message);
        }
    }

    showError(message) {
        // Simple error display - could be enhanced with a toast system
        console.error(message);
        alert(message);
    }
}

// Initialize the application when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.app = new WebRTCDetectionApp();
});

// Export for potential module usage
if (typeof module !== 'undefined' && module.exports) {
    module.exports = WebRTCDetectionApp;
}