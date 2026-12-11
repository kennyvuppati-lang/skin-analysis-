# 🎯 Complete Model Training Guide

> **Status note (2026-11-27).** The Flask prototype (`GUI/main.py`) and the original classifier files
> (`DenseNetFT.h5`, `VGG16FT.h5`, `model.h5`) have been removed from this repository. Skip any step that
> tells you to edit `GUI/main.py`. The accuracy ranges in this guide are expectations, not measured
> results. Confirm each dataset's licence permits commercial use before training.

## Current Problem

Your models have **poor accuracy**, especially for malignant (cancerous) cases:

| Issue | Current State | Impact |
|-------|---------------|--------|
| Melanoma Detection | 0.01% confidence | ❌ Missing dangerous cancers |
| Basal Cell Carcinoma | 7% accuracy | ❌ Low detection rate |
| Model Bias | 90% predicts "Melanocytic nevi" | ❌ Always predicts benign |
| Overall Accuracy | ~40% | ❌ Not reliable |

## 🚀 Solution: Retrain with Better Approach

I've created **3 training scripts** for you:

### 1. 📊 Dataset Analysis (Run First!)

```bash
cd training
python analyze_dataset.py
```

**What it does:**
- Shows class distribution
- Identifies imbalance issues
- Provides training recommendations
- Creates visualization

**Update the path first:**
```python
DATA_CSV_PATH = 'C:/path/to/hmnist_64_64_RGB.csv'
```

### 2. ⚡ Quick Retrain (Recommended)

```bash
python quick_retrain.py
```

**What it does:**
- Uses modern EfficientNetB0 architecture
- Applies data augmentation
- Handles class imbalance
- Extra weight for malignant classes
- Two-phase training (head → fine-tune)

**Time:** 1-3 hours  
**Expected Accuracy:** 75-85%  
**Melanoma Recall:** 60-75%

### 3. 🔬 Advanced Training (Best Results)

```bash
python improved_model_training.py
```

**What it does:**
- Trains TWO models (EfficientNetB3 + DenseNet121)
- Comprehensive evaluation
- Confusion matrices
- Training history plots
- TensorBoard logging

**Time:** 3-6 hours  
**Expected Accuracy:** 80-90%  
**Melanoma Recall:** 70-85%

## 📋 Step-by-Step Instructions

### Step 1: Get the Dataset

Download from: https://drive.google.com/file/d/1PzFAhIJZbW_ApsxYNeCHwY2MY1gBRN44/view?usp=share_link

Save as: `hmnist_64_64_RGB.csv`

### Step 2: Install Dependencies

```bash
cd training
pip install -r requirements.txt
```

### Step 3: Analyze Your Data

```bash
python analyze_dataset.py
```

Update the path in the script first!

### Step 4: Train the Model

**For quick results:**
```bash
python quick_retrain.py
```

**For best results:**
```bash
python improved_model_training.py
```

### Step 5: Use the New Model

1. The model will be saved to `models/improved_model.h5`

2. Update `GUI/main.py`:
```python
def get_model(method):
    if method not in models_cache:
        if method == 'improved':
            model_path = r'..\models\improved_model.h5'
        elif method == 'dense':
            model_path = r'..\models\DenseNetFT.h5'
        # ... rest of code
```

3. Update frontend dropdown to include "Improved Model"

4. Restart Flask backend

## 🎓 What Makes These Models Better?

### 1. Modern Architecture
- **Old:** Simple CNN with few layers
- **New:** EfficientNet/DenseNet (state-of-the-art)

### 2. Transfer Learning
- **Old:** Trained from scratch
- **New:** Pre-trained on ImageNet, fine-tuned on skin lesions

### 3. Data Augmentation
- **Old:** No augmentation
- **New:** Rotation, flip, zoom, contrast adjustment

### 4. Class Balancing
- **Old:** No balancing
- **New:** Weighted loss with extra penalty for malignant classes

### 5. Two-Phase Training
- **Old:** Single training phase
- **New:** Train head first, then fine-tune entire model

