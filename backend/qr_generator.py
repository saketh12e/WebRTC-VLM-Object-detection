import base64
import io
import json
import logging
import socket
from typing import Dict, Optional

import qrcode
from PIL import Image

logger = logging.getLogger(__name__)


class QRCodeGenerator:
    """QR code generator for mobile onboarding"""
    
    def __init__(self):
        self.server_host = self._get_local_ip()
        self.server_port = 8000  # Default FastAPI port
        self.network_ip = self.server_host
        self.is_https = False  # Default to HTTP
        # QR Generator initialized
    
    def _get_local_ip(self):
        """Get local IP address for QR code generation"""
        try:
            # Connect to a remote address to determine local IP
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                return local_ip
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
    
    def set_server_info(self, host: str, port: int, is_https: bool = False):
        """Update server host, port, and protocol information"""
        self.server_host = host
        self.server_port = port
        self.is_https = is_https
        protocol = "https" if is_https else "http"
        # Server info updated
    
    def generate_connection_qr(self, session_id: Optional[str] = None, 
                             room_id: Optional[str] = None) -> str:
        """Generate QR code for mobile connection"""
        # Create connection URL with appropriate protocol
        protocol = "https" if self.is_https else "http"
        ws_protocol = "wss" if self.is_https else "ws"
        base_url = f"{protocol}://{self.server_host}:{self.server_port}"
        
        # Connection data
        connection_data = {
            "type": "webrtc_connection",
            "server_url": base_url,
            "websocket_url": f"{ws_protocol}://{self.server_host}:{self.server_port}/ws/signaling",
            "mobile_url": f"{base_url}/mobile",
            "session_id": session_id,
            "room_id": room_id or "default",
            "timestamp": int(__import__('time').time()),
            "instructions": {
                "step1": "Open camera app on your phone",
                "step2": "Scan this QR code",
                "step3": "Allow camera permissions",
                "step4": "Start streaming video"
            }
        }
        
        # Convert to JSON string
        qr_data = json.dumps(connection_data, separators=(',', ':'))
        
        # Generate QR code
        return self._create_qr_code(qr_data)
    
    def generate_stream_url_qr(self, session_id: Optional[str] = None) -> str:
        """Generate QR code with direct mobile URL for mobile browsers"""
        # Create mobile URL with parameters
        protocol = "https" if self.is_https else "http"
        mobile_url = f"{protocol}://{self.server_host}:{self.server_port}/mobile"
        
        if session_id:
            mobile_url += f"?session_id={session_id}"
        
        return self._create_qr_code(mobile_url)
    
    def generate_benchmark_qr(self, session_id: str, duration: int = 30) -> str:
        """Generate QR code for benchmark testing"""
        protocol = "https" if self.is_https else "http"
        ws_protocol = "wss" if self.is_https else "ws"
        benchmark_data = {
            "type": "benchmark_test",
            "server_url": f"{protocol}://{self.server_host}:{self.server_port}",
            "websocket_url": f"{ws_protocol}://{self.server_host}:{self.server_port}/ws/signaling",
            "session_id": session_id,
            "duration_seconds": duration,
            "benchmark_url": f"{protocol}://{self.server_host}:{self.server_port}/benchmark?session_id={session_id}",
            "instructions": {
                "step1": "This is a benchmark test",
                "step2": f"Test will run for {duration} seconds",
                "step3": "Keep phone steady during test",
                "step4": "Results will be displayed automatically"
            }
        }
        
        qr_data = json.dumps(benchmark_data, separators=(',', ':'))
        return self._create_qr_code(qr_data)
    
    def _create_qr_code(self, data: str, size: int = 10, border: int = 4) -> str:
        """Create QR code and return as base64 encoded image"""
        try:
            # Create QR code instance
            qr = qrcode.QRCode(
                version=1,  # Controls the size of the QR Code
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=size,
                border=border,
            )
            
            # Add data
            qr.add_data(data)
            qr.make(fit=True)
            
            # Create image
            qr_image = qr.make_image(fill_color="black", back_color="white")
            
            # Convert to base64
            buffer = io.BytesIO()
            qr_image.save(buffer, format='PNG')
            buffer.seek(0)
            
            # Encode as base64
            qr_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            return f"data:image/png;base64,{qr_base64}"
            
        except Exception as e:
            logger.error(f"Error generating QR code: {e}")
            return self._create_fallback_qr()
    
    def _create_fallback_qr(self) -> str:
        """Create a simple fallback QR code with basic connection info"""
        try:
            protocol = "https" if self.is_https else "http"
            fallback_url = f"{protocol}://{self.server_host}:{self.server_port}/mobile"
            
            qr = qrcode.QRCode(version=1, box_size=8, border=2)
            qr.add_data(fallback_url)
            qr.make(fit=True)
            
            qr_image = qr.make_image(fill_color="black", back_color="white")
            
            buffer = io.BytesIO()
            qr_image.save(buffer, format='PNG')
            buffer.seek(0)
            
            qr_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            return f"data:image/png;base64,{qr_base64}"
            
        except Exception as e:
            logger.error(f"Error creating fallback QR code: {e}")
            # Return a minimal SVG QR code as last resort
            return self._create_svg_fallback()
    
    def _create_svg_fallback(self) -> str:
        """Create a simple SVG-based QR code as ultimate fallback"""
        svg_qr = '''
        <svg width="200" height="200" xmlns="http://www.w3.org/2000/svg">
            <rect width="200" height="200" fill="white"/>
            <rect x="20" y="20" width="20" height="20" fill="black"/>
            <rect x="40" y="20" width="20" height="20" fill="black"/>
            <rect x="80" y="20" width="20" height="20" fill="black"/>
            <rect x="120" y="20" width="20" height="20" fill="black"/>
            <rect x="140" y="20" width="20" height="20" fill="black"/>
            <rect x="160" y="20" width="20" height="20" fill="black"/>
            <rect x="20" y="40" width="20" height="20" fill="black"/>
            <rect x="160" y="40" width="20" height="20" fill="black"/>
            <rect x="20" y="60" width="20" height="20" fill="black"/>
            <rect x="60" y="60" width="20" height="20" fill="black"/>
            <rect x="80" y="60" width="20" height="20" fill="black"/>
            <rect x="100" y="60" width="20" height="20" fill="black"/>
            <rect x="160" y="60" width="20" height="20" fill="black"/>
            <rect x="20" y="80" width="20" height="20" fill="black"/>
            <rect x="160" y="80" width="20" height="20" fill="black"/>
            <rect x="20" y="100" width="20" height="20" fill="black"/>
            <rect x="40" y="100" width="20" height="20" fill="black"/>
            <rect x="80" y="100" width="20" height="20" fill="black"/>
            <rect x="120" y="100" width="20" height="20" fill="black"/>
            <rect x="140" y="100" width="20" height="20" fill="black"/>
            <rect x="160" y="100" width="20" height="20" fill="black"/>
            <text x="100" y="140" text-anchor="middle" font-family="Arial" font-size="12" fill="black">
                Scan to Connect
            </text>
            <text x="100" y="160" text-anchor="middle" font-family="Arial" font-size="10" fill="gray">
                ''' + f"{self.server_host}:{self.server_port}" + '''
            </text>
        </svg>
        '''
        
        # Convert SVG to base64
        svg_base64 = base64.b64encode(svg_qr.encode('utf-8')).decode('utf-8')
        return f"data:image/svg+xml;base64,{svg_base64}"
    
    def get_connection_info(self, session_id: Optional[str] = None) -> Dict:
        """Get connection information for manual setup"""
        protocol = "https" if self.is_https else "http"
        ws_protocol = "wss" if self.is_https else "ws"
        return {
            "server_host": self.server_host,
            "server_port": self.server_port,
            "server_url": f"{protocol}://{self.server_host}:{self.server_port}",
            "websocket_url": f"{ws_protocol}://{self.server_host}:{self.server_port}/ws/signaling",
            "mobile_url": f"{protocol}://{self.server_host}:{self.server_port}/mobile",
            "session_id": session_id,
            "instructions": [
                "1. Open a web browser on your mobile device",
                f"2. Navigate to: {protocol}://{self.server_host}:{self.server_port}/mobile",
                "3. Allow camera permissions when prompted",
                "4. Your video stream will appear on the main screen"
            ]
        }
    
    def generate_setup_instructions_qr(self) -> str:
        """Generate QR code with setup instructions"""
        instructions = {
            "title": "WebRTC Object Detection Setup",
            "server": f"{self.server_host}:{self.server_port}",
            "steps": [
                "1. Ensure your phone and computer are on the same network",
                "2. Open your phone's camera or QR scanner",
                "3. Scan the connection QR code",
                "4. Allow camera permissions",
                "5. Point camera at objects to detect"
            ],
            "troubleshooting": [
                "If connection fails, check network connectivity",
                "Try refreshing the browser page",
                "Ensure camera permissions are granted"
            ],
            "direct_url": f"{protocol}://{self.server_host}:{self.server_port}/mobile"
        }
        
        qr_data = json.dumps(instructions, separators=(',', ':'))
        return self._create_qr_code(qr_data)
    
    def validate_qr_data(self, qr_data: str) -> Dict:
        """Validate and parse QR code data"""
        try:
            data = json.loads(qr_data)
            
            # Basic validation
            if not isinstance(data, dict):
                return {"valid": False, "error": "Invalid QR data format"}
            
            # Check for required fields based on type
            qr_type = data.get("type", "unknown")
            
            if qr_type == "webrtc_connection":
                required_fields = ["server_url", "websocket_url", "stream_url"]
                missing_fields = [field for field in required_fields if field not in data]
                
                if missing_fields:
                    return {
                        "valid": False, 
                        "error": f"Missing required fields: {', '.join(missing_fields)}"
                    }
            
            return {"valid": True, "data": data, "type": qr_type}
            
        except json.JSONDecodeError as e:
            return {"valid": False, "error": f"Invalid JSON in QR code: {str(e)}"}
        except Exception as e:
            return {"valid": False, "error": f"QR validation error: {str(e)}"}