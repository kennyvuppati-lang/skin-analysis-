# Angular Frontend Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                     Browser (Port 4200)                      │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              Angular Application                        │ │
│  │                                                         │ │
│  │  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐ │ │
│  │  │    Pages     │  │  Components  │  │  Services   │ │ │
│  │  │              │  │              │  │             │ │ │
│  │  │ • Home       │  │ • Layout     │  │ • API       │ │ │
│  │  │ • Thank You  │  │ • Modal      │  │ • Storage   │ │ │
│  │  │ • Result     │  │ • Upload     │  │             │ │ │
│  │  │              │  │ • Analysis   │  │             │ │ │
│  │  └──────────────┘  └──────────────┘  └─────────────┘ │ │
│  │                                                         │ │
│  │  ┌──────────────────────────────────────────────────┐ │ │
│  │  │           Angular Router                          │ │ │
│  │  │  / → Home | /thankyou → Thank You | /result      │ │ │
│  │  └──────────────────────────────────────────────────┘ │ │
│  └────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
                            ↕ HTTP
┌─────────────────────────────────────────────────────────────┐
│              Flask Backend (Port 5000)                       │
│                                                              │
│  POST /predict                                               │
│  • Receives image data                                       │
│  • Runs AI models                                            │
│  • Returns analysis results                                  │
└─────────────────────────────────────────────────────────────┘
```

## Component Hierarchy

```
AppComponent (Root)
│
└── RouterOutlet
    │
    ├── HomeComponent
    │   └── LayoutComponent
    │       └── UploadModalComponent
    │           └── ModalComponent
    │
    ├── ThankyouComponent
    │   └── LayoutComponent
    │
    └── ResultComponent
        └── LayoutComponent
            └── LesionAnalysisComponent
```

## Data Flow

### Upload Flow

```
1. User Action
   ↓
2. HomeComponent
   • User clicks "Upload image"
   • Opens UploadModalComponent
   ↓
3. UploadModalComponent
   • User selects/drops image
   • Validates file size
   • Converts to base64
   ↓
4. ApiService
   • Sends POST to Flask backend
   • Includes image data + method
   ↓
5. Flask Backend
   • Preprocesses image
   • Runs AI models
   • Analyzes features
   • Returns results
   ↓
6. UploadModalComponent
   • Receives response
   ↓
7. StorageService
   • Saves to sessionStorage
   • Stores analysis data
   • Stores uploaded image
   ↓
8. Router
   • Navigates to /thankyou
   ↓
9. ThankyouComponent
   • Shows confirmation
   • Link to results
```

### Results Flow

```
1. User clicks "View detailed analysis"
   ↓
2. Router navigates to /result
   ↓
3. ResultComponent.ngOnInit()
   ↓
4. StorageService
   • Retrieves analysis data
   • Retrieves uploaded image
   ↓
5. ResultComponent
   • Displays image
   • Passes data to LesionAnalysisComponent
   ↓
6. LesionAnalysisComponent
   • Renders classification
   • Renders risk level
   • Renders detailed analysis
   • Renders concerning features
```

## Service Architecture

### ApiService

```typescript
┌─────────────────────────────────┐
│         ApiService              │
├─────────────────────────────────┤
│ - apiUrl: string                │
│ - http: HttpClient              │
├─────────────────────────────────┤
│ + uploadImage(data): Observable │
└─────────────────────────────────┘
         │
         ↓
    HttpClient
         │
         ↓
   Flask Backend
```

### StorageService

```typescript
┌─────────────────────────────────┐
│       StorageService            │
├─────────────────────────────────┤
│ + setAnalysisData(data)         │
│ + getAnalysisData(): any        │
│ + setUploadedImage(image)       │
│ + getUploadedImage(): string    │
│ + clearAll()                    │
└─────────────────────────────────┘
         │
         ↓
  sessionStorage
```

## Routing Architecture

```
┌──────────────────────────────────────────────────────┐
│                  Angular Router                       │
├──────────────────────────────────────────────────────┤
│                                                       │
│  Route: ''                                            │
│  ├─ Component: HomeComponent (lazy loaded)           │
│  └─ Shows: Upload interface                          │
│                                                       │
│  Route: 'thankyou'                                    │
│  ├─ Component: ThankyouComponent (lazy loaded)       │
│  └─ Shows: Confirmation message                      │
│                                                       │
│  Route: 'result'                                      │
│  ├─ Component: ResultComponent (lazy loaded)         │
│  └─ Shows: Analysis results                          │
│                                                       │
│  Route: '**'                                          │
│  └─ Redirect: '' (home)                              │
│                                                       │
└──────────────────────────────────────────────────────┘
```

## State Management

### Session Storage Schema

```typescript
// Key: 'lesion_analysis'
{
  predicted_label: string,
  confidence: number,
  metadata: {
    color: {
      description: string,
      dominant_color: string,
      uniformity: number,
      colors_present: Record<string, boolean>
    },
    shape: {
      description: string,
      is_irregular: boolean,
      asymmetry_score: number
    },
    texture: {
      description: string,
      has_bleeding: boolean,
      has_scaling: boolean
    },
    border: {
      description: string,
      is_irregular: boolean,
      is_notched: boolean
    },
    summary: {
      risk_level: string,
      concerning_features: string[],
      feature_count: number,
      narrative?: string,
      keywords?: Array<{text: string, severity: string}>
    }
  }
}

