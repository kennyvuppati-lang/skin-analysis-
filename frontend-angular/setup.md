> **Status note (2026-12-08).** The application now calls the relative path `/api/skin-analysis`. In local development the dev server proxies that path to the Python analysis service (see `proxy.conf.json`); start everything with `..\run-app.ps1`. In production the company backend must serve the same path. Sections below that mention the Flask prototype on port 5000 are obsolete.

# Setup Instructions

## Complete Setup Guide for Angular Frontend

### Step-by-Step Installation

#### 1. Prerequisites Check

Verify you have the required tools:

```bash
# Check Node.js version (should be 18+)
node --version

# Check npm version
npm --version

# Check if Angular CLI is installed
ng version
```

If Angular CLI is not installed:
```bash
npm install -g @angular/cli
```

#### 2. Install Project Dependencies

Navigate to the Angular frontend directory:

```bash
cd Skin-cancer-image-classifier/frontend-angular
```

Install all dependencies:

```bash
npm install
```

This will install:
- Angular framework (core, common, router, animations)
- Tailwind CSS and plugins
- TypeScript
- Development tools

Expected installation time: 2-5 minutes

#### 3. Verify Installation

Check that everything installed correctly:

```bash
# Should show no errors
ng version

# Should list all dependencies
npm list --depth=0
```

#### 4. Start the Backend

The Angular frontend needs the Flask backend running.

In a **separate terminal**, navigate to the backend:

```bash
cd Skin-cancer-image-classifier/GUI
```

Install Python dependencies (if not already done):

```bash
pip install -r requirements.txt
```

Start the Flask server:

```bash
python main.py
```

You should see:
```
* Running on http://127.0.0.1:5000
```

#### 5. Start the Angular Development Server

Back in the Angular frontend terminal:

```bash
npm start
```

Or use Angular CLI directly:

```bash
ng serve
```

The app will compile and open at:
```
http://localhost:4200
```

#### 6. Verify Everything Works

1. Open browser to `http://localhost:4200`
2. You should see the home page with "Upload Images of Your Skin Condition"
3. Click "Upload image" button
4. Modal should open
5. Try uploading an image
6. Should redirect to thank you page
7. Click "View detailed analysis"
8. Should show results page

### Common Issues and Solutions

#### Issue: Port 4200 Already in Use

**Solution:**
```bash
ng serve --port 4300
```

Then open `http://localhost:4300`

#### Issue: Cannot Connect to Backend

**Error:** `HttpErrorResponse` or connection refused

**Solution:**
1. Verify Flask is running: `curl http://127.0.0.1:5000`
2. Check Flask terminal for errors
3. Restart Flask server

#### Issue: Tailwind Styles Not Loading

**Solution:**
```bash
# Rebuild with Tailwind
npm run build
npm start
```

#### Issue: Module Not Found Errors

**Solution:**
```bash
# Clean install
rm -rf node_modules package-lock.json
npm install
```

#### Issue: TypeScript Errors

**Solution:**
```bash
# Check TypeScript version
npm list typescript

# Should be ~5.4.2
# If not, reinstall
npm install typescript@~5.4.2 --save-dev
```

#### Issue: Angular CLI Not Found

**Solution:**
```bash
# Install globally
npm install -g @angular/cli

# Or use npx
npx ng serve
```

### Development Workflow

#### Making Changes

1. Edit files in `src/app/`
2. Save the file
3. Angular automatically recompiles
4. Browser auto-refreshes
5. Check browser console for errors

#### Adding New Components

```bash
# Generate a new component
ng generate component components/my-component --standalone

# Generate a new service
ng generate service services/my-service
```

#### Building for Production

```bash
# Production build
npm run build

# Output will be in dist/skin-analysis-angular/
```

#### Running Tests

```bash
# Unit tests
ng test

# E2E tests
ng e2e
```

### Project Structure Overview

```
frontend-angular/
├── src/
│   ├── app/
│   │   ├── components/      # Reusable UI components
│   │   ├── pages/           # Route components
│   │   ├── services/        # Business logic
│   │   ├── app.component.ts # Root component
│   │   └── app.routes.ts    # Routing config
│   ├── styles.css           # Global styles
│   └── index.html           # HTML entry
├── angular.json             # Angular config
├── tailwind.config.js       # Tailwind config
├── tsconfig.json            # TypeScript config
└── package.json             # Dependencies
```

### Environment Configuration

If you need to change the backend URL:

Edit `src/app/services/api.service.ts`:

```typescript
private apiUrl = 'http://127.0.0.1:5000'; // Change this
```

### Browser DevTools

Useful for debugging:

1. **Console**: Check for JavaScript errors
2. **Network**: Monitor API calls
3. **Application**: Check session storage
4. **Elements**: Inspect DOM and styles

### Performance Tips

1. **Use Production Build**: `ng build --configuration production`
2. **Enable Compression**: Serve with gzip
3. **Lazy Loading**: Already implemented for routes
4. **AOT Compilation**: Enabled by default

### Next Steps

Once setup is complete:

1. ✅ Read `README.md` for feature documentation
2. ✅ Check `ANGULAR_MIGRATION_GUIDE.md` for technical details
3. ✅ Review `FRAMEWORK_COMPARISON.md` to understand differences
4. ✅ Explore the code in `src/app/`
5. ✅ Try uploading test images

### Getting Help

If you're stuck:

1. Check browser console for errors
2. Check terminal for compilation errors
3. Verify Flask backend is running
4. Clear browser cache and restart
5. Review the documentation files

### Success Checklist

- [ ] Node.js 18+ installed
- [ ] Angular CLI installed
- [ ] Dependencies installed (`npm install`)
- [ ] Flask backend running on port 5000
- [ ] Angular dev server running on port 4200
- [ ] Can access app in browser
- [ ] Can upload images
- [ ] Can see analysis results

If all boxes are checked, you're ready to go! 🎉
