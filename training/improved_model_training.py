"""
Improved Skin Cancer Classification Model Training Script
This script implements best practices for medical image classification:
- Class balancing with weighted loss
- Advanced data augmentation
- Transfer learning with fine-tuning
- Proper validation and metrics
- Model checkpointing
"""

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow import keras
from keras import layers, Model
from keras.applications import EfficientNetB3, DenseNet121, ResNet50V2
from keras.callbacks import ModelCheckpoint, EarlyStopping, ReduceLROnPlateau, TensorBoard
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime
import os

# Configuration
class Config:
    # Data parameters
    IMG_SIZE = 224  # Standard size for transfer learning models
    BATCH_SIZE = 32
    EPOCHS = 50
    
    # Class names
    CLASS_NAMES = [
        'Actinic Keratoses',
        'Basal Cell Carcinoma',
        'Benign Keratosis',
        'Dermatofibroma',
        'Melanocytic nevi',
        'Vascular Lesions',
        'Melanoma'
    ]
    
    # Critical classes (malignant) - we want to be extra careful with these
    CRITICAL_CLASSES = [1, 6]  # Basal Cell Carcinoma, Melanoma
    
    # Paths
    # Download from: https://drive.google.com/file/d/1PzFAhIJZbW_ApsxYNeCHwY2MY1gBRN44/view?usp=share_link
    DATA_PATH = r'C:\Users\Kenneth.Vuppati\Downloads\hmnist_64_64_RGB.csv'
    MODEL_SAVE_DIR = '../models/improved'
    LOGS_DIR = '../logs'
    
    # Training parameters
    LEARNING_RATE = 0.0001
    VALIDATION_SPLIT = 0.2
    TEST_SPLIT = 0.1

config = Config()

# Create directories
os.makedirs(config.MODEL_SAVE_DIR, exist_ok=True)
os.makedirs(config.LOGS_DIR, exist_ok=True)


def load_and_preprocess_data(csv_path):
    """Load data from CSV and preprocess"""
    print("Loading data...")
    df = pd.read_csv(csv_path)
    
    # Separate features and labels
    X = df.drop('label', axis=1).values
    y = df['label'].values
    
    # Reshape images
    X = X.reshape(-1, 64, 64, 3)
    
    # Resize to target size
    X_resized = np.zeros((X.shape[0], config.IMG_SIZE, config.IMG_SIZE, 3))
    for i in range(X.shape[0]):
        X_resized[i] = tf.image.resize(X[i], [config.IMG_SIZE, config.IMG_SIZE]).numpy()
    
    # Normalize to [0, 1]
    X_resized = X_resized / 255.0
    
    print(f"Data shape: {X_resized.shape}")
    print(f"Labels shape: {y.shape}")
    print(f"Number of classes: {len(np.unique(y))}")
    
    # Print class distribution
    unique, counts = np.unique(y, return_counts=True)
    print("\nClass distribution:")
    for cls, count in zip(unique, counts):
        print(f"  {config.CLASS_NAMES[cls]}: {count} ({count/len(y)*100:.2f}%)")
    
    return X_resized, y


def create_data_generators():
    """Create advanced data augmentation generators"""
    
    # Training augmentation - aggressive for better generalization
    train_datagen = ImageDataGenerator(
        rotation_range=40,
        width_shift_range=0.2,
        height_shift_range=0.2,
        shear_range=0.2,
        zoom_range=0.2,
        horizontal_flip=True,
        vertical_flip=True,
        fill_mode='nearest',
        brightness_range=[0.8, 1.2],
        channel_shift_range=20.0
    )
    
    # Validation - no augmentation
    val_datagen = ImageDataGenerator()
    
    return train_datagen, val_datagen


def compute_class_weights_custom(y, critical_classes):
    """
    Compute class weights with extra penalty for misclassifying critical classes
    """
    # Standard class weights
    classes = np.unique(y)
    weights = compute_class_weight('balanced', classes=classes, y=y)
    class_weights = dict(zip(classes, weights))
    
    # Increase weight for critical classes (malignant cancers)
    for cls in critical_classes:
        class_weights[cls] *= 2.0  # Double the importance
    
    print("\nClass weights:")
    for cls, weight in class_weights.items():
        marker = " (CRITICAL)" if cls in critical_classes else ""
        print(f"  {config.CLASS_NAMES[cls]}: {weight:.3f}{marker}")
    
    return class_weights


