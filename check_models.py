#!/usr/bin/env python3
"""
Quick script to check model files and GPU status
"""
import os
from pathlib import Path

def check_models():
    """Check for existing model files"""
    models_dir = Path('models')
    
    print("=" * 60)
    print("ML Models Status")
    print("=" * 60)
    
    if not models_dir.exists():
        print(f"❌ Models directory not found: {models_dir}")
        print(f"   Creating directory...")
        models_dir.mkdir(exist_ok=True)
        print(f"   ✓ Created {models_dir}")
    else:
        print(f"✓ Models directory exists: {models_dir}")
    
    print("\nModel Files:")
    model_files = {
        'crypto': models_dir / 'crypto_model.pkl',
        'forex': models_dir / 'forex_model.pkl',
        'stocks': models_dir / 'stocks_model.pkl'
    }
    
    for asset_type, model_path in model_files.items():
        if model_path.exists():
            size = model_path.stat().st_size / 1024  # KB
            mtime = os.path.getmtime(model_path)
            from datetime import datetime
            mod_time = datetime.fromtimestamp(mtime).strftime('%Y-%m-%d %H:%M:%S')
            print(f"  ✓ {asset_type}: {model_path.name} ({size:.1f} KB, modified: {mod_time})")
        else:
            print(f"  ✗ {asset_type}: {model_path.name} (not found)")
    
    print("\n" + "=" * 60)
    print("GPU Status")
    print("=" * 60)
    
    try:
        from utils.gpu_support import detect_gpu, is_gpu_available, get_device, setup_gpu
        setup_gpu()
        detect_gpu()
        
        if is_gpu_available():
            print(f"✓ GPU Available: {get_device()}")
        else:
            print("ℹ GPU not available or disabled")
            print("  Install PyTorch or TensorFlow with CUDA for GPU support")
    except Exception as e:
        print(f"⚠ Could not check GPU: {e}")
    
    print("\n" + "=" * 60)
    print("To enable GPU:")
    print("  python run.py all --gpu")
    print("=" * 60)

if __name__ == '__main__':
    check_models()

