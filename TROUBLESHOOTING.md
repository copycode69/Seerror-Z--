# Troubleshooting Guide

## 500 Internal Server Error

If you're getting `500 Internal Server Error` on `/register` or `/login` endpoints, it's because **face-recognition library is not installed**.

### Error Message
You should now see a clear error message:
```
Face recognition library not installed. Please install CMake and dlib first. See README.md for instructions.
```

### Solution

#### Step 1: Install CMake
1. Download from: https://cmake.org/download/
2. Install "Windows x64 Installer"
3. **IMPORTANT:** Check "Add CMake to system PATH" during installation
4. Restart PowerShell/terminal

#### Step 2: Verify CMake
```powershell
cmake --version
```

#### Step 3: Install dlib
```powershell
pip install dlib
```
(This may take 5-10 minutes)

#### Step 4: Install face-recognition
```powershell
pip install face-recognition
```

### Current Status

✅ **Server Running:** Port 5001  
⚠️ **Face Recognition:** Not installed (needs CMake + dlib)  
⚠️ **Firebase:** Credentials missing (optional for testing)

### Testing Without Face Recognition

The server runs, but face recognition endpoints will return errors until dlib is installed.

You can still:
- ✅ Test API endpoints at `http://localhost:5001/docs`
- ✅ View API documentation
- ❌ Register/login (requires face-recognition)

### Quick Test

Visit `http://localhost:5001/docs` to see the API documentation and test endpoints.



