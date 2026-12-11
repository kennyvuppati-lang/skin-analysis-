> **ARCHIVED DOCUMENT. DO NOT RELY ON IT.**
> This file describes the retired Flask prototype (`GUI/`), which has been removed from this repository.
> The accuracy and performance figures below were never measured on real clinical images and must not be quoted.
> The current system is documented in [analysis-service/README.md](../../analysis-service/README.md).

# "What Does It Look Like?" - Selection Logic

## 🎯 New Approach: Top 3 Most Relevant Options

Instead of selecting all matching options, the system now uses a **scoring system** to select only the **top 3 most relevant** "looks" based on image analysis confidence.

---

## 📊 Scoring System

Each "look" option gets a score based on how strongly the image analysis supports it. The system then selects the top 3 highest-scoring options.

### Score Ranges
- **9-10**: Very strong indicator (definitive feature)
- **7-8**: Strong indicator (clear feature)
- **5-6**: Moderate indicator (noticeable feature)
- **4-5**: Weak-moderate indicator (possible feature)

---

## 🔍 Scoring Rules

### Texture-Based (Highest Priority)

#### Scaling Detected
```python
if has_scaling:
    'scaly': 10.0   # Very strong - direct match
    # Note: flaky/crusty removed to avoid redundancy
```

#### Bleeding Detected
```python
if has_bleeding:
    'ulcer': 9.0    # Very strong - bleeding indicates ulceration
```

### Shape-Based

#### Irregular Shape
```python
if is_irregular:
    'irregular': 5.0 + (asymmetry * 3.0)  # 5.0-8.0 range
    
    if asymmetry > 0.6:
        'patch': 4.0 + (asymmetry * 2.0)  # 4.0-6.0 range
```
**Example**: If asymmetry = 0.75, then irregular = 7.25

#### Regular Shape
```python
if not is_irregular:
    'round': 7.0    # Strong - clearly round/regular
```

### Border-Based

#### Irregular Border
```python
if border_is_irregular:
    'rough': 6.0    # Moderate-strong
```

#### Regular Border
```python
if not border_is_irregular:
    'smooth': 6.0   # Moderate-strong
```

#### Notched Border
```python
if is_notched:
    'warty': 7.0    # Strong - notched borders look warty
```

### Color Uniformity

#### High Uniformity (> 0.7)
```python
if uniformity > 0.7:
    'smooth': +4.0  # Boost smooth score (total: 10.0)
    'flat': 5.0     # Moderate
```

#### Low Uniformity (< 0.4)
```python
if uniformity < 0.4:
    'rough': +4.0   # Boost rough score (total: 10.0)
    'spots': 6.0    # Moderate-strong
```

### Elevation

#### Raised
```python
if has_scaling or border_is_irregular:
    'raised': 5.0   # Moderate
```

#### Flat
```python
if not (has_scaling or border_is_irregular):
    'flat': +4.0    # Boost flat score (total: 9.0)
```

---

## 🎯 Example Scenarios

### Example 1: Scaly, Irregular Lesion with Rough Borders

**Image Analysis:**
```json
{
  "texture": {"has_scaling": true, "has_bleeding": false},
  "shape": {"is_irregular": true, "asymmetry_score": 0.65},
  "border": {"is_irregular": true, "is_notched": false},
  "color": {"uniformity": 0.45}
}
```

**Scoring:**
```
✓ scaly: 10.0        (has_scaling)
✓ irregular: 6.95    (5.0 + 0.65*3.0)
✓ rough: 6.0         (border_is_irregular)
  raised: 5.0        (has_scaling)
  patch: 5.3         (4.0 + 0.65*2.0)
```

**Selected:** scaly, irregular, rough

---

### Example 2: Smooth, Round, Flat Lesion

**Image Analysis:**
```json
{
  "texture": {"has_scaling": false, "has_bleeding": false},
  "shape": {"is_irregular": false, "asymmetry_score": 0.25},
  "border": {"is_irregular": false, "is_notched": false},
  "color": {"uniformity": 0.85}
}
```

**Scoring:**
```
✓ smooth: 10.0       (6.0 base + 4.0 uniformity boost)
✓ flat: 9.0          (5.0 base + 4.0 elevation boost)
✓ round: 7.0         (not irregular)
```

**Selected:** smooth, flat, round

---

### Example 3: Bleeding Ulcer with Irregular Shape

**Image Analysis:**
```json
{
  "texture": {"has_scaling": false, "has_bleeding": true},
  "shape": {"is_irregular": true, "asymmetry_score": 0.80},
  "border": {"is_irregular": true, "is_notched": true},
  "color": {"uniformity": 0.35}
}
```

