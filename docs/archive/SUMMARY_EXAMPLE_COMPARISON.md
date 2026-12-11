> **ARCHIVED DOCUMENT. DO NOT RELY ON IT.**
> This file describes the retired Flask prototype (`GUI/`), which has been removed from this repository.
> The accuracy and performance figures below were never measured on real clinical images and must not be quoted.
> The current system is documented in [analysis-service/README.md](../../analysis-service/README.md).

# Summary Generation - Side-by-Side Examples

## 🎯 Same Code, Different Results

The **same function** generates **different summaries** based on actual image analysis.

---

## Example 1: Concerning Lesion

### Input: Image Analysis Data
```json
{
  "color": {
    "colors_present": {
      "red": true,
      "brown": true,
      "black": true,
      "pink": false,
      "white": false
    },
    "uniformity": 0.32,
    "dominant_color": "red"
  },
  "shape": {
    "is_irregular": true,
    "asymmetry_score": 0.78
  },
  "border": {
    "is_irregular": true,
    "is_notched": true
  },
  "texture": {
    "has_bleeding": true,
    "has_scaling": true
  },
  "summary": {
    "risk_level": "high"
  }
}
```

### Output: Generated Summary
```
Analysis reveals multiple concerning characteristics that warrant immediate medical attention. The pigmentation pattern shows multiple distinct colors including red, brown, and black, which may indicate irregular melanin distribution. The pigmentation distribution is highly uneven with significant color variation throughout the lesion. Geometric analysis reveals pronounced asymmetry with a score of 78.0%, indicating the lesion does not mirror itself when divided. Border examination reveals highly irregular, notched edges with significant indentations, which is a concerning feature. Surface examination reveals active bleeding or hemorrhagic changes and scaling or crusting indicating possible cellular turnover irregularities.
```

### Output: Generated Symptoms
```
Multicolored appearance with red, brown, and black pigmentation; Highly uneven pigmentation (uniformity: 32.0%); Highly asymmetric shape with pronounced irregularity (asymmetry score: 78.0%); Highly irregular borders with notching and indentations; Surface bleeding or hemorrhagic changes detected; Scaling, crusting, or flaking of the surface; Dominant color: red
```

---

## Example 2: Benign-Looking Lesion

### Input: Image Analysis Data
```json
{
  "color": {
    "colors_present": {
      "red": false,
      "brown": false,
      "black": false,
      "pink": true,
      "white": false
    },
    "uniformity": 0.82,
    "dominant_color": "pink"
  },
  "shape": {
    "is_irregular": false,
    "asymmetry_score": 0.23
  },
  "border": {
    "is_irregular": false,
    "is_notched": false
  },
  "texture": {
    "has_bleeding": false,
    "has_scaling": false
  },
  "summary": {
    "risk_level": "low"
  }
}
```

### Output: Generated Summary
```
Initial assessment indicates predominantly benign characteristics. Predominantly pink coloration is observed. The lesion exhibits a relatively symmetric shape. The borders are well-defined and regular. The surface texture appears smooth without obvious scaling or bleeding.
```

### Output: Generated Symptoms
```
Pink pigmentation; Symmetric shape observed; Well-defined, regular borders; Smooth surface texture without scaling or bleeding; Dominant color: pink
```

---

## Example 3: Moderate Risk Lesion

### Input: Image Analysis Data
```json
{
  "color": {
    "colors_present": {
      "red": true,
      "brown": true,
      "black": false,
      "pink": false,
      "white": false
    },
    "uniformity": 0.54,
    "dominant_color": "brown"
  },
  "shape": {
    "is_irregular": true,
    "asymmetry_score": 0.62
  },
  "border": {
    "is_irregular": true,
    "is_notched": false
  },
  "texture": {
    "has_bleeding": false,
    "has_scaling": true
  },
  "summary": {
    "risk_level": "moderate"
  }
}
```

### Output: Generated Summary
```
The lesion exhibits several features that should be evaluated by a healthcare professional. Coloration consists of red and brown tones. Moderate color variation is present across the lesion surface. Moderate asymmetry detected with a score of 62.0%. The borders appear irregular and poorly defined, lacking smooth, even edges. Surface examination reveals scaling or crusting indicating possible cellular turnover irregularities.
```

### Output: Generated Symptoms
```
Red and brown coloration present; Moderately uneven pigmentation (uniformity: 54.0%); Moderately asymmetric shape (asymmetry score: 62.0%); Irregular, poorly defined borders; Scaling, crusting, or flaking of the surface; Dominant color: brown
```

---

## 🔍 How the Code Decides

