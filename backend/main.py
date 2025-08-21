import asyncio
import json
import logging
import os
import time
import uuid
from typing import Dict, List, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from aiortc import RTCPeerConnection, RTCSessionDescription, RTCIceCandidate
from aiortc.contrib.media import MediaPlayer, MediaRelay
from aiortc.contrib.signaling import BYE

from .detection_service import DetectionService
from .metrics_collector import MetricsCollector
from .database import DatabaseManager
from .qr_generator import QRCodeGenerator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(title="WebRTC Multi-Object Detection Demo", version="1.0.0")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="frontend/templates")

# Global instances
detection_service = DetectionService()
metrics_collector = MetricsCollector()
db_manager = DatabaseManager()
qr_generator = QRCodeGenerator()
relay = MediaRelay()

# WebRTC peer connections
peer_connections: Dict[str, RTCPeerConnection] = {}
active_sessions: Dict[str, dict] = {}


class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.peer_connections: Dict[str, RTCPeerConnection] = {}
    
    async def connect(self, websocket: WebSocket, client_id: str):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"Client {client_id} connected")
    
    def disconnect(self, websocket: WebSocket, client_id: str):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        if client_id in self.peer_connections:
            asyncio.create_task(self.peer_connections[client_id].close())
            del self.peer_connections[client_id]
        logger.info(f"Client {client_id} disconnected")
    
    async def send_personal_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)
    
    async def broadcast(self, message: str):
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except:
                pass

