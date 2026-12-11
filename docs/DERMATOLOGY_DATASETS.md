# Real Dermatology Image Datasets

## 🎯 Where to Get Real Dermatology Images

---

## 🆓 Free Public Datasets

### 1. **HAM10000 (Highly Recommended)** ⭐⭐⭐⭐⭐
- **Name**: Human Against Machine with 10000 training images
- **Size**: 10,015 dermatoscopic images
- **Labels**: 7 classes of skin lesions
- **Quality**: High-quality, expert-verified
- **License**: CC BY-NC 4.0 (free for research)

**Classes:**
- Melanocytic nevi (nv)
- Melanoma (mel)
- Benign keratosis (bkl)
- Basal cell carcinoma (bcc)
- Actinic keratoses (akiec)
- Vascular lesions (vasc)
- Dermatofibroma (df)

**Download:**
- Kaggle: https://www.kaggle.com/datasets/kmader/skin-cancer-mnist-ham10000
- Harvard Dataverse: https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/DBW86T

**Format:** JPG images with CSV metadata

---

### 2. **ISIC Archive** ⭐⭐⭐⭐⭐
- **Name**: International Skin Imaging Collaboration
- **Size**: 50,000+ images (growing)
- **Labels**: Multiple classifications
- **Quality**: Clinical-grade, expert annotations
- **License**: Various (mostly CC BY-NC)

**What's Included:**
- Dermoscopic images
- Clinical images
- Metadata (age, sex, location)
- Expert diagnoses
- Segmentation masks

**Download:**
- Website: https://www.isic-archive.com/
- API: https://api.isic-archive.com/api/v1
- Kaggle: https://www.kaggle.com/datasets/nodoubttome/skin-cancer9-classesisic

**Challenges:**
- ISIC 2019: 25,331 images, 8 classes
- ISIC 2020: 33,126 images, binary classification

---

### 3. **DermNet** ⭐⭐⭐⭐
- **Name**: DermNet New Zealand
- **Size**: 23,000+ images
- **Labels**: 23 skin conditions
- **Quality**: Clinical photos
- **License**: Educational use

**Classes Include:**
- Acne
- Eczema
- Psoriasis
- Melanoma
- Basal cell carcinoma
- And 18 more conditions

**Download:**
- Kaggle: https://www.kaggle.com/datasets/shubhamgoel27/dermnet
- Website: https://dermnetnz.org/

---

### 4. **PAD-UFES-20** ⭐⭐⭐⭐
- **Name**: Skin Lesion Dataset from Brazil
- **Size**: 2,298 images
- **Labels**: 6 classes
- **Quality**: Clinical smartphone images
- **License**: Open access

**Classes:**
- Basal cell carcinoma
- Squamous cell carcinoma
- Actinic keratosis
- Seborrheic keratosis
- Nevus
- Melanoma

**Download:**
- Mendeley Data: https://data.mendeley.com/datasets/zr7vgbcyr2/1

**Special Feature:** Includes patient clinical data

---

### 5. **BCN20000** ⭐⭐⭐
- **Name**: Barcelona Clinic Dataset
- **Size**: 19,424 images
- **Labels**: 8 classes
- **Quality**: Dermoscopic images
- **License**: Research use

**Download:**
- Website: https://challenge2020.isic-archive.com/

---

### 6. **Fitzpatrick17k** ⭐⭐⭐⭐
- **Name**: Diverse Skin Tone Dataset
- **Size**: 16,577 images
- **Labels**: 114 skin conditions
- **Quality**: Clinical images
- **License**: Research use

**Special Feature:** Includes Fitzpatrick skin type labels (I-VI)

**Download:**
- GitHub: https://github.com/mattgroh/fitzpatrick17k

---

## 💰 Commercial/Licensed Datasets

### 7. **DermQuest**
- **Size**: 40,000+ images
- **Quality**: Professional clinical photos
- **Cost**: Subscription required
- **Website**: https://www.dermquest.com/

### 8. **VisualDx**
- **Size**: 30,000+ images
- **Quality**: Clinical-grade
- **Cost**: Institutional license
- **Website**: https://www.visualdx.com/

---

## 🏥 Academic/Research Sources

### 9. **Partner with Medical Institutions**

**Options:**
1. **Local Dermatology Clinics**
   - Approach local dermatologists
   - Offer collaboration
   - IRB approval required

2. **University Hospitals**
   - Research partnerships
   - Data sharing agreements
   - Ethical approval needed

3. **Telemedicine Platforms**
   - Partner with teledermatology services
   - Access to diverse cases
   - Privacy agreements required

**Requirements:**
- IRB (Institutional Review Board) approval
- Patient consent forms
- HIPAA compliance (US) or GDPR (EU)
- Data anonymization
- Research ethics approval

---

## 📊 Dataset Comparison

| Dataset | Size | Classes | Quality | License | Best For |
|---------|------|---------|---------|---------|----------|
| **HAM10000** | 10K | 7 | ⭐⭐⭐⭐⭐ | Free | General training |
| **ISIC** | 50K+ | 8+ | ⭐⭐⭐⭐⭐ | Free | Large-scale training |
| **DermNet** | 23K | 23 | ⭐⭐⭐⭐ | Free | Diverse conditions |
| **PAD-UFES-20** | 2.3K | 6 | ⭐⭐⭐⭐ | Free | Smartphone images |
| **Fitzpatrick17k** | 16K | 114 | ⭐⭐⭐⭐ | Free | Skin tone diversity |

---

> **Licence note (2026-11-27).** Several public dermatology datasets restrict commercial use. Have the
> licence of every dataset reviewed before it is used to train a model for a commercial product. The
> accuracy ranges in this document are expectations, not measured results.

