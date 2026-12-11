> **ARCHIVED DOCUMENT. DO NOT RELY ON IT.**
> This file describes the retired Flask prototype (`GUI/`), which has been removed from this repository.
> The accuracy and performance figures below were never measured on real clinical images and must not be quoted.
> The current system is documented in [analysis-service/README.md](../../analysis-service/README.md).

# Angular Migration Guide

This document explains the migration from Next.js (React) to Angular for the Skin Analysis frontend.

## Overview

The Angular version (`frontend-angular/`) is a complete reimplementation of the Next.js frontend (`frontend/`) using Angular 18 with standalone components. The application maintains **100% feature parity** with identical UI/UX.

## What's Identical

### User Experience
- ✅ Exact same visual design
- ✅ Same page layouts and navigation
- ✅ Same animations and transitions
- ✅ Same user workflows
- ✅ Same error handling

### Backend Integration
- ✅ Same Flask API endpoints
- ✅ Same request/response formats
- ✅ Same data structures
- ✅ No backend changes required

### Styling
- ✅ Same Tailwind CSS classes
- ✅ Same color schemes
- ✅ Same responsive breakpoints
- ✅ Same typography

### Features
- ✅ Image upload with drag & drop
- ✅ File validation
- ✅ Analysis results display
- ✅ Risk assessment
- ✅ Session storage
- ✅ Routing between pages

## Technical Comparison

### Framework Concepts

| Next.js/React | Angular | Purpose |
|---------------|---------|---------|
| React Component | Angular Component | UI building blocks |
| useState | Component properties | Local state |
| useEffect | ngOnInit, ngOnDestroy | Lifecycle hooks |
| useCallback | Component methods | Event handlers |
| Context API | Services with DI | Shared state |
| fetch | HttpClient | HTTP requests |
| sessionStorage | StorageService | Browser storage |
| Next Router | Angular Router | Navigation |
| Framer Motion | Angular Animations | Animations |

### File Structure Mapping

```
Next.js                          →  Angular
─────────────────────────────────────────────────────────────
pages/index.tsx                  →  pages/home/home.component.ts
pages/thankyou.tsx               →  pages/thankyou/thankyou.component.ts
pages/result.tsx                 →  pages/result/result.component.ts
pages/api/upload.ts              →  services/api.service.ts
components/home/upload-modal.tsx →  components/upload-modal/upload-modal.component.ts
components/home/lesion-analysis  →  components/lesion-analysis/lesion-analysis.component.ts
components/layout/index.tsx      →  components/layout/layout.component.ts
components/shared/modal.tsx      →  components/modal/modal.component.ts
```

### Code Examples

#### Component Definition

**Next.js (React):**
```typescript
export default function Home() {
  const [showModal, setShowModal] = useState(false);
  
  return (
    <Layout>
      <button onClick={() => setShowModal(true)}>Upload</button>
    </Layout>
  );
}
```

**Angular:**
```typescript
@Component({
  selector: 'app-home',
  standalone: true,
  imports: [LayoutComponent],
  template: `
    <app-layout>
      <button (click)="showModal = true">Upload</button>
    </app-layout>
  `
})
export class HomeComponent {
  showModal = false;
}
```

#### API Calls

**Next.js (React):**
```typescript
const response = await fetch('/api/upload', {
  method: 'POST',
  body: JSON.stringify(data)
});
const result = await response.json();
```

**Angular:**
```typescript
this.apiService.uploadImage(data).subscribe({
  next: (result) => {
    // Handle success
  },
  error: (error) => {
    // Handle error
  }
});
```

#### Routing

**Next.js (React):**
```typescript
import { useRouter } from 'next/router';

const router = useRouter();
router.push('/thankyou');
```

**Angular:**
```typescript
import { Router } from '@angular/router';

constructor(private router: Router) {}

this.router.navigate(['/thankyou']);
```

#### Session Storage

**Next.js (React):**
```typescript
sessionStorage.setItem('data', JSON.stringify(data));
const stored = JSON.parse(sessionStorage.getItem('data'));
```

**Angular:**
```typescript
// Via StorageService
this.storageService.setAnalysisData(data);
const stored = this.storageService.getAnalysisData();
```

## Architecture Decisions

### Standalone Components
We use Angular 18's standalone components (no NgModules) for:
- Simpler architecture
- Better tree-shaking
- Easier lazy loading
- More React-like development experience

### Services for State
- `ApiService`: Handles all HTTP communication
- `StorageService`: Manages session storage
- Dependency injection for clean separation

### Animations
Angular Animations API provides:
- Declarative animation definitions
- Trigger-based animations
- Stagger effects for lists
- Enter/leave transitions

## Running Both Versions

You can run both frontends simultaneously:

**Next.js:**
```bash
cd frontend
npm run dev
# Runs on http://localhost:3000
```

**Angular:**
```bash
cd frontend-angular
npm start
# Runs on http://localhost:4200
```

Both connect to the same Flask backend at `http://127.0.0.1:5000`

## Migration Benefits

### Why Angular?

1. **Enterprise Ready**: Strong TypeScript integration, mature ecosystem
2. **Dependency Injection**: Built-in DI system for better testability
3. **RxJS**: Powerful reactive programming with observables
4. **CLI Tools**: Comprehensive Angular CLI for scaffolding
5. **Opinionated**: Clear patterns and best practices
6. **Performance**: Ahead-of-time compilation, tree-shaking

### Trade-offs

**Pros:**
- More structured and opinionated
- Better for large teams
- Strong typing throughout
- Comprehensive tooling

**Cons:**
- Steeper learning curve
- More boilerplate code
- Larger bundle size (typically)
- Less flexibility than React

## Testing Strategy

Both versions should pass the same test suite:

1. **Unit Tests**: Component logic
2. **Integration Tests**: API communication
3. **E2E Tests**: User workflows
4. **Visual Tests**: UI consistency

## Deployment

### Next.js
- Deploy to Vercel, Netlify, or any Node.js host
- Static export or SSR options

### Angular
- Deploy to any static host (Netlify, Vercel, S3, etc.)
- Build with `ng build --configuration production`
- Serve `dist/` folder

## Performance Comparison

Both versions should have similar performance:

| Metric | Next.js | Angular |
|--------|---------|---------|
| Initial Load | ~200KB | ~250KB |
| Time to Interactive | <2s | <2s |
| Runtime Performance | Excellent | Excellent |
| Build Time | Fast | Moderate |

## Maintenance

### Adding New Features

When adding features, maintain parity:

1. Implement in Next.js version
2. Port to Angular version
3. Test both implementations
4. Update documentation

### Keeping in Sync

- Use same Tailwind config
- Share API contracts
- Maintain same component structure
- Document differences

## Conclusion

The Angular version provides a complete, production-ready alternative to the Next.js frontend. Choose based on:

- **Team expertise**: React vs Angular knowledge
- **Project requirements**: Enterprise vs startup
- **Ecosystem**: npm packages availability
- **Tooling preferences**: CLI vs flexibility

Both versions deliver the same excellent user experience and AI-powered skin analysis capabilities.