def build_efficientnet_model(num_classes):
    """Build EfficientNetB3 model with custom head"""
    base_model = EfficientNetB3(
        include_top=False,
        weights='imagenet',
        input_shape=(config.IMG_SIZE, config.IMG_SIZE, 3)
    )
    
    # Freeze base model initially
    base_model.trainable = False
    
    # Custom head
    inputs = keras.Input(shape=(config.IMG_SIZE, config.IMG_SIZE, 3))
    x = base_model(inputs, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.BatchNormalization()(x)
    x = layers.Dropout(0.5)(x)
    x = layers.Dense(512, activation='relu')(x)
    x = layers.BatchNormalization()(x)
    x = layers.Dropout(0.3)(x)
    x = layers.Dense(256, activation='relu')(x)
    x = layers.Dropout(0.2)(x)
    outputs = layers.Dense(num_classes, activation='softmax')(x)
    
    model = Model(inputs, outputs)
    return model, base_model


def build_densenet_model(num_classes):
    """Build DenseNet121 model with custom head"""
    base_model = DenseNet121(
        include_top=False,
        weights='imagenet',
        input_shape=(config.IMG_SIZE, config.IMG_SIZE, 3)
    )
    
    base_model.trainable = False
    
    inputs = keras.Input(shape=(config.IMG_SIZE, config.IMG_SIZE, 3))
    x = base_model(inputs, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.BatchNormalization()(x)
    x = layers.Dropout(0.5)(x)
    x = layers.Dense(512, activation='relu')(x)
    x = layers.BatchNormalization()(x)
    x = layers.Dropout(0.3)(x)
    outputs = layers.Dense(num_classes, activation='softmax')(x)
    
    model = Model(inputs, outputs)
    return model, base_model


def train_model(model, base_model, X_train, y_train, X_val, y_val, 
                class_weights, model_name):
    """Train model with two-phase approach"""
    
    print(f"\n{'='*60}")
    print(f"Training {model_name}")
    print(f"{'='*60}\n")
    
    # Compile model
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=config.LEARNING_RATE),
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy', 
                 keras.metrics.Precision(name='precision'),
                 keras.metrics.Recall(name='recall')]
    )
    
    # Callbacks
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    model_path = os.path.join(config.MODEL_SAVE_DIR, f'{model_name}_{timestamp}.h5')
    
    callbacks = [
        ModelCheckpoint(
            model_path,
            monitor='val_loss',
            save_best_only=True,
            verbose=1
        ),
        EarlyStopping(
            monitor='val_loss',
            patience=10,
            restore_best_weights=True,
            verbose=1
        ),
        ReduceLROnPlateau(
            monitor='val_loss',
            factor=0.5,
            patience=5,
            min_lr=1e-7,
            verbose=1
        ),
        TensorBoard(
            log_dir=os.path.join(config.LOGS_DIR, f'{model_name}_{timestamp}'),
            histogram_freq=1
        )
    ]
    
    # Phase 1: Train only the head
    print("\nPhase 1: Training custom head...")
    history1 = model.fit(
        X_train, y_train,
        batch_size=config.BATCH_SIZE,
        epochs=15,
        validation_data=(X_val, y_val),
        class_weight=class_weights,
        callbacks=callbacks,
        verbose=1
    )
    
    # Phase 2: Fine-tune the entire model
    print("\nPhase 2: Fine-tuning entire model...")
    base_model.trainable = True
    
    # Freeze early layers, fine-tune later layers
    for layer in base_model.layers[:-30]:
        layer.trainable = False
    
    # Recompile with lower learning rate
    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=config.LEARNING_RATE / 10),
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy',
                 keras.metrics.Precision(name='precision'),
                 keras.metrics.Recall(name='recall')]
    )
    
    history2 = model.fit(
        X_train, y_train,
        batch_size=config.BATCH_SIZE,
        epochs=config.EPOCHS - 15,
        validation_data=(X_val, y_val),
        class_weight=class_weights,
        callbacks=callbacks,
        verbose=1
    )
    
    return model, history1, history2, model_path


def evaluate_model(model, X_test, y_test, model_name):
    """Comprehensive model evaluation"""
    print(f"\n{'='*60}")
    print(f"Evaluating {model_name}")
    print(f"{'='*60}\n")
    
    # Predictions
    y_pred_probs = model.predict(X_test)
    y_pred = np.argmax(y_pred_probs, axis=1)
    
    # Classification report
    print("\nClassification Report:")
    print(classification_report(y_test, y_pred, 
                                target_names=config.CLASS_NAMES,
                                digits=4))
    
    # Confusion matrix
    cm = confusion_matrix(y_test, y_pred)
    plt.figure(figsize=(12, 10))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues',
                xticklabels=config.CLASS_NAMES,
                yticklabels=config.CLASS_NAMES)
    plt.title(f'Confusion Matrix - {model_name}')
    plt.ylabel('True Label')
    plt.xlabel('Predicted Label')
    plt.xticks(rotation=45, ha='right')
    plt.yticks(rotation=0)
    plt.tight_layout()
    plt.savefig(os.path.join(config.MODEL_SAVE_DIR, f'{model_name}_confusion_matrix.png'))
    plt.close()
    
    # Per-class accuracy
    print("\nPer-class Accuracy:")
    for i, class_name in enumerate(config.CLASS_NAMES):
        class_mask = y_test == i
        if class_mask.sum() > 0:
            class_acc = (y_pred[class_mask] == i).sum() / class_mask.sum()
            marker = " (CRITICAL)" if i in config.CRITICAL_CLASSES else ""
            print(f"  {class_name}: {class_acc:.4f}{marker}")
    
    return y_pred, y_pred_probs


