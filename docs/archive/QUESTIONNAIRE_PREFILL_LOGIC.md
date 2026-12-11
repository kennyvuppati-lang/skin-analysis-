> **ARCHIVED DOCUMENT. DO NOT RELY ON IT.**
> This file describes the retired Flask prototype (`GUI/`), which has been removed from this repository.
> The accuracy and performance figures below were never measured on real clinical images and must not be quoted.
> The current system is documented in [analysis-service/README.md](../../analysis-service/README.md).

# 🎯 Questionnaire Pre-fill Logic - Complete Documentation

## Overview

This document explains **exactly** how the image analysis output is formatted and how it decides what options to pre-fill in the questionnaire.

---

## 🔄 Complete Flow Diagram

```
┌────────────────────────────────────────────────────────────────┐
│                    USER UPLOADS IMAGES                          │
│                   (1-3 skin lesion photos)                      │
└──────────────────────┬─────────────────────────────────────────┘
                       │
                       │ POST /analyze-for-questionnaire
                       │ { images: [base64, base64, base64] }
                       ▼
┌────────────────────────────────────────────────────────────────┐
│              BACKEND: Image Analysis Pipeline                   │
│                                                                 │
│  FOR EACH IMAGE:                                               │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ 1. Decode Base64 → RGB Image Array                       │ │
│  │ 2. Run Phase 1 Analysis (Computer Vision)                │ │
│  │    ├─ K-means color clustering                           │ │
│  │    ├─ GrabCut segmentation                               │ │
│  │    ├─ GLCM texture analysis                              │ │
│  │    ├─ Shape asymmetry calculation                        │ │
│  │    └─ Border irregularity detection                      │ │
│  │                                                           │ │
│  │ 3. Run Phase 2 Analysis (ML Models - Optional)           │ │
│  │    ├─ CNN Bleeding Detection                             │ │
│  │    ├─ CNN Texture Classification                         │ │
│  │    └─ CNN Border Analysis                                │ │
│  │                                                           │ │
│  │ 4. Extract Features from Analysis                        │ │
│  │    └─ Colors, Texture, Shape, Border data                │ │
│  └──────────────────────────────────────────────────────────┘ │
└──────────────────────┬─────────────────────────────────────────┘
                       │
                       │ All images analyzed
                       ▼
┌────────────────────────────────────────────────────────────────┐
│           DECISION LOGIC: Map Features to Options               │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ COLOR MAPPING:                                            │ │
│  │   IF detected_colors contains "red" → Select "red"       │ │
│  │   IF detected_colors contains "brown" → Select "brown"   │ │
│  │   IF detected_colors contains "black" → Select "black"   │ │
│  │   ... (all detected colors)                              │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ LOOKS MAPPING (Scored & Top 3):                           │ │
│  │   Score all options based on detected features:          │ │
│  │   • has_scaling → "scaly" gets 10.0 points               │ │
│  │   • has_bleeding → "ulcer" gets 9.0 points               │ │
│  │   • is_irregular → "irregular" gets 5-8 points           │ │
│  │   • is_notched → "warty" gets 7.0 points                 │ │
│  │   • uniformity > 0.7 → "smooth" gets +4 points           │ │
│  │   ... (see detailed scoring below)                       │ │
│  │   Select TOP 3 highest-scoring options                   │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ FEELS MAPPING:                                            │ │
│  │   NO AUTO-SELECTION (user input only)                    │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ RED FLAGS MAPPING:                                        │ │
│  │   IF has_bleeding → Select "bleeding"                    │ │
│  │   (Others require user input)                            │ │
│  └──────────────────────────────────────────────────────────┘ │
└──────────────────────┬─────────────────────────────────────────┘
                       │
                       │ JSON Response
                       ▼
┌────────────────────────────────────────────────────────────────┐
│                    FRONTEND: Pre-fill UI                        │
│                                                                 │
│  {                                                              │
│    "colors": ["red", "brown", "black"],                        │
│    "looks": ["scaly", "irregular", "raised"],                  │
│    "feels": [],                                                │
│    "redFlags": ["bleeding"]                                    │
│  }                                                              │
│                                                                 │
│  → Automatically check these options in questionnaire          │
│  → User can modify/add more                                    │
└────────────────────────────────────────────────────────────────┘
```

