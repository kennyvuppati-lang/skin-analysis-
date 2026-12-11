> **ARCHIVED DOCUMENT. DO NOT RELY ON IT.**
> This file describes the retired Flask prototype (`GUI/`), which has been removed from this repository.
> The accuracy and performance figures below were never measured on real clinical images and must not be quoted.
> The current system is documented in [analysis-service/README.md](../../analysis-service/README.md).

# Testing Phase 2 Deep Learning Models

## 🎯 Quick Test Guide

### System Status
✅ Backend: Running on http://127.0.0.1:5000
✅ Frontend: Running (Angular dev server)
✅ Phase 2 Models: LOADED and ACTIVE

---

## 🧪 How to Test

### 1. Upload Images
1. Open the application in your browser
2. Click "Upload Images" or similar button
3. Select one or more skin lesion images
4. Images will be analyzed with Phase 2 ML models

### 2. Watch Console Output
Open the backend terminal and look for:

```
🩸 ML Bleeding Detection: XX.X% confidence
🔬 ML Texture: [texture_type] (XX.X% confidence)
📐 ML Border Irregularity: XX.X%
```

These lines confirm Phase 2 models are working!

### 3. Check JSON Output
In the result page, look for these new fields in the Image Analysis JSON:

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

## 🔍 What to Look For

### Good Signs ✅
- Console shows "Enhanced analysis mode: ACTIVE"
- ML prediction logs appear during analysis
- JSON includes `phase2_enabled: true`
- Confidence scores are present (0.0 to 1.0)
- Processing completes in ~1-2 seconds

### Warning Signs ⚠️
- Console shows "Falling back to Phase 1"
- No ML prediction logs
- JSON shows `phase2_enabled: false`
- This means models failed to load (but Phase 1 still works)

---

## 📊 Understanding ML Predictions

### Bleeding Detection
- **Score > 0.7**: High confidence bleeding detected
- **Score 0.3-0.7**: Uncertain, check manually
- **Score < 0.3**: Likely no bleeding

### Texture Classification
- **Classes**: smooth, rough, scaly, crusty, blistering
- **Confidence > 0.8**: Very confident
- **Confidence 0.5-0.8**: Moderately confident
- **Confidence < 0.5**: Uncertain

### Border Irregularity
- **Score > 0.8**: Highly irregular (concerning)
- **Score 0.6-0.8**: Moderately irregular
- **Score 0.4-0.6**: Slightly irregular
- **Score < 0.4**: Regular border

---

## 🎨 Test Image Characteristics

### Best Test Cases
1. **High Bleeding**: Red/dark red lesions with visible blood
2. **Scaly Texture**: Flaky, rough surface
3. **Irregular Border**: Jagged, notched edges
4. **Smooth Lesion**: Uniform, regular appearance

### Expected Results
- Bleeding images → High bleeding_confidence
- Scaly images → texture_class_ml: "scaly"
- Irregular borders → High irregularity_ml
- Smooth lesions → Low scores across all metrics

---

## 🐛 Troubleshooting

### Models Not Loading
**Symptom**: Console shows "Phase 2 not available"

**Solutions**:
1. Check if model files exist:
   - `models/bleeding_detector.weights.h5`
   - `models/texture_classifier.weights.h5`
   - `models/border_analyzer.weights.h5`

2. Verify TensorFlow is installed:
   ```bash
   pip install tensorflow
   ```

3. Restart backend:
   ```bash
   cd GUI
   python main.py
   ```

### Slow Processing
**Symptom**: Analysis takes > 3 seconds

**Causes**:
- First prediction is slower (model initialization)
- Large images take longer
- CPU-only inference (no GPU)

**Normal**: 1-2 seconds per image after first prediction

### Low Confidence Scores
**Symptom**: All ML scores are < 0.5

**Causes**:
- Models trained on synthetic data (baseline)
- Real images differ from training data
- Need fine-tuning with real dermatology images

**Solution**: This is expected with baseline models. Fine-tune with real data for better accuracy.

---

## 📈 Performance Comparison

### Test Workflow
1. Upload same image twice (or use multiple similar images)
2. First time: Note Phase 1 results
3. Second time: Compare with Phase 2 ML predictions
4. Check if ML predictions make sense

### Expected Improvements
- More accurate bleeding detection
- Better texture classification
- Improved border irregularity assessment
- Slightly longer processing time (+0.2s)

---

## 🎯 Success Criteria

Phase 2 is working correctly if:
- [x] Backend starts with "Enhanced analysis mode: ACTIVE"
- [x] ML prediction logs appear in console
- [x] JSON includes ML confidence scores
- [x] Processing completes without errors
- [x] Results are reasonable (not random)

---

## 📝 Reporting Issues

If you encounter problems, note:
1. Console error messages
2. Which model failed (bleeding/texture/border)
3. Image characteristics that caused issues
4. JSON output received

---

**Ready to Test!** 🚀

Upload some images and watch the ML models in action. Check the console for real-time predictions!
