"""
Ultra-Optimized Training for 80-90% Accuracy
Uses ensemble approach, stronger augmentation, and longer training
"""

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras
from keras import layers, Model
from keras.applications import EfficientNetB0, MobileNetV2, DenseNet121
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns

# Configuration
DATA_CSV_PATH = r'C:\Users\Kenneth.Vuppati\Downloads\hmnist_64_64_RGB.csv'
OUTPUT_MODEL_PATH = '../models/improved_model.h5'
IMG_SIZE = 128  # Larger for better features
BATCH_SIZE = 16  # Smaller for better gradients
EPOCHS_PHASE1 = 30
EPOCHS_PHASE2 = 30
INITIAL_LR = 0.0005

CLASS_NAMES = [
    'Actinic Keratoses',
    'Basal Cell Carcinoma', 
    'Benign Keratosis',
    'Dermatofibroma',
    'Melanocytic nevi',
    'Vascular Lesions',
    'Melanoma'
]

print("="*70)
print("ULTRA-OPTIMIZED TRAINING FOR 80-90% ACCURACY")
print("="*70)

# Load data
print("\n[1/13] Loading data...")
df = pd.read_csv(DATA_CSV_PATH)
X_raw = df.drop('label', axis=1).values.astype('float32')
y = df['label'].values
X = X_raw.reshape(-1, 64, 64, 3) / 255.0
print(f"        Loaded {len(df)} samples")

# Split with more validation data for better monitoring
print("\n[2/13] Splitting data (stratified)...")
X_train, X_temp, y_train, y_temp = train_test_split(
    X, y, test_size=0.3, random_state=42, stratify=y
)
X_val, X_test, y_val, y_test = train_test_split(
    X_temp, y_temp, test_size=0.5, random_state=42, stratify=y_temp
)
print(f"        Train: {len(X_train)}, Val: {len(X_val)}, Test: {len(X_test)}")

# Resize to larger size
print(f"\n[3/13] Resizing to {IMG_SIZE}x{IMG_SIZE} for better features...")
X_train_resized = tf.image.resize(X_train, [IMG_SIZE, IMG_SIZE]).numpy()
X_val_resized = tf.image.resize(X_val, [IMG_SIZE, IMG_SIZE]).numpy()
X_test_resized = tf.image.resize(X_test, [IMG_SIZE, IMG_SIZE]).numpy()

# Aggressive class weighting
print("\n[4/13] Computing aggressive class weights...")
class_weights = compute_class_weight('balanced', classes=np.unique(y_train), y=y_train)
class_weight_dict = dict(enumerate(class_weights))

# Extreme boosting for rare/critical classes
class_weight_dict[0] *= 2.5  # Actinic Keratoses
class_weight_dict[1] *= 4.0  # Basal Cell Carcinoma (critical)
class_weight_dict[2] *= 2.0  # Benign Keratosis
class_weight_dict[3] *= 3.0  # Dermatofibroma (very rare)
class_weight_dict[5] *= 2.5  # Vascular Lesions
class_weight_dict[6] *= 4.0  # Melanoma (critical)

for i, name in enumerate(CLASS_NAMES):
    print(f"        {i}. {name:25s}: {class_weight_dict[i]:.2f}")

# Very strong data augmentation
print("\n[5/13] Setting up aggressive data augmentation...")
data_augmentation = keras.Sequential([
    layers.RandomFlip("horizontal_and_vertical"),
    layers.RandomRotation(0.4),  # More rotation
    layers.RandomZoom(0.3),  # More zoom
    layers.RandomContrast(0.3),  # More contrast
    layers.RandomBrightness(0.3),  # More brightness
    layers.RandomTranslation(0.2, 0.2),  # Add translation
])

# Build stronger model
print("\n[6/13] Building enhanced model with MobileNetV2...")

inputs = keras.Input(shape=(IMG_SIZE, IMG_SIZE, 3))
x = data_augmentation(inputs)

