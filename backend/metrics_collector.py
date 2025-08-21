import asyncio
import logging
import time
from collections import deque
from typing import Dict, List, Optional, Deque
from dataclasses import dataclass, asdict
import statistics

logger = logging.getLogger(__name__)


@dataclass
class FrameMetrics:
    """Individual frame metrics"""
    timestamp: float
    frame_id: str
    fps: float = 0.0
    latency_ms: float = 0.0
    inference_ms: float = 0.0
    bandwidth_kbps: float = 0.0
    detection_count: int = 0
    frame_size_bytes: int = 0


class MetricsCollector:
    """Real-time metrics collection and analysis"""
    
    def __init__(self, window_size: int = 100):
        self.window_size = window_size
        self.frame_metrics: Deque[FrameMetrics] = deque(maxlen=window_size)
        self.frame_timestamps: Deque[float] = deque(maxlen=window_size)
        self.bandwidth_samples: Deque[float] = deque(maxlen=window_size)
        
        # Session tracking
        self.session_start_time = time.time()
        self.total_frames_processed = 0
        self.total_bytes_received = 0
        
        # Real-time calculations
        self.current_fps = 0.0
        self.current_latency_ms = 0.0
        self.current_bandwidth_kbps = 0.0
        
        # Performance tracking
        self.last_fps_calculation = time.time()
        self.fps_frame_count = 0
        
        # MetricsCollector initialized
    
    def record_frame_received(self, frame_id: str, frame_size_bytes: int = 0):
        """Record when a frame is received from WebRTC"""
        current_time = time.time()
        self.frame_timestamps.append(current_time)
        self.total_frames_processed += 1
        self.total_bytes_received += frame_size_bytes
        
        # Calculate FPS
        self._calculate_fps(current_time)
        
        # Calculate bandwidth
        if frame_size_bytes > 0:
            self._calculate_bandwidth(frame_size_bytes, current_time)
    
    def record_inference_complete(self, frame_id: str, inference_time_ms: float, 
                                detection_count: int = 0, capture_timestamp: Optional[float] = None):
        """Record when inference is completed for a frame"""
        current_time = time.time()
        
        # Calculate latency if capture timestamp is provided
        latency_ms = 0.0
        if capture_timestamp:
            latency_ms = (current_time - capture_timestamp) * 1000
        
        # Create frame metrics
        metrics = FrameMetrics(
            timestamp=current_time,
            frame_id=frame_id,
            fps=self.current_fps,
            latency_ms=latency_ms,
            inference_ms=inference_time_ms,
            bandwidth_kbps=self.current_bandwidth_kbps,
            detection_count=detection_count
        )
        
        self.frame_metrics.append(metrics)
        
        # Update current metrics
        self.current_latency_ms = latency_ms
    
    def _calculate_fps(self, current_time: float):
        """Calculate current FPS based on recent frames"""
        self.fps_frame_count += 1
        
        # Calculate FPS every second
        if current_time - self.last_fps_calculation >= 1.0:
            time_diff = current_time - self.last_fps_calculation
            self.current_fps = self.fps_frame_count / time_diff
            self.fps_frame_count = 0
            self.last_fps_calculation = current_time
        
        # Alternative: Calculate FPS based on recent frame timestamps
        if len(self.frame_timestamps) >= 2:
            recent_timestamps = list(self.frame_timestamps)[-10:]  # Last 10 frames
            if len(recent_timestamps) >= 2:
                time_span = recent_timestamps[-1] - recent_timestamps[0]
                if time_span > 0:
                    fps_estimate = (len(recent_timestamps) - 1) / time_span
                    # Smooth the FPS calculation
                    self.current_fps = (self.current_fps * 0.7) + (fps_estimate * 0.3)
    
    def _calculate_bandwidth(self, frame_size_bytes: int, current_time: float):
        """Calculate current bandwidth based on recent frames"""
        # Convert bytes to kilobits
        frame_size_kbits = (frame_size_bytes * 8) / 1000
        
        # Store bandwidth sample with timestamp
        self.bandwidth_samples.append(frame_size_kbits)
        
        # Calculate bandwidth over the last second
        if len(self.bandwidth_samples) >= 2:
            # Sum recent samples (approximate bandwidth per second)
            recent_samples = list(self.bandwidth_samples)[-10:]  # Last 10 frames
            total_kbits = sum(recent_samples)
            
            # Estimate bandwidth (assuming roughly current_fps frames per second)
            if self.current_fps > 0:
                self.current_bandwidth_kbps = total_kbits * (self.current_fps / len(recent_samples))
            else:
                self.current_bandwidth_kbps = total_kbits  # Fallback
    
    def get_current_metrics(self) -> Dict:
        """Get current real-time metrics"""
        return {
            "fps": round(self.current_fps, 2),
            "latency_ms": round(self.current_latency_ms, 2),
            "bandwidth_kbps": round(self.current_bandwidth_kbps, 2),
            "total_frames": self.total_frames_processed,
            "session_duration_seconds": round(time.time() - self.session_start_time, 1)
        }
    
    def get_statistical_metrics(self) -> Dict:
        """Get statistical analysis of recent metrics"""
        if not self.frame_metrics:
            return {
                "median_latency_ms": 0.0,
                "p95_latency_ms": 0.0,
                "median_inference_ms": 0.0,
                "p95_inference_ms": 0.0,
                "avg_fps": 0.0,
                "avg_bandwidth_kbps": 0.0,
                "total_detections": 0,
                "frames_analyzed": 0
            }
        
        # Extract values for statistical analysis
        latency_values = [m.latency_ms for m in self.frame_metrics if m.latency_ms > 0]
        inference_values = [m.inference_ms for m in self.frame_metrics if m.inference_ms > 0]
        fps_values = [m.fps for m in self.frame_metrics if m.fps > 0]
        bandwidth_values = [m.bandwidth_kbps for m in self.frame_metrics if m.bandwidth_kbps > 0]
        detection_counts = [m.detection_count for m in self.frame_metrics]
        
        def safe_percentile(values: List[float], percentile: float) -> float:
            """Safely calculate percentile, return 0 if no data"""
            if not values:
                return 0.0
            try:
                return statistics.quantiles(values, n=100)[int(percentile) - 1]
            except (statistics.StatisticsError, IndexError):
                return statistics.median(values) if values else 0.0
        
        def safe_mean(values: List[float]) -> float:
            """Safely calculate mean, return 0 if no data"""
            return statistics.mean(values) if values else 0.0
        
        def safe_median(values: List[float]) -> float:
            """Safely calculate median, return 0 if no data"""
            return statistics.median(values) if values else 0.0
        
        return {
            "median_latency_ms": round(safe_median(latency_values), 2),
            "p95_latency_ms": round(safe_percentile(latency_values, 95), 2),
            "median_inference_ms": round(safe_median(inference_values), 2),
            "p95_inference_ms": round(safe_percentile(inference_values, 95), 2),
            "avg_fps": round(safe_mean(fps_values), 2),
            "avg_bandwidth_kbps": round(safe_mean(bandwidth_values), 2),
            "total_detections": sum(detection_counts),
            "frames_analyzed": len(self.frame_metrics)
        }
    
    def get_performance_summary(self) -> Dict:
        """Get comprehensive performance summary"""
        current = self.get_current_metrics()
        statistical = self.get_statistical_metrics()
        
        # Calculate session averages
        session_duration = time.time() - self.session_start_time
        avg_session_fps = self.total_frames_processed / session_duration if session_duration > 0 else 0
        avg_session_bandwidth = (self.total_bytes_received * 8 / 1000) / session_duration if session_duration > 0 else 0
        
        return {
            "current": current,
            "statistical": statistical,
            "session": {
                "duration_seconds": round(session_duration, 1),
                "total_frames": self.total_frames_processed,
                "total_bytes_received": self.total_bytes_received,
                "avg_fps": round(avg_session_fps, 2),
                "avg_bandwidth_kbps": round(avg_session_bandwidth, 2)
            }
        }
    
    def export_metrics_for_database(self) -> List[Dict]:
        """Export metrics in format suitable for database storage"""
        return [asdict(metrics) for metrics in self.frame_metrics]
    
    def reset_session(self):
        """Reset metrics for a new session"""
        self.frame_metrics.clear()
        self.frame_timestamps.clear()
        self.bandwidth_samples.clear()
        
        self.session_start_time = time.time()
        self.total_frames_processed = 0
        self.total_bytes_received = 0
        
        self.current_fps = 0.0
        self.current_latency_ms = 0.0
        self.current_bandwidth_kbps = 0.0
        
        self.last_fps_calculation = time.time()
        self.fps_frame_count = 0
        
        # MetricsCollector session reset
    
    def update_frame_metrics(self, frame_id: str, inference_time_ms: float = 0.0, 
                           detection_count: int = 0, frame_size_bytes: int = 0,
                           capture_timestamp: Optional[float] = None):
        """Update frame metrics with processing results"""
        current_time = time.time()
        
        # Record frame received if frame size is provided
        if frame_size_bytes > 0:
            self.record_frame_received(frame_id, frame_size_bytes)
        
        # Record inference completion
        if inference_time_ms > 0:
            self.record_inference_complete(frame_id, inference_time_ms, detection_count, capture_timestamp)
        
        # Update current metrics
        self._calculate_fps(current_time)
        if frame_size_bytes > 0:
            self._calculate_bandwidth(frame_size_bytes, current_time)
    
    def get_benchmark_metrics(self, session_id: str) -> Dict:
        """Get metrics formatted for benchmark results"""
        stats = self.get_statistical_metrics()
        current = self.get_current_metrics()
        
        return {
            "session_id": session_id,
            "fps": current["fps"],
            "latency_ms": stats["median_latency_ms"],
            "inference_ms": stats["median_inference_ms"],
            "bandwidth_kbps": current["bandwidth_kbps"],
            "detection_count": stats["total_detections"]
        }
    
    async def start_monitoring(self, interval_seconds: float = 1.0):
        """Start background monitoring task"""
        while True:
            try:
                # Log current metrics periodically
                metrics = self.get_current_metrics()
                # Log current metrics periodically
                logger.info(f"Metrics - FPS: {metrics['fps']}, Latency: {metrics['latency_ms']}ms, "
                           f"Bandwidth: {metrics['bandwidth_kbps']}kbps, Frames: {metrics['total_frames']}")
                
                await asyncio.sleep(interval_seconds)
                
            except asyncio.CancelledError:
                logger.info("Metrics monitoring stopped")
                break
            except Exception as e:
                logger.error(f"Error in metrics monitoring: {e}")
                await asyncio.sleep(interval_seconds)