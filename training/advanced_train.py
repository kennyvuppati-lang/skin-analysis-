"""
Advanced Training Script for Skin Cancer Classification
Uses best practices for medical imaging with severe class imbalance
"""

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras
from keras import layers, Model
from keras.applications import EfficientNetB0, MobileNetV2
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns

# Configuration
DATA_CSV_PATH = r'C:\Users\Kenneth.Vuppati\Downloads\hmnist_64_64_RGB.csv'
OUTPUT_MODEL_PATH = '../models/improved_model.h5'
IMG_SIZE = 96  # Balanced size
BATCH_SIZE = 32
EPOCHS = 50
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
print("ADVANCED SKIN CANCER CLASSIFICATION TRAINING")
print("="*70)

# Load data
print("\n1. Loading data...")
df = pd.read_csv(DATA_CSV_PATH)
print(f"   Loaded {len(df)} samples")

X_raw = df.drop('label', axis=1).values.astype('float32')
y = df['label'].values

# Reshape and normalize
print("\n2. Preprocessing...")
X = X_raw.reshape(-1, 64, 64, 3) / 255.0

# Split data with stratification
print("\n3. Splitting data (stratified)...")
X_train, X_temp, y_train, y_temp = train_test_split(
    X, y, test_size=0.25, random_state=42, stratify=y
)
X_val, X_test, y_val, y_test = train_test_split(
    X_temp, y_temp, test_size=0.5, random_state=42, stratify=y_temp
)

print(f"   Training: {len(X_train)} samples")
print(f"   Validation: {len(X_val)} samples")
print(f"   Test: {len(X_test)} samples")

# Resize images for better feature extraction
print("\n4. Resizing images...")
X_train_resized = tf.image.resize(X_train, [IMG_SIZE, IMG_SIZE]).numpy()
X_val_resized = tf.image.resize(X_val, [IMG_SIZE, IMG_SIZE]).numpy()
X_test_resized = tf.image.resize(X_test, [IMG_SIZE, IMG_SIZE]).numpy()

# Compute class weights with extra emphasis on rare/critical classes
print("\n5. Computing balanced class weights...")
class_weights = compute_class_weight('balanced', classes=np.unique(y_train), y=y_train)
class_weight_dict = dict(enumerate(class_weights))

# Boost critical malignant classes even more
class_weight_dict[1] *= 2.0  # Basal Cell Carcinoma
class_weight_dict[6] *= 3.0  # Melanoma (most dangerous)
class_weight_dict[3] *= 1.5  # Dermatofibroma (rare)
class_weight_dict[5] *= 1.5  # Vascular Lesions (rare)

print("   Adjusted class weights:")
for i, name in enumerate(CLASS_NAMES):
    print(f"   {i}. {name:25s}: {class_weight_dict[i]:.2f}")

# Advanced data augmentation
print("\n6. Setting up advanced data augmentation...")
data_augmentation = keras.Sequential([
    layers.RandomFlip("horizontal_and_vertical"),
    layers.RandomRotation(0.3),
    layers.RandomZoom(0.2),
    layers.RandomContrast(0.2),
    layers.RandomBrightness(0.2),
])

# Build improved model with better architecture
print("\n7. Building advanced model...")

def create_model():
    # Input
    inputs = keras.Input(shape=(IMG_SIZE, IMG_SIZE, 3))
    
    # Data augmentation (only during training)
    x = data_augmentation(inputs)
    
    # Use MobileNetV2 as backbone (lighter and often better for medical images)
    base_model = MobileNetV2(
        include_top=False,
        weights='imagenet',
        input_shape=(IMG_SIZE, IMG_SIZE, 3)
    )
    
    # Freeze base model initially
    base_model.trainable = False
    
    # Pass through base model
    x = base_model(x, training=False)
    
    # Custom classification head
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
    
    # Output layer
    outputs = layers.Dense(7, activation='softmax')(x)
    
    model = Model(inputs, outputs)
    return model, base_model

model, base_model = create_model()

