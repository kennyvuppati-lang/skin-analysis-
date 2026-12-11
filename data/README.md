# Dataset Folder

## 📥 Download the Dataset

You need to download the ISIC 2018 Skin Lesion dataset to train the models.

### Download Link:
**https://drive.google.com/file/d/1PzFAhIJZbW_ApsxYNeCHwY2MY1gBRN44/view?usp=share_link**

### File Name:
`hmnist_64_64_RGB.csv`

### File Size:
Approximately 1-2 GB

## 📂 Where to Save

Save the downloaded file **in this folder** (`data/`):

```
Skin-cancer-image-classifier/
├── data/
│   ├── hmnist_64_64_RGB.csv  ← Save here!
│   └── README.md
├── training/
│   ├── quick_retrain.py
│   └── ...
└── ...
```

## ✅ After Downloading

Once you've saved the file here, the training scripts will automatically find it!

Just run:
```bash
cd training
python quick_retrain.py
```

## 🔍 Dataset Information

- **Name:** ISIC 2018 Skin Lesion Classification Dataset
- **Format:** CSV file with flattened 64x64 RGB images
- **Classes:** 7 types of skin lesions
- **Total Samples:** ~10,000 images

### Classes:
0. Actinic Keratoses
1. Basal Cell Carcinoma (malignant)
2. Benign Keratosis
3. Dermatofibroma
4. Melanocytic nevi
5. Vascular Lesions
6. Melanoma (malignant)

## ⚠️ Alternative Location

If you saved the file somewhere else (like Downloads), update the path in the training scripts:

```python
# In training/quick_retrain.py, line 20:
DATA_CSV_PATH = r'C:\Users\YourName\Downloads\hmnist_64_64_RGB.csv'
```

Use the full path to where you saved the file.
