# Firebase Admin SDK Setup Guide

Your backend Python code needs **Firebase Admin SDK credentials** (different from the web config you have).

## Step-by-Step Instructions

### 1. Go to Firebase Console
1. Visit [Firebase Console](https://console.firebase.google.com/)
2. Select your project: **seerror-z**

### 2. Navigate to Service Accounts
1. Click the **gear icon** ⚙️ next to "Project Overview"
2. Select **Project Settings**
3. Click on the **Service Accounts** tab

### 3. Generate Service Account Key
1. Scroll down to the **"Firebase Admin SDK"** section
2. Make sure **Node.js** is selected (the JSON format is the same for Python)
3. Click **"Generate New Private Key"** button
4. A warning dialog will appear - click **"Generate Key"**
5. A JSON file will be downloaded automatically

### 4. Save the Credentials File
1. The downloaded file will have a name like: `seerror-z-firebase-adminsdk-xxxxx-xxxxxxxxxx.json`
2. **Rename it** to: `firebase-credentials.json`
3. **Move it** to your project root directory: `C:\Users\LENOVO\Desktop\testing\`

### 5. Enable Firestore Database
1. In Firebase Console, go to **Build** → **Firestore Database**
2. Click **"Create Database"** if you haven't already
3. Choose **"Start in test mode"** (for development)
4. Select a location (choose one close to you)
5. Click **"Enable"**

### 6. Verify Setup
After placing `firebase-credentials.json` in your project folder, restart your server:
```bash
python app.py
```

You should see:
```
Firebase initialized successfully!
```

## Important Notes

⚠️ **Security Warning:**
- The `firebase-credentials.json` file contains sensitive credentials
- **NEVER** commit this file to Git (it's already in `.gitignore`)
- Keep it secure and don't share it publicly

## File Structure
Your project should look like this:
```
testing/
├── app.py
├── firebase-credentials.json  ← This file (you need to add it)
├── firebase-credentials.json.example
├── requirements.txt
└── ...
```

## Troubleshooting

### "Firebase credentials not found"
- Make sure the file is named exactly: `firebase-credentials.json`
- Make sure it's in the same folder as `app.py`
- Check that the file contains valid JSON

### "Permission denied" errors
- Make sure Firestore Database is enabled in Firebase Console
- Check that the service account has proper permissions

### Still having issues?
The system will work with **in-memory storage** (temporary) if Firebase isn't set up. Users will be lost when the server restarts, but you can test the functionality.