# Compile with focal loss-like approach (helps with imbalance)
model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=INITIAL_LR),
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
        mode='max',
        verbose=1
    ),
    keras.callbacks.EarlyStopping(
        monitor='val_loss',
        patience=10,
        restore_best_weights=True,
        verbose=1
    ),
    keras.callbacks.ReduceLROnPlateau(
        monitor='val_loss',
        factor=0.5,
        patience=5,
        min_lr=1e-7,
        verbose=1
    ),
    keras.callbacks.LearningRateScheduler(
        lambda epoch: INITIAL_LR * (0.95 ** epoch),
        verbose=0
    )
]

# Phase 1: Train only the classification head
print("\n8. PHASE 1: Training classification head...")
print(f"   Epochs: {EPOCHS // 2}")
print(f"   Base model frozen: Yes")

history1 = model.fit(
    X_train_resized, y_train,
    validation_data=(X_val_resized, y_val),
    epochs=EPOCHS // 2,
    batch_size=BATCH_SIZE,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=1
)

# Phase 2: Fine-tune the entire model
print("\n9. PHASE 2: Fine-tuning entire model...")
print(f"   Unfreezing last 30 layers of base model...")

# Unfreeze the base model
base_model.trainable = True

# Freeze all layers except the last 30
for layer in base_model.layers[:-30]:
    layer.trainable = False

# Recompile with lower learning rate
model.compile(
    optimizer=keras.optimizers.Adam(learning_rate=INITIAL_LR / 10),
    loss='sparse_categorical_crossentropy',
    metrics=['accuracy']
)

print(f"   Trainable parameters: {sum([tf.size(w).numpy() for w in model.trainable_weights]):,}")

history2 = model.fit(
    X_train_resized, y_train,
    validation_data=(X_val_resized, y_val),
    epochs=EPOCHS // 2,
    batch_size=BATCH_SIZE,
    class_weight=class_weight_dict,
    callbacks=callbacks,
    verbose=1
)

# Evaluate on test set
print("\n10. Evaluating on test set...")
test_loss, test_acc = model.evaluate(X_test_resized, y_test, verbose=0)

print(f"   Test Loss: {test_loss:.4f}")
print(f"   Test Accuracy: {test_acc*100:.2f}%")

# Detailed per-class evaluation
print("\n11. Per-class evaluation...")
y_pred_probs = model.predict(X_test_resized, verbose=0)
y_pred = np.argmax(y_pred_probs, axis=1)

print("\nClassification Report:")
print(classification_report(y_test, y_pred, target_names=CLASS_NAMES, digits=3))

# Per-class accuracy
print("\nPer-class accuracy:")
for i, name in enumerate(CLASS_NAMES):
    mask = y_test == i
    if mask.sum() > 0:
        class_acc = (y_pred[mask] == i).sum() / mask.sum()
        print(f"   {i}. {name:25s}: {class_acc*100:5.2f}% ({mask.sum()} samples)")

# Confusion matrix
print("\n12. Creating visualizations...")
cm = confusion_matrix(y_test, y_pred)

plt.figure(figsize=(12, 10))
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', 
            xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES,
            cbar_kws={'label': 'Count'})
plt.title('Confusion Matrix - Test Set', fontsize=14, fontweight='bold')
plt.ylabel('True Label', fontsize=12)
plt.xlabel('Predicted Label', fontsize=12)
plt.xticks(rotation=45, ha='right')
plt.yticks(rotation=0)
plt.tight_layout()
plt.savefig('confusion_matrix.png', dpi=150, bbox_inches='tight')
print("   Confusion matrix saved to: confusion_matrix.png")

# Training history
fig, axes = plt.subplots(2, 2, figsize=(15, 12))

# Combine histories
all_history = {
    'accuracy': history1.history['accuracy'] + history2.history['accuracy'],
    'val_accuracy': history1.history['val_accuracy'] + history2.history['val_accuracy'],
    'loss': history1.history['loss'] + history2.history['loss'],
    'val_loss': history1.history['val_loss'] + history2.history['val_loss']
}

# Accuracy
axes[0, 0].plot(all_history['accuracy'], label='Train', linewidth=2)
axes[0, 0].plot(all_history['val_accuracy'], label='Validation', linewidth=2)
axes[0, 0].axvline(x=len(history1.history['accuracy']), color='r', linestyle='--', 
                   label='Fine-tuning starts', alpha=0.7)
