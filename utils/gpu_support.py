"""
GPU Support Utilities
Detects and configures GPU for ML model training and inference
"""
import os
import logging

logger = logging.getLogger(__name__)

# Global GPU configuration
USE_GPU = False
DEVICE = 'cpu'
GPU_AVAILABLE = False
CUDA_AVAILABLE = False

def detect_gpu():
    """Detect available GPU frameworks"""
    global USE_GPU, DEVICE, GPU_AVAILABLE, CUDA_AVAILABLE
    
    # Check PyTorch
    try:
        import torch
        CUDA_AVAILABLE = torch.cuda.is_available()
        if CUDA_AVAILABLE:
            DEVICE = 'cuda'
            GPU_AVAILABLE = True
            logger.info(f"[OK] PyTorch GPU detected: {torch.cuda.get_device_name(0)}")
            logger.info(f"  CUDA Version: {torch.version.cuda}")
            logger.info(f"  GPU Memory: {torch.cuda.get_device_properties(0).total_memory / 1e9:.2f} GB")
            return True
    except ImportError:
        pass
    
    # Check TensorFlow
    try:
        import tensorflow as tf
        gpus = tf.config.list_physical_devices('GPU')
        if gpus:
            DEVICE = 'gpu'
            GPU_AVAILABLE = True
            logger.info(f"[OK] TensorFlow GPU detected: {len(gpus)} GPU(s)")
            for i, gpu in enumerate(gpus):
                logger.info(f"  GPU {i}: {gpu.name}")
            return True
    except ImportError:
        pass
    
    # Check CUDA directly
    try:
        import subprocess
        result = subprocess.run(['nvidia-smi'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            logger.info("[OK] NVIDIA GPU detected (nvidia-smi available)")
            logger.info("  Install PyTorch or TensorFlow for GPU acceleration")
            return False  # GPU exists but no framework
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    
    logger.info("ℹ No GPU detected, using CPU")
    return False

def setup_gpu(force_cpu=False):
    """Setup GPU configuration"""
    global USE_GPU, DEVICE, GPU_AVAILABLE
    
    if force_cpu:
        USE_GPU = False
        DEVICE = 'cpu'
        logger.info("Forcing CPU mode")
        return False
    
    # Check environment variable
    use_gpu_env = os.environ.get('USE_GPU', '').lower()
    if use_gpu_env in ['true', '1', 'yes']:
        USE_GPU = True
    elif use_gpu_env in ['false', '0', 'no']:
        USE_GPU = False
        DEVICE = 'cpu'
        return False
    
    # Auto-detect if not specified
    if not hasattr(setup_gpu, '_initialized'):
        GPU_AVAILABLE = detect_gpu()
        USE_GPU = GPU_AVAILABLE
        setup_gpu._initialized = True
    
    return USE_GPU

def get_device():
    """Get the current device (cpu/cuda/gpu)"""
    return DEVICE

def is_gpu_available():
    """Check if GPU is available"""
    return GPU_AVAILABLE and USE_GPU

def get_torch_device():
    """Get PyTorch device"""
    try:
        import torch
        if USE_GPU and torch.cuda.is_available():
            return torch.device('cuda')
        return torch.device('cpu')
    except ImportError:
        return 'cpu'

def get_tf_device():
    """Get TensorFlow device strategy"""
    try:
        import tensorflow as tf
        if USE_GPU and len(tf.config.list_physical_devices('GPU')) > 0:
            return tf.distribute.MirroredStrategy()
        return None
    except ImportError:
        return None

def clear_gpu_cache():
    """Clear GPU memory cache"""
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            logger.debug("GPU cache cleared")
    except ImportError:
        pass

# Initialize on import
setup_gpu()