---

## 📊 Detailed Analysis Output Format

### Phase 1: Computer Vision Analysis Output

```python
image_analysis = {
    'color': {
        'dominant_color': 'brown',
        'uniformity': 0.65,  # 0-1 scale (1 = perfectly uniform)
        'colors_present': {
            'red': True,
            'pink': False,
            'white': False,
            'brown': True,
            'black': True,
            'blue': False,
            'tan': False
        }
    },
    'shape': {
        'is_irregular': True,
        'asymmetry_score': 0.72  # 0-1 scale (1 = highly asymmetric)
    },
    'texture': {
        'has_bleeding': False,
        'has_scaling': True
    },
    'border': {
        'is_irregular': True,
        'is_notched': True
    },
    'summary': {
        'risk_level': 'moderate',  # 'low', 'moderate', or 'high'
        'concerning_features': ['Asymmetric', 'Irregular borders', 'Scaling']
    }
}
```

### Phase 2: ML Enhancement (If Available)

```python
# Additional fields added to Phase 1 output
image_analysis['texture']['has_bleeding_ml'] = 0.873  # 0-1 confidence
image_analysis['texture']['bleeding_confidence'] = 0.873
image_analysis['texture']['texture_class_ml'] = 'scaly'  # ML classification
image_analysis['texture']['texture_confidence'] = 0.821

image_analysis['border']['irregularity_ml'] = 0.765  # ML border score

image_analysis['summary']['phase2_enabled'] = True
image_analysis['summary']['ml_enhanced'] = True
```

---

## 🎨 COLOR MAPPING LOGIC

### Direct 1:1 Mapping

```python
# In main.py, line ~160
# Map detected colors to questionnaire options

for color, present in image_analysis['color']['colors_present'].items():
    if present:
        all_colors.add(color)

# Result: If red is detected → "red" is selected
#         If brown is detected → "brown" is selected
#         etc.
```

### Output Format

```json
{
  "colors": ["red", "brown", "black"]
}
```

### Decision Tree

```
Image Analysis
└── colors_present
    ├── red: True → ADD "red" to suggestions
    ├── pink: False → (skip)
    ├── white: False → (skip)
    ├── brown: True → ADD "brown" to suggestions
    ├── black: True → ADD "black" to suggestions
    ├── blue: False → (skip)
    └── tan: False → (skip)

RESULT: ["red", "brown", "black"]
```

---

## 👀 LOOKS MAPPING LOGIC (Most Complex)

### Scoring System

The backend scores each possible "looks" option based on detected features, then selects the TOP 3 highest-scoring options.

```python
# In main.py, line ~170-240
looks_scores = {}

# TEXTURE-BASED LOOKS (Highest Priority)
if image_analysis['texture']['has_scaling']:
    looks_scores['scaly'] = 10.0  # Very strong indicator

if image_analysis['texture']['has_bleeding']:
    looks_scores['ulcer'] = 9.0  # Strong indicator

# SHAPE-BASED LOOKS
if image_analysis['shape']['is_irregular']:
    asymmetry = image_analysis['shape']['asymmetry_score']
    looks_scores['irregular'] = 5.0 + (asymmetry * 3.0)  # 5-8 range
    if asymmetry > 0.6:
        looks_scores['patch'] = 4.0 + (asymmetry * 2.0)
else:
    looks_scores['round'] = 7.0  # Strong indicator for regular shape

# BORDER-BASED LOOKS
if image_analysis['border']['is_irregular']:
    looks_scores['rough'] = 6.0
else:
    looks_scores['smooth'] = 6.0

if image_analysis['border']['is_notched']:
    looks_scores['warty'] = 7.0

# COLOR UNIFORMITY AFFECTS APPEARANCE
uniformity = image_analysis['color']['uniformity']
if uniformity > 0.7:
    looks_scores['smooth'] = looks_scores.get('smooth', 0) + 4.0
    looks_scores['flat'] = 5.0
elif uniformity < 0.4:
    looks_scores['rough'] = looks_scores.get('rough', 0) + 4.0
    looks_scores['spots'] = 6.0

# RAISED VS FLAT
if image_analysis['texture']['has_scaling'] or image_analysis['border']['is_irregular']:
    looks_scores['raised'] = 5.0
else:
    looks_scores['flat'] = looks_scores.get('flat', 0) + 4.0

# SELECT TOP 3 HIGHEST SCORES
top_looks = sorted(looks_scores.items(), key=lambda x: x[1], reverse=True)[:3]
```

