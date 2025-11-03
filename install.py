#!/usr/bin/env python3
"""
One-command installation script for WhatsApp Audio Transcription Web App
"""

import os
import sys
import subprocess
import platform
import shutil

def check_python_version():
    """Check if Python version is 3.8 or higher"""
    if sys.version_info < (3, 8):
        print("❌ Error: Python 3.8 or higher is required")
        print(f"Current version: {sys.version}")
        return False
    print(f"✅ Python version: {sys.version}")
    return True

def check_ffmpeg():
    """Check if FFmpeg is installed"""
    if shutil.which('ffmpeg') is None:
        print("❌ Error: FFmpeg is not installed")
        print("\nPlease install FFmpeg:")
        if platform.system() == "Darwin":  # macOS
            print("  brew install ffmpeg")
        elif platform.system() == "Linux":
            print("  sudo apt update && sudo apt install ffmpeg  # Ubuntu/Debian")
            print("  sudo yum install ffmpeg  # CentOS/RHEL")
        elif platform.system() == "Windows":
            print("  Download from: https://ffmpeg.org/download.html")
        return False
    print("✅ FFmpeg is installed")
    return True

def create_virtual_environment():
    """Create virtual environment"""
    print("\n📦 Creating virtual environment...")
    try:
        subprocess.run([sys.executable, "-m", "venv", "venv"], check=True)
        print("✅ Virtual environment created")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error creating virtual environment: {e}")
        return False

def get_pip_command():
    """Get the correct pip command for the platform"""
    if platform.system() == "Windows":
        return os.path.join("venv", "Scripts", "pip")
    else:
        return os.path.join("venv", "bin", "pip")

def install_dependencies():
    """Install Python dependencies"""
    print("\n📚 Installing Python dependencies...")
    pip_cmd = get_pip_command()
    
    try:
        # Upgrade pip first
        subprocess.run([pip_cmd, "install", "--upgrade", "pip"], check=True)
        
        # Install dependencies
        subprocess.run([pip_cmd, "install", "-r", "requirements.txt"], check=True)
        print("✅ Dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error installing dependencies: {e}")
        return False

def create_directories():
    """Create necessary directories"""
    print("\n📁 Creating directories...")
    directories = ["uploads", "models"]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"✅ Created directory: {directory}")

def test_installation():
    """Test if the installation works"""
    print("\n🧪 Testing installation...")
    python_cmd = get_python_command()
    
    try:
        # Test import of key packages
        test_script = """
import flask
import whisper
import ffmpeg
import sqlite3
print("All imports successful!")
"""
        
        result = subprocess.run([python_cmd, "-c", test_script], 
                              capture_output=True, text=True, check=True)
        print("✅ Installation test passed")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Installation test failed: {e}")
        print(f"Error output: {e.stderr}")
        return False

def get_python_command():
    """Get the correct Python command for the platform"""
    if platform.system() == "Windows":
        return os.path.join("venv", "Scripts", "python")
    else:
        return os.path.join("venv", "bin", "python")

def print_next_steps():
    """Print instructions for running the app"""
    python_cmd = get_python_command()
    activate_cmd = get_activate_command()
    
    print("\n🎉 Installation completed successfully!")
    print("\n📋 Next steps:")
    print(f"1. Activate virtual environment:")
    print(f"   {activate_cmd}")
    print(f"2. Run the application:")
    print(f"   {python_cmd} app.py")
    print(f"3. Open your browser to: http://localhost:5000")
    print("\n💡 Tips:")
    print("- First run will download Whisper models (may take a few minutes)")
    print("- Medium model (~1GB) provides best balance of speed and accuracy")
    print("- Ensure you have at least 4GB free RAM for optimal performance")

def get_activate_command():
    """Get the correct activation command for the platform"""
    if platform.system() == "Windows":
        return "venv\\Scripts\\activate"
    else:
        return "source venv/bin/activate"

def main():
    """Main installation function"""
    print("🚀 WhatsApp Audio Transcription Web App - Installation")
    print("=" * 50)
    
    # Check prerequisites
    print("\n🔍 Checking prerequisites...")
    if not check_python_version():
        sys.exit(1)
    
    if not check_ffmpeg():
        sys.exit(1)
    
    # Create virtual environment
    if not create_virtual_environment():
        sys.exit(1)
    
    # Install dependencies
    if not install_dependencies():
        sys.exit(1)
    
    # Create directories
    create_directories()
    
    # Test installation
    if not test_installation():
        print("\n⚠️  Installation completed but test failed")
        print("You may still be able to run the app, but some features might not work")
    
    # Print next steps
    print_next_steps()

if __name__ == "__main__":
    main()