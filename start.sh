#!/bin/bash

# WebRTC Multi-Object Detection Demo - Startup Script
# This script provides easy deployment options for development and production

set -e  # Exit on any error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
APP_NAME="WebRTC Multi-Object Detection Demo"
APP_PORT=8000
DOCKER_IMAGE="webrtc-detection"
REQUIREMENTS_FILE="requirements.txt"
MODEL_URL="https://github.com/ultralytics/yolov5/releases/download/v7.0/yolov5n.onnx"
MODEL_PATH="models/yolov5n.onnx"

# Functions
print_banner() {
    echo -e "${BLUE}"
    echo "================================================"
    echo "  $APP_NAME"
    echo "================================================"
    echo -e "${NC}"
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_error() {
    echo -e "${RED}✗ $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

print_info() {
    echo -e "${BLUE}ℹ $1${NC}"
}

check_dependencies() {
    print_info "Checking dependencies..."
    
    # Check Python
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 is required but not installed."
        exit 1
    fi
    
    # Check pip
    if ! command -v pip3 &> /dev/null; then
        print_error "pip3 is required but not installed."
        exit 1
    fi
    
    print_success "Dependencies check passed"
}

check_docker() {
    if ! command -v docker &> /dev/null; then
        print_error "Docker is required but not installed."
        return 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        print_error "Docker Compose is required but not installed."
        return 1
    fi
    
    return 0
}

setup_directories() {
    print_info "Setting up directories..."
    
    mkdir -p database
    mkdir -p logs
    mkdir -p models
    mkdir -p static/css
    mkdir -p static/js
    mkdir -p static/icons
    
    print_success "Directories created"
}

download_model() {
    if [ ! -f "$MODEL_PATH" ]; then
        print_info "Downloading YOLOv5n model..."
        
        if command -v wget &> /dev/null; then
            wget -O "$MODEL_PATH" "$MODEL_URL" || {
                print_warning "Model download failed, will use dummy model"
                return 0
            }
        elif command -v curl &> /dev/null; then
            curl -L -o "$MODEL_PATH" "$MODEL_URL" || {
                print_warning "Model download failed, will use dummy model"
                return 0
            }
        else
            print_warning "Neither wget nor curl found, will use dummy model"
            return 0
        fi
        
        print_success "Model downloaded successfully"
    else
        print_success "Model already exists"
    fi
}

install_requirements() {
    print_info "Installing Python requirements..."
    
    if [ -f "$REQUIREMENTS_FILE" ]; then
        pip3 install -r "$REQUIREMENTS_FILE" || {
            print_error "Failed to install requirements"
            exit 1
        }
        print_success "Requirements installed"
    else
        print_error "Requirements file not found: $REQUIREMENTS_FILE"
        exit 1
    fi
}

setup_database() {
    print_info "Setting up database..."
    
    # Create database directory if it doesn't exist
    mkdir -p database
    
    # Initialize database (will be done by the application on first run)
    print_success "Database setup completed"
}

setup_ssl() {
    print_info "Setting up SSL certificates..."
    
    mkdir -p ssl
    
    if [ -f "ssl/cert.pem" ] && [ -f "ssl/key.pem" ]; then
        print_warning "SSL certificates already exist. Regenerating..."
    fi
    
    # Get local IP address
    LOCAL_IP=$(python3 -c "import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8', 80)); print(s.getsockname()[0]); s.close()")
    
    # Create certificate with both localhost and IP address
    openssl req -x509 -newkey rsa:4096 -keyout ssl/key.pem -out ssl/cert.pem -days 365 -nodes \
        -subj "/C=US/ST=State/L=City/O=WebRTC-Detection/CN=localhost" \
        -addext "subjectAltName=DNS:localhost,IP:127.0.0.1,IP:${LOCAL_IP}"
    
    print_success "SSL certificates generated successfully"
    print_info "Certificates location:"
    echo "  - Certificate: ssl/cert.pem"
    echo "  - Private Key: ssl/key.pem"
    echo "  - Valid for: localhost, 127.0.0.1, ${LOCAL_IP}"
}

start_development() {
    print_info "Starting development server..."
    
    export PYTHONPATH="$(pwd)"
    export DATABASE_URL="sqlite:///$(pwd)/database/detection.db"
    export LOG_LEVEL="DEBUG"
    export DETECTION_MODEL_PATH="$(pwd)/$MODEL_PATH"
    
    # Start the FastAPI server with auto-reload
    python3 -m uvicorn backend.main:app --host 0.0.0.0 --port $APP_PORT --reload
}

start_development_https() {
    print_info "Starting development server with HTTPS..."
    
    # Check if SSL certificates exist
    if [ ! -f "ssl/cert.pem" ] || [ ! -f "ssl/key.pem" ]; then
        print_info "Generating SSL certificates..."
        mkdir -p ssl
        
        # Get local IP address
        LOCAL_IP=$(python3 -c "import socket; s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(('8.8.8.8', 80)); print(s.getsockname()[0]); s.close()")
        
        # Create certificate with both localhost and IP address
        openssl req -x509 -newkey rsa:4096 -keyout ssl/key.pem -out ssl/cert.pem -days 365 -nodes \
            -subj "/C=US/ST=State/L=City/O=WebRTC-Detection/CN=localhost" \
            -addext "subjectAltName=DNS:localhost,IP:127.0.0.1,IP:${LOCAL_IP}"
        
        print_success "SSL certificates generated for localhost, 127.0.0.1, ${LOCAL_IP}"
    fi
    
    export PYTHONPATH="$(pwd)"
    export DATABASE_URL="sqlite:///$(pwd)/database/detection.db"
    export LOG_LEVEL="DEBUG"
    export DETECTION_MODEL_PATH="$(pwd)/$MODEL_PATH"
    
    # Start the FastAPI server with HTTPS and auto-reload
    python3 -m uvicorn backend.main:app --host 0.0.0.0 --port $APP_PORT --reload --ssl-keyfile ssl/key.pem --ssl-certfile ssl/cert.pem
}

start_production() {
    print_info "Starting production server..."
    
    export PYTHONPATH="$(pwd)"
    export DATABASE_URL="sqlite:///$(pwd)/database/detection.db"
    export LOG_LEVEL="INFO"
    export DETECTION_MODEL_PATH="$(pwd)/$MODEL_PATH"
    
    # Start the FastAPI server
    python3 -m uvicorn backend.main:app --host 0.0.0.0 --port $APP_PORT --workers 4
}

start_production_https() {
    print_info "Starting production server with HTTPS..."
    
    # Check if SSL certificates exist
    if [ ! -f "ssl/cert.pem" ] || [ ! -f "ssl/key.pem" ]; then
        print_error "SSL certificates not found. Please generate them first or use 'setup-ssl' command."
        exit 1
    fi
    
    export PYTHONPATH="$(pwd)"
    export DATABASE_URL="sqlite:///$(pwd)/database/detection.db"
    export LOG_LEVEL="INFO"
    export DETECTION_MODEL_PATH="$(pwd)/$MODEL_PATH"
    
    # Start the FastAPI server with HTTPS
    python3 -m uvicorn backend.main:app --host 0.0.0.0 --port $APP_PORT --workers 4 --ssl-keyfile ssl/key.pem --ssl-certfile ssl/cert.pem
}

start_docker() {
    print_info "Starting with Docker..."
    
    if ! check_docker; then
        exit 1
    fi
    
    # Build and start containers
    docker-compose up --build -d
    
    print_success "Docker containers started"
    print_info "Application will be available at: http://localhost:$APP_PORT"
    
    # Show logs
    echo ""
    print_info "Showing application logs (Ctrl+C to stop):"
    docker-compose logs -f webrtc-detection
}

stop_docker() {
    print_info "Stopping Docker containers..."
    
    if check_docker; then
        docker-compose down
        print_success "Docker containers stopped"
    fi
}

clean_docker() {
    print_info "Cleaning Docker resources..."
    
    if check_docker; then
        docker-compose down -v --rmi all
        print_success "Docker resources cleaned"
    fi
}

show_status() {
    print_info "Application Status:"
    
    # Check if running locally
    if lsof -Pi :$APP_PORT -sTCP:LISTEN -t >/dev/null 2>&1; then
        print_success "Application is running on port $APP_PORT"
        echo "  URL: http://localhost:$APP_PORT"
    else
        print_warning "Application is not running locally"
    fi
    
    # Check Docker status
    if check_docker; then
        if docker-compose ps | grep -q "webrtc-detection.*Up"; then
            print_success "Docker container is running"
        else
            print_warning "Docker container is not running"
        fi
    fi
}

show_help() {
    echo "Usage: $0 [COMMAND]"
    echo ""
    echo "Commands:"
    echo "  setup       Set up the application (install dependencies, download model)"
    echo "  setup-ssl   Generate SSL certificates for HTTPS"
    echo "  dev         Start development server with auto-reload (HTTP)"
    echo "  dev-https   Start development server with HTTPS"
    echo "  start       Start production server (HTTP)"
    echo "  start-https Start production server with HTTPS"
    echo "  docker      Start with Docker Compose"
    echo "  stop        Stop Docker containers"
    echo "  clean       Clean Docker resources"
    echo "  status      Show application status"
    echo "  help        Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 setup       # First-time setup"
    echo "  $0 setup-ssl   # Generate SSL certificates"
    echo "  $0 dev-https   # Development mode with HTTPS (recommended for mobile)"
    echo "  $0 start-https # Production mode with HTTPS"
    echo "  $0 docker      # Production with Docker"
    echo ""
    echo "Note: HTTPS is required for camera access on mobile devices (iOS Safari, Chrome)"
    echo ""
}

get_local_ip() {
    # Try to get local IP address
    if command -v ip &> /dev/null; then
        ip route get 1.1.1.1 | awk '{print $7}' | head -1
    elif command -v ifconfig &> /dev/null; then
        ifconfig | grep -Eo 'inet (addr:)?([0-9]*\.){3}[0-9]*' | grep -Eo '([0-9]*\.){3}[0-9]*' | grep -v '127.0.0.1' | head -1
    else
        echo "localhost"
    fi
}

show_qr_info() {
    local_ip=$(get_local_ip)
    echo ""
    print_info "Mobile Access:"
    echo "  Local URL: http://$local_ip:$APP_PORT"
    echo "  Scan QR code on the home page to connect mobile device"
    echo ""
}

# Main script logic
main() {
    print_banner
    
    case "${1:-help}" in
        setup)
            check_dependencies
            setup_directories
            install_requirements
            download_model
            setup_database
            print_success "Setup completed successfully!"
            echo ""
            print_info "Next steps:"
            echo "  - Run '$0 dev' for development"
            echo "  - Run '$0 docker' for production"
            ;;
        setup-ssl)
            setup_ssl
            ;;
        dev)
            check_dependencies
            setup_directories
            download_model
            setup_database
            show_qr_info
            start_development
            ;;
        dev-https)
            check_dependencies
            setup_directories
            download_model
            setup_database
            show_qr_info
            start_development_https
            ;;
        start)
            check_dependencies
            setup_directories
            download_model
            setup_database
            show_qr_info
            start_production
            ;;
        start-https)
            check_dependencies
            setup_directories
            download_model
            setup_database
            show_qr_info
            start_production_https
            ;;
        docker)
            setup_directories
            download_model
            show_qr_info
            start_docker
            ;;
        stop)
            stop_docker
            ;;
        clean)
            clean_docker
            ;;
        status)
            show_status
            ;;
        help|--help|-h)
            show_help
            ;;
        *)
            print_error "Unknown command: $1"
            echo ""
            show_help
            exit 1
            ;;
    esac
}

# Run main function with all arguments
main "$@"