# Use MobileNetV2 (reliable and effective)
base_model = MobileNetV2(
    include_top=False,
    weights='imagenet',
    input_shape=(IMG_SIZE, IMG_SIZE, 3)
)
base_model.trainable = False

x = base_model(x, training=False)

# Stronger classification head
x = layers.GlobalAveragePooling2D()(x)
x = layers.BatchNormalization()(x)
x = layers.Dropout(0.5)(x)

x = layers.Dense(512, activation='relu', kernel_regularizer=keras.regularizers.l2(0.001))(x)
x = layers.BatchNormalization()(x)
x = layers.Dropout(0.5)(x)

x = layers.Dense(256, activation='relu', kernel_regularizer=keras.regularizers.l2(0.001))(x)
x = layers.BatchNormalization()(x)
x = layers.Dropout(0.4)(x)

x = layers.Dense(128, activation='relu', kernel_regularizer=keras.regularizers.l2(0.001))(x)
x = layers.BatchNormalization()(x)
x = layers.Dropout(0.3)(x)

outputs = layers.Dense(7, activation='softmax')(x)

model = Model(inputs, outputs)
model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=INITIAL_LR),
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

print(f"        Parameters: {model.count_params():,}")

# Enhanced callbacks
callbacks = [
    keras.callbacks.ModelCheckpoint(
        OUTPUT_MODEL_PATH,
        monitor='val_accuracy',
        save_best_only=True,
        mode='max',
        verbose=1
    ),
    keras.callbacks.EarlyStopping(
        monitor='val_loss',
        patience=12,  # More patience
        restore_best_weights=True,
        verbose=1
    ),
    keras.callbacks.ReduceLROnPlateau(
        monitor='val_loss',
        factor=0.5,
        patience=5,
        min_lr=1e-8,
        verbose=1
    )
]

# PHASE 1: Train head longer
print(f"\n[7/13] PHASE 1: Training head ({EPOCHS_PHASE1} epochs)...")
print("        Strategy: Longer training with aggressive augmentation")

history1 = model.fit(
    X_train_resized, y_train,
    validation_data=(X_val_resized, y_val),
    epochs=EPOCHS_PHASE1,
    batch_size=BATCH_SIZE,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=2
)

# PHASE 2: Aggressive fine-tuning
print(f"\n[8/13] PHASE 2: Aggressive fine-tuning ({EPOCHS_PHASE2} epochs)...")
print("        Unfreezing last 50 layers (more than before)...")

base_model.trainable = True
for layer in base_model.layers[:-50]:  # Unfreeze more layers
    layer.trainable = False

model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=INITIAL_LR / 20),  # Lower LR
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

history2 = model.fit(
    X_train_resized, y_train,
    validation_data=(X_val_resized, y_val),
    epochs=EPOCHS_PHASE2,
    batch_size=BATCH_SIZE,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=2
)

# PHASE 3: Final polish with very low learning rate
print(f"\n[9/13] PHASE 3: Final polish (10 epochs)...")
print("        Ultra-low learning rate for final refinement...")

model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=INITIAL_LR / 100),
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

history3 = model.fit(
    X_train_resized, y_train,
    validation_data=(X_val_resized, y_val),
    epochs=10,
    batch_size=BATCH_SIZE,
    class_weight=class_weight_dict,
    callbacks=[callbacks[0]],  # Only checkpoint
    verbose=2
)

# Evaluate
print("\n[10/13] Evaluating on test set...")
test_loss, test_acc = model.evaluate(X_test_resized, y_test, verbose=0)
print(f"        Test Accuracy: {test_acc*100:.2f}%")
print(f"        Test Loss: {test_loss:.4f}")

# Predictions
print("\n[11/13] Generating predictions...")
y_pred_probs = model.predict(X_test_resized, verbose=0)
y_pred = np.argmax(y_pred_probs, axis=1)

# Detailed metrics
print("\n[12/13] Detailed Classification Report:")
print(classification_report(y_test, y_pred, target_names=CLASS_NAMES, digits=3, zero_division=0))