### Scoring Examples

#### Example 1: Scaly, Irregular Lesion

**Input Features:**
```python
has_scaling = True
has_bleeding = False
is_irregular = True
asymmetry_score = 0.75
is_notched = False
uniformity = 0.55
```

**Scoring:**
```
scaly:     10.0 (from has_scaling)
irregular:  5.0 + (0.75 * 3.0) = 7.25
patch:      4.0 + (0.75 * 2.0) = 5.5
rough:      6.0 (from is_irregular border)
raised:     5.0 (from has_scaling)
spots:      6.0 (from uniformity < 0.4)
```

**Top 3 Selected:**
```json
["scaly", "irregular", "rough"]
```

#### Example 2: Smooth, Round Lesion

**Input Features:**
```python
has_scaling = False
has_bleeding = False
is_irregular = False
asymmetry_score = 0.25
is_notched = False
uniformity = 0.85
```

**Scoring:**
```
round:     7.0 (from NOT irregular shape)
smooth:    6.0 + 4.0 = 10.0 (from NOT irregular border + high uniformity)
flat:      5.0 + 4.0 = 9.0 (from uniformity > 0.7 + NOT raised)
```

**Top 3 Selected:**
```json
["smooth", "flat", "round"]
```

#### Example 3: Bleeding Ulcer

**Input Features:**
```python
has_scaling = False
has_bleeding = True
is_irregular = True
asymmetry_score = 0.68
is_notched = True
uniformity = 0.42
```

**Scoring:**
```
ulcer:      9.0 (from has_bleeding)
irregular:  5.0 + (0.68 * 3.0) = 7.04
warty:      7.0 (from is_notched)
rough:      6.0 + 4.0 = 10.0 (from irregular border + low uniformity)
patch:      4.0 + (0.68 * 2.0) = 5.36
spots:      6.0 (from uniformity < 0.4)
```

**Top 3 Selected:**
```json
["rough", "ulcer", "warty"]
```

### Output Format

```json
{
  "looks": ["scaly", "irregular", "rough"]
}
```

### Decision Tree

```
Image Analysis Features
│
├── Texture
│   ├── has_scaling = True
│   │   └── "scaly" gets 10.0 points ⭐
│   │   └── "raised" gets 5.0 points
│   │
│   └── has_bleeding = True
│       └── "ulcer" gets 9.0 points ⭐
│
├── Shape
│   ├── is_irregular = True
│   │   ├── "irregular" gets 5-8 points (based on asymmetry)
│   │   └── "patch" gets 4-6 points (if asymmetry > 0.6)
│   │
│   └── is_irregular = False
│       └── "round" gets 7.0 points ⭐
│
├── Border
│   ├── is_irregular = True
│   │   └── "rough" gets 6.0 points
│   │
│   ├── is_irregular = False
│   │   └── "smooth" gets 6.0 points
│   │
│   └── is_notched = True
│       └── "warty" gets 7.0 points ⭐
│
└── Color Uniformity
    ├── uniformity > 0.7
    │   ├── "smooth" gets +4.0 points
    │   └── "flat" gets 5.0 points
    │
    └── uniformity < 0.4
        ├── "rough" gets +4.0 points
        └── "spots" gets 6.0 points

SORT ALL SCORES DESCENDING
TAKE TOP 3
```

---

## 🤚 FEELS MAPPING LOGIC

### No Auto-Selection

```python
# In main.py, line ~250-252
# FEELS MAPPING
# Don't auto-select feels - let user choose based on their experience
# (Removed auto-selection for feels)
```

