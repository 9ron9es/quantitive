# ML Models Location and GPU Support

## Model Storage Location

### Models Directory
Models are stored in: **`models/`** directory (in project root)

### Model Files
- `models/crypto_model.pkl` - Crypto trading model
- `models/forex_model.pkl` - Forex trading model  
- `models/stocks_model.pkl` - Stocks trading model

### Model Format
- **Format**: Pickle files (`.pkl`)
- **Structure**: Contains:
  - `model`: Trained River ML model
  - `feature_columns`: List of feature names
  - `timestamp`: When model was trained

### Model Loading
Models are automatically loaded by:
- `scout_backtest.py` - `load_model(asset_type)` function
- `unified_signal_generator.py` - `_load_ml_models()` method

---

## GPU Support

### Current Status
- **Current ML Framework**: River (online learning)
- **GPU Support**: River doesn't natively support GPU
- **Future**: Can add PyTorch/TensorFlow models for GPU acceleration

### Enable GPU

#### Option 1: Command Line
```bash
# Enable GPU (auto-detect)
python run.py all --gpu

# Force CPU
python run.py all --cpu
```

#### Option 2: Environment Variable
```bash
# Windows
set USE_GPU=true
python run.py all

# Linux/Mac
export USE_GPU=true
python run.py all
```

#### Option 3: In Code
```python
from utils.gpu_support import setup_gpu, get_device
setup_gpu()
device = get_device()  # 'cuda', 'gpu', or 'cpu'
```

---

## GPU Detection

The system automatically detects:
1. **PyTorch with CUDA** - Uses `torch.cuda.is_available()`
2. **TensorFlow with GPU** - Uses `tf.config.list_physical_devices('GPU')`
3. **NVIDIA GPU** - Checks `nvidia-smi` command

### Check GPU Status
```python
from utils.gpu_support import is_gpu_available, get_device, detect_gpu

# Detect GPU
detect_gpu()

# Check if GPU is available
if is_gpu_available():
    print(f"GPU enabled: {get_device()}")
else:
    print("Running on CPU")
```

---

## Adding GPU-Accelerated Models

### For PyTorch Models
```python
from utils.gpu_support import get_torch_device
import torch

device = get_torch_device()  # Returns 'cuda' or 'cpu'

# Create model
model = YourPyTorchModel()
model = model.to(device)

# Training/inference
data = data.to(device)
output = model(data)
```

### For TensorFlow Models
```python
from utils.gpu_support import get_tf_device
import tensorflow as tf

strategy = get_tf_device()  # Returns MirroredStrategy or None

if strategy:
    with strategy.scope():
        model = tf.keras.Sequential([...])
else:
    model = tf.keras.Sequential([...])
```

---

## Performance Tips

### Current Models (River)
- **CPU Only**: River models run on CPU
- **Fast Enough**: For online learning, CPU is usually sufficient
- **Batch Processing**: If processing large batches, consider GPU

### Future GPU Models
- **Training**: GPU can speed up training 10-100x
- **Inference**: GPU can speed up inference 5-50x
- **Batch Size**: Larger batches = better GPU utilization

---

## Requirements for GPU

### PyTorch with CUDA
```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

### TensorFlow with GPU
```bash
pip install tensorflow[and-cuda]
```

### Check Installation
```bash
# PyTorch
python -c "import torch; print(torch.cuda.is_available())"

# TensorFlow
python -c "import tensorflow as tf; print(len(tf.config.list_physical_devices('GPU')))"
```

---

## Model Management

### List Models
```bash
dir models  # Windows
ls models   # Linux/Mac
```

### Delete Old Models
```bash
# Delete all models
del models\*.pkl  # Windows
rm models/*.pkl   # Linux/Mac

# Delete specific model
del models\crypto_model.pkl
```

### Model Age
- Models older than 7 days are automatically retrained
- Check timestamp in model file or logs

---

## Troubleshooting

### "No existing model found"
- **Solution**: Train models first by running the trading engine
- Models are created automatically when enough data is available

### "GPU not detected"
- **Check**: `nvidia-smi` command works
- **Install**: PyTorch or TensorFlow with CUDA support
- **Verify**: GPU drivers are installed

### "GPU available but not used"
- **Check**: `USE_GPU=true` environment variable
- **Use**: `--gpu` flag when running
- **Verify**: Model code uses GPU device

---

**Note**: Current River models don't use GPU, but the infrastructure is ready for future PyTorch/TensorFlow models.