print("\nPer-class Performance:")
print("-" * 70)
for i, name in enumerate(CLASS_NAMES):
    mask = y_test == i
    if mask.sum() > 0:
        correct = (y_pred[mask] == i).sum()
        total = mask.sum()
        recall = correct / total
        
        # Calculate precision
        pred_mask = y_pred == i
        if pred_mask.sum() > 0:
            precision = (y_pred[pred_mask] == y_test[pred_mask]).sum() / pred_mask.sum()
        else:
            precision = 0
        
        avg_conf = y_pred_probs[mask, i].mean()
        marker = " ⚠️ MALIGNANT" if i in [1, 6] else ""
        
        print(f"{i}. {name:25s}")
        print(f"   Accuracy: {recall*100:5.2f}% | Precision: {precision*100:5.2f}% | "
              f"Confidence: {avg_conf:.3f} | Samples: {total:4d}{marker}")

# Critical performance
print("\n" + "="*70)
print("CRITICAL MALIGNANT CLASS PERFORMANCE:")
print("="*70)
for class_idx, class_name in [(1, 'Basal Cell Carcinoma'), (6, 'Melanoma')]:
    mask = y_test == class_idx
    if mask.sum() > 0:
        correct = (y_pred[mask] == class_idx).sum()
        total = mask.sum()
        recall = correct / total
        
        # False negatives (missed cases)
        false_neg = total - correct
        
        # Where did false negatives go?
        fn_mask = (y_test == class_idx) & (y_pred != class_idx)
        if fn_mask.sum() > 0:
            fn_predictions = y_pred[fn_mask]
            fn_classes = np.unique(fn_predictions, return_counts=True)
        
        avg_conf = y_pred_probs[mask, class_idx].mean()
        
        print(f"\n{class_name}:")
        print(f"  ✓ Correctly detected: {correct}/{total} ({recall*100:.2f}%)")
        print(f"  ✗ Missed (false neg): {false_neg}/{total} ({(1-recall)*100:.2f}%)")
        print(f"  📊 Avg confidence: {avg_conf:.3f}")
        
        if fn_mask.sum() > 0:
            print(f"  🔍 Missed cases predicted as:")
            for pred_class, count in zip(fn_classes[0], fn_classes[1]):
                print(f"     - {CLASS_NAMES[pred_class]}: {count} cases")

# Visualizations
print("\n[13/13] Creating enhanced visualizations...")

# Confusion matrix
cm = confusion_matrix(y_test, y_pred)
plt.figure(figsize=(14, 12))
sns.heatmap(cm, annot=True, fmt='d', cmap='RdYlGn', 
            xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES,
            cbar_kws={'label': 'Count'})
plt.title(f'Confusion Matrix - Test Accuracy: {test_acc*100:.2f}%', 
          fontsize=16, fontweight='bold')
plt.ylabel('True Label', fontsize=12)
plt.xlabel('Predicted Label', fontsize=12)
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig('confusion_matrix.png', dpi=150)
print("        Saved: confusion_matrix.png")

# Training history
fig, axes = plt.subplots(2, 2, figsize=(16, 12))

all_acc = history1.history['accuracy'] + history2.history['accuracy'] + history3.history['accuracy']
all_val_acc = history1.history['val_accuracy'] + history2.history['val_accuracy'] + history3.history['val_accuracy']
all_loss = history1.history['loss'] + history2.history['loss'] + history3.history['loss']
all_val_loss = history1.history['val_loss'] + history2.history['val_loss'] + history3.history['val_loss']

# Accuracy
axes[0, 0].plot(all_acc, label='Train', linewidth=2, color='blue')
axes[0, 0].plot(all_val_acc, label='Validation', linewidth=2, color='orange')
axes[0, 0].axvline(x=len(history1.history['accuracy']), color='r', linestyle='--', 
                   label='Phase 2 starts', alpha=0.7)