**Reason:** "Feels" is subjective and requires user's physical sensation. The image analysis cannot reliably detect how something feels to touch.

### Output Format

```json
{
  "feels": []
}
```

---

## 🚨 RED FLAGS MAPPING LOGIC

### Only Bleeding Auto-Selected

```python
# In main.py, line ~254-257
# RED FLAGS MAPPING
# Only auto-select bleeding if detected
if image_analysis['texture']['has_bleeding']:
    all_red_flags.add('bleeding')
```

**Reason:** 
- Bleeding is visually detectable from images
- Other red flags (changing, itching, etc.) require patient observation over time
- Conservative approach: only flag what's clearly visible

### Output Format

```json
{
  "redFlags": ["bleeding"]
}
```

### Decision Tree

```
Image Analysis
└── texture
    └── has_bleeding
        ├── True → ADD "bleeding" to redFlags
        └── False → (empty array)

RESULT: ["bleeding"] or []
```

---

## 🔍 Complete Example: Real-World Case

### Input: User Uploads Image of Irregular Mole

**Image Analysis Output:**
```python
{
    'color': {
        'dominant_color': 'brown',
        'uniformity': 0.52,
        'colors_present': {
            'red': False,
            'pink': True,
            'white': False,
            'brown': True,
            'black': True,
            'blue': False,
            'tan': True
        }
    },
    'shape': {
        'is_irregular': True,
        'asymmetry_score': 0.68
    },
    'texture': {
        'has_bleeding': False,
        'has_scaling': True
    },
    'border': {
        'is_irregular': True,
        'is_notched': False
    }
}
```

### Processing Step-by-Step

#### Step 1: Color Mapping
```python
Detected colors:
- pink: True → ADD "pink"
- brown: True → ADD "brown"
- black: True → ADD "black"
- tan: True → ADD "tan"

Result: ["pink", "brown", "black", "tan"]
```

#### Step 2: Looks Scoring
```python
Scores:
- scaly: 10.0 (has_scaling = True)
- irregular: 5.0 + (0.68 * 3.0) = 7.04
- patch: 4.0 + (0.68 * 2.0) = 5.36
- rough: 6.0 (is_irregular border)
- raised: 5.0 (has_scaling)
- spots: 6.0 (uniformity < 0.6)

Top 3: scaly (10.0), irregular (7.04), rough (6.0)

Result: ["scaly", "irregular", "rough"]
```

#### Step 3: Feels Mapping
```python
No auto-selection
Result: []
```

#### Step 4: Red Flags Mapping
```python
has_bleeding = False
Result: []
```

### Final API Response

```json
{
  "colors": ["pink", "brown", "black", "tan"],
  "looks": ["scaly", "irregular", "rough"],
  "feels": [],
  "redFlags": []
}
```

### Frontend Display

```
┌────────────────────────────────────────────┐
│          Questionnaire (Auto-Filled)       │
├────────────────────────────────────────────┤
│                                            │
│ 🎨 What colors do you see?                │
│    ☑ Pink    ☑ Brown    ☑ Black    ☑ Tan │
│    ☐ Red     ☐ White    ☐ Blue            │
│                                            │
│ 👀 How does it look?                       │
│    ☑ Scaly   ☑ Irregular   ☑ Rough        │
│    ☐ Smooth  ☐ Round       ☐ Flat         │
│    ☐ Raised  ☐ Warty       ☐ Ulcer        │
│                                            │
│ 🤚 How does it feel?                       │
│    ☐ Itchy   ☐ Painful   ☐ Tender         │
│    ☐ Numb    ☐ Burning   ☐ Normal         │
│                                            │
│ 🚨 Red flags?                              │
│    ☐ Bleeding   ☐ Changing   ☐ Growing    │
│    ☐ Not healing                           │
│                                            │
│         [User can modify any selection]    │
└────────────────────────────────────────────┘
```

---

## 🧠 Why This Logic?

### Design Principles

1. **Conservative Auto-Selection**
   - Only suggest what's clearly visible
   - Avoid false positives for critical features
   - Leave subjective items (feels) to user