axes[0, 0].set_title('Model Accuracy', fontsize=12, fontweight='bold')
axes[0, 0].set_xlabel('Epoch')
axes[0, 0].set_ylabel('Accuracy')
axes[0, 0].legend()
axes[0, 0].grid(True, alpha=0.3)

# Loss
axes[0, 1].plot(all_history['loss'], label='Train', linewidth=2)
axes[0, 1].plot(all_history['val_loss'], label='Validation', linewidth=2)
axes[0, 1].axvline(x=len(history1.history['loss']), color='r', linestyle='--', 
                   label='Fine-tuning starts', alpha=0.7)
axes[0, 1].set_title('Model Loss', fontsize=12, fontweight='bold')
axes[0, 1].set_xlabel('Epoch')
axes[0, 1].set_ylabel('Loss')
axes[0, 1].legend()
axes[0, 1].grid(True, alpha=0.3)

# Class distribution
axes[1, 0].bar(range(7), [np.sum(y_test == i) for i in range(7)], color='steelblue', alpha=0.7)
axes[1, 0].set_title('Test Set Class Distribution', fontsize=12, fontweight='bold')
axes[1, 0].set_xlabel('Class')
axes[1, 0].set_ylabel('Count')
axes[1, 0].set_xticks(range(7))
axes[1, 0].set_xticklabels([f'{i}' for i in range(7)])
axes[1, 0].grid(True, alpha=0.3, axis='y')

# Per-class accuracy bar chart
class_accuracies = []
for i in range(7):
    mask = y_test == i
    if mask.sum() > 0:
        class_acc = (y_pred[mask] == i).sum() / mask.sum()
        class_accuracies.append(class_acc * 100)
    else:
        class_accuracies.append(0)

colors = ['red' if i in [1, 6] else 'steelblue' for i in range(7)]
axes[1, 1].bar(range(7), class_accuracies, color=colors, alpha=0.7)
axes[1, 1].set_title('Per-Class Accuracy (Red = Malignant)', fontsize=12, fontweight='bold')
axes[1, 1].set_xlabel('Class')
axes[1, 1].set_ylabel('Accuracy (%)')
axes[1, 1].set_xticks(range(7))
axes[1, 1].set_xticklabels([f'{i}' for i in range(7)])
axes[1, 1].axhline(y=test_acc*100, color='green', linestyle='--', 
                   label=f'Overall: {test_acc*100:.1f}%', linewidth=2)
axes[1, 1].legend()
axes[1, 1].grid(True, alpha=0.3, axis='y')

plt.tight_layout()
plt.savefig('training_results.png', dpi=150, bbox_inches='tight')
print("   Training results saved to: training_results.png")

# Save prediction confidence analysis
print("\n13. Analyzing prediction confidence...")
confidence_scores = np.max(y_pred_probs, axis=1)
correct_predictions = (y_pred == y_test)

print(f"   Average confidence (correct): {confidence_scores[correct_predictions].mean():.3f}")
print(f"   Average confidence (incorrect): {confidence_scores[~correct_predictions].mean():.3f}")

# Critical class performance
print("\n14. Critical malignant class performance:")
for class_idx, class_name in [(1, 'Basal Cell Carcinoma'), (6, 'Melanoma')]:
    mask = y_test == class_idx
    if mask.sum() > 0:
        correct = (y_pred[mask] == class_idx).sum()
        total = mask.sum()
        recall = correct / total
        avg_conf = confidence_scores[mask].mean()
        print(f"   {class_name}:")
        print(f"      Recall: {recall*100:.2f}% ({correct}/{total})")
        print(f"      Avg confidence: {avg_conf:.3f}")

print("\n" + "="*70)
print("TRAINING COMPLETE!")
print("="*70)
print(f"Model saved to: {OUTPUT_MODEL_PATH}")
print(f"Final test accuracy: {test_acc*100:.2f}%")
print(f"Top-2 accuracy: {test_top2_acc*100:.2f}%")
print("\nKey improvements:")
print("- Used MobileNetV2 pre-trained on ImageNet")
print("- Two-phase training (head + fine-tuning)")
print("- Advanced data augmentation")
print("- Heavily weighted malignant classes")
print("- Regularization to prevent overfitting")
