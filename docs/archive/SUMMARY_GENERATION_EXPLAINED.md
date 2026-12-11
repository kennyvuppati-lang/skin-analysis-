> **ARCHIVED DOCUMENT. DO NOT RELY ON IT.**
> This file describes the retired Flask prototype (`GUI/`), which has been removed from this repository.
> The accuracy and performance figures below were never measured on real clinical images and must not be quoted.
> The current system is documented in [analysis-service/README.md](../../analysis-service/README.md).

# How Summaries Are Generated - Explained

## 🎯 Summary Generation is 100% Dynamic

The summaries are **NOT hardcoded**. They are dynamically generated based on actual image analysis results using conditional logic.

---

## 📊 The Process

### Step 1: Image Analysis
```python
# Phase 1: Computer Vision Analysis
image_analysis = analyzer.analyze_image(image)

# Returns structured data like:
{
  'color': {
    'colors_present': {'red': True, 'pink': True, 'brown': False},
    'uniformity': 0.45,
    'dominant_color': 'red'
  },
  'shape': {
    'is_irregular': True,
    'asymmetry_score': 0.73
  },
  'border': {
    'is_irregular': True,
    'is_notched': True
  },
  'texture': {
    'has_bleeding': True,
    'has_scaling': True
  },
  'summary': {
    'risk_level': 'high',
    'concerning_features': [...]
  }
}
```

### Step 2: Dynamic Summary Generation
```python
def generate_per_image_summary(analysis):
    """Builds summary sentence by sentence based on actual data"""
    
    summary_sentences = []
    
    # 1. Opening based on ACTUAL risk level
    if risk_level == 'high':
        summary_sentences.append("Analysis reveals multiple concerning characteristics...")
    elif risk_level == 'moderate':
        summary_sentences.append("The lesion exhibits several features...")
    else:
        summary_sentences.append("Initial assessment indicates benign characteristics...")
    
    # 2. Color description based on ACTUAL colors detected
    colors_present = [color for color, present in analysis['color']['colors_present'].items() if present]
    if len(colors_present) > 2:
        summary_sentences.append(f"Multiple colors including {', '.join(colors_present)}...")
    
    # 3. Uniformity based on ACTUAL uniformity score
    uniformity = analysis['color']['uniformity']
    if uniformity < 0.4:
        summary_sentences.append("Highly uneven pigmentation...")
    elif uniformity < 0.6:
        summary_sentences.append("Moderate color variation...")
    
    # 4. Asymmetry based on ACTUAL asymmetry score
    if analysis['shape']['is_irregular']:
        asymmetry = analysis['shape']['asymmetry_score']
        if asymmetry > 0.7:
            summary_sentences.append(f"Pronounced asymmetry with score of {asymmetry:.1%}...")
    
    # 5. Border based on ACTUAL border analysis
    if analysis['border']['is_notched']:
        summary_sentences.append("Highly irregular, notched edges...")
    elif analysis['border']['is_irregular']:
        summary_sentences.append("Irregular and poorly defined borders...")
    
    # 6. Texture based on ACTUAL texture findings
    if analysis['texture']['has_bleeding']:
        summary_sentences.append("Active bleeding detected...")
    if analysis['texture']['has_scaling']:
        summary_sentences.append("Scaling or crusting present...")
    
    return " ".join(summary_sentences)
```

---

## 🔍 Example: How Different Images Get Different Summaries

### Example 1: High-Risk Lesion
**Image Analysis Results:**
```python
{
  'color': {'colors_present': {'red': True, 'brown': True, 'black': True}, 'uniformity': 0.32},
  'shape': {'is_irregular': True, 'asymmetry_score': 0.78},
  'border': {'is_notched': True},
  'texture': {'has_bleeding': True, 'has_scaling': True},
  'summary': {'risk_level': 'high'}
}
```

**Generated Summary:**
> "Analysis reveals multiple concerning characteristics that warrant immediate medical attention. The pigmentation pattern shows multiple distinct colors including red, brown, and black, which may indicate irregular melanin distribution. The pigmentation distribution is highly uneven with significant color variation throughout the lesion. Geometric analysis reveals pronounced asymmetry with a score of 78.0%, indicating the lesion does not mirror itself when divided. Border examination reveals highly irregular, notched edges with significant indentations, which is a concerning feature. Surface examination reveals active bleeding or hemorrhagic changes and scaling or crusting indicating possible cellular turnover irregularities."

### Example 2: Low-Risk Lesion
**Image Analysis Results:**
```python
{
  'color': {'colors_present': {'pink': True}, 'uniformity': 0.82},
  'shape': {'is_irregular': False, 'asymmetry_score': 0.23},
  'border': {'is_notched': False, 'is_irregular': False},
  'texture': {'has_bleeding': False, 'has_scaling': False},
  'summary': {'risk_level': 'low'}
}
```