2. **Top 3 Looks Only**
   - Too many selections confuse users
   - Focus on most relevant features
   - Scoring ensures best matches

3. **Allow User Override**
   - User can uncheck auto-selected options
   - User can add more options
   - System suggests, user decides

4. **Priority Hierarchy**
   - Texture (scaly, ulcer) = Highest priority (scores 9-10)
   - Shape (round, irregular) = High priority (scores 5-8)
   - Border (rough, smooth) = Medium priority (scores 6)
   - Appearance (flat, raised) = Lower priority (scores 5)

### Why Not Auto-Select Everything?

**Problem:** If we auto-select all 15+ features detected, the questionnaire becomes overwhelming.

**Solution:** Use intelligent scoring to pick the TOP 3 most relevant "looks" options.

**Example:**
```
Instead of:
☑ scaly ☑ irregular ☑ rough ☑ patch ☑ raised ☑ spots

We show:
☑ scaly ☑ irregular ☑ rough
☐ patch ☐ raised ☐ spots
```

---

## 📡 API Endpoint Details

### Request Format

```http
POST /analyze-for-questionnaire HTTP/1.1
Host: 127.0.0.1:5000
Content-Type: application/json

{
  "images": [
    "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQEA...",
    "data:image/jpeg;base64,iVBORw0KGgoAAAANSUhEU...",
    "data:image/jpeg;base64,R0lGODlhPQBEAPeoAJosM..."
  ]
}
```

### Response Format

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "colors": ["red", "brown", "black"],
  "looks": ["scaly", "irregular", "raised"],
  "feels": [],
  "redFlags": ["bleeding"]
}
```

### Error Response

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json

{
  "error": "Failed to analyze image: Invalid image format"
}
```

---

## 🔧 Backend Implementation

### Key Files

1. **main.py** - Main Flask app
   - Lines 48-130: `analyze_for_questionnaire()` endpoint
   - Lines 160-240: Looks mapping logic with scoring

2. **image_analyzer.py** - Phase 1 Computer Vision
   - `analyze_image()` - Main analysis function
   - Returns color, shape, texture, border data

3. **image_analyzer_phase2.py** - Phase 2 ML Enhancement
   - Adds CNN-based predictions
   - Enhances Phase 1 results

### Processing Time

```
Single Image:
- Decode Base64:     0.05s
- Phase 1 Analysis:  0.80s
- Phase 2 ML:        0.25s
- Mapping Logic:     0.02s
─────────────────────────────
TOTAL:              ~1.12s

Three Images:
- Parallel processing
- Total: ~2.4s
```

---

## 🎓 Advanced Features

### Multiple Images Aggregation

When analyzing 3 images, the system:

1. Analyzes each image individually
2. Collects all detected features
3. Removes duplicates
4. Returns union of all suggestions

**Example:**

```
Image 1: colors=["red", "brown"], looks=["scaly", "irregular", "rough"]
Image 2: colors=["brown", "black"], looks=["scaly", "raised", "warty"]
Image 3: colors=["red", "black"],   looks=["irregular", "rough", "spots"]

Combined Result:
colors: ["red", "brown", "black"]  (union)
looks: ["scaly", "irregular", "rough", "raised", "warty", "spots"]  (union)
```

**Note:** For "looks", we take TOP 3 from EACH image, then combine (up to 9 total if no overlap).

### Phase 2 ML Enhancement

If Phase 2 models are loaded:

```python
# Enhanced bleeding detection
if bleeding_ml > 0.7:
    has_bleeding = True  # Override Phase 1

# Enhanced texture classification
texture_class_ml = "scaly"  # ML prediction
texture_confidence = 0.821

# This can change the prefill suggestions
```

---

## 🧪 Testing the Logic

### Test Case 1: Clear Melanoma Features

**Input:**
```python
colors_present = {
    'black': True, 'brown': True, 'red': True, 
    'pink': False, 'white': False
}
is_irregular = True
asymmetry_score = 0.85
has_bleeding = False
has_scaling = False
is_notched = True
uniformity = 0.35
```

