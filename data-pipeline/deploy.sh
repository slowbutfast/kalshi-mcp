#!/bin/bash
# Deployment script for Tennis Predictions Data Pipeline
# Usage: ./deploy.sh [--install] [--setup-db] [--run]

set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$PROJECT_DIR/venv"
LOG_DIR="$PROJECT_DIR/logs"
SERVICE_NAME="tennis-pipeline"

echo "=== Tennis Data Pipeline Deployment ==="
echo "Project directory: $PROJECT_DIR"

# Parse arguments
INSTALL=false
SETUP_DB=false
RUN=false

for arg in "$@"; do
    case $arg in
        --install) INSTALL=true ;;
        --setup-db) SETUP_DB=true ;;
        --run) RUN=true ;;
        --help)
            echo "Usage: ./deploy.sh [--install] [--setup-db] [--run]"
            echo "  --install   Install dependencies and set up virtual environment"
            echo "  --setup-db  Create database schema"
            echo "  --run       Execute the pipeline"
            exit 0
            ;;
    esac
done

# Step 1: Install dependencies
if [ "$INSTALL" = true ]; then
    echo ""
    echo "--- Step 1: Installing dependencies ---"
    
    # Create virtual environment if it doesn't exist
    if [ ! -d "$VENV_DIR" ]; then
        echo "Creating virtual environment..."
        python3 -m venv "$VENV_DIR"
    fi
    
    # Install dependencies
    echo "Installing Python packages..."
    "$VENV_DIR/bin/pip" install --upgrade pip
    "$VENV_DIR/bin/pip" install -r "$PROJECT_DIR/requirements.txt"
    
    echo "✓ Dependencies installed"
fi

# Step 2: Setup database schema
if [ "$SETUP_DB" = true ]; then
    echo ""
    echo "--- Step 2: Setting up database schema ---"
    
    if [ ! -f "$PROJECT_DIR/.env" ]; then
        echo "ERROR: .env file not found. Create it with:"
        echo "  DATABASE_URL=postgresql://user:password@localhost:5432/tennis_predictions"
        echo "  RAPIDAPI_KEY=your_api_key_here"
        exit 1
    fi
    
    echo "Running schema setup..."
    cd "$PROJECT_DIR"
    "$VENV_DIR/bin/python" src/db/setup_schema.py
    
    echo "✓ Database schema created"
fi

# Step 3: Run pipeline
if [ "$RUN" = true ]; then
    echo ""
    echo "--- Step 3: Running pipeline ---"
    
    # Create log directory
    mkdir -p "$LOG_DIR"
    
    TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
    LOG_FILE="$LOG_DIR/pipeline_$TIMESTAMP.log"
    
    echo "Logging to: $LOG_FILE"
    
    cd "$PROJECT_DIR"
    "$VENV_DIR/bin/python" src/pipeline.py --no-prefect 2>&1 | tee "$LOG_FILE"
    
    echo "✓ Pipeline execution complete (log: $LOG_FILE)"
fi

echo ""
echo "=== Deployment completed ==="
