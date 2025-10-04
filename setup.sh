#!/bin/bash

# Video RAG System - Setup Script
# This script sets up the development environment for the Video RAG project

set -e  # Exit on error

echo "========================================="
echo "Video RAG System - Environment Setup"
echo "========================================="
echo ""

# Check if conda is installed
if ! command -v conda &> /dev/null; then
    echo "❌ Error: Conda is not installed or not in PATH"
    echo "Please install Anaconda or Miniconda first:"
    echo "  https://docs.conda.io/en/latest/miniconda.html"
    exit 1
fi

echo "✓ Conda found"

# Check if FFmpeg is installed
if ! command -v ffmpeg &> /dev/null; then
    echo "⚠️  Warning: FFmpeg is not installed"
    echo "FFmpeg is required for audio extraction from videos"
    echo ""

    # Detect OS and provide installation instructions
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "To install on macOS, run:"
        echo "  brew install ffmpeg"
    elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
        echo "To install on Linux, run:"
        echo "  sudo apt-get install ffmpeg  # Ubuntu/Debian"
        echo "  sudo yum install ffmpeg      # CentOS/RHEL"
    else
        echo "Please install FFmpeg manually for your operating system"
    fi
    echo ""
    read -p "Do you want to continue without FFmpeg? (y/n) " -n 1 -r
    echo ""
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
else
    echo "✓ FFmpeg found"
fi

# Check if environment already exists
if conda env list | grep -q "videoRAG_env"; then
    echo ""
    echo "⚠️  Environment 'videoRAG_env' already exists"
    read -p "Do you want to remove and recreate it? (y/n) " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Removing existing environment..."
        conda env remove -n videoRAG_env -y
    else
        echo "Skipping environment creation..."
        echo ""
        echo "To activate the existing environment, run:"
        echo "  conda activate videoRAG_env"
        exit 0
    fi
fi

# Create conda environment
echo ""
echo "Creating conda environment 'videoRAG_env' with Python 3.11..."
conda create -n videoRAG_env python=3.11 -y

# Activate environment and install dependencies
echo ""
echo "Installing Python packages from requirements.txt..."
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate videoRAG_env
pip install -r requirements.txt

# Create .env template if it doesn't exist
if [ ! -f .env ]; then
    echo ""
    echo "Creating .env template file..."
    cat > .env << 'EOF'
# API Keys - Replace with your actual keys
DEEPGRAM_API_KEY=your_deepgram_api_key_here
ANTHROPIC_API_KEY=your_anthropic_api_key_here

# Server Configuration
HOST=0.0.0.0
PORT=8000

# Storage Configuration
UPLOAD_DIR=./uploads
TRANSCRIPT_DIR=./transcripts
MAX_UPLOAD_SIZE=524288000  # 500MB in bytes

# Application Settings
DEBUG=True
EOF
    echo "✓ Created .env template file"
    echo "⚠️  Please edit .env and add your API keys before running the application"
else
    echo "✓ .env file already exists"
fi

# Create necessary directories
echo ""
echo "Creating project directories..."
mkdir -p uploads
mkdir -p transcripts
mkdir -p logs

echo ""
echo "========================================="
echo "✓ Setup completed successfully!"
echo "========================================="
echo ""
echo "Next steps:"
echo "1. Activate the environment:"
echo "   conda activate videoRAG_env"
echo ""
echo "2. Edit the .env file and add your API keys:"
echo "   - Get Deepgram API key: https://console.deepgram.com/"
echo "   - Get Anthropic API key: https://console.anthropic.com/"
echo ""
echo "3. Run the application (once implemented):"
echo "   uvicorn main:app --reload"
echo ""