### 6. Better Preprocessing
- **Old:** Incorrect normalization (mean/std)
- **New:** Standard 0-1 normalization (divide by 255)

## 📊 Expected Improvements

| Metric | Before | After | Improvement |
|--------|--------|-------|-------------|
| Overall Accuracy | 40% | 75-85% | +35-45% |
| Melanoma Recall | 0% | 60-75% | +60-75% |
| Basal Cell Carcinoma | 7% | 65-80% | +58-73% |
| Confidence | Low | High | Better |

## 💡 Key Features

### Class Weights
```python
# Automatically computed based on class frequency
# Extra weight for critical classes:
class_weights[1] *= 1.5  # Basal Cell Carcinoma
class_weights[6] *= 2.0  # Melanoma (most dangerous)
```

### Data Augmentation
```python
- Random rotation (±40°)
- Horizontal & vertical flip
- Zoom (±20%)
- Brightness adjustment
- Contrast adjustment
```

### Early Stopping
```python
# Stops training if validation loss doesn't improve
# Prevents overfitting
# Restores best weights
```

### Learning Rate Reduction
```python
# Automatically reduces learning rate when stuck
# Helps find better minima
```

## 🐛 Troubleshooting

### "Out of Memory" Error
```python
# In the script, reduce batch size:
BATCH_SIZE = 16  # or 8
```

### "File not found" Error
```python
# Check your data path:
DATA_CSV_PATH = 'C:/Users/YourName/Downloads/hmnist_64_64_RGB.csv'
# Use forward slashes or double backslashes
```

### Training Too Slow
```python
# Use GPU if available (automatic with TensorFlow)
# Or reduce image size:
IMG_SIZE = 128  # instead of 224
```

### Poor Results on Specific Class
```python
# Increase class weight:
class_weights[6] *= 3.0  # Triple weight for Melanoma
```

## 📈 Monitoring Training

Watch for these signs:

✅ **Good Training:**
- Validation loss decreasing
- Training and validation accuracy both increasing
- Gap between train/val accuracy < 10%

❌ **Overfitting:**
- Training accuracy high, validation low
- Large gap between train/val accuracy
- Solution: More dropout, more augmentation

❌ **Underfitting:**
- Both train and val accuracy low
- Solution: Larger model, more epochs

## 🎯 After Training

### 1. Evaluate Performance
```python
# The script will show:
- Overall accuracy
- Per-class accuracy
- Confusion matrix
- Precision/Recall for each class
```

### 2. Test with Real Images
- Upload various skin lesion images
- Check if predictions make sense
- Compare with baseline model

### 3. Focus on Critical Classes
- **Melanoma** (most dangerous)
- **Basal Cell Carcinoma** (common cancer)
- These MUST have good recall (>70%)

### 4. Deploy if Satisfied
- Copy model to production
- Update Flask backend
- Add model version tracking

## ⚠️ Important Notes

1. **Medical Use:** These models are for EDUCATIONAL purposes only. NOT for actual medical diagnosis.

2. **Validation:** Always validate with medical professionals.

3. **Bias:** Model performance may vary across:
   - Different skin types
   - Image quality
   - Lighting conditions
   - Camera types

4. **Regular Updates:** Retrain periodically with new data.

## 📚 Files Created

```
training/
├── README.md                      # Detailed training guide
├── requirements.txt               # Python dependencies
├── analyze_dataset.py            # Dataset analysis tool
├── quick_retrain.py              # Fast retraining script
└── improved_model_training.py    # Advanced training script
```

## 🤝 Next Steps

1. ✅ Run `analyze_dataset.py` to understand your data
2. ✅ Run `quick_retrain.py` to get improved model
3. ✅ Test the new model with various images
4. ✅ Compare results with baseline
5. ✅ Deploy if results are satisfactory
6. ✅ Consider advanced training for even better results

## 📞 Need Help?

Common issues and solutions are in `training/README.md`

Good luck with training! 🚀
