import asyncio
import time
import uuid
from typing import Dict, List, Tuple, Optional

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image


class DetectionService:
    """Object detection service using ONNX runtime with YOLOv5n model"""
    
    def __init__(self, model_path: str = "models/yolov5n.onnx", confidence_threshold: float = 0.5):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.session = None
        self.input_name = None
        self.output_names = None
        self.input_shape = (640, 640)  # YOLOv5 default input size
        
        # Detection service initialized
        
        # COCO class names for YOLOv5
        self.class_names = [
            'person', 'bicycle', 'car', 'motorcycle', 'airplane', 'bus', 'train', 'truck', 'boat',
            'traffic light', 'fire hydrant', 'stop sign', 'parking meter', 'bench', 'bird', 'cat',
            'dog', 'horse', 'sheep', 'cow', 'elephant', 'bear', 'zebra', 'giraffe', 'backpack',
            'umbrella', 'handbag', 'tie', 'suitcase', 'frisbee', 'skis', 'snowboard', 'sports ball',
            'kite', 'baseball bat', 'baseball glove', 'skateboard', 'surfboard', 'tennis racket',
            'bottle', 'wine glass', 'cup', 'fork', 'knife', 'spoon', 'bowl', 'banana', 'apple',
            'sandwich', 'orange', 'broccoli', 'carrot', 'hot dog', 'pizza', 'donut', 'cake',
            'chair', 'couch', 'potted plant', 'bed', 'dining table', 'toilet', 'tv', 'laptop',
            'mouse', 'remote', 'keyboard', 'cell phone', 'microwave', 'oven', 'toaster', 'sink',
            'refrigerator', 'book', 'clock', 'vase', 'scissors', 'teddy bear', 'hair drier',
            'toothbrush'
        ]
    
    async def load_model(self):
        """Load ONNX model for inference"""
        try:
            # Create ONNX runtime session with CPU provider for modest hardware
            providers = ['CPUExecutionProvider']
            self.session = ort.InferenceSession(self.model_path, providers=providers)
            
            # Get input and output names
            self.input_name = self.session.get_inputs()[0].name
            self.output_names = [output.name for output in self.session.get_outputs()]
            
            print(f"Model loaded successfully: {self.model_path}")
            print(f"Input name: {self.input_name}")
            print(f"Output names: {self.output_names}")
            
        except FileNotFoundError:
            print(f"Model file not found: {self.model_path}")
            print("Creating dummy model for development...")
            await self._create_dummy_model()
        except Exception as e:
            print(f"Error loading model: {e}")
            await self._create_dummy_model()
    
    async def _create_dummy_model(self):
        """Create dummy model for development when actual model is not available"""
        self.session = None
        print("Using dummy detection service for development")
    
    def preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """Preprocess image for YOLO inference"""
        # Resize image to model input size
        original_shape = image.shape[:2]
        image_resized = cv2.resize(image, self.input_shape)
        
        # Convert BGR to RGB
        image_rgb = cv2.cvtColor(image_resized, cv2.COLOR_BGR2RGB)
        
        # Normalize to [0, 1] and convert to float16 (required by ONNX model)
        image_normalized = image_rgb.astype(np.float16) / 255.0
        
        # Add batch dimension and transpose to NCHW format
        image_input = np.transpose(image_normalized, (2, 0, 1))[np.newaxis, ...]
        
        return image_input, original_shape
    
    def postprocess_detections(self, outputs: np.ndarray, original_shape: Tuple[int, int]) -> List[Dict]:
        """Postprocess YOLO outputs to detection results"""
        detections = []
        
        # YOLO output format: [batch, num_detections, 85]
        # 85 = 4 (bbox) + 1 (confidence) + 80 (classes)
        predictions = outputs[0]  # Remove batch dimension
        
        for detection in predictions:
            # Extract bbox, confidence, and class scores
            bbox = detection[:4]
            confidence = detection[4]
            class_scores = detection[5:]
            
            # Filter by confidence threshold
            if confidence < self.confidence_threshold:
                continue
            
            # Get class with highest score
            class_id = np.argmax(class_scores)
            class_confidence = class_scores[class_id]
            
            # Final confidence is object confidence * class confidence
            final_confidence = confidence * class_confidence
            
            if final_confidence < self.confidence_threshold:
                continue
            
            # Convert bbox from center format to corner format
            x_center, y_center, width, height = bbox
            x1 = x_center - width / 2
            y1 = y_center - height / 2
            x2 = x_center + width / 2
            y2 = y_center + height / 2
            
            # Normalize coordinates to [0, 1] based on original image size
            orig_height, orig_width = original_shape
            x1_norm = max(0, min(1, x1 / self.input_shape[0]))
            y1_norm = max(0, min(1, y1 / self.input_shape[1]))
            x2_norm = max(0, min(1, x2 / self.input_shape[0]))
            y2_norm = max(0, min(1, y2 / self.input_shape[1]))
            
            # Get class name
            class_name = self.class_names[class_id] if class_id < len(self.class_names) else f"class_{class_id}"
            
            detections.append({
                "label": class_name,
                "confidence": float(final_confidence),
                "xmin": float(x1_norm),
                "ymin": float(y1_norm),
                "xmax": float(x2_norm),
                "ymax": float(y2_norm)
            })
        
        return detections
    
    def _generate_dummy_detections(self, image_shape: Tuple[int, int]) -> List[Dict]:
        """Generate dummy detections for development"""
        import random
        
        # Generate 1-3 random detections
        num_detections = random.randint(1, 3)
        detections = []
        
        for i in range(num_detections):
            # Random bounding box
            x1 = random.uniform(0.1, 0.5)
            y1 = random.uniform(0.1, 0.5)
            x2 = random.uniform(x1 + 0.1, min(x1 + 0.4, 0.9))
            y2 = random.uniform(y1 + 0.1, min(y1 + 0.4, 0.9))
            
            # Random class and confidence
            class_name = random.choice(['person', 'car', 'bicycle', 'dog', 'cat'])
            confidence = random.uniform(0.6, 0.95)
            
            detections.append({
                "label": class_name,
                "confidence": confidence,
                "xmin": x1,
                "ymin": y1,
                "xmax": x2,
                "ymax": y2
            })
        
        return detections
    
    async def detect_objects(self, image: np.ndarray, frame_id: str) -> Dict:
        """Perform object detection on image"""
        start_time = time.time()
        capture_ts = int(start_time * 1000)
        
        try:
            if self.session is None:
                # Use dummy detections for development
                detections = self._generate_dummy_detections(image.shape[:2])
                inference_time = random.uniform(50, 150)  # Simulate inference time
                await asyncio.sleep(inference_time / 1000)  # Simulate processing delay
            else:
                # Real inference
                input_tensor, original_shape = self.preprocess_image(image)
                
                # Run inference
                inference_start = time.time()
                outputs = self.session.run(self.output_names, {self.input_name: input_tensor})
                inference_time = (time.time() - inference_start) * 1000
                
                # Postprocess results
                detections = self.postprocess_detections(outputs[0], original_shape)
            
            # Create result with timestamps
            recv_ts = int(time.time() * 1000)
            inference_ts = recv_ts
            
            result = {
                "frame_id": frame_id,
                "capture_ts": capture_ts,
                "recv_ts": recv_ts,
                "inference_ts": inference_ts,
                "overlay_ts": None,  # Will be set by frontend
                "detections": detections
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error during detection: {e}")
            return {
                "frame_id": frame_id,
                "capture_ts": capture_ts,
                "recv_ts": int(time.time() * 1000),
                "inference_ts": int(time.time() * 1000),
                "overlay_ts": None,
                "detections": []
            }
    
    def update_confidence_threshold(self, threshold: float):
        """Update confidence threshold for detections"""
        self.confidence_threshold = max(0.1, min(0.9, threshold))
        print(f"Updated confidence threshold to {self.confidence_threshold}")
    
    async def benchmark_inference(self, num_frames: int = 100) -> Dict:
        """Run benchmark test on inference performance"""
        if self.session is None:
            return {
                "error": "Model not loaded",
                "avg_inference_time_ms": 0,
                "fps": 0
            }
        
        # Create dummy image for benchmarking
        dummy_image = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        inference_times = []
        start_time = time.time()
        
        for i in range(num_frames):
            frame_start = time.time()
            await self.detect_objects(dummy_image, f"benchmark_{i}")
            inference_times.append((time.time() - frame_start) * 1000)
        
        total_time = time.time() - start_time
        avg_inference_time = np.mean(inference_times)
        fps = num_frames / total_time
        
        return {
            "avg_inference_time_ms": avg_inference_time,
            "min_inference_time_ms": np.min(inference_times),
            "max_inference_time_ms": np.max(inference_times),
            "fps": fps,
            "total_frames": num_frames,
            "total_time_seconds": total_time
        }