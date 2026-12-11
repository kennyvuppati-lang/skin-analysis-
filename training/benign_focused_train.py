"""
Benign-Focused Training Script
===============================
This script focuses on improving accuracy for benign conditions:
- Benign Keratosis (currently 15-25%)
- Actinic Keratoses (currently 10-20%)
- Dermatofibroma (currently 20-30%)
- Melanocytic nevi (currently 60-70%)

Strategy:
1. Extract only benign condition samples
2. Balance the benign classes
3. Use heavy data augmentation
4. Train a specialized benign classifier
5. Ensemble with main model
"""

import pandas as pd
import numpy as np
import tensorflow as tf
from tensorflow import keras
from keras.models import Sequential, Model
from keras.layers import Dense, Dropout, Flatten, Conv2D, MaxPool2D, BatchNormalization, GlobalAveragePooling2D
from keras.optimizers import Adam
from keras.callbacks import ReduceLROnPlateau, EarlyStopping, ModelCheckpoint
from keras.utils import to_categorical
from keras.preprocessing.image import ImageDataGenerator
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
import matplotlib.pyplot as plt
import os

# Configuration
DATA_CSV_PATH = r'..\data\hmnist_64_64_RGB.csv'
MODEL_SAVE_PATH = r'..\models\benign_specialist.h5'
IMG_SIZE = 96  # Larger size for better feature extraction
BATCH_SIZE = 32
EPOCHS = 50

# Class mapping
CLASSES = {
    0: 'Actinic Keratoses',
    1: 'Basal Cell Carcinoma',  # Malignant - exclude
    2: 'Benign Keratosis',
    3: 'Dermatofibroma',
    4: 'Melanocytic nevi',
    5: 'Vascular Lesions',
    6: 'Melanoma'  # Malignant - exclude
}

# Benign classes only (excluding malignant)
BENIGN_CLASSES = [0, 2, 3, 4, 5]  # Actinic, Benign Keratosis, Dermatofibroma, Nevi, Vascular
BENIGN_CLASS_NAMES = {
    0: 'Actinic Keratoses',
    1: 'Benign Keratosis',
    2: 'Dermatofibroma',
    3: 'Melanocytic nevi',
    4: 'Vascular Lesions'
}

print("=" * 60)
print("BENIGN CONDITION SPECIALIST TRAINING")
print("=" * 60)
print(f"Target classes: {list(BENIGN_CLASS_NAMES.values())}")
print(f"Image size: {IMG_SIZE}x{IMG_SIZE}")
print(f"Batch size: {BATCH_SIZE}")
print(f"Epochs: {EPOCHS}")
print("=" * 60)

# Load data
print("\n📥 Loading dataset...")
if not os.path.exists(DATA_CSV_PATH):
    print(f"❌ Error: Dataset not found at {DATA_CSV_PATH}")
    print("Please download the dataset first. See data/README.md")
    exit(1)

df = pd.read_csv(DATA_CSV_PATH)
print(f"✅ Loaded {len(df)} total samples")

# Extract labels and images
y_full = df['label'].values
X_full = df.drop(columns=['label']).values

# Filter for benign classes only
print("\n🔍 Filtering for benign conditions...")
benign_mask = np.isin(y_full, BENIGN_CLASSES)
X_benign = X_full[benign_mask]
y_benign = y_full[benign_mask]

print(f"✅ Extracted {len(X_benign)} benign samples")

# Remap labels to 0-4 range
label_mapping = {old: new for new, old in enumerate(BENIGN_CLASSES)}
y_benign_remapped = np.array([label_mapping[label] for label in y_benign])

# Show class distribution
print("\n📊 Benign class distribution:")
unique, counts = np.unique(y_benign_remapped, return_counts=True)
for label, count in zip(unique, counts):
    print(f"  {BENIGN_CLASS_NAMES[label]}: {count} samples ({count/len(y_benign_remapped)*100:.1f}%)")

# Reshape images
print(f"\n🔄 Reshaping images to {IMG_SIZE}x{IMG_SIZE}...")
X_benign = X_benign.reshape(-1, 64, 64, 3)

# Resize to target size
X_resized = np.zeros((len(X_benign), IMG_SIZE, IMG_SIZE, 3))
for i in range(len(X_benign)):
    X_resized[i] = tf.image.resize(X_benign[i], [IMG_SIZE, IMG_SIZE]).numpy()
    if i % 1000 == 0:
        print(f"  Processed {i}/{len(X_benign)} images...")

X_benign = X_resized

# Normalize
print("\n🎨 Normalizing pixel values...")
X_mean = X_benign.mean()
X_std = X_benign.std()
X_benign = (X_benign - X_mean) / X_std
print(f"  Mean: {X_mean:.2f}, Std: {X_std:.2f}")

# One-hot encode labels
y_benign_cat = to_categorical(y_benign_remapped, num_classes=5)

# Split data
print("\n✂️ Splitting data...")
X_train, X_test, y_train, y_test = train_test_split(
    X_benign, y_benign_cat, 
    test_size=0.2, 
    random_state=42,
    stratify=y_benign_remapped
)
print(f"  Training: {len(X_train)} samples")
print(f"  Testing: {len(X_test)} samples")

# Compute class weights for imbalanced data
print("\n⚖️ Computing class weights...")
class_weights = compute_class_weight(
    'balanced',
    classes=np.unique(y_benign_remapped),
    y=y_benign_remapped
)
class_weight_dict = {i: weight for i, weight in enumerate(class_weights)}
print("  Class weights:")
for i, weight in class_weight_dict.items():
    print(f"    {BENIGN_CLASS_NAMES[i]}: {weight:.2f}")

