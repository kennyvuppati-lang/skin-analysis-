"""
Dataset Analysis Script
Run this first to understand your data before training
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from collections import Counter

# UPDATE THIS PATH
# Download from: https://drive.google.com/file/d/1PzFAhIJZbW_ApsxYNeCHwY2MY1gBRN44/view?usp=share_link
# Change this to where you downloaded the dataset:
DATA_CSV_PATH = r'C:\Users\Kenneth.Vuppati\Downloads\hmnist_64_64_RGB.csv'

CLASS_NAMES = [
    'Actinic Keratoses',
    'Basal Cell Carcinoma',
    'Benign Keratosis',
    'Dermatofibroma',
    'Melanocytic nevi',
    'Vascular Lesions',
    'Melanoma'
]

def analyze_dataset(csv_path):
    """Analyze the dataset and show statistics"""
    
    print("="*60)
    print("DATASET ANALYSIS")
    print("="*60)
    
    # Check if path is set
    if 'path/to' in csv_path:
        print("\n⚠️  ERROR: Please update DATA_CSV_PATH in the script!")
        return
    
    # Load data
    print("\nLoading data...")
    df = pd.read_csv(csv_path)
    
    print(f"✅ Data loaded successfully!")
    print(f"   Shape: {df.shape}")
    print(f"   Columns: {df.columns.tolist()[:5]}... (showing first 5)")
    
    # Extract labels
    y = df['label'].values
    X = df.drop('label', axis=1).values
    
    print(f"\n📊 Dataset Statistics:")
    print(f"   Total samples: {len(y)}")
    print(f"   Number of features: {X.shape[1]}")
    print(f"   Image size: 64x64x3 (RGB)")
    
    # Class distribution
    print(f"\n📈 Class Distribution:")
    unique, counts = np.unique(y, return_counts=True)
    
    total = len(y)
    for cls, count in zip(unique, counts):
        percentage = count / total * 100
        bar = '█' * int(percentage / 2)
        print(f"   {cls}. {CLASS_NAMES[cls]:25s}: {count:5d} ({percentage:5.2f}%) {bar}")
    
    # Check for imbalance
    max_count = counts.max()
    min_count = counts.min()
    imbalance_ratio = max_count / min_count
    
    print(f"\n⚖️  Class Imbalance:")
    print(f"   Most common class: {CLASS_NAMES[counts.argmax()]} ({max_count} samples)")
    print(f"   Least common class: {CLASS_NAMES[counts.argmin()]} ({min_count} samples)")
    print(f"   Imbalance ratio: {imbalance_ratio:.2f}x")
    
    if imbalance_ratio > 3:
        print(f"   ⚠️  HIGH IMBALANCE DETECTED!")
        print(f"      → Use class weights during training")
        print(f"      → Consider data augmentation for minority classes")
    
    # Malignant vs Benign
    malignant_classes = [1, 6]  # Basal Cell Carcinoma, Melanoma
    malignant_count = sum(counts[cls] for cls in malignant_classes)
    benign_count = total - malignant_count
    
    print(f"\n🏥 Clinical Distribution:")
    print(f"   Malignant (cancerous): {malignant_count:5d} ({malignant_count/total*100:.2f}%)")
    print(f"   Benign (non-cancerous): {benign_count:5d} ({benign_count/total*100:.2f}%)")
    
    if malignant_count / total < 0.2:
        print(f"   ⚠️  Low malignant samples!")
        print(f"      → Increase weight for malignant classes")
        print(f"      → Use focal loss or weighted loss")
    
    # Pixel statistics
    print(f"\n🎨 Pixel Value Statistics:")
    sample_images = X[:1000]  # Sample for speed
    print(f"   Mean pixel value: {sample_images.mean():.2f}")
    print(f"   Std pixel value: {sample_images.std():.2f}")
    print(f"   Min pixel value: {sample_images.min():.2f}")
    print(f"   Max pixel value: {sample_images.max():.2f}")
    
    # Recommendations
    print(f"\n💡 Training Recommendations:")
    print(f"   1. Normalize images: divide by 255.0")
    print(f"   2. Use class weights (computed automatically in training script)")
    print(f"   3. Apply data augmentation (rotation, flip, zoom)")
    print(f"   4. Use stratified train/val/test split")
    print(f"   5. Monitor per-class accuracy, especially for malignant classes")
    
    # Suggested split
    train_size = int(0.7 * total)
    val_size = int(0.15 * total)
    test_size = total - train_size - val_size
    
    print(f"\n📂 Suggested Data Split:")
    print(f"   Training:   {train_size:5d} samples (70%)")
    print(f"   Validation: {val_size:5d} samples (15%)")
    print(f"   Test:       {test_size:5d} samples (15%)")
    
    # Create visualization
    create_visualizations(y, counts, CLASS_NAMES)
    
    print(f"\n✅ Analysis complete!")
    print(f"   Visualization saved to: dataset_analysis.png")


def create_visualizations(y, counts, class_names):
    """Create visualization plots"""
    
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    
    # Plot 1: Class distribution bar chart
    ax1 = axes[0]
    colors = ['red' if i in [1, 6] else 'blue' for i in range(len(class_names))]
    bars = ax1.bar(range(len(counts)), counts, color=colors, alpha=0.7)
    ax1.set_xlabel('Class')
    ax1.set_ylabel('Number of Samples')
    ax1.set_title('Class Distribution\n(Red = Malignant, Blue = Benign)')
    ax1.set_xticks(range(len(class_names)))
    ax1.set_xticklabels([f"{i}\n{name[:15]}" for i, name in enumerate(class_names)], 
                        rotation=45, ha='right', fontsize=8)
    ax1.grid(axis='y', alpha=0.3)
    
    # Add count labels on bars
    for bar, count in zip(bars, counts):
        height = bar.get_height()
        ax1.text(bar.get_x() + bar.get_width()/2., height,
                f'{int(count)}',
                ha='center', va='bottom', fontsize=9)
    
    # Plot 2: Pie chart for malignant vs benign
    ax2 = axes[1]
    malignant_count = counts[1] + counts[6]
    benign_count = counts.sum() - malignant_count
    
    sizes = [malignant_count, benign_count]
    labels = [f'Malignant\n({malignant_count})', f'Benign\n({benign_count})']
    colors_pie = ['#ff6b6b', '#4ecdc4']
    explode = (0.1, 0)
    
    ax2.pie(sizes, explode=explode, labels=labels, colors=colors_pie,
            autopct='%1.1f%%', shadow=True, startangle=90, textprops={'fontsize': 12})
    ax2.set_title('Malignant vs Benign Distribution')
    
    plt.tight_layout()
    plt.savefig('dataset_analysis.png', dpi=150, bbox_inches='tight')
    print("\n📊 Visualization created!")


if __name__ == "__main__":
    analyze_dataset(DATA_CSV_PATH)