def plot_training_history(history1, history2, model_name):
    """Plot training history"""
    # Combine histories
    metrics = ['loss', 'accuracy', 'precision', 'recall']
    
    fig, axes = plt.subplots(2, 2, figsize=(15, 12))
    axes = axes.ravel()
    
    for idx, metric in enumerate(metrics):
        # Combine phase 1 and phase 2
        train_metric = history1.history[metric] + history2.history[metric]
        val_metric = history1.history[f'val_{metric}'] + history2.history[f'val_{metric}']
        
        axes[idx].plot(train_metric, label=f'Train {metric}')
        axes[idx].plot(val_metric, label=f'Val {metric}')
        axes[idx].axvline(x=len(history1.history[metric]), color='r', 
                         linestyle='--', label='Fine-tuning starts')
        axes[idx].set_xlabel('Epoch')
        axes[idx].set_ylabel(metric.capitalize())
        axes[idx].set_title(f'{metric.capitalize()} - {model_name}')
        axes[idx].legend()
        axes[idx].grid(True)
    
    plt.tight_layout()
    plt.savefig(os.path.join(config.MODEL_SAVE_DIR, f'{model_name}_training_history.png'))
    plt.close()


def main():
    """Main training pipeline"""
    print("="*60)
    print("IMPROVED SKIN CANCER CLASSIFICATION MODEL TRAINING")
    print("="*60)
    
    # Set random seeds for reproducibility
    np.random.seed(42)
    tf.random.set_seed(42)
    
    # Load data
    X, y = load_and_preprocess_data(config.DATA_PATH)
    
    # Split data
    X_temp, X_test, y_temp, y_test = train_test_split(
        X, y, test_size=config.TEST_SPLIT, random_state=42, stratify=y
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_temp, y_temp, test_size=config.VALIDATION_SPLIT, 
        random_state=42, stratify=y_temp
    )
    
    print(f"\nData splits:")
    print(f"  Training: {len(X_train)}")
    print(f"  Validation: {len(X_val)}")
    print(f"  Test: {len(X_test)}")
    
    # Compute class weights
    class_weights = compute_class_weights_custom(y_train, config.CRITICAL_CLASSES)
    
    num_classes = len(config.CLASS_NAMES)
    
    # Train EfficientNet model
    print("\n" + "="*60)
    print("Building EfficientNetB3 model...")
    print("="*60)
    efficientnet_model, efficientnet_base = build_efficientnet_model(num_classes)
    efficientnet_model.summary()
    
    efficientnet_trained, hist1_eff, hist2_eff, eff_path = train_model(
        efficientnet_model, efficientnet_base,
        X_train, y_train, X_val, y_val,
        class_weights, 'EfficientNetB3'
    )
    
    plot_training_history(hist1_eff, hist2_eff, 'EfficientNetB3')
    evaluate_model(efficientnet_trained, X_test, y_test, 'EfficientNetB3')
    
    # Train DenseNet model
    print("\n" + "="*60)
    print("Building DenseNet121 model...")
    print("="*60)
    densenet_model, densenet_base = build_densenet_model(num_classes)
    densenet_model.summary()
    
    densenet_trained, hist1_dense, hist2_dense, dense_path = train_model(
        densenet_model, densenet_base,
        X_train, y_train, X_val, y_val,
        class_weights, 'DenseNet121'
    )
    
    plot_training_history(hist1_dense, hist2_dense, 'DenseNet121')
    evaluate_model(densenet_trained, X_test, y_test, 'DenseNet121')
    
    print("\n" + "="*60)
    print("TRAINING COMPLETE!")
    print("="*60)
    print(f"\nModels saved:")
    print(f"  EfficientNetB3: {eff_path}")
    print(f"  DenseNet121: {dense_path}")
    print(f"\nLogs saved to: {config.LOGS_DIR}")
    print(f"Visualizations saved to: {config.MODEL_SAVE_DIR}")


if __name__ == "__main__":
    main()
