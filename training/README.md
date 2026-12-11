# Model Training Guide

> **Status note (2026-11-27).** The Flask prototype (`GUI/main.py`) and the original classifier files
> (`DenseNetFT.h5`, `VGG16FT.h5`, `model.h5`) have been removed from this repository. Skip any step that
> tells you to edit `GUI/main.py`. The accuracy ranges in this guide are expectations, not measured
> results. Confirm each dataset's licence permits commercial use before training.

This directory contains scripts to retrain and improve the skin cancer classification models.

## 🎯 Why Retrain?

The current models have issues:
- **Low accuracy** on malignant cases (Melanoma, Basal Cell Carcinoma)
- **Class imbalance** - biased toward common benign cases
- **Old architecture** - using outdated model designs
- **Poor preprocessing** - incorrect normalization

## 📋 Prerequisites

### 1. Get the Dataset

Download the ISIC 2018 dataset from:
https://drive.google.com/file/d/1PzFAhIJZbW_ApsxYNeCHwY2MY1gBRN44/view?usp=share_link

The file should be named: `hmnist_64_64_RGB.csv`

### 2. Install Dependencies

```bash
cd training
pip install -r requirements.txt
```

## 🚀 Quick Start (Recommended)

### Option 1: Quick Retrain Script

This is the **fastest way** to get a better model:

1. **Edit the script** and update the data path:
   ```python
   # In quick_retrain.py, line 18:
   DATA_CSV_PATH = 'C:/path/to/your/hmnist_64_64_RGB.csv'
   ```

2. **Run the training**:
   ```bash
   python quick_retrain.py
   ```

3. **Wait** (this will take 1-3 hours depending on your hardware)

4. **Use the new model** - it will be saved to `../models/improved_model.h5`

### What This Script Does:

✅ Uses **EfficientNetB0** (modern, accurate architecture)  
✅ Applies **data augmentation** (rotation, flip, zoom, contrast)  
✅ Uses **class weights** to handle imbalance  
✅ **Extra penalty** for misclassifying malignant cancers  
✅ **Two-phase training**: train head first, then fine-tune  
✅ **Early stopping** to prevent overfitting  

### Expected Results:

- **Overall accuracy**: 75-85% (vs current ~40%)
- **Melanoma recall**: 60-75% (vs current ~0%)
- **Basal Cell Carcinoma recall**: 65-80% (vs current ~7%)

## 🔬 Advanced Training (For Best Results)

### Option 2: Comprehensive Training Script

For the **best possible accuracy**, use the advanced script:

```bash
python improved_model_training.py
```

This trains **two models** (EfficientNetB3 and DenseNet121) and provides:
- Detailed evaluation metrics
- Confusion matrices
- Training history plots
- TensorBoard logs
- Per-class performance analysis

**Note**: This takes longer (3-6 hours) but gives better results.

## 📊 Understanding the Output

After training, you'll see:

```
Per-class Performance:
  Actinic Keratoses        : 0.7234 (145/200)
  Basal Cell Carcinoma     : 0.7891 (158/200)  ← CRITICAL
  Benign Keratosis         : 0.8123 (162/200)
  Dermatofibroma           : 0.6789 (135/200)
  Melanocytic nevi         : 0.8456 (169/200)
  Vascular Lesions         : 0.7012 (140/200)
  Melanoma                 : 0.7234 (144/200)  ← CRITICAL
```

**Focus on the CRITICAL classes** - these are the malignant cancers where accuracy matters most.

## 🔧 Using Your New Model

### Update Flask Backend

1. Copy your new model to the models directory:
   ```bash
   cp ../models/improved_model.h5 ../models/improved_model.h5
   ```

2. Update `GUI/main.py` to use the new model:
   ```python
   # In get_model() function, add:
   elif method == 'improved':
       model_path = r'..\models\improved_model.h5'
   ```

3. Update the frontend dropdown to include "Improved Model"

## 💡 Tips for Better Results

### 1. More Data
- The model will improve with more training data
- Consider data augmentation if you have limited data

### 2. Class Balancing
- The script already handles this with class weights
- You can adjust weights in the script for critical classes

### 3. Hyperparameter Tuning
- Try different learning rates (0.0001 to 0.00001)
- Adjust batch size (16, 32, 64)
- Change dropout rates (0.3 to 0.5)

### 4. Ensemble Models
- Train multiple models and average their predictions
- This often gives 2-5% accuracy boost

## 🐛 Troubleshooting

### Out of Memory Error
```python
# Reduce batch size in the script:
BATCH_SIZE = 16  # or even 8
```

### Training Too Slow
```python
# Use smaller model:
from keras.applications import MobileNetV2
# Replace EfficientNetB0 with MobileNetV2
```

### Poor Accuracy on Specific Class
```python
# Increase class weight:
class_weights[6] *= 3.0  # Triple weight for Melanoma
```

## 📈 Monitoring Training

### Using TensorBoard (Advanced Script Only)

```bash
tensorboard --logdir=../logs
```

Then open http://localhost:6006 in your browser to see:
- Training/validation loss curves
- Accuracy over time
- Learning rate changes

## ⚠️ Important Notes

1. **Medical Disclaimer**: These models are for educational purposes only. They should NOT be used for actual medical diagnosis.

2. **Validation**: Always validate model predictions with medical professionals.

3. **Bias**: Be aware that model performance may vary across different skin types and image qualities.

4. **Updates**: Regularly retrain models with new data to maintain accuracy.

## 📚 Next Steps

After training:

1. ✅ Evaluate on test set
2. ✅ Check per-class accuracy (especially malignant classes)
3. ✅ Test with real images
4. ✅ Compare with baseline model
5. ✅ Deploy if results are satisfactory

## 🤝 Need Help?

If you encounter issues:
1. Check the error message carefully
2. Verify your data path is correct
3. Ensure you have enough disk space (5-10 GB)
4. Check GPU memory if using GPU
5. Try the quick_retrain.py script first (simpler)

## 📝 Model Comparison

| Model | Accuracy | Melanoma Recall | Training Time |
|-------|----------|-----------------|---------------|
| Current Baseline | ~40% | ~0% | N/A |
| Quick Retrain | 75-85% | 60-75% | 1-3 hours |
| Advanced Training | 80-90% | 70-85% | 3-6 hours |

Choose based on your time and accuracy requirements!