# Heavy data augmentation for benign conditions
print("\n🎨 Setting up data augmentation...")
datagen = ImageDataGenerator(
    rotation_range=40,
    width_shift_range=0.3,
    height_shift_range=0.3,
    shear_range=0.3,
    zoom_range=0.3,
    horizontal_flip=True,
    vertical_flip=True,
    fill_mode='nearest',
    brightness_range=[0.7, 1.3]
)

# Build model - MobileNetV2 with custom head
print("\n🏗️ Building benign specialist model...")
base_model = keras.applications.MobileNetV2(
    input_shape=(IMG_SIZE, IMG_SIZE, 3),
    include_top=False,
    weights='imagenet'
)

# Freeze base model initially
base_model.trainable = False

# Custom classification head
model = Sequential([
    base_model,
    GlobalAveragePooling2D(),
    BatchNormalization(),
    Dense(256, activation='relu'),
    Dropout(0.5),
    BatchNormalization(),
    Dense(128, activation='relu'),
    Dropout(0.4),
    Dense(5, activation='softmax')  # 5 benign classes
])

# Compile
model.compile(
    optimizer=Adam(learning_rate=0.001),
    loss='categorical_crossentropy',
    metrics=['accuracy']
)

print("\n📋 Model Summary:")
model.summary()

# Callbacks
callbacks = [
    ReduceLROnPlateau(
        monitor='val_loss',
        factor=0.5,
        patience=3,
        min_lr=1e-7,
        verbose=1
    ),
    EarlyStopping(
        monitor='val_loss',
        patience=8,
        restore_best_weights=True,
        verbose=1
    ),
    ModelCheckpoint(
        MODEL_SAVE_PATH,
        monitor='val_accuracy',
        save_best_only=True,
        verbose=1
    )
]

# Phase 1: Train with frozen base
print("\n" + "=" * 60)
print("PHASE 1: Training with frozen base model")
print("=" * 60)

history1 = model.fit(
    datagen.flow(X_train, y_train, batch_size=BATCH_SIZE),
    validation_data=(X_test, y_test),
    epochs=20,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=1
)

# Phase 2: Fine-tune with unfrozen base
print("\n" + "=" * 60)
print("PHASE 2: Fine-tuning with unfrozen base model")
print("=" * 60)

# Unfreeze base model
base_model.trainable = True

# Recompile with lower learning rate
model.compile(
    optimizer=Adam(learning_rate=0.0001),
    loss='categorical_crossentropy',
    metrics=['accuracy']
)

history2 = model.fit(
    datagen.flow(X_train, y_train, batch_size=BATCH_SIZE),
    validation_data=(X_test, y_test),
    epochs=30,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=1
)

# Evaluate
print("\n" + "=" * 60)
print("FINAL EVALUATION")
print("=" * 60)

test_loss, test_acc = model.evaluate(X_test, y_test, verbose=0)
print(f"\n✅ Test Accuracy: {test_acc*100:.2f}%")
print(f"✅ Test Loss: {test_loss:.4f}")

# Per-class accuracy
y_pred = model.predict(X_test)
y_pred_classes = np.argmax(y_pred, axis=1)
y_true_classes = np.argmax(y_test, axis=1)

print("\n📊 Per-Class Accuracy:")
for i in range(5):
    mask = y_true_classes == i
    if mask.sum() > 0:
        class_acc = (y_pred_classes[mask] == i).sum() / mask.sum()
        print(f"  {BENIGN_CLASS_NAMES[i]}: {class_acc*100:.2f}%")

# Save model
print(f"\n💾 Model saved to: {MODEL_SAVE_PATH}")

# Plot training history
print("\n📈 Generating training plots...")
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5))

# Combine histories
all_acc = history1.history['accuracy'] + history2.history['accuracy']
all_val_acc = history1.history['val_accuracy'] + history2.history['val_accuracy']
all_loss = history1.history['loss'] + history2.history['loss']
all_val_loss = history1.history['val_loss'] + history2.history['val_loss']

# Accuracy plot
ax1.plot(all_acc, label='Training Accuracy')
ax1.plot(all_val_acc, label='Validation Accuracy')
ax1.axvline(x=20, color='r', linestyle='--', label='Fine-tuning starts')
ax1.set_title('Benign Specialist - Accuracy')
ax1.set_xlabel('Epoch')
ax1.set_ylabel('Accuracy')
ax1.legend()
ax1.grid(True)

# Loss plot
ax2.plot(all_loss, label='Training Loss')
ax2.plot(all_val_loss, label='Validation Loss')
ax2.axvline(x=20, color='r', linestyle='--', label='Fine-tuning starts')
ax2.set_title('Benign Specialist - Loss')
ax2.set_xlabel('Epoch')
ax2.set_ylabel('Loss')
ax2.legend()
ax2.grid(True)

plt.tight_layout()
plt.savefig('../logs/benign_specialist_training.png', dpi=300, bbox_inches='tight')
print("✅ Training plots saved to: ../logs/benign_specialist_training.png")

print("\n" + "=" * 60)
print("✅ BENIGN SPECIALIST TRAINING COMPLETE!")
print("=" * 60)
print(f"\nModel saved at: {MODEL_SAVE_PATH}")
print(f"Test Accuracy: {test_acc*100:.2f}%")
print("\nNext steps:")
print("1. Test the model with benign images")
print("2. Integrate with main ensemble system")
print("3. Compare with original model performance")
