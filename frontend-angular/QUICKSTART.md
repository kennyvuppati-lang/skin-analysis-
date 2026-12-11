> **Status note (2026-12-08).** The application now calls the relative path `/api/skin-analysis`. In local development the dev server proxies that path to the Python analysis service (see `proxy.conf.json`); start everything with `..\run-app.ps1`. In production the company backend must serve the same path. Sections below that mention the Flask prototype on port 5000 are obsolete.

# Quick Start Guide - Angular Version

Get the Angular frontend running in 3 simple steps.

## Prerequisites

Make sure you have:
- Node.js v18+ installed
- npm or yarn
- Flask backend running on port 5000

## Step 1: Install Dependencies

```bash
cd Skin-cancer-image-classifier/frontend-angular
npm install
```

This will install:
- Angular 18 framework
- Tailwind CSS for styling
- Angular Router for navigation
- HttpClient for API calls
- Angular Animations

## Step 2: Start Flask Backend

In a separate terminal:

```bash
cd Skin-cancer-image-classifier/GUI
python main.py
```

The backend should be running on `http://127.0.0.1:5000`

## Step 3: Start Angular Dev Server

```bash
npm start
```

The app will open at `http://localhost:4200`

## That's It!

You should now see the exact same skin analysis application, but powered by Angular instead of Next.js.

## Verify It's Working

1. Click "Upload image" button
2. Select or drag a skin lesion image
3. Click "Submit"
4. You should see the thank you page
5. Click "View detailed analysis" to see results

## Troubleshooting

### Port Already in Use
If port 4200 is busy:
```bash
ng serve --port 4300
```

### Backend Connection Error
Make sure Flask is running:
```bash
curl http://127.0.0.1:5000/predict
```

### Module Not Found
Reinstall dependencies:
```bash
rm -rf node_modules package-lock.json
npm install
```

### Tailwind Styles Not Loading
Rebuild:
```bash
npm run build
npm start
```

## Development Tips

### Hot Reload
Angular automatically reloads when you save files.

### Component Generation
```bash
ng generate component components/my-component --standalone
```

### Service Generation
```bash
ng generate service services/my-service
```

### Build for Production
```bash
npm run build
```

Output will be in `dist/skin-analysis-angular/`

## Next Steps

- Read `README.md` for full documentation
- Check `ANGULAR_MIGRATION_GUIDE.md` for technical details
- Explore the code in `src/app/`

## Support

If you encounter issues:
1. Check that Flask backend is running
2. Verify Node.js version (v18+)
3. Clear browser cache
4. Check browser console for errors