// Key: 'uploaded_image'
"data:image/jpeg;base64,/9j/4AAQSkZJRg..."
```

## Component Communication

### Parent → Child (Input)

```typescript
// ResultComponent → LesionAnalysisComponent
<app-lesion-analysis
  [result]="analysisData.predicted_label"
  [confidence]="analysisData.confidence"
  [metadata]="analysisData.metadata"
></app-lesion-analysis>
```

### Child → Parent (Output)

```typescript
// ModalComponent → UploadModalComponent
<app-modal [(show)]="show">
  <!-- Two-way binding -->
</app-modal>
```

### Service Injection

```typescript
// Any Component → Service
constructor(
  private apiService: ApiService,
  private storageService: StorageService,
  private router: Router
) {}
```

## Animation Architecture

```
┌─────────────────────────────────────────┐
│        Angular Animations               │
├─────────────────────────────────────────┤
│                                         │
│  fadeIn                                 │
│  • Opacity: 0 → 1                       │
│  • Duration: 200ms                      │
│                                         │
│  fadeInUp                               │
│  • Opacity: 0 → 1                       │
│  • Transform: translateY(20px) → 0     │
│  • Duration: 500ms                      │
│                                         │
│  staggerFadeIn                          │
│  • Multiple items                       │
│  • Stagger: 150ms                       │
│  • Each: fadeInUp                       │
│                                         │
│  slideUp                                │
│  • Transform: translateY(20px) → 0     │
│  • Opacity: 0 → 1                       │
│  • Duration: 300ms                      │
│                                         │
└─────────────────────────────────────────┘
```

## HTTP Request Flow

```
Component
   │
   ↓ calls method
ApiService
   │
   ↓ creates Observable
HttpClient
   │
   ↓ HTTP POST
Network
   │
   ↓ request
Flask Backend
   │
   ↓ response
Network
   │
   ↓ HTTP 200
HttpClient
   │
   ↓ emits value
Observable
   │
   ↓ subscribe
Component
   │
   ↓ handles response
StorageService
   │
   ↓ saves data
sessionStorage
```

## Error Handling Flow

```
HTTP Error
   │
   ↓
HttpClient
   │
   ↓ error Observable
ApiService
   │
   ↓ propagates error
Component
   │
   ↓ subscribe error callback
Error Handler
   │
   ├─ Log to console
   ├─ Show user message
   └─ Reset loading state
```

## Build Process

```
Source Code (TypeScript)
   │
   ↓ ng build
Angular Compiler
   │
   ├─ TypeScript → JavaScript
   ├─ Templates → JavaScript
   ├─ Styles → CSS
   └─ Assets → Copy
   │
   ↓
Webpack Bundler
   │
   ├─ Bundle modules
   ├─ Tree shake
   ├─ Minify
   └─ Optimize
   │
   ↓
dist/
   │
   ├─ main.js (app code)
   ├─ polyfills.js (browser support)
   ├─ styles.css (compiled CSS)
   └─ index.html (entry point)
```

## Dependency Injection Tree

```
Root Injector
   │
   ├─ ApiService (singleton)
   ├─ StorageService (singleton)
   └─ HttpClient (provided by Angular)
   │
   ↓ injected into
Components
   │
   ├─ HomeComponent
   ├─ ThankyouComponent
   └─ ResultComponent
```

## Lazy Loading Strategy

```
Initial Bundle
   │
   ├─ AppComponent
   ├─ Router
   ├─ Services
   └─ Shared Components
   │
   ↓ user navigates
Route Activated
   │
   ├─ Load HomeComponent chunk
   ├─ Load ThankyouComponent chunk
   └─ Load ResultComponent chunk
```

## Performance Optimization

```
┌─────────────────────────────────────┐
│     Optimization Strategies         │
├─────────────────────────────────────┤
│                                     │
│  1. Lazy Loading                    │
│     • Routes loaded on demand       │
│     • Smaller initial bundle        │
│                                     │
│  2. AOT Compilation                 │
│     • Templates pre-compiled        │
│     • Faster runtime                │
│                                     │
│  3. Tree Shaking                    │
│     • Unused code removed           │
│     • Smaller bundle size           │
│                                     │
│  4. OnPush Change Detection         │
│     • Fewer checks                  │
│     • Better performance            │
│                                     │
│  5. Standalone Components           │
│     • No NgModules overhead         │
│     • Better tree shaking           │
│                                     │
└─────────────────────────────────────┘
```

## Security Architecture

```
┌─────────────────────────────────────┐
│       Security Measures             │
├─────────────────────────────────────┤
│                                     │
│  1. Input Validation                │
│     • File size check               │
│     • File type check               │
│                                     │
│  2. XSS Protection                  │
│     • Angular sanitization          │
│     • Safe HTML binding             │
│                                     │
│  3. CORS Handling                   │
│     • Backend CORS config           │
│     • Proper headers                │
│                                     │
│  4. Session Storage                 │
│     • Client-side only              │
│     • No sensitive data             │
│                                     │
└─────────────────────────────────────┘
```

This architecture ensures a clean, maintainable, and performant Angular application that mirrors the Next.js version's functionality while following Angular best practices.
