"""
Final Optimized Training Script for Skin Cancer Classification
Simplified and reliable approach with proven techniques
"""

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras
from keras import layers, Model
from keras.applications import MobileNetV2
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns

# Configuration
DATA_CSV_PATH = r'C:\Users\Kenneth.Vuppati\Downloads\hmnist_64_64_RGB.csv'
OUTPUT_MODEL_PATH = '../models/improved_model.h5'
IMG_SIZE = 96
BATCH_SIZE = 32
EPOCHS_PHASE1 = 20
EPOCHS_PHASE2 = 20
INITIAL_LR = 0.001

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
print("FINAL OPTIMIZED SKIN CANCER CLASSIFICATION TRAINING")
print("="*70)

# Load and preprocess data
print("\n[1/12] Loading data...")
df = pd.read_csv(DATA_CSV_PATH)
X_raw = df.drop('label', axis=1).values.astype('float32')
y = df['label'].values
X = X_raw.reshape(-1, 64, 64, 3) / 255.0
print(f"        Loaded {len(df)} samples")

# Split data
print("\n[2/12] Splitting data (stratified)...")
X_train, X_temp, y_train, y_temp = train_test_split(
    X, y, test_size=0.25, random_state=42, stratify=y
)
X_val, X_test, y_val, y_test = train_test_split(
    X_temp, y_temp, test_size=0.5, random_state=42, stratify=y_temp
)
print(f"        Train: {len(X_train)}, Val: {len(X_val)}, Test: {len(X_test)}")

# Resize images
print("\n[3/12] Resizing images to {IMG_SIZE}x{IMG_SIZE}...")
X_train_resized = tf.image.resize(X_train, [IMG_SIZE, IMG_SIZE]).numpy()
X_val_resized = tf.image.resize(X_val, [IMG_SIZE, IMG_SIZE]).numpy()
X_test_resized = tf.image.resize(X_test, [IMG_SIZE, IMG_SIZE]).numpy()

# Compute class weights
print("\n[4/12] Computing class weights...")
class_weights = compute_class_weight('balanced', classes=np.unique(y_train), y=y_train)
class_weight_dict = dict(enumerate(class_weights))

# Boost critical classes
class_weight_dict[1] *= 2.0  # Basal Cell Carcinoma
class_weight_dict[6] *= 3.0  # Melanoma
class_weight_dict[3] *= 1.5  # Dermatofibroma
class_weight_dict[5] *= 1.5  # Vascular Lesions

for i, name in enumerate(CLASS_NAMES):
    print(f"        {i}. {name:25s}: {class_weight_dict[i]:.2f}")

# Build model
print("\n[5/12] Building model with MobileNetV2...")

# Data augmentation
data_augmentation = keras.Sequential([
    layers.RandomFlip("horizontal_and_vertical"),
    layers.RandomRotation(0.3),
    layers.RandomZoom(0.2),
    layers.RandomContrast(0.2),
])

# Model architecture
inputs = keras.Input(shape=(IMG_SIZE, IMG_SIZE, 3))
x = data_augmentation(inputs)

base_model = MobileNetV2(
    include_top=False,
    weights='imagenet',
    input_shape=(IMG_SIZE, IMG_SIZE, 3)
)
base_model.trainable = False

x = base_model(x, training=False)
x = layers.GlobalAveragePooling2D()(x)
x = layers.BatchNormalization()(x)
x = layers.Dropout(0.5)(x)
x = layers.Dense(256, activation='relu')(x)
x = layers.BatchNormalization()(x)
x = layers.Dropout(0.4)(x)
x = layers.Dense(128, activation='relu')(x)
x = layers.Dropout(0.3)(x)
outputs = layers.Dense(7, activation='softmax')(x)

model = Model(inputs, outputs)
model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=INITIAL_LR),
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

print(f"        Parameters: {model.count_params():,}")

# Callbacks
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
        patience=8,
        restore_best_weights=True,
        verbose=1
    ),
    keras.callbacks.ReduceLROnPlateau(
        monitor='val_loss',
        factor=0.5,
        patience=4,
        min_lr=1e-7,
        verbose=1
    )
]

# PHASE 1: Train classification head
print(f"\n[6/12] PHASE 1: Training classification head ({EPOCHS_PHASE1} epochs)...")
print("        Base model: FROZEN")

history1 = model.fit(
    X_train_resized, y_train,
    validation_data=(X_val_resized, y_val),
    epochs=EPOCHS_PHASE1,
    batch_size=BATCH_SIZE,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=2
)

# PHASE 2: Fine-tune
print(f"\n[7/12] PHASE 2: Fine-tuning model ({EPOCHS_PHASE2} epochs)...")
print("        Unfreezing last 30 layers...")

