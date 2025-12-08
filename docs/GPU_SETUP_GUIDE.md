# GPU Setup Guide

## Quick Start

### Enable GPU
```bash
python run.py all --gpu
```

### Force CPU
```bash
python run.py all --cpu
```

### Check Models and GPU Status
```bash
python check_models.py
```

---

## Model Location

**Models are stored in:** `models/` directory

**Model files:**
- `models/crypto_model.pkl`
- `models/forex_model.pkl`
- `models/stocks_model.pkl`

**To find models:**
```bash
# Windows
dir models

# Linux/Mac
ls models
```

---

## GPU Support

### Current Status
- ✅ GPU detection and configuration added
- ✅ Command-line flags (`--gpu`, `--cpu`)
- ⚠️ Current models (River) don't use GPU (CPU-only framework)
- ✅ Ready for future PyTorch/TensorFlow GPU models

### How It Works

1. **Auto-detection**: Automatically detects PyTorch/TensorFlow with CUDA
2. **Environment variable**: Can set `USE_GPU=true/false`
3. **Command-line**: Use `--gpu` or `--cpu` flags
4. **Logging**: Shows GPU status when starting

### Enable GPU

#### Method 1: Command Line (Recommended)
```bash
python run.py all --gpu
```

#### Method 2: Environment Variable
```bash
# Windows
set USE_GPU=true
python run.py all

# Linux/Mac
export USE_GPU=true
python run.py all
```

#### Method 3: In Code
```python
from utils.gpu_support import setup_gpu
setup_gpu()
```

---

## Install GPU Support

### For PyTorch (Recommended)
```bash
# CUDA 11.8
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118

# CUDA 12.1
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
```

### For TensorFlow
```bash
pip install tensorflow[and-cuda]
```

### Verify Installation
```bash
# PyTorch
python -c "import torch; print('CUDA available:', torch.cuda.is_available())"

# TensorFlow
python -c "import tensorflow as tf; print('GPUs:', len(tf.config.list_physical_devices('GPU')))"
```

---

## What Gets Faster with GPU?

### Current Models (River - CPU Only)
- ❌ **No GPU acceleration** - River is CPU-only
- ✅ **Fast enough** - Online learning is efficient on CPU

### Future GPU Models (PyTorch/TensorFlow)
- ✅ **Training**: 10-100x faster
- ✅ **Inference**: 5-50x faster
- ✅ **Batch Processing**: Much faster for large batches

---

## Usage Examples

### Run with GPU
```bash
python run.py all --gpu
```

Output:
```
🚀 GPU acceleration enabled: cuda
Starting web server...
Starting trading engine...
```

### Run with CPU (force)
```bash
python run.py all --cpu
```

Output:
```
💻 Running on CPU
Starting web server...
```

### Check Status
```bash
python check_models.py
```

---

## Troubleshooting

### "GPU not detected"
1. **Check NVIDIA drivers**: `nvidia-smi` should work
2. **Install PyTorch/TensorFlow**: With CUDA support
3. **Verify CUDA**: `python -c "import torch; print(torch.cuda.is_available())"`

### "Models not found"
- Models are created automatically when training
- Run the trading engine to generate models
- Check `models/` directory exists

### "GPU available but not used"
- Current River models don't support GPU
- Need to implement PyTorch/TensorFlow models
- Infrastructure is ready, just need model code

---

## Files Created

1. **`utils/gpu_support.py`** - GPU detection and configuration
2. **`check_models.py`** - Check models and GPU status
3. **`MODELS_LOCATION.md`** - Detailed model documentation
4. **`GPU_SETUP_GUIDE.md`** - This guide

---

## Next Steps

1. **Check models**: `python check_models.py`
2. **Enable GPU**: `python run.py all --gpu`
3. **Monitor**: Check logs for GPU status
4. **Future**: Implement PyTorch/TensorFlow models for GPU acceleration

---

**Note**: Current River models run on CPU. GPU support is ready for future PyTorch/TensorFlow implementations.

