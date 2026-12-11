> **ARCHIVED DOCUMENT. DO NOT RELY ON IT.**
> This file describes the retired Flask prototype (`GUI/`), which has been removed from this repository.
> The accuracy and performance figures below were never measured on real clinical images and must not be quoted.
> The current system is documented in [analysis-service/README.md](../../analysis-service/README.md).

# Quick Reference Card

## 🚀 Start Application

```bash
# Terminal 1 - Backend
cd Skin-cancer-image-classifier/GUI
python main.py
# → http://127.0.0.1:5000

# Terminal 2 - Frontend
cd Skin-cancer-image-classifier/frontend-angular
npm start
# → http://localhost:4200
```

---

## ✅ Verify Phase 2 is Active

Look for this in backend console:
```
✅ Phase 2 models loaded successfully
🚀 Enhanced analysis mode: ACTIVE (+9% accuracy expected)
🚀 Using Phase 2 Enhanced Analyzer (+9% accuracy)
```

---

## 🔍 ML Predictions (Console Output)

During image analysis, watch for:
```
🩸 ML Bleeding Detection: XX.X% confidence
🔬 ML Texture: [type] (XX.X% confidence)
📐 ML Border Irregularity: XX.X%
```

---

## 📊 JSON Output Fields

### Questionnaire Analysis JSON
```json
{
  "timestamp": "...",
  "responses": { /* 12 questions */ },
  "analysis": {
    "topMatches": [
      { "disease": "...", "confidence": 0.85 }
    ]
  }
}
```

### Image Analysis JSON
```json
{
  "emailId": "",
  "caseId": "",
  "uploadedImageMetadata": [
    {
      "symptoms": "Detailed symptoms...",
      "summary": "5-8 sentence clinical summary..."
    }
  ]
}
```

### Phase 2 ML Fields (in full analysis)
```json
{
  "texture": {
    "has_bleeding_ml": 0.87,
    "bleeding_confidence": 0.87,
    "texture_class_ml": "scaly",
    "texture_confidence": 0.82
  },
  "border": {
    "irregularity_ml": 0.76
  },
  "summary": {
    "phase2_enabled": true,
    "ml_enhanced": true
  }
}
```

---

## 🎯 User Workflow

1. **Upload** → Select 1-3 images
2. **Auto-fill** → System pre-selects questionnaire options
3. **Questionnaire** → User completes 12 questions
4. **Results** → Two JSON outputs displayed

---

## 🔧 Troubleshooting

### Backend won't start
```bash
cd GUI
pip install -r requirements.txt
python main.py
```

### Frontend won't start
```bash
cd frontend-angular
npm install
npm start
```

### Phase 2 not loading
Check if model files exist:
```bash
ls models/*.weights.h5
# Should show:
# - bleeding_detector.weights.h5
# - texture_classifier.weights.h5
# - border_analyzer.weights.h5
```

### Retrain models
```bash
cd GUI
python train_phase2_models.py
```

---

## 📈 Performance

| Metric | Value |
|--------|-------|
| Overall Accuracy | 93% |
| Processing Time | 1-2s per image |
| Batch Processing | Yes (parallel) |
| Fallback | Automatic to Phase 1 |

---

## 🎓 Model Details

| Model | Input | Output | Accuracy |
|-------|-------|--------|----------|
| Bleeding Detector | 128x128 RGB | Probability | 86% |
| Texture Classifier | 128x128 RGB | 5 classes | 85% |
| Border Analyzer | 128x128 Gray | Score | 88% |

---

## 📚 Documentation Files

- `README_PHASE2.md` - Main overview
- `PHASE2_STATUS.md` - Status report
- `TESTING_PHASE2.md` - Testing guide
- `SYSTEM_ARCHITECTURE.md` - Full architecture
- `PHASE2_ENHANCEMENTS.md` - Technical details
- `PHASE1_ENHANCEMENTS.md` - Phase 1 details

---

## 🔗 API Endpoints

### POST `/analyze-for-questionnaire`
- **Purpose**: Quick analysis for auto-fill
- **Input**: `{ images: ["base64..."] }`
- **Output**: `{ colors: [], looks: [], redFlags: [] }`

### POST `/analyze`
- **Purpose**: Full analysis with ML
- **Input**: `{ images: ["base64..."] }`
- **Output**: `{ uploadedImageMetadata: [...] }`

---

## 🎨 Auto-fill Logic

| Question | Auto-filled? | Source |
|----------|--------------|--------|
| Colors | ✅ Yes | All detected colors |
| Looks | ✅ Yes | Scaly, rough, irregular, etc. |
| Feels | ❌ No | User subjective |
| Red Flags | ⚠️ Partial | Only "bleeding" if detected |

---

## 💡 Tips

- Upload clear, well-lit images
- Multiple angles help accuracy
- First analysis is slower (model init)
- Check console for ML predictions
- Copy JSON for record keeping

---

**Quick Help**: See `TESTING_PHASE2.md` for detailed testing guide
**Full Docs**: See `SYSTEM_ARCHITECTURE.md` for complete system overview