**Generated Summary:**
> "Initial assessment indicates predominantly benign characteristics. Predominantly pink coloration is observed. The lesion exhibits a relatively symmetric shape. The borders are well-defined and regular. The surface texture appears smooth without obvious scaling or bleeding."

---

## 🎨 Summary Components Breakdown

### 1. Opening Statement (Risk-Based)
```python
if risk_level == 'high':
    "Analysis reveals multiple concerning characteristics..."
elif risk_level == 'moderate':
    "The lesion exhibits several features..."
else:
    "Initial assessment indicates benign characteristics..."
```
**Dynamic**: Changes based on calculated risk level

### 2. Color Description
```python
colors_present = [color for color, present in analysis['color']['colors_present'].items() if present]

if len(colors_present) > 2:
    f"Multiple colors including {', '.join(colors_present)}..."
elif len(colors_present) > 1:
    f"{' and '.join(colors_present)} tones."
else:
    f"Predominantly {colors_present[0]} coloration."
```
**Dynamic**: Lists actual colors detected by K-means clustering

### 3. Uniformity Assessment
```python
uniformity = analysis['color']['uniformity']  # 0.0 to 1.0

if uniformity < 0.4:
    "Highly uneven pigmentation..."
elif uniformity < 0.6:
    "Moderate color variation..."
# else: no mention (uniform)
```
**Dynamic**: Based on actual color variance calculation

### 4. Asymmetry Analysis
```python
asymmetry = analysis['shape']['asymmetry_score']  # 0.0 to 1.0

if asymmetry > 0.7:
    f"Pronounced asymmetry with score of {asymmetry:.1%}..."
elif asymmetry > 0.5:
    f"Moderate asymmetry with score of {asymmetry:.1%}..."
else:
    f"Slight asymmetry with score of {asymmetry:.1%}..."
```
**Dynamic**: Uses actual calculated asymmetry score

### 5. Border Description
```python
if analysis['border']['is_notched']:
    "Highly irregular, notched edges..."
elif analysis['border']['is_irregular']:
    "Irregular and poorly defined borders..."
else:
    "Well-defined and regular borders."
```
**Dynamic**: Based on fractal dimension and contour analysis

### 6. Texture Findings
```python
texture_findings = []

if analysis['texture']['has_bleeding']:
    texture_findings.append("active bleeding...")
if analysis['texture']['has_scaling']:
    texture_findings.append("scaling or crusting...")

if texture_findings:
    f"Surface examination reveals {' and '.join(texture_findings)}."
else:
    "Surface texture appears smooth..."
```
**Dynamic**: Lists only detected texture features

---

## 🧮 How Analysis Values Are Calculated

### Color Detection (K-means Clustering)
```python
# Phase 1: image_analyzer.py
def _detect_colors_enhanced(self, image, mask):
    # Extract lesion pixels
    lesion_pixels = image[mask > 0]
    
    # K-means clustering (3 clusters)
    kmeans = KMeans(n_clusters=3, random_state=42)
    kmeans.fit(lesion_pixels)
    
    # Analyze cluster centers
    for center in kmeans.cluster_centers_:
        # Determine color based on RGB values
        if is_red(center):
            colors['red'] = True
        if is_brown(center):
            colors['brown'] = True
        # etc...
    
    return colors
```

### Uniformity Calculation
```python
def _calculate_uniformity(self, image, mask):
    lesion_pixels = image[mask > 0]
    
    # Calculate standard deviation of colors
    std_dev = np.std(lesion_pixels, axis=0)
    
    # Convert to uniformity score (0-1)
    uniformity = 1.0 - (np.mean(std_dev) / 255.0)
    
    return uniformity
```

### Asymmetry Score
```python
def _calculate_asymmetry(self, mask):
    # Find center of mass
    moments = cv2.moments(mask)
    cx = int(moments['m10'] / moments['m00'])
    cy = int(moments['m01'] / moments['m00'])
    
    # Split vertically and horizontally
    left_half = mask[:, :cx]
    right_half = mask[:, cx:]
    
    # Compare halves
    difference = np.sum(left_half != np.flip(right_half, axis=1))
    total_pixels = np.sum(mask > 0)
    
    asymmetry_score = difference / total_pixels
    
    return asymmetry_score
```

