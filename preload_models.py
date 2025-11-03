#!/usr/bin/env python3
"""
Pre-download Whisper models to avoid timeouts during first transcription
"""

import sys
import os
import whisper
from tqdm import tqdm

def download_model(model_name):
    """Download a specific Whisper model"""
    print(f"\n📥 Downloading Whisper '{model_name}' model...")
    print("This may take a few minutes depending on your internet connection.")
    
    try:
        # Create models directory
        os.makedirs("models", exist_ok=True)
        
        # Download model with progress
        model = whisper.load_model(model_name, download_root="models")
        print(f"✅ Successfully downloaded '{model_name}' model!")
        return True
        
    except Exception as e:
        print(f"❌ Error downloading '{model_name}' model: {e}")
        return False

def main():
    """Download essential Whisper models"""
    print("🚀 Pre-downloading Whisper models for optimal performance...")
    print("This prevents timeouts during your first transcription.")
    
    # List of models to download (starting with most useful ones)
    models_to_download = ["medium", "small", "base"]
    
    for model_name in models_to_download:
        success = download_model(model_name)
        if not success:
            print(f"⚠️  Failed to download {model_name} model, but continuing...")
    
    print("\n🎉 Model pre-download complete!")
    print("You can now run the app with: python app.py")

if __name__ == "__main__":
    main()