## 🚀 Quick Start Guide

### Step 1: Download HAM10000 (Easiest)

```bash
# Option 1: Kaggle (requires Kaggle account)
kaggle datasets download -d kmader/skin-cancer-mnist-ham10000

# Option 2: Direct download from Harvard Dataverse
# Visit: https://dataverse.harvard.edu/dataset.xhtml?persistentId=doi:10.7910/DVN/DBW86T
```

### Step 2: Extract and Organize

```bash
# Extract files
unzip skin-cancer-mnist-ham10000.zip -d data/ham10000/

# Structure:
data/
  ham10000/
    HAM10000_images_part_1/
    HAM10000_images_part_2/
    HAM10000_metadata.csv
```

### Step 3: Load and Explore

```python
import pandas as pd
import cv2
import os

# Load metadata
metadata = pd.read_csv('data/ham10000/HAM10000_metadata.csv')

print(f"Total images: {len(metadata)}")
print(f"Classes: {metadata['dx'].unique()}")
print(f"Class distribution:\n{metadata['dx'].value_counts()}")

# Load sample image
image_id = metadata.iloc[0]['image_id']
image_path = f'data/ham10000/HAM10000_images_part_1/{image_id}.jpg'
image = cv2.imread(image_path)
```

---

## 🔧 Data Preparation

### Preprocessing Steps

```python
import cv2
import numpy as np
from sklearn.model_selection import train_test_split

def preprocess_image(image_path, target_size=(224, 224)):
    """Preprocess dermatology image"""
    # Read image
    img = cv2.imread(image_path)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    
    # Resize
    img = cv2.resize(img, target_size)
    
    # Normalize
    img = img / 255.0
    
    return img

# Split data
train_df, test_df = train_test_split(
    metadata, 
    test_size=0.2, 
    stratify=metadata['dx'],
    random_state=42
)

train_df, val_df = train_test_split(
    train_df,
    test_size=0.15,
    stratify=train_df['dx'],
    random_state=42
)

print(f"Train: {len(train_df)}")
print(f"Validation: {len(val_df)}")
print(f"Test: {len(test_df)}")
```

---

## 📋 Legal & Ethical Considerations

### ✅ What You CAN Do
- Use for research and education
- Train ML models
- Publish academic papers
- Share results (with proper attribution)

### ❌ What You CANNOT Do
- Commercial use without license
- Redistribute without permission
- Claim ownership of data
- Use for clinical diagnosis without validation

### 📝 Requirements
1. **Attribution**: Cite the dataset
2. **License Compliance**: Follow CC BY-NC terms
3. **Privacy**: Don't attempt to identify patients
4. **Ethics**: Use responsibly

---

## 🎓 Citation Examples

### HAM10000
```
Tschandl, P., Rosendahl, C. & Kittler, H. The HAM10000 dataset, 
a large collection of multi-source dermatoscopic images of common 
pigmented skin lesions. Sci. Data 5, 180161 (2018).
```

### ISIC
```
International Skin Imaging Collaboration. ISIC Archive. 
Available at: https://www.isic-archive.com/
```

---

## 🚀 Next Steps After Getting Data

### 1. Data Exploration
- Analyze class distribution
- Check image quality
- Identify imbalances
- Visualize samples

### 2. Data Augmentation
- Rotation
- Flipping
- Color jittering
- Cropping
- Brightness/contrast adjustment

### 3. Model Retraining
- Use transfer learning
- Fine-tune on real data
- Cross-validation
- Hyperparameter tuning

### 4. Validation
- Test on held-out set
- Calculate metrics
- Compare with baseline
- Error analysis

---

## 💡 Recommended Approach

### For Your Project

**Start with HAM10000:**
1. ✅ Free and accessible
2. ✅ Well-documented
3. ✅ Good size (10K images)
4. ✅ Expert-verified labels
5. ✅ Widely used (can compare results)

**Then expand to ISIC:**
1. ✅ Larger dataset (50K+)
2. ✅ More diverse
3. ✅ Regular updates
4. ✅ Competition benchmarks

**Finally, add diversity:**
1. ✅ Fitzpatrick17k (skin tones)
2. ✅ PAD-UFES-20 (smartphone images)
3. ✅ DermNet (more conditions)

---

## 📊 Expected Results with Real Data

### Current (Synthetic Training)
- Accuracy: 60-70% (estimated)
- Reliability: Unknown
- Clinical use: Not ready

### After HAM10000 Training
- Accuracy: 75-85% (expected)
- Reliability: Validated
- Clinical use: Screening tool

### After ISIC Training
- Accuracy: 85-93% (expected)
- Reliability: High
- Clinical use: Decision support

---

## 🔗 Quick Links

**Download Now:**
- HAM10000 Kaggle: https://www.kaggle.com/datasets/kmader/skin-cancer-mnist-ham10000
- ISIC Archive: https://www.isic-archive.com/
- DermNet: https://www.kaggle.com/datasets/shubhamgoel27/dermnet

**Documentation:**
- HAM10000 Paper: https://www.nature.com/articles/sdata2018161
- ISIC Challenge: https://challenge.isic-archive.com/

**Tools:**
- Kaggle API: https://github.com/Kaggle/kaggle-api
- ISIC API: https://api.isic-archive.com/api/v1

---

## 📝 Summary

**Best Starting Point:** HAM10000 dataset
- 10,015 images
- 7 skin lesion classes
- Free download from Kaggle
- Expert-verified labels
- Perfect for retraining your Phase 2 models

**Download command:**
```bash
kaggle datasets download -d kmader/skin-cancer-mnist-ham10000
```

This will give you real dermatology images to properly train and validate your models!
