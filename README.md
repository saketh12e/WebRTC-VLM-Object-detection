# Real-time WebRTC Multi-Object Detection Demo

A real-time object detection system using WebRTC for video streaming and ONNX runtime for ML inference. Features live video streaming, object detection overlays, performance metrics, and mobile device support.

## 🚀 Features

- **Real-time Object Detection**: YOLOv5n model with ONNX runtime
- **WebRTC Streaming**: Low-latency video streaming with P2P connections
- **Mobile Support**: QR code onboarding for mobile devices
- **Performance Metrics**: Real-time FPS, latency, and bandwidth monitoring
- **Benchmark Testing**: Automated performance analysis
- **Dark Theme UI**: Modern, responsive interface
- **Docker Support**: Easy deployment with Docker Compose
- **SQLite Database**: Detection results and metrics storage

## 📋 Requirements

### System Requirements
- Python 3.8+
- 2GB RAM minimum (4GB recommended)
- Modern web browser with WebRTC support
- Camera access for video streaming

### Dependencies
- FastAPI + Uvicorn (Web framework)
- aiortc (WebRTC implementation)
- OpenCV (Computer vision)
- ONNX Runtime (ML inference)
- SQLite (Database)
- Docker + Docker Compose (Optional)

## 🛠️ Quick Start

### Option 1: Using the Startup Script (Recommended)

```bash
# First-time setup
./start.sh setup

# Development mode (with auto-reload)
./start.sh dev

# Production mode
./start.sh start

# Docker deployment
./start.sh docker
```

### Option 2: Manual Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Create directories
mkdir -p database logs models

# Download YOLOv5n model (optional - will use dummy model if not available)
wget -O models/yolov5n.onnx https://github.com/ultralytics/yolov5/releases/download/v7.0/yolov5n.onnx

# Start the application
export PYTHONPATH=$(pwd)
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### Option 3: Docker Deployment

```bash
# Build and start all services
docker-compose up --build -d

# View logs
docker-compose logs -f webrtc-detection

# Stop services
docker-compose down
```

## 🌐 Access the Application

Once started, the application will be available at:
- **Local**: http://localhost:8000
- **Network**: http://[your-ip]:8000

### Pages
- **Home** (`/`): Main landing page with QR code for mobile access
- **Live Stream** (`/stream`): Real-time video streaming with object detection
- **Benchmark** (`/benchmark`): Performance testing and analysis

## 📱 Mobile Access

1. Open the home page on your computer
2. Scan the QR code with your mobile device
3. Grant camera permissions when prompted
4. Start streaming and view real-time object detection

## 🔧 Configuration

### Environment Variables

```bash
# Database
DATABASE_URL=sqlite:///./database/detection.db

# Model
DETECTION_MODEL_PATH=./models/yolov5n.onnx
DETECTION_THRESHOLD=0.5

# Performance
MAX_CONNECTIONS=10
FRAME_BUFFER_SIZE=30

# Logging
LOG_LEVEL=INFO
```

### Detection Settings

- **Threshold**: Confidence threshold for object detection (0.0-1.0)
- **Model**: YOLOv5n ONNX model (automatically downloaded)
- **Classes**: 80 COCO dataset classes supported

## 📊 API Endpoints

### WebRTC Signaling
- `POST /offer` - Handle WebRTC offer
- `POST /answer` - Handle WebRTC answer
- `POST /ice-candidate` - Handle ICE candidates

### Metrics API
- `GET /api/metrics` - Get current performance metrics
- `GET /api/metrics/history` - Get historical metrics

### Benchmark API
- `POST /api/benchmark/start` - Start benchmark test
- `GET /api/benchmark/status/{session_id}` - Get benchmark status
- `GET /api/benchmark/results/{session_id}` - Get benchmark results
- `GET /api/benchmark/history` - Get benchmark history

### Health Check
- `GET /health` - Application health status

## 🏗️ Project Structure

```
.
├── backend/                 # Python backend
│   ├── main.py             # FastAPI application
│   ├── detection_service.py # Object detection service
│   ├── database.py         # Database operations
│   ├── metrics_collector.py # Performance metrics
│   └── qr_generator.py     # QR code generation
├── frontend/               # Frontend templates
│   └── templates/
│       ├── index.html      # Home page
│       ├── stream.html     # Live stream page
│       └── benchmark.html  # Benchmark page
├── static/                 # Static assets
│   ├── css/styles.css      # Stylesheet
│   └── js/app.js          # JavaScript application
├── database/               # SQLite database
├── models/                 # ML models
├── logs/                   # Application logs
├── docker/                 # Docker configuration
├── requirements.txt        # Python dependencies
├── Dockerfile             # Docker image
├── docker-compose.yml     # Multi-service setup
├── nginx.conf             # Nginx configuration
└── start.sh               # Startup script
```

## 🔍 Troubleshooting

### Common Issues

1. **Camera Access Denied**
   - Ensure HTTPS is used for production
   - Check browser permissions
   - Try different browsers

2. **Model Download Failed**
   - Check internet connection
   - Manual download: `wget -O models/yolov5n.onnx [URL]`
   - Application will use dummy model as fallback

3. **WebRTC Connection Failed**
   - Check firewall settings
   - Ensure proper network configuration
   - Try different STUN/TURN servers

4. **Performance Issues**
   - Reduce detection threshold
   - Lower video resolution
   - Check CPU/memory usage

### Debug Mode

```bash
# Enable debug logging
export LOG_LEVEL=DEBUG
./start.sh dev
```

### Check Application Status

```bash
# Check if application is running
./start.sh status

# View Docker logs
docker-compose logs webrtc-detection

# Check health endpoint
curl http://localhost:8000/health
```

## 🧪 Testing

### Manual Testing
1. Open the application in a web browser
2. Navigate to the stream page
3. Allow camera access
4. Verify video streaming and object detection
5. Check metrics display

### Benchmark Testing
1. Go to the benchmark page
2. Configure test parameters
3. Start the benchmark
4. Review performance results

### API Testing

```bash
# Test health endpoint
curl http://localhost:8000/health

# Test metrics endpoint
curl http://localhost:8000/api/metrics

# Start benchmark
curl -X POST http://localhost:8000/api/benchmark/start \
  -H "Content-Type: application/json" \
  -d '{"duration": 30, "threshold": 0.5}'
```

## 🚀 Deployment

### Development
```bash
./start.sh dev
```

### Production (Local)
```bash
./start.sh start
```

### Production (Docker)
```bash
./start.sh docker
```

### Production (with Nginx)
```bash
# Enable production profile
docker-compose --profile production up -d
```

## 📈 Performance Optimization

### CPU Optimization
- Use quantized ONNX models
- Adjust detection threshold
- Limit concurrent connections
- Enable frame skipping

### Memory Optimization
- Configure frame buffer size
- Limit video resolution
- Use efficient data structures
- Regular garbage collection

### Network Optimization
- Use appropriate video codecs
- Configure bandwidth limits
- Implement adaptive bitrate
- Use CDN for static assets

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🙏 Acknowledgments

- [YOLOv5](https://github.com/ultralytics/yolov5) for the object detection model
- [aiortc](https://github.com/aiortc/aiortc) for WebRTC implementation
- [FastAPI](https://fastapi.tiangolo.com/) for the web framework
- [ONNX Runtime](https://onnxruntime.ai/) for ML inference

## 📞 Support

For issues and questions:
1. Check the troubleshooting section
2. Review the logs: `./start.sh status`
3. Open an issue on GitHub
4. Check the documentation

---

**Happy coding! 🎉**