base_model.trainable = True
for layer in base_model.layers[:-30]:
    layer.trainable = False

model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=INITIAL_LR / 10),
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

# Evaluate
print("\n[8/12] Evaluating on test set...")
test_loss, test_acc = model.evaluate(X_test_resized, y_test, verbose=0)
print(f"        Test Accuracy: {test_acc*100:.2f}%")
print(f"        Test Loss: {test_loss:.4f}")

# Predictions
print("\n[9/12] Generating predictions...")
y_pred_probs = model.predict(X_test_resized, verbose=0)
y_pred = np.argmax(y_pred_probs, axis=1)

# Classification report
print("\n[10/12] Classification Report:")
print(classification_report(y_test, y_pred, target_names=CLASS_NAMES, digits=3, zero_division=0))

# Per-class accuracy
print("\nPer-class accuracy:")
for i, name in enumerate(CLASS_NAMES):
    mask = y_test == i
    if mask.sum() > 0:
        class_acc = (y_pred[mask] == i).sum() / mask.sum()
        marker = " ⚠️ MALIGNANT" if i in [1, 6] else ""
        print(f"  {i}. {name:25s}: {class_acc*100:5.2f}% ({mask.sum():4d} samples){marker}")

# Critical class performance
print("\n[11/12] Critical malignant class performance:")
for class_idx, class_name in [(1, 'Basal Cell Carcinoma'), (6, 'Melanoma')]:
    mask = y_test == class_idx
    if mask.sum() > 0:
        correct = (y_pred[mask] == class_idx).sum()
        total = mask.sum()
        recall = correct / total
        avg_conf = y_pred_probs[mask, class_idx].mean()
        print(f"  {class_name}:")
        print(f"    Recall: {recall*100:.2f}% ({correct}/{total})")
        print(f"    Avg confidence: {avg_conf:.3f}")

# Visualizations
print("\n[12/12] Creating visualizations...")

# Confusion matrix
cm = confusion_matrix(y_test, y_pred)
plt.figure(figsize=(12, 10))
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', 
            xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES)
plt.title('Confusion Matrix', fontsize=14, fontweight='bold')
plt.ylabel('True Label')
plt.xlabel('Predicted Label')
plt.xticks(rotation=45, ha='right')
plt.tight_layout()
plt.savefig('confusion_matrix.png', dpi=150)
print("        Saved: confusion_matrix.png")

# Training history
fig, axes = plt.subplots(1, 2, figsize=(15, 5))

all_acc = history1.history['accuracy'] + history2.history['accuracy']
all_val_acc = history1.history['val_accuracy'] + history2.history['val_accuracy']
all_loss = history1.history['loss'] + history2.history['loss']
all_val_loss = history1.history['val_loss'] + history2.history['val_loss']

axes[0].plot(all_acc, label='Train', linewidth=2)
axes[0].plot(all_val_acc, label='Validation', linewidth=2)
axes[0].axvline(x=len(history1.history['accuracy']), color='r', linestyle='--', 
                label='Fine-tuning starts', alpha=0.7)
axes[0].set_title('Model Accuracy', fontsize=12, fontweight='bold')
axes[0].set_xlabel('Epoch')
axes[0].set_ylabel('Accuracy')
axes[0].legend()
axes[0].grid(True, alpha=0.3)

axes[1].plot(all_loss, label='Train', linewidth=2)
axes[1].plot(all_val_loss, label='Validation', linewidth=2)
axes[1].axvline(x=len(history1.history['loss']), color='r', linestyle='--', 
                label='Fine-tuning starts', alpha=0.7)
axes[1].set_title('Model Loss', fontsize=12, fontweight='bold')
axes[1].set_xlabel('Epoch')
axes[1].set_ylabel('Loss')
axes[1].legend()
axes[1].grid(True, alpha=0.3)

plt.tight_layout()
plt.savefig('training_history.png', dpi=150)
print("        Saved: training_history.png")

print("\n" + "="*70)
print("✅ TRAINING COMPLETE!")
print("="*70)
print(f"Model saved to: {OUTPUT_MODEL_PATH}")
print(f"Final test accuracy: {test_acc*100:.2f}%")
print("\nKey improvements:")
print("  • MobileNetV2 pre-trained on ImageNet")
print("  • Two-phase training (head + fine-tuning)")
print("  • Advanced data augmentation")
print("  • Heavily weighted malignant classes (Melanoma 3x, Basal Cell 2x)")
print("  • Dropout and regularization to prevent overfitting")
print("\nNext step: Update GUI/main.py to use the new model!")
