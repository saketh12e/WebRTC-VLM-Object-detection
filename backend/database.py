import asyncio
import sqlite3
import time
import uuid
from typing import Dict, List, Optional, Any

import aiosqlite


class DatabaseManager:
    """SQLite database manager for detection results and metrics"""
    
    def __init__(self, db_path: str = "database/webrtc_detection.db"):
        self.db_path = db_path
        self.connection = None
    
    async def initialize(self):
        """Initialize database and create tables"""
        # Ensure database directory exists
        import os
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        # Create tables
        await self._create_tables()
        # Database initialized successfully
    
    async def _create_tables(self):
        """Create all required database tables"""
        async with aiosqlite.connect(self.db_path) as db:
            # Create detection results table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS detection_results (
                    frame_id VARCHAR(50) PRIMARY KEY,
                    capture_ts BIGINT NOT NULL,
                    recv_ts BIGINT NOT NULL,
                    inference_ts BIGINT NOT NULL,
                    overlay_ts BIGINT DEFAULT NULL,
                    processing_time_ms FLOAT DEFAULT 0.0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Create detections table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS detections (
                    id VARCHAR(50) PRIMARY KEY,
                    frame_id VARCHAR(50) NOT NULL,
                    label VARCHAR(50) NOT NULL,
                    confidence FLOAT NOT NULL CHECK (confidence >= 0.0 AND confidence <= 1.0),
                    xmin FLOAT NOT NULL CHECK (xmin >= 0.0 AND xmin <= 1.0),
                    ymin FLOAT NOT NULL CHECK (ymin >= 0.0 AND ymin <= 1.0),
                    xmax FLOAT NOT NULL CHECK (xmax >= 0.0 AND xmax <= 1.0),
                    ymax FLOAT NOT NULL CHECK (ymax >= 0.0 AND ymax <= 1.0),
                    FOREIGN KEY (frame_id) REFERENCES detection_results(frame_id)
                )
            """)
            
            # Create benchmark sessions table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS benchmark_sessions (
                    session_id VARCHAR(50) PRIMARY KEY,
                    start_time BIGINT NOT NULL,
                    end_time BIGINT DEFAULT NULL,
                    duration_seconds INTEGER DEFAULT 30,
                    model_name VARCHAR(50) DEFAULT 'yolov5n',
                    threshold FLOAT DEFAULT 0.5 CHECK (threshold >= 0.1 AND threshold <= 0.9),
                    status VARCHAR(20) DEFAULT 'created' CHECK (status IN ('created', 'running', 'completed', 'failed'))
                )
            """)
            
            # Create frame metrics table
            await db.execute("""
                CREATE TABLE IF NOT EXISTS frame_metrics (
                    id VARCHAR(50) PRIMARY KEY,
                    session_id VARCHAR(50),
                    timestamp BIGINT NOT NULL,
                    fps FLOAT DEFAULT 0.0,
                    latency_ms FLOAT DEFAULT 0.0,
                    inference_ms FLOAT DEFAULT 0.0,
                    bandwidth_kbps FLOAT DEFAULT 0.0,
                    detection_count INTEGER DEFAULT 0,
                    FOREIGN KEY (session_id) REFERENCES benchmark_sessions(session_id)
                )
            """)
            
            # Create indexes for performance
            await db.execute("CREATE INDEX IF NOT EXISTS idx_detection_results_capture_ts ON detection_results(capture_ts DESC)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_detections_frame_id ON detections(frame_id)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_detections_label ON detections(label)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_frame_metrics_session_id ON frame_metrics(session_id)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_frame_metrics_timestamp ON frame_metrics(timestamp DESC)")
            await db.execute("CREATE INDEX IF NOT EXISTS idx_benchmark_sessions_status ON benchmark_sessions(status)")
            
            await db.commit()
    
    async def store_detection_result(self, detection_data: Dict) -> bool:
        """Store detection result and individual detections"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                # Store detection result
                await db.execute("""
                    INSERT OR REPLACE INTO detection_results 
                    (frame_id, capture_ts, recv_ts, inference_ts, overlay_ts, processing_time_ms)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    detection_data["frame_id"],
                    detection_data["capture_ts"],
                    detection_data["recv_ts"],
                    detection_data["inference_ts"],
                    detection_data.get("overlay_ts"),
                    detection_data.get("processing_time_ms", 0.0)
                ))
                
                # Store individual detections
                for detection in detection_data.get("detections", []):
                    detection_id = str(uuid.uuid4())
                    await db.execute("""
                        INSERT INTO detections 
                        (id, frame_id, label, confidence, xmin, ymin, xmax, ymax)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        detection_id,
                        detection_data["frame_id"],
                        detection["label"],
                        detection["confidence"],
                        detection["xmin"],
                        detection["ymin"],
                        detection["xmax"],
                        detection["ymax"]
                    ))
                
                await db.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error storing detection result: {e}")
            return False
    
    async def create_benchmark_session(self, session_id: str, duration_seconds: int = 30, 
                                     model_name: str = "yolov5n", threshold: float = 0.5) -> bool:
        """Create a new benchmark session"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                await db.execute("""
                    INSERT INTO benchmark_sessions 
                    (session_id, start_time, duration_seconds, model_name, threshold, status)
                    VALUES (?, ?, ?, ?, ?, 'created')
                """, (
                    session_id,
                    int(time.time() * 1000),
                    duration_seconds,
                    model_name,
                    threshold
                ))
                await db.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error creating benchmark session: {e}")
            return False
    
    async def update_benchmark_session(self, session_id: str, status: str, end_time: Optional[int] = None) -> bool:
        """Update benchmark session status"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                if end_time is None and status == "completed":
                    end_time = int(time.time() * 1000)
                
                if end_time:
                    await db.execute("""
                        UPDATE benchmark_sessions 
                        SET status = ?, end_time = ?
                        WHERE session_id = ?
                    """, (status, end_time, session_id))
                else:
                    await db.execute("""
                        UPDATE benchmark_sessions 
                        SET status = ?
                        WHERE session_id = ?
                    """, (status, session_id))
                
                await db.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error updating benchmark session: {e}")
            return False
    
    async def store_frame_metrics(self, session_id: Optional[str], metrics: Dict) -> bool:
        """Store frame metrics data"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                metric_id = str(uuid.uuid4())
                await db.execute("""
                    INSERT INTO frame_metrics 
                    (id, session_id, timestamp, fps, latency_ms, inference_ms, bandwidth_kbps, detection_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    metric_id,
                    session_id,
                    int(time.time() * 1000),
                    metrics.get("fps", 0.0),
                    metrics.get("latency_ms", 0.0),
                    metrics.get("inference_ms", 0.0),
                    metrics.get("bandwidth_kbps", 0.0),
                    metrics.get("detection_count", 0)
                ))
                await db.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error storing frame metrics: {e}")
            return False
    
    async def get_benchmark_results(self, session_id: str) -> Dict:
        """Get benchmark test results with statistical analysis"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                # Get session info
                async with db.execute("""
                    SELECT * FROM benchmark_sessions WHERE session_id = ?
                """, (session_id,)) as cursor:
                    session = await cursor.fetchone()
                
                if not session:
                    return {"error": "Session not found"}
                
                # Get frame metrics for this session
                async with db.execute("""
                    SELECT fps, latency_ms, inference_ms, bandwidth_kbps, detection_count
                    FROM frame_metrics 
                    WHERE session_id = ?
                    ORDER BY timestamp
                """, (session_id,)) as cursor:
                    metrics = await cursor.fetchall()
                
                if not metrics:
                    return {
                        "session_id": session_id,
                        "status": session[6],  # status column
                        "error": "No metrics data found"
                    }
                
                # Calculate statistics
                fps_values = [m[0] for m in metrics if m[0] > 0]
                latency_values = [m[1] for m in metrics if m[1] > 0]
                inference_values = [m[2] for m in metrics if m[2] > 0]
                bandwidth_values = [m[3] for m in metrics if m[3] > 0]
                detection_counts = [m[4] for m in metrics]
                
                def calculate_percentiles(values):
                    if not values:
                        return {"median": 0, "p95": 0, "avg": 0}
                    
                    sorted_values = sorted(values)
                    n = len(sorted_values)
                    
                    return {
                        "median": sorted_values[n // 2] if n > 0 else 0,
                        "p95": sorted_values[int(n * 0.95)] if n > 0 else 0,
                        "avg": sum(values) / len(values) if values else 0
                    }
                
                latency_stats = calculate_percentiles(latency_values)
                inference_stats = calculate_percentiles(inference_values)
                fps_stats = calculate_percentiles(fps_values)
                bandwidth_stats = calculate_percentiles(bandwidth_values)
                
                return {
                    "session_id": session_id,
                    "status": session[6],  # status column
                    "duration_seconds": session[3],  # duration_seconds column
                    "model_name": session[4],  # model_name column
                    "threshold": session[5],  # threshold column
                    "median_latency_ms": latency_stats["median"],
                    "p95_latency_ms": latency_stats["p95"],
                    "median_inference_ms": inference_stats["median"],
                    "p95_inference_ms": inference_stats["p95"],
                    "avg_fps": fps_stats["avg"],
                    "avg_bandwidth_kbps": bandwidth_stats["avg"],
                    "total_frames": len(metrics),
                    "total_detections": sum(detection_counts)
                }
                
        except Exception as e:
            logger.error(f"Error getting benchmark results: {e}")
            return {"error": str(e)}
    
    async def get_recent_detections(self, limit: int = 100) -> List[Dict]:
        """Get recent detection results"""
        try:
            async with aiosqlite.connect(self.db_path) as db:
                async with db.execute("""
                    SELECT dr.*, d.label, d.confidence, d.xmin, d.ymin, d.xmax, d.ymax
                    FROM detection_results dr
                    LEFT JOIN detections d ON dr.frame_id = d.frame_id
                    ORDER BY dr.capture_ts DESC
                    LIMIT ?
                """, (limit,)) as cursor:
                    rows = await cursor.fetchall()
                
                # Group detections by frame_id
                results = {}
                for row in rows:
                    frame_id = row[0]
                    if frame_id not in results:
                        results[frame_id] = {
                            "frame_id": row[0],
                            "capture_ts": row[1],
                            "recv_ts": row[2],
                            "inference_ts": row[3],
                            "overlay_ts": row[4],
                            "processing_time_ms": row[5],
                            "detections": []
                        }
                    
                    # Add detection if it exists
                    if row[7]:  # label exists
                        results[frame_id]["detections"].append({
                            "label": row[7],
                            "confidence": row[8],
                            "xmin": row[9],
                            "ymin": row[10],
                            "xmax": row[11],
                            "ymax": row[12]
                        })
                
                return list(results.values())
                
        except Exception as e:
            logger.error(f"Error getting recent detections: {e}")
            return []
    
    async def get_detection_statistics(self, hours: int = 24) -> Dict:
        """Get detection statistics for the last N hours"""
        try:
            cutoff_time = int((time.time() - hours * 3600) * 1000)
            
            async with aiosqlite.connect(self.db_path) as db:
                # Total frames processed
                async with db.execute("""
                    SELECT COUNT(*) FROM detection_results 
                    WHERE capture_ts > ?
                """, (cutoff_time,)) as cursor:
                    total_frames = (await cursor.fetchone())[0]
                
                # Total detections
                async with db.execute("""
                    SELECT COUNT(*) FROM detections d
                    JOIN detection_results dr ON d.frame_id = dr.frame_id
                    WHERE dr.capture_ts > ?
                """, (cutoff_time,)) as cursor:
                    total_detections = (await cursor.fetchone())[0]
                
                # Detection counts by label
                async with db.execute("""
                    SELECT d.label, COUNT(*) as count
                    FROM detections d
                    JOIN detection_results dr ON d.frame_id = dr.frame_id
                    WHERE dr.capture_ts > ?
                    GROUP BY d.label
                    ORDER BY count DESC
                """, (cutoff_time,)) as cursor:
                    label_counts = await cursor.fetchall()
                
                # Average processing time
                async with db.execute("""
                    SELECT AVG(processing_time_ms) FROM detection_results 
                    WHERE capture_ts > ? AND processing_time_ms > 0
                """, (cutoff_time,)) as cursor:
                    avg_processing_time = (await cursor.fetchone())[0] or 0
                
                return {
                    "total_frames": total_frames,
                    "total_detections": total_detections,
                    "avg_processing_time_ms": avg_processing_time,
                    "detections_per_frame": total_detections / total_frames if total_frames > 0 else 0,
                    "label_counts": dict(label_counts)
                }
                
        except Exception as e:
            logger.error(f"Error getting detection statistics: {e}")
            return {}
    
    async def close(self):
        """Close database connection"""
        if self.connection:
            await self.connection.close()
            # Database connection closed