manager = ConnectionManager()


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup"""
    await db_manager.initialize()
    await detection_service.load_model()
    
    # Initialize QR generator with proper HTTPS configuration
    import socket
    
    def get_network_ip():
        try:
            # Connect to a remote address to determine local IP
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                return s.getsockname()[0]
        except Exception:
            # Try alternative methods before falling back to localhost
            try:
                import subprocess
                # Try to get IP from ifconfig/ipconfig
                result = subprocess.run(['ifconfig'], capture_output=True, text=True, timeout=5)
                for line in result.stdout.split('\n'):
                    if 'inet ' in line and '127.0.0.1' not in line and 'inet 169.254' not in line:
                        ip = line.split('inet ')[1].split(' ')[0]
                        if ip and '.' in ip:
                            return ip
            except Exception:
                pass
            # Final fallback to localhost
            return "localhost"
    
    network_ip = get_network_ip()
    port = 8000  # Default port
    
    # Determine if HTTPS is being used by checking for SSL certificates
    is_https = os.path.exists("ssl/cert.pem")
    
    # Initialize QR generator with server info
    qr_generator.set_server_info(network_ip, port, is_https)
    
    protocol = "https" if is_https else "http"
    logger.info(f"WebRTC Multi-Object Detection Demo started")
    logger.info(f"Server info updated: {protocol}://{network_ip}:{port}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    for pc in peer_connections.values():
        await pc.close()
    await db_manager.close()
    logger.info("Application shutdown complete")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """Home page with QR code and system controls"""
    host = request.headers.get("host", "localhost:8080")
    
    # Determine if HTTPS is being used
    is_https = (
        request.url.scheme == "https" or 
        request.headers.get("x-forwarded-proto") == "https" or
        os.path.exists("ssl/cert.pem")  # Check if SSL certificates exist
    )
    
    protocol = "https" if is_https else "http"
    qr_url = f"{protocol}://{host}/stream"
    qr_code_data = qr_generator.generate_connection_qr()
    
    return templates.TemplateResponse("index.html", {
        "request": request,
        "qr_code_data": qr_code_data,
        "qr_url": qr_url
    })


@app.get("/stream", response_class=HTMLResponse)
async def stream_page(request: Request):
    """Live stream page with detection overlays"""
    return templates.TemplateResponse("stream.html", {"request": request})


@app.get("/benchmark", response_class=HTMLResponse)
async def benchmark_page(request: Request):
    """Benchmark testing interface"""
    return templates.TemplateResponse("benchmark.html", {"request": request})


@app.get("/mobile", response_class=HTMLResponse)
async def mobile_page(request: Request):
    """Mobile camera streaming page"""
    return templates.TemplateResponse("mobile.html", {"request": request})


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": int(time.time() * 1000),
        "active_connections": len(manager.active_connections),
        "peer_connections": len(peer_connections)
    }


@app.get("/api/metrics")
async def get_metrics():
    """Get real-time performance metrics"""
    metrics = await metrics_collector.get_current_metrics()
    return metrics


@app.get("/api/qr-code")
async def get_qr_code(request: Request):
    """Get QR code for mobile connection"""
    # Get the actual network IP instead of using host header
    import socket
    
    def get_network_ip():
        try:
            # Connect to a remote address to determine local IP
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                return s.getsockname()[0]
        except Exception:
            # Try alternative methods before falling back to localhost
            try:
                import subprocess
                # Try to get IP from ifconfig/ipconfig
                result = subprocess.run(['ifconfig'], capture_output=True, text=True, timeout=5)
                for line in result.stdout.split('\n'):
                    if 'inet ' in line and '127.0.0.1' not in line and 'inet 169.254' not in line:
                        ip = line.split('inet ')[1].split(' ')[0]
                        if ip and '.' in ip:
                            return ip
            except Exception:
                pass
            # Final fallback to localhost
            return "localhost"
    
    network_ip = get_network_ip()
    port = 8000  # Default port
    
    # Try to get port from host header if available
    host_header = request.headers.get("host", "")
    if ":" in host_header:
        try:
            port = int(host_header.split(":")[1])
        except (ValueError, IndexError):
            port = 8000
    
    # Determine if HTTPS is being used
    # Check if request is secure (HTTPS) or if we're using SSL certificates
    is_https = (
        request.url.scheme == "https" or 
        request.headers.get("x-forwarded-proto") == "https" or
        os.path.exists("ssl/cert.pem")  # Check if SSL certificates exist
    )
    
    protocol = "https" if is_https else "http"
    mobile_url = f"{protocol}://{network_ip}:{port}/mobile"
    
    # Update QR generator with network IP and protocol
    qr_generator.set_server_info(network_ip, port, is_https)
    
    # Generate simple URL QR code
    qr_code_data = qr_generator.generate_stream_url_qr()
    
    return {
        "qr_code": qr_code_data,
        "url": mobile_url
    }


@app.post("/api/benchmark/start")
async def start_benchmark(request: Request):
    """Start benchmark testing session"""
    data = await request.json()
    duration = data.get("duration", 30)
    model = data.get("model", "yolov5n")
    threshold = data.get("threshold", 0.5)
    
    session_id = str(uuid.uuid4())
    
    # Store benchmark session in database
    await db_manager.create_benchmark_session(
        session_id=session_id,
        duration_seconds=duration,
        model_name=model,
        threshold=threshold
    )
    
    # Start benchmark task
    asyncio.create_task(run_benchmark(session_id, duration, model, threshold))
    
    return {
        "test_id": session_id,
        "status": "started"
    }


@app.get("/api/benchmark/results/{test_id}")
async def get_benchmark_results(test_id: str):
    """Get benchmark test results"""
    results = await db_manager.get_benchmark_results(test_id)
    return results


@app.websocket("/ws")
@app.websocket("/ws/signaling")
async def websocket_endpoint(websocket: WebSocket):
    """WebRTC signaling WebSocket endpoint"""
    client_id = str(uuid.uuid4())
    await manager.connect(websocket, client_id)
    
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            await handle_signaling_message(websocket, client_id, message)
            
    except WebSocketDisconnect:
        manager.disconnect(websocket, client_id)
    except Exception as e:
        logger.error(f"WebSocket error for client {client_id}: {e}")
        manager.disconnect(websocket, client_id)


pending_offers = {}

async def handle_signaling_message(websocket: WebSocket, client_id: str, message: dict):
    """Handle WebRTC signaling messages"""
    msg_type = message.get("type")
    
    if msg_type == "offer":
        pending_offers[client_id] = (websocket, message)
        await manager.broadcast(json.dumps({
            "type": "connection_request",
            "request_id": client_id
        }))
    elif msg_type == "accept_connection":
        request_id = message.get("request_id")
        if request_id in pending_offers:
            pend_ws, pend_msg = pending_offers.pop(request_id)
            await handle_offer(pend_ws, request_id, pend_msg)
    elif msg_type == "decline_connection":
        request_id = message.get("request_id")
        if request_id in pending_offers:
            pend_ws, _ = pending_offers.pop(request_id)
            await pend_ws.send_text(json.dumps({"type": "connection_declined"}))
    elif msg_type == "answer":
        await handle_answer(websocket, client_id, message)
    elif msg_type == "ice-candidate":
        await handle_ice_candidate(websocket, client_id, message)
    else:
        logger.warning(f"Unknown message type: {msg_type}")


async def handle_offer(websocket: WebSocket, client_id: str, message: dict):
    """Handle WebRTC offer"""
    pc = RTCPeerConnection()
    manager.peer_connections[client_id] = pc
    
    @pc.on("track")
    async def on_track(track):
        logger.info(f"Received track: {track.kind}")
        
        if track.kind == "video":
            # Process video frames for object detection
            asyncio.create_task(process_video_track(track, client_id, websocket))
    
    @pc.on("connectionstatechange")
    async def on_connectionstatechange():
        logger.info(f"Connection state: {pc.connectionState}")
        if pc.connectionState == "closed":
            manager.disconnect(websocket, client_id)
    
    # Set remote description
    offer = RTCSessionDescription(sdp=message["sdp"], type=message["type"])
    await pc.setRemoteDescription(offer)
    
    # Create answer
    answer = await pc.createAnswer()
    await pc.setLocalDescription(answer)
    
    # Send answer back
    await manager.send_personal_message(json.dumps({
        "type": "answer",
        "sdp": pc.localDescription.sdp
    }), websocket)


async def handle_answer(websocket: WebSocket, client_id: str, message: dict):
    """Handle WebRTC answer"""
    if client_id in manager.peer_connections:
        pc = manager.peer_connections[client_id]
        answer = RTCSessionDescription(sdp=message["sdp"], type=message["type"])
        await pc.setRemoteDescription(answer)


async def handle_ice_candidate(websocket: WebSocket, client_id: str, message: dict):
    """Handle ICE candidate"""
    if client_id in manager.peer_connections:
        pc = manager.peer_connections[client_id]
        try:
            # Handle different ICE candidate message formats
            candidate_data = message.get("candidate")
            if not candidate_data:
                logger.warning(f"No candidate data in message: {message}")
                return
            
            # Check if candidate_data is a string (SDP format) or dict
            if isinstance(candidate_data, str):
                # Parse SDP format candidate
                candidate = RTCIceCandidate.from_sdp(candidate_data)
            else:
                # Handle dict format with proper error checking
                candidate = RTCIceCandidate(
                    component=candidate_data.get("component", 1),
                    foundation=candidate_data.get("foundation", ""),
                    ip=candidate_data.get("ip", candidate_data.get("address", "")),
                    port=candidate_data.get("port", 0),
                    priority=candidate_data.get("priority", 0),
                    protocol=candidate_data.get("protocol", "udp"),
                    type=candidate_data.get("type", "host")
                )
            
            await pc.addIceCandidate(candidate)
            # ICE candidate added
            
        except Exception as e:
            logger.error(f"Error handling ICE candidate for client {client_id}: {e}")
            logger.error(f"Candidate message: {message}")


async def process_video_track(track, client_id: str, websocket: WebSocket):
    """Process video frames for object detection"""
    if not track:
        logger.error(f"No track provided for client {client_id}")
        return
        
    frame_count = 0
    
    try:
        while True:
            try:
                # Check if track is still valid
                if not track or track.readyState == "ended":
                    logger.info(f"Track ended for client {client_id}")
                    break
                    
                # Check if websocket is still connected
                if websocket.client_state.name != "CONNECTED":
                    logger.info(f"WebSocket disconnected for client {client_id}")
                    break
                
                # Receive frame from track using correct aiortc method
                frame = await track.recv()
                if not frame:
                    logger.warning(f"Received null frame for client {client_id}")
                    continue
                    
                frame_count += 1
                frame_id = f"{client_id}_{frame_count}"
                
                # Convert frame to numpy array
                img = frame.to_ndarray(format="bgr24")
                
                # Perform object detection
                detections = await detection_service.detect_objects(img, frame_id)
                
                # Send detection results via WebSocket only if connected
                if detections and websocket.client_state.name == "CONNECTED":
                    try:
                        await manager.send_personal_message(json.dumps({
                            "type": "detection-result",
                            "data": detections
                        }), websocket)
                    except Exception as ws_error:
                        logger.error(f"Failed to send detection result for client {client_id}: {ws_error}")
                        break
                
                # Update metrics with proper validation
                detection_count = 0
                if detections and isinstance(detections, dict):
                    detection_list = detections.get("detections", [])
                    if isinstance(detection_list, list):
                        detection_count = len(detection_list)
                
                metrics_collector.update_frame_metrics(frame_id, detection_count)
                
            except Exception as frame_error:
                logger.error(f"Error processing frame for client {client_id}: {frame_error}")
                # Break on serious errors to avoid infinite loops
                if "Cannot call 'send' once a close message has been sent" in str(frame_error):
                    break
                continue
                
    except Exception as e:
        logger.error(f"Video track processing ended for client {client_id}: {e}")
    finally:
        logger.info(f"Video track processing stopped for client {client_id}")


async def run_benchmark(session_id: str, duration: int, model: str, threshold: float):
    """Run automated benchmark test"""
    logger.info(f"Starting benchmark session {session_id} for {duration} seconds")
    
    start_time = time.time()
    end_time = start_time + duration
    
    # Update session status
    await db_manager.update_benchmark_session(session_id, status="running")
    
    try:
        while time.time() < end_time:
            # Collect metrics during benchmark
            metrics = metrics_collector.get_current_metrics()
            await db_manager.store_frame_metrics(session_id, metrics)
            
            await asyncio.sleep(1)  # Collect metrics every second
        
        # Mark session as completed
        await db_manager.update_benchmark_session(session_id, status="completed")
        logger.info(f"Benchmark session {session_id} completed")
        
    except Exception as e:
        logger.error(f"Benchmark session {session_id} failed: {e}")
        await db_manager.update_benchmark_session(session_id, status="failed")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)