"""
Quick Retraining Script for Skin Cancer Classification
This is a simplified version that you can run immediately to improve your models.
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

# ============================================================================
# CONFIGURATION - UPDATE THESE PATHS
# ============================================================================
# Download dataset from: https://drive.google.com/file/d/1PzFAhIJZbW_ApsxYNeCHwY2MY1gBRN44/view?usp=share_link
# Save it to the 'data' folder and update the path below:
DATA_CSV_PATH = r'C:\Users\Kenneth.Vuppati\Downloads\hmnist_64_64_RGB.csv'
OUTPUT_MODEL_PATH = '../models/improved_model.h5'

# Model parameters
IMG_SIZE = 224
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

# ============================================================================
# FUNCTIONS
# ============================================================================

def load_data(csv_path):
    """Load and preprocess data"""
    print("Loading data from CSV...")
    df = pd.read_csv(csv_path)
    
    X = df.drop('label', axis=1).values
    y = df['label'].values
    
    # Reshape to images
    X = X.reshape(-1, 64, 64, 3)
    
    # Resize to target size
    print(f"Resizing images to {IMG_SIZE}x{IMG_SIZE}...")
    X_resized = []
    for i in range(len(X)):
        img = tf.image.resize(X[i], [IMG_SIZE, IMG_SIZE]).numpy()
        X_resized.append(img)
        if (i + 1) % 1000 == 0:
            print(f"  Processed {i + 1}/{len(X)} images")
    
    X_resized = np.array(X_resized) / 255.0  # Normalize
    
    print(f"\nData loaded: {X_resized.shape}")
    print(f"Labels: {y.shape}")
    
    # Show class distribution
    unique, counts = np.unique(y, return_counts=True)
    print("\nClass distribution:")
    for cls, count in zip(unique, counts):
        print(f"  {CLASS_NAMES[cls]}: {count} ({count/len(y)*100:.1f}%)")
    
    return X_resized, y


def create_augmentation_layer():
    """Create data augmentation layer"""
    return keras.Sequential([
        layers.RandomFlip("horizontal_and_vertical"),
        layers.RandomRotation(0.3),
        layers.RandomZoom(0.2),
        layers.RandomContrast(0.2),
    ])


def build_model(num_classes):
    """Build improved model with EfficientNet"""
    print("\nBuilding model...")
    
    # Load pre-trained base
    base_model = EfficientNetB0(
        include_top=False,
        weights='imagenet',
        input_shape=(IMG_SIZE, IMG_SIZE, 3)
    )
    base_model.trainable = False  # Freeze initially
    
    # Build model
    inputs = keras.Input(shape=(IMG_SIZE, IMG_SIZE, 3))
    
    # Data augmentation (only during training)
    x = create_augmentation_layer()(inputs)
    
    # Base model
    x = base_model(x, training=False)
    
    # Custom head
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.BatchNormalization()(x)
    x = layers.Dropout(0.5)(x)
    x = layers.Dense(256, activation='relu')(x)
    x = layers.BatchNormalization()(x)
    x = layers.Dropout(0.3)(x)
    x = layers.Dense(128, activation='relu')(x)
    x = layers.Dropout(0.2)(x)
    outputs = layers.Dense(num_classes, activation='softmax')(x)
    
    model = Model(inputs, outputs)
    
    print("Model built successfully!")
    return model, base_model


def train_model(model, base_model, X_train, y_train, X_val, y_val, class_weights):
    """Train the model"""
    
    # Compile
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=LEARNING_RATE),
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy']
    )
    
    print("\n" + "="*60)
    print("PHASE 1: Training custom layers (15 epochs)")
    print("="*60)
    
    # Callbacks
    callbacks = [
        keras.callbacks.EarlyStopping(
            monitor='val_loss',
            patience=5,
            restore_best_weights=True
        ),
        keras.callbacks.ReduceLROnPlateau(
            monitor='val_loss',
            factor=0.5,
            patience=3,
            min_lr=1e-7
        )
    ]
    
    # Phase 1: Train head only
    history1 = model.fit(
        X_train, y_train,
        batch_size=BATCH_SIZE,
        epochs=15,
        validation_data=(X_val, y_val),
        class_weight=class_weights,
        callbacks=callbacks
    )
    
    print("\n" + "="*60)
    print("PHASE 2: Fine-tuning (remaining epochs)")
    print("="*60)
    
    # Phase 2: Unfreeze and fine-tune
    base_model.trainable = True
    
    # Freeze early layers
    for layer in base_model.layers[:-20]:
        layer.trainable = False
    
    # Recompile with lower learning rate
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=LEARNING_RATE / 10),
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy']
    )
    
    history2 = model.fit(
        X_train, y_train,
        batch_size=BATCH_SIZE,
        epochs=EPOCHS - 15,
        validation_data=(X_val, y_val),
        class_weight=class_weights,
        callbacks=callbacks
    )
    
    return model, history1, history2


def evaluate_model(model, X_test, y_test):
    """Evaluate the model"""
    print("\n" + "="*60)
    print("EVALUATING MODEL")
    print("="*60)
    
    # Get predictions
    y_pred_probs = model.predict(X_test)
    y_pred = np.argmax(y_pred_probs, axis=1)
    
    # Overall accuracy
    accuracy = np.mean(y_pred == y_test)
    print(f"\nOverall Accuracy: {accuracy:.4f}")
    
    # Per-class accuracy
    print("\nPer-class Performance:")
    for i, class_name in enumerate(CLASS_NAMES):
        mask = y_test == i
        if mask.sum() > 0:
            class_acc = (y_pred[mask] == i).sum() / mask.sum()
            total = mask.sum()
            correct = (y_pred[mask] == i).sum()
            print(f"  {class_name:25s}: {class_acc:.4f} ({correct}/{total})")


def main():
    """Main training pipeline"""
    print("="*60)
    print("SKIN CANCER MODEL RETRAINING")
    print("="*60)
    
    # Check if data path is set
    if 'path/to' in DATA_CSV_PATH:
        print("\n⚠️  ERROR: Please update DATA_CSV_PATH in the script!")
        print("   Set it to the path of your hmnist_64_64_RGB.csv file")
        return
    
    # Set seeds
    np.random.seed(42)
    tf.random.set_seed(42)
    
    # Load data
    X, y = load_data(DATA_CSV_PATH)
    
    # Split data
    X_temp, X_test, y_temp, y_test = train_test_split(
        X, y, test_size=0.15, random_state=42, stratify=y
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_temp, y_temp, test_size=0.15, random_state=42, stratify=y_temp
    )
    
    print(f"\nData splits:")
    print(f"  Training:   {len(X_train):5d} samples")
    print(f"  Validation: {len(X_val):5d} samples")
    print(f"  Test:       {len(X_test):5d} samples")
    
    # Compute class weights (to handle imbalance)
    print("\nComputing class weights...")
    classes = np.unique(y_train)
    weights = compute_class_weight('balanced', classes=classes, y=y_train)
    class_weights = dict(zip(classes, weights))
    
    # Extra weight for critical classes (malignant cancers)
    class_weights[1] *= 1.5  # Basal Cell Carcinoma
    class_weights[6] *= 2.0  # Melanoma (most dangerous)
    
    print("Class weights:")
    for cls, weight in class_weights.items():
        print(f"  {CLASS_NAMES[cls]:25s}: {weight:.3f}")
    
    # Build model
    model, base_model = build_model(len(CLASS_NAMES))
    
    # Train model
    model, hist1, hist2 = train_model(
        model, base_model,
        X_train, y_train,
        X_val, y_val,
        class_weights
    )
    
    # Evaluate
    evaluate_model(model, X_test, y_test)
    
    # Save model
    print(f"\nSaving model to: {OUTPUT_MODEL_PATH}")
    os.makedirs(os.path.dirname(OUTPUT_MODEL_PATH), exist_ok=True)
    model.save(OUTPUT_MODEL_PATH)
    
    print("\n" + "="*60)
    print("✅ TRAINING COMPLETE!")
    print("="*60)
    print(f"\nYour improved model is saved at:")
    print(f"  {OUTPUT_MODEL_PATH}")
    print(f"\nTo use it, update your Flask app to load this model.")


if __name__ == "__main__":
    main()