**Scoring:**
```
✓ ulcer: 9.0         (has_bleeding)
✓ irregular: 7.4     (5.0 + 0.80*3.0)
✓ warty: 7.0         (is_notched)
  rough: 10.0        (6.0 base + 4.0 uniformity boost)
  spots: 6.0         (uniformity < 0.4)
  patch: 5.6         (4.0 + 0.80*2.0)
  raised: 5.0        (border_is_irregular)
```

Wait, rough should be 10.0 here! Let me recalculate...

**Corrected Scoring:**
```
✓ rough: 10.0        (6.0 base + 4.0 uniformity boost)
✓ ulcer: 9.0         (has_bleeding)
✓ irregular: 7.4     (5.0 + 0.80*3.0)
  warty: 7.0         (is_notched)
  spots: 6.0         (uniformity < 0.4)
  patch: 5.6         (4.0 + 0.80*2.0)
  raised: 5.0        (border_is_irregular)
```

**Selected:** rough, ulcer, irregular

---

## 📋 Console Output

When you upload images, you'll see the scoring in the backend console:

```
Looks Scoring for Image 1:
  [✓] scaly: 10.0
  [✓] irregular: 6.9
  [✓] rough: 6.0
  [ ] raised: 5.0
  [ ] patch: 5.3
```

This helps you understand why certain options were selected!

---

## 🎨 Benefits of This Approach

### ✅ Advantages
1. **Limited Selection**: Always exactly 3 options (not overwhelming)
2. **Prioritized**: Most relevant features selected first
3. **Diverse**: Avoids selecting redundant options (no scaly + flaky + crusty)
4. **Transparent**: Console shows all scores and selection reasoning
5. **Data-Driven**: Based on actual image analysis metrics

### 🔄 How It Differs from Before

**Before:**
- Selected ALL matching options
- Could select 8-10 options
- Many redundant selections (scaly, flaky, crusty all selected)
- No prioritization

**After:**
- Selects TOP 3 only
- Always exactly 3 options
- Avoids redundancy (only scaly, not flaky/crusty)
- Clear prioritization based on confidence

---

## 🧮 Score Calculation Examples

### Scenario: Scaling + Irregular + Rough Border + Low Uniformity

```python
# Texture
has_scaling = True → scaly: 10.0

# Shape
is_irregular = True, asymmetry = 0.65
→ irregular: 5.0 + (0.65 * 3.0) = 6.95

# Border
border_is_irregular = True → rough: 6.0

# Uniformity
uniformity = 0.35 (< 0.4)
→ rough: 6.0 + 4.0 = 10.0
→ spots: 6.0

# Elevation
has_scaling = True → raised: 5.0

# Final Scores
scaly: 10.0
rough: 10.0
irregular: 6.95
spots: 6.0
raised: 5.0

# Top 3: scaly, rough, irregular
```

---

## 💡 Tips for Understanding Selections

### High-Confidence Selections (Score 9-10)
- **scaly**: Scaling definitely detected
- **ulcer**: Bleeding definitely detected
- **smooth**: Very uniform + regular borders
- **rough**: Very uneven + irregular borders

### Moderate-Confidence Selections (Score 6-8)
- **irregular**: Shape asymmetry detected
- **warty**: Notched borders present
- **round**: Regular shape confirmed
- **spots**: Color variation present

### Lower-Confidence Selections (Score 4-6)
- **raised**: Inferred from texture/borders
- **flat**: Inferred from smoothness
- **patch**: Moderate asymmetry

---

## 🔧 Customization

If you want to adjust the selection logic, modify these values in `main.py`:

```python
# Change number of selections (currently 3)
top_looks = sorted(looks_scores.items(), key=lambda x: x[1], reverse=True)[:3]

# Adjust score weights
looks_scores['scaly'] = 10.0  # Increase/decrease priority
looks_scores['irregular'] = 5.0 + (asymmetry * 3.0)  # Adjust multiplier
```

---

## 📝 Summary

**The system now:**
- ✅ Selects exactly 3 "looks" options
- ✅ Prioritizes based on confidence scores
- ✅ Avoids redundant selections
- ✅ Shows transparent scoring in console
- ✅ Provides diverse, relevant options

**User can still:**
- ✅ Deselect any pre-selected options
- ✅ Select additional options manually
- ✅ Override the AI suggestions completely

This gives the best balance between helpful auto-fill and user control!