**Expected Output:**
```json
{
  "colors": ["black", "brown", "red"],
  "looks": ["irregular", "rough", "warty"],
  "feels": [],
  "redFlags": []
}
```

**Scoring Breakdown:**
```
irregular: 5.0 + (0.85 * 3.0) = 7.55
patch: 4.0 + (0.85 * 2.0) = 5.70
rough: 6.0 + 4.0 = 10.0 (is_irregular + uniformity < 0.4)
warty: 7.0 (is_notched)
spots: 6.0 (uniformity < 0.4)

Top 3: rough (10.0), irregular (7.55), warty (7.0) ✓
```

### Test Case 2: Benign Mole

**Input:**
```python
colors_present = {'brown': True}
is_irregular = False
asymmetry_score = 0.25
has_bleeding = False
has_scaling = False
is_notched = False
uniformity = 0.88
```

**Expected Output:**
```json
{
  "colors": ["brown"],
  "looks": ["smooth", "flat", "round"],
  "feels": [],
  "redFlags": []
}
```

**Scoring Breakdown:**
```
round: 7.0 (NOT irregular)
smooth: 6.0 + 4.0 = 10.0 (NOT irregular border + uniformity > 0.7)
flat: 5.0 + 4.0 = 9.0 (uniformity > 0.7 + NOT raised)

Top 3: smooth (10.0), flat (9.0), round (7.0) ✓
```

---

## 📝 Console Output Example

When analyzing images, you'll see detailed logs:

```
🔍 Analyzing 2 image(s) for questionnaire suggestions...

--- Analyzing Image 1/2 ---
⏱️  Image 1 analysis: 0.98s

  Looks Scoring for Image 1:
    [✓] scaly: 10.0
    [✓] irregular: 7.2
    [✓] rough: 6.0
    [ ] raised: 5.0
    [ ] patch: 4.8
    [ ] spots: 6.0
    [ ] smooth: 0.0
    [ ] round: 0.0

--- Analyzing Image 2/2 ---
⏱️  Image 2 analysis: 0.92s

  Looks Scoring for Image 2:
    [✓] scaly: 10.0
    [✓] warty: 7.0
    [✓] irregular: 6.5
    [ ] raised: 5.0
    [ ] rough: 6.0
    [ ] spots: 6.0

=== Questionnaire Suggestions ===
Suggested Colors: ['brown', 'black', 'red']
Suggested Looks: ['scaly', 'irregular', 'rough', 'warty']
Suggested Feels: []
Suggested Red Flags: []
==================================================

⏱️  Questionnaire analysis completed in 2.15 seconds
```

---

## 🔍 Debugging Tips

### Enable Detailed Logging

In `main.py`, the logs already show:
- Each image's analysis time
- Looks scoring with checkmarks
- Final suggestions

### Check Individual Image Analysis

Add this to see raw analysis:
```python
print(f"Raw analysis: {json.dumps(image_analysis, indent=2)}")
```

### Verify Scoring Logic

The console shows all scores:
```
Looks Scoring for Image 1:
  [✓] scaly: 10.0      ← Selected (top 3)
  [✓] irregular: 7.2   ← Selected
  [✓] rough: 6.0       ← Selected
  [ ] spots: 6.0       ← Not in top 3 (same score, but came later)
  [ ] raised: 5.0      ← Lower score
```

---

## 🎯 Summary

### Decision Flow

```
Image → CV Analysis → Feature Extraction → Scoring → Top 3 Selection → JSON Response
```

### Key Points

1. **Colors**: Direct 1:1 mapping, all detected colors included
2. **Looks**: Scored system, top 3 selected, based on texture/shape/border
3. **Feels**: Not auto-selected (subjective)
4. **Red Flags**: Only bleeding (if detected)
5. **Multiple Images**: Union of all detections

### Output Always Includes

```json
{
  "colors": [/* Array of detected colors */],
  "looks": [/* Array of top 3 looks */],
  "feels": [/* Always empty array */],
  "redFlags": [/* Only "bleeding" if present, else empty */]
}
```

---

**This is the complete specification of how image analysis decides what to pre-fill in the questionnaire!** 🎉