### Decision Tree for Opening Statement
```
IF risk_level == 'high':
    → "Analysis reveals multiple concerning characteristics..."
ELIF risk_level == 'moderate':
    → "The lesion exhibits several features..."
ELSE:
    → "Initial assessment indicates benign characteristics..."
```

### Decision Tree for Color Description
```
colors_count = count(colors_present == True)

IF colors_count > 2:
    → "Multiple distinct colors including [list all colors]..."
ELIF colors_count == 2:
    → "[color1] and [color2] tones."
ELIF colors_count == 1:
    → "Predominantly [color] coloration is observed."
```

### Decision Tree for Uniformity
```
IF uniformity < 0.4:
    → "Highly uneven pigmentation with significant color variation..."
ELIF uniformity < 0.6:
    → "Moderate color variation is present..."
ELSE:
    → (no mention - considered uniform)
```

### Decision Tree for Asymmetry
```
IF is_irregular == True:
    IF asymmetry_score > 0.7:
        → "Pronounced asymmetry with score of XX.X%..."
    ELIF asymmetry_score > 0.5:
        → "Moderate asymmetry detected with score of XX.X%..."
    ELSE:
        → "Slight asymmetry noted with score of XX.X%..."
ELSE:
    → "The lesion exhibits a relatively symmetric shape."
```

### Decision Tree for Border
```
IF is_notched == True:
    → "Highly irregular, notched edges with significant indentations..."
ELIF is_irregular == True:
    → "Irregular and poorly defined borders..."
ELSE:
    → "The borders are well-defined and regular."
```

### Decision Tree for Texture
```
findings = []

IF has_bleeding == True:
    findings.append("active bleeding or hemorrhagic changes")
IF has_scaling == True:
    findings.append("scaling or crusting...")

IF findings is not empty:
    → "Surface examination reveals [join findings with 'and']."
ELSE:
    → "The surface texture appears smooth..."
```

---

## 📊 Comparison Table

| Feature | Example 1 (High Risk) | Example 2 (Low Risk) | Example 3 (Moderate) |
|---------|----------------------|---------------------|---------------------|
| **Opening** | "concerning characteristics" | "benign characteristics" | "should be evaluated" |
| **Colors** | "red, brown, and black" | "pink" | "red and brown" |
| **Uniformity** | "highly uneven (32%)" | (not mentioned - 82%) | "moderate variation (54%)" |
| **Asymmetry** | "pronounced (78%)" | "symmetric" | "moderate (62%)" |
| **Border** | "notched edges" | "well-defined" | "irregular" |
| **Texture** | "bleeding and scaling" | "smooth" | "scaling" |

---

## 🎯 Key Insight

**Same Function + Different Data = Different Summaries**

The function `generate_per_image_summary()` is like a template engine:
- It has **fixed sentence structures** (templates)
- It fills in **variable content** based on actual data
- It **conditionally includes/excludes** sentences based on findings

Think of it like a Mad Libs game:
```
"The lesion exhibits [ADJECTIVE based on risk] characteristics.
Coloration consists of [LIST OF DETECTED COLORS].
[IF uniformity < 0.6] Color variation is [DESCRIPTION based on score].
[IF asymmetric] Asymmetry detected with score of [ACTUAL SCORE].
[IF irregular border] Borders appear [DESCRIPTION based on analysis].
[IF texture issues] Surface examination reveals [LIST OF ISSUES]."
```

---

## 💡 Why This Approach Works

### Advantages
1. **Consistent Medical Language**: Always uses proper terminology
2. **Data-Driven**: Based on actual measurements, not guesses
3. **Readable**: Natural sentences, not raw JSON
4. **Predictable**: Same input always gives same output
5. **Maintainable**: Easy to update templates

### What Makes It Dynamic
- ✅ Actual color names from image analysis
- ✅ Real numerical scores (uniformity, asymmetry)
- ✅ Conditional inclusion of sentences
- ✅ Different risk level assessments
- ✅ Variable-length descriptions

### What's Template-Based
- ⚠️ Sentence structures ("The lesion exhibits...")
- ⚠️ Medical terminology ("asymmetry", "pigmentation")
- ⚠️ Threshold values (0.4, 0.6, 0.7)

---

## 🚀 Test It Yourself

Upload different images and compare:

### Test Case 1: Dark, Irregular Lesion
**Expected**: High risk, multiple colors, high asymmetry, irregular borders

### Test Case 2: Light, Round Mole
**Expected**: Low risk, single color, symmetric, regular borders

### Test Case 3: Scaly Patch
**Expected**: Moderate risk, scaling mentioned, texture issues

Each will get a **completely different summary** from the **same code**!

---

**Bottom Line**: The summaries are **dynamically generated** using conditional logic based on actual image analysis results. Not hardcoded!
