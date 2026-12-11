"""
Memory-Efficient Training Script for Skin Cancer Classification
Uses data generators to avoid loading all images into memory at once
"""

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras
from keras import layers, Model
from keras.applications import EfficientNetB0
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
import os

# Configuration
DATA_CSV_PATH = r'C:\Users\Kenneth.Vuppati\Downloads\hmnist_64_64_RGB.csv'
OUTPUT_MODEL_PATH = '../models/improved_model.h5'
IMG_SIZE = 128  # Reduced from 224 to save memory
BATCH_SIZE = 32
EPOCHS = 30
LEARNING_RATE = 0.0001

CLASS_NAMES = [
    'Actinic Keratoses',
    'Basal Cell Carcinoma', 
    'Benign Keratosis',
    'Dermatofibroma',
    'Melanocytic nevi',
    'Vascular Lesions',
    'Melanoma'
]

print("="*60)
print("MEMORY-EFFICIENT SKIN CANCER MODEL TRAINING")
print("="*60)

# Load data
print("\n1. Loading data...")
df = pd.read_csv(DATA_CSV_PATH)
print(f"   Loaded {len(df)} samples")

# Split features and labels
X_raw = df.drop('label', axis=1).values
y = df['label'].values

# Split data
print("\n2. Splitting data...")
X_train_raw, X_temp_raw, y_train, y_temp = train_test_split(
    X_raw, y, test_size=0.3, random_state=42, stratify=y
)
X_val_raw, X_test_raw, y_val, y_test = train_test_split(
    X_temp_raw, y_temp, test_size=0.5, random_state=42, stratify=y_temp
)

print(f"   Training: {len(X_train_raw)} samples")
print(f"   Validation: {len(X_val_raw)} samples")
print(f"   Test: {len(X_test_raw)} samples")

# Data generator class
class DataGenerator(keras.utils.Sequence):
    def __init__(self, X_raw, y, batch_size, img_size, augment=False):
        self.X_raw = X_raw
        self.y = y
        self.batch_size = batch_size
        self.img_size = img_size
        self.augment = augment
        self.indexes = np.arange(len(self.X_raw))
        
    def __len__(self):
        return int(np.ceil(len(self.X_raw) / self.batch_size))
    
    def __getitem__(self, index):
        batch_indexes = self.indexes[index * self.batch_size:(index + 1) * self.batch_size]
        X_batch = self._process_batch(batch_indexes)
        y_batch = self.y[batch_indexes]
        return X_batch, y_batch
    
    def _process_batch(self, batch_indexes):
        X_batch = []
        for idx in batch_indexes:
            # Reshape from flat to 64x64x3
            img = self.X_raw[idx].reshape(64, 64, 3).astype('float32')
            # Normalize
            img = img / 255.0
            # Resize to target size
            img = tf.image.resize(img, [self.img_size, self.img_size]).numpy()
            
            # Data augmentation for training
            if self.augment:
                if np.random.random() > 0.5:
                    img = np.fliplr(img)
                if np.random.random() > 0.5:
                    img = np.flipud(img)
                # Random rotation
                k = np.random.randint(0, 4)
                img = np.rot90(img, k)
                # Random brightness
                img = img * np.random.uniform(0.8, 1.2)
                img = np.clip(img, 0, 1)
            
            X_batch.append(img)
        
        return np.array(X_batch)
    
    def on_epoch_end(self):
        if self.augment:
            np.random.shuffle(self.indexes)

print("\n3. Creating data generators...")
train_gen = DataGenerator(X_train_raw, y_train, BATCH_SIZE, IMG_SIZE, augment=True)
val_gen = DataGenerator(X_val_raw, y_val, BATCH_SIZE, IMG_SIZE, augment=False)
test_gen = DataGenerator(X_test_raw, y_test, BATCH_SIZE, IMG_SIZE, augment=False)

# Compute class weights
print("\n4. Computing class weights...")
class_weights = compute_class_weight('balanced', classes=np.unique(y_train), y=y_train)
class_weight_dict = dict(enumerate(class_weights))

# Extra weight for critical classes
class_weight_dict[1] *= 1.5  # Basal Cell Carcinoma
class_weight_dict[6] *= 2.0  # Melanoma (most dangerous)

print("   Class weights:")
for i, name in enumerate(CLASS_NAMES):
    print(f"   {i}. {name:25s}: {class_weight_dict[i]:.2f}")

# Build model
print("\n5. Building model...")
base_model = EfficientNetB0(
    include_top=False,
    weights='imagenet',
    input_shape=(IMG_SIZE, IMG_SIZE, 3)
)
base_model.trainable = False

inputs = keras.Input(shape=(IMG_SIZE, IMG_SIZE, 3))
x = base_model(inputs, training=False)
x = layers.GlobalAveragePooling2D()(x)
x = layers.Dropout(0.3)(x)
x = layers.Dense(256, activation='relu')(x)
x = layers.Dropout(0.3)(x)
outputs = layers.Dense(7, activation='softmax')(x)

model = Model(inputs, outputs)

model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=LEARNING_RATE),
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

print(f"   Model built with {model.count_params():,} parameters")

# Callbacks
callbacks = [
    keras.callbacks.ModelCheckpoint(
        OUTPUT_MODEL_PATH,
        monitor='val_accuracy',
        save_best_only=True,
        verbose=1
    ),
    keras.callbacks.EarlyStopping(
        monitor='val_loss',
        patience=5,
        restore_best_weights=True,
        verbose=1
    ),
    keras.callbacks.ReduceLROnPlateau(
        monitor='val_loss',
        factor=0.5,
        patience=3,
        min_lr=1e-7,
        verbose=1
    )
]

# Phase 1: Train classifier head
print("\n6. Phase 1: Training classifier head...")
print(f"   Epochs: {EPOCHS // 2}")
history1 = model.fit(
    train_gen,
    validation_data=val_gen,
    epochs=EPOCHS // 2,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=1
)

# Phase 2: Fine-tune entire model
print("\n7. Phase 2: Fine-tuning entire model...")
base_model.trainable = True
for layer in base_model.layers[:-20]:
    layer.trainable = False

model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=LEARNING_RATE / 10),
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

print(f"   Epochs: {EPOCHS // 2}")
history2 = model.fit(
    train_gen,
    validation_data=val_gen,
    epochs=EPOCHS // 2,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=1
)

# Evaluate
print("\n8. Evaluating on test set...")
test_loss, test_acc = model.evaluate(test_gen, verbose=0)
print(f"   Test Accuracy: {test_acc*100:.2f}%")
print(f"   Test Loss: {test_loss:.4f}")

# Per-class evaluation
print("\n9. Per-class evaluation...")
y_pred = []
y_true = []
for i in range(len(test_gen)):
    X_batch, y_batch = test_gen[i]
    pred_batch = model.predict(X_batch, verbose=0)
    y_pred.extend(np.argmax(pred_batch, axis=1))
    y_true.extend(y_batch)

from sklearn.metrics import classification_report
print("\nClassification Report:")
print(classification_report(y_true, y_pred, target_names=CLASS_NAMES, digits=3))

print("\n" + "="*60)
print("TRAINING COMPLETE!")
print("="*60)
print(f"Model saved to: {OUTPUT_MODEL_PATH}")
print(f"Final test accuracy: {test_acc*100:.2f}%")