### Border Irregularity (Fractal Dimension)
```python
def _calculate_fractal_dimension(self, contour):
    # Box-counting method
    scales = [2, 4, 8, 16, 32, 64]
    counts = []
    
    for scale in scales:
        # Count boxes containing contour points
        boxes = count_boxes_at_scale(contour, scale)
        counts.append(boxes)
    
    # Calculate fractal dimension
    coeffs = np.polyfit(np.log(scales), np.log(counts), 1)
    fractal_dim = -coeffs[0]
    
    # Higher fractal dimension = more irregular
    return fractal_dim
```

### Bleeding Detection
```python
# Phase 1: Color-based
def _detect_bleeding(self, image, mask):
    lesion_pixels = image[mask > 0]
    
    # Look for dark red/brown pixels
    dark_red_pixels = np.sum((lesion_pixels[:, 0] > 100) & 
                             (lesion_pixels[:, 1] < 50) & 
                             (lesion_pixels[:, 2] < 50))
    
    percentage = dark_red_pixels / len(lesion_pixels)
    
    return percentage > 0.15  # 15% threshold

# Phase 2: CNN-based (if available)
def _detect_bleeding_ml(self, image, mask):
    lesion_region = extract_lesion_region(image, mask)
    lesion_batch = np.expand_dims(lesion_region, axis=0) / 255.0
    
    # CNN prediction
    prediction = self.bleeding_model.predict(lesion_batch)[0][0]
    
    return prediction  # 0.0 to 1.0 confidence
```

---

## 🎯 Key Points

### ✅ What IS Dynamic
- Every sentence in the summary
- All numerical values (scores, percentages)
- Color lists
- Feature descriptions
- Risk level assessment

### ❌ What is NOT Dynamic
- Sentence templates (e.g., "Analysis reveals...")
- Medical terminology (e.g., "asymmetry", "pigmentation")
- Threshold values (e.g., uniformity < 0.4 = "highly uneven")

### 🔄 The Flow
```
Image Upload
    ↓
Computer Vision Analysis (Phase 1)
    ├─ K-means color clustering → colors_present
    ├─ Color variance → uniformity score
    ├─ Contour analysis → asymmetry score
    ├─ Fractal dimension → border irregularity
    └─ Texture analysis → bleeding, scaling
    ↓
Deep Learning Enhancement (Phase 2)
    ├─ CNN bleeding detection → confidence score
    ├─ CNN texture classification → texture class
    └─ CNN border analysis → irregularity score
    ↓
Summary Generation (Conditional Logic)
    ├─ IF risk_level == 'high' → "concerning characteristics"
    ├─ IF colors > 2 → "multiple colors including..."
    ├─ IF uniformity < 0.4 → "highly uneven"
    ├─ IF asymmetry > 0.7 → "pronounced asymmetry"
    ├─ IF has_bleeding → "active bleeding detected"
    └─ Combine all sentences → Final Summary
    ↓
JSON Output
```

---

## 💡 Why This Approach?

### Advantages
1. **Consistent Format**: All summaries follow same structure
2. **Medically Accurate**: Uses proper terminology
3. **Data-Driven**: Based on actual measurements
4. **Readable**: Natural language, not raw numbers
5. **Scalable**: Easy to add new features

### Limitations
1. **Template-Based**: Sentence structures are predefined
2. **Threshold-Dependent**: Uses fixed thresholds (e.g., 0.4, 0.7)
3. **Not True NLP**: Doesn't use language models

---

## 🚀 Future Enhancements

### Possible Improvements
1. **Use GPT/LLM**: Generate truly natural summaries
2. **Context-Aware**: Consider patient history
3. **Comparative**: "Compared to previous images..."
4. **Confidence Levels**: "Likely...", "Possibly...", "Definitely..."
5. **Localization**: Multi-language support

### Example with LLM
```python
def generate_summary_with_llm(analysis):
    prompt = f"""
    Generate a medical summary for a skin lesion with these characteristics:
    - Colors: {analysis['color']['colors_present']}
    - Uniformity: {analysis['color']['uniformity']}
    - Asymmetry: {analysis['shape']['asymmetry_score']}
    - Border: {'irregular' if analysis['border']['is_irregular'] else 'regular'}
    - Bleeding: {analysis['texture']['has_bleeding']}
    - Risk: {analysis['summary']['risk_level']}
    
    Write a 5-8 sentence clinical summary.
    """
    
    summary = call_llm_api(prompt)
    return summary
```

---

## 📝 Summary

**The summaries are dynamically generated using:**
1. ✅ Actual image analysis results (colors, scores, features)
2. ✅ Conditional logic (if/else based on thresholds)
3. ✅ Template sentences with variable content
4. ✅ Real-time calculations from computer vision and ML

**They are NOT:**
- ❌ Hardcoded strings
- ❌ Random text
- ❌ Pre-written for specific images

Every image gets a unique summary based on its actual characteristics!
