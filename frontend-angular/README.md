> **Status note (2026-12-08).** The application now calls the relative path `/api/skin-analysis`. In local development the dev server proxies that path to the Python analysis service (see `proxy.conf.json`); start everything with `..\run-app.ps1`. In production the company backend must serve the same path. Sections below that mention the Flask prototype on port 5000 are obsolete.

# Skin Analysis - Angular Version

This is the Angular implementation of the Skin Analysis application. It provides the exact same functionality, appearance, and user experience as the Next.js version, but built with Angular framework.

## Features

- ✅ Same visual design and styling (Tailwind CSS)
- ✅ Same user workflow and experience
- ✅ Same API integration with Flask backend
- ✅ Same animations and transitions
- ✅ Detailed lesion analysis with metadata
- ✅ Risk assessment and reporting

## Technology Stack

- **Framework**: Angular 18 (Standalone Components)
- **Styling**: Tailwind CSS
- **Animations**: Angular Animations API
- **HTTP Client**: Angular HttpClient
- **Routing**: Angular Router
- **State Management**: Services with RxJS

## Prerequisites

- Node.js (v18 or higher)
- npm or yarn
- Angular CLI (`npm install -g @angular/cli`)
- Flask backend running on `http://127.0.0.1:5000`

## Installation

1. Navigate to the Angular frontend directory:
```bash
cd Skin-cancer-image-classifier/frontend-angular
```

2. Install dependencies:
```bash
npm install
```

## Development

Start the development server:
```bash
npm start
```

The application will be available at `http://localhost:4200`

## Build

Build for production:
```bash
npm run build
```

The build artifacts will be stored in the `dist/` directory.

## Project Structure

```
src/
├── app/
│   ├── components/          # Reusable components
│   │   ├── layout/         # Layout wrapper
│   │   ├── modal/          # Modal component
│   │   ├── upload-modal/   # Upload modal with drag & drop
│   │   └── lesion-analysis/ # Analysis results display
│   ├── pages/              # Route components
│   │   ├── home/           # Home page with upload
│   │   ├── thankyou/       # Thank you page
│   │   └── result/         # Results page
│   ├── services/           # Angular services
│   │   ├── api.service.ts  # API communication
│   │   └── storage.service.ts # Session storage
│   ├── app.component.ts    # Root component
│   └── app.routes.ts       # Route configuration
├── styles.css              # Global styles
└── index.html              # HTML entry point
```

## Key Differences from Next.js Version

### What Changed:
- React components → Angular standalone components
- React hooks → Angular services and lifecycle hooks
- Next.js routing → Angular Router
- fetch API → Angular HttpClient
- Framer Motion → Angular Animations
- React state → Angular signals/observables

### What Stayed the Same:
- All UI/UX design
- All Tailwind CSS classes
- All API endpoints and contracts
- All business logic
- All features and functionality
- Flask backend (no changes)

## API Integration

The Angular app communicates with the Flask backend at `http://127.0.0.1:5000/predict`

Make sure the Flask backend is running before starting the Angular app.

## Features

### Upload Modal
- Drag and drop image upload
- File size validation (max 5MB)
- Image preview
- Loading states

### Analysis Results
- Predicted condition with confidence score
- Risk level assessment (High/Moderate/Low)
- Detailed image analysis:
  - Color analysis
  - Shape and symmetry
  - Texture and surface
- Concerning features detection
- AI-generated narrative summary

### Session Storage
- Analysis results persist across page navigation
- Uploaded image stored for results page

## Browser Support

- Chrome (latest)
- Firefox (latest)
- Safari (latest)
- Edge (latest)

## License

Same as the main project.
