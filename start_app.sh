#!/bin/bash

# WhatsApp Audio Transcription Web App Startup Script

echo "🚀 Starting WhatsApp Audio Transcription Web App..."

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found. Please run 'python3 install.py' first."
    exit 1
fi

# Check if models directory exists and has models
if [ ! -d "models" ] || [ -z "$(ls -A models 2>/dev/null)" ]; then
    echo "📥 First time setup - downloading Whisper models..."
    echo "This will take a few minutes but only happens once."
    ./venv/bin/python preload_models.py
fi

# Check if FFmpeg is available
if command -v ffmpeg &> /dev/null; then
    echo "✅ FFmpeg found - using full app with .opus support"
    echo "🌐 Open your browser to: http://localhost:5001"
    ./venv/bin/python app.py
else
    echo "⚠️  FFmpeg not found - using limited app (.wav, .mp3, .m4a only)"
    echo "   To support .opus files, install FFmpeg with: brew install ffmpeg"
    echo "🌐 Open your browser to: http://localhost:5001"
    ./venv/bin/python app_no_ffmpeg.py
fi