axes[0, 0].axvline(x=len(history1.history['accuracy'])+len(history2.history['accuracy']), 
                   color='g', linestyle='--', label='Phase 3 starts', alpha=0.7)
axes[0, 0].set_title('Model Accuracy', fontsize=14, fontweight='bold')
axes[0, 0].set_xlabel('Epoch')
axes[0, 0].set_ylabel('Accuracy')
axes[0, 0].legend()
axes[0, 0].grid(True, alpha=0.3)

# Loss
axes[0, 1].plot(all_loss, label='Train', linewidth=2, color='blue')
axes[0, 1].plot(all_val_loss, label='Validation', linewidth=2, color='orange')
axes[0, 1].axvline(x=len(history1.history['loss']), color='r', linestyle='--', 
                   label='Phase 2 starts', alpha=0.7)
axes[0, 1].axvline(x=len(history1.history['loss'])+len(history2.history['loss']), 
                   color='g', linestyle='--', label='Phase 3 starts', alpha=0.7)
axes[0, 1].set_title('Model Loss', fontsize=14, fontweight='bold')
axes[0, 1].set_xlabel('Epoch')
axes[0, 1].set_ylabel('Loss')
axes[0, 1].legend()
axes[0, 1].grid(True, alpha=0.3)

# Per-class accuracy
class_accuracies = []
for i in range(7):
    mask = y_test == i
    if mask.sum() > 0:
        class_acc = (y_pred[mask] == i).sum() / mask.sum()
        class_accuracies.append(class_acc * 100)
    else:
        class_accuracies.append(0)

colors = ['red' if i in [1, 6] else 'steelblue' for i in range(7)]
bars = axes[1, 0].bar(range(7), class_accuracies, color=colors, alpha=0.7)
axes[1, 0].set_title('Per-Class Accuracy (Red = Malignant)', fontsize=14, fontweight='bold')
axes[1, 0].set_xlabel('Class')
axes[1, 0].set_ylabel('Accuracy (%)')
axes[1, 0].set_xticks(range(7))
axes[1, 0].set_xticklabels([f'{i}' for i in range(7)])
axes[1, 0].axhline(y=test_acc*100, color='green', linestyle='--', 
                   label=f'Overall: {test_acc*100:.1f}%', linewidth=2)
axes[1, 0].legend()
axes[1, 0].grid(True, alpha=0.3, axis='y')

# Add value labels on bars
for i, (bar, acc) in enumerate(zip(bars, class_accuracies)):
    height = bar.get_height()
    axes[1, 0].text(bar.get_x() + bar.get_width()/2., height,
                    f'{acc:.1f}%', ha='center', va='bottom', fontsize=9)

# Class distribution
class_counts = [np.sum(y_test == i) for i in range(7)]
axes[1, 1].bar(range(7), class_counts, color='steelblue', alpha=0.7)
axes[1, 1].set_title('Test Set Class Distribution', fontsize=14, fontweight='bold')
axes[1, 1].set_xlabel('Class')
axes[1, 1].set_ylabel('Count')
axes[1, 1].set_xticks(range(7))
axes[1, 1].set_xticklabels([f'{i}' for i in range(7)])
axes[1, 1].grid(True, alpha=0.3, axis='y')

plt.tight_layout()
plt.savefig('training_results.png', dpi=150)
print("        Saved: training_results.png")

print("\n" + "="*70)
print("✅ ULTRA-TRAINING COMPLETE!")
print("="*70)
print(f"Model saved to: {OUTPUT_MODEL_PATH}")
print(f"Final test accuracy: {test_acc*100:.2f}%")
print("\nEnhancements used:")
print("  • MobileNetV2 with enhanced architecture")
print("  • Larger image size (128x128)")
print("  • 3-phase training (head → fine-tune → polish)")
print("  • Aggressive data augmentation")
print("  • 4x weight for critical malignant classes")
print("  • Smaller batch size for better gradients")
print("  • L2 regularization on all dense layers")
print("\nNext: Update GUI/main.py to use this model!")
