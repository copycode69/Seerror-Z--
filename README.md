# Seerror Z++ 🔐

A comprehensive facial recognition authentication system with dual-mode login capabilities, featuring standard one-time authentication and high-security continuous verification modes. Built with FastAPI backend and modern web technologies.

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)
![Firebase](https://img.shields.io/badge/Firebase-Firestore-orange.svg)
![License](https://img.shields.io/badge/License-MIT-yellow.svg)

## 🌟 Features

### 🔹 Registration System
- **Live Photo Capture** with real-time face detection
- **Liveness Detection** to prevent spoofing attacks
- **Comprehensive Facial Feature Extraction**:
  - 128-dimensional facial embeddings
  - Face landmarks (eyes, nose, mouth, chin)
  - Face structure analysis
  - Eye distance calculations
  - Facial contours and edges
- **Encrypted Storage** - All images encrypted before storing in Firestore
- **User Profile Management** - Store user ID, email, name, and metadata

### 🔹 Authentication Modes

#### Mode 1: Standard Login (One-Time Authentication)
- Simple face recognition login
- One-time authentication - no continuous monitoring
- Fast and efficient for regular use
- Redirects to dashboard after successful login
- Clean, simple interface

#### Mode 2: High Security Mode (Continuous Verification)
- **Continuous Face Detection** - Verifies user presence every 5 seconds
- **30-Second Countdown Timer** - Auto-logout if face not detected
- **Real-Time Session Monitoring** - Camera runs continuously in background
- **Session Management** - Track active sessions with session IDs
- **Automatic Logout** - Security-first approach with immediate logout on face mismatch
- **Dashboard Integration** - Shows session status, countdown timer, and user details

### 🔹 Dashboard Features
- **User Dashboard** - Personalized workspace after login
- **Task Management** - Add and track tasks
- **Activity Feed** - Recent login and authentication events
- **Statistics Cards** - Tasks completed, active projects, login sessions
- **Account Information** - User details, confidence scores, authentication method
- **Quick Actions** - Easy navigation to re-authenticate, add users, settings
- **Mode-Specific UI** - Different interface for standard vs high security modes

## 🚀 Quick Start

### Prerequisites
- Python 3.8 or higher
- CMake (for face recognition library)
- Firebase account
- Modern web browser with camera access

### Installation

1. **Clone the repository**
```bash
git clone <repository-url>
cd testing
```

2. **Install Python dependencies**
```bash
pip install -r requirements.txt
```

**Note:** For `dlib` and `face-recognition` installation:
- **Windows:** Install Visual Studio Build Tools, then `pip install dlib face-recognition`
- **Linux:** `sudo apt-get install build-essential cmake` then `pip install dlib face-recognition`
- **macOS:** `brew install cmake` then `pip install dlib face-recognition`
- **Alternative:** Use conda: `conda install -c conda-forge dlib` then `pip install face-recognition`

3. **Set up Firebase**
   - Go to [Firebase Console](https://console.firebase.google.com/)
   - Create a new project (or use existing)
   - Enable Firestore Database
   - Go to Project Settings → Service Accounts
   - Click "Generate New Private Key"
   - Save the JSON file as `firebase-credentials.json` in the project root
   - See `FIREBASE_SETUP.md` for detailed instructions

4. **Set Environment Variables (Optional)**
```bash
# For production, set encryption key
export ENCRYPTION_KEY="your-base64-encoded-key-here"
```

5. **Run the Server**
```bash
python app.py
```

The server will start on `http://localhost:5001` (or next available port)

6. **Open the Application**
   - **Registration:** Open `registration.html` in your browser
   - **Login:** Open `login.html` in your browser
   - **Dashboard:** Automatically redirects after successful login

## 📁 Project Structure

```
Seerror-Z++/
├── app.py                          # FastAPI backend server
├── dashboard.html                   # User dashboard (post-login)
├── login.html                      # Login page (standard & high security modes)
├── registration.html               # User registration page
├── index.html                      # Landing/home page
├── requirements.txt                # Python dependencies
├── firebase-credentials.json       # Firebase service account (not in repo)
├── firebase-credentials.json.example  # Example Firebase config
├── start_server.py                 # Server startup script
├── update_html_ports.py            # Port update utility
│
├── FIREBASE_SETUP.md               # Firebase setup guide
├── INSTALL_FACE_RECOGNITION.md     # Face recognition installation guide
├── FIX_CONDA_ENVIRONMENT.md        # Conda environment fixes
├── TROUBLESHOOTING.md              # Common issues and solutions
└── README.md                       # This file
```

## 🔌 API Endpoints

### Registration
```http
POST /register
Content-Type: application/json

{
    "user_id": "string",
    "email": "string",
    "name": "string",
    "image_data": "base64_image_string",
    "liveness_data": {}
}
```

**Response:**
```json
{
    "success": true,
    "message": "User registered successfully (Firebase)",
    "user_id": "string",
    "storage_type": "Firebase"
}
```

### Standard Login
```http
POST /login
Content-Type: application/json

{
    "image_data": "base64_image_string"
}
```

**Response:**
```json
{
    "success": true,
    "authenticated": true,
    "user": {
        "user_id": "string",
        "name": "string",
        "email": "string",
        "confidence": 0.95
    }
}
```

### High Security Mode

#### Start Session
```http
POST /high_security/start
Content-Type: application/json

{
    "user_id": "string",
    "image_data": "base64_image_string"
}
```

**Response:**
```json
{
    "success": true,
    "authenticated": true,
    "session_id": "user_id_timestamp",
    "user": {
        "user_id": "string",
        "name": "string",
        "email": "string",
        "confidence": 1.0
    },
    "message": "High security mode activated"
}
```

#### Verify Face (called every 5 seconds)
```http
POST /high_security/verify
Content-Type: application/json

{
    "session_id": "string",
    "image_data": "base64_image_string"
}
```

**Response:**
```json
{
    "success": true,
    "face_detected": true,
    "verified": true
}
```

#### Stop Session
```http
POST /high_security/stop
Content-Type: application/json

{
    "session_id": "string"
}
```

**Response:**
```json
{
    "success": true,
    "message": "Session stopped"
}
```

### API Documentation
- **Swagger UI:** `http://localhost:5001/docs`
- **ReDoc:** `http://localhost:5001/redoc`

## 🔒 Security Features

1. **Image Encryption**
   - All user images encrypted using Fernet (symmetric encryption)
   - Encryption key can be set via environment variable
   - Images stored securely in Firestore

2. **Facial Recognition**
   - Uses 128-dimensional facial embeddings (not raw images)
   - Face comparison with configurable tolerance
   - Prevents image-based attacks

3. **Liveness Detection**
   - Blink detection
   - Head movement tracking
   - Prevents photo/video spoofing

4. **Session Management**
   - High security mode tracks active sessions
   - Automatic session expiration
   - Session-based verification

5. **Continuous Monitoring**
   - Real-time face verification in high security mode
   - Automatic logout on face mismatch
   - 30-second countdown for face absence

## 🎨 User Interface

### Registration Page
- Live camera feed with face detection
- Real-time face detection indicators
- Liveness detection progress
- Form validation
- Status indicators

### Login Page
- **Standard Mode:** Simple face recognition login
- **High Security Mode:** User ID input + continuous verification
- Real-time face detection
- Authentication status feedback
- Mode selection toggle

### Dashboard
- **Welcome Section:** Personalized greeting with user details
- **Statistics Cards:** Tasks, projects, sessions, security level
- **Task Management:** Add, complete, and track tasks
- **Activity Feed:** Recent authentication events
- **Account Info Panel:** User ID, authentication method, confidence score
- **Quick Actions:** Re-authenticate, add user, home, settings
- **High Security Status:** Session details, countdown timer (when active)

## 🛠️ Technologies Used

### Backend
- **FastAPI** - Modern, fast Python web framework
- **Uvicorn** - ASGI server
- **Pydantic** - Data validation
- **face_recognition** - Facial recognition library (dlib)
- **Firebase Admin SDK** - Firestore database
- **cryptography** - Image encryption (Fernet)
- **Pillow** - Image processing
- **NumPy** - Numerical computations

### Frontend
- **HTML5** - Structure
- **CSS3** - Styling with modern gradients and animations
- **JavaScript (ES6+)** - Client-side logic
- **MediaPipe Face Detection** - Real-time face detection
- **Font Awesome** - Icons
- **Google Fonts** - Typography

### Database & Storage
- **Firebase Firestore** - NoSQL database
- **In-Memory Storage** - Fallback when Firebase unavailable

## 📊 How It Works

### Registration Flow
1. User opens registration page
2. Camera captures face with liveness detection
3. Facial features extracted (128-dim embedding)
4. Image encrypted and stored in Firestore
5. User profile created with metadata

### Standard Login Flow
1. User opens login page
2. Camera captures face
3. Facial features extracted
4. Compared with all registered users
5. Best match found → Redirect to dashboard
6. Dashboard shows user details and workspace

### High Security Login Flow
1. User enters User ID and starts high security mode
2. Initial face verification
3. Session created with unique session ID
4. Redirect to dashboard
5. Background camera starts continuous verification
6. Every 5 seconds: Verify face matches registered user
7. If face not detected: Start 30-second countdown
8. If countdown reaches 0: Auto-logout
9. If face mismatch: Immediate logout

## 🐛 Troubleshooting

### Camera Access Issues
- Ensure browser permissions granted for camera
- Use HTTPS or localhost (required for camera access)
- Check browser console for permission errors

### Face Recognition Not Working
- Ensure good lighting conditions
- Face should be clearly visible and centered
- Check if face-recognition library is installed correctly
- Verify dlib installation

### Firebase Connection Issues
- Verify `firebase-credentials.json` exists and is valid
- Check Firestore Database is enabled in Firebase Console
- Verify service account has proper permissions
- See `FIREBASE_SETUP.md` for detailed setup

### dlib Installation Issues
- **Windows:** Install Visual Studio Build Tools
- **Linux:** Install cmake and build-essential
- **macOS:** Install cmake via Homebrew
- **Alternative:** Use conda: `conda install -c conda-forge dlib`
- See `INSTALL_FACE_RECOGNITION.md` for detailed instructions

### Port Already in Use
- Server automatically finds next available port
- Check console output for actual port number
- Update HTML files if port changes (or use `update_html_ports.py`)

### High Security Mode Issues
- Ensure camera permissions granted
- Check browser console for errors
- Verify session ID is valid
- Check network connectivity to server

## 🔧 Configuration

### Server Port
Default port is 5001. Server automatically finds next available port if 5001 is busy.

### Encryption Key
Set environment variable for production:
```bash
export ENCRYPTION_KEY="your-base64-encoded-key"
```

Generate a key:
```python
from cryptography.fernet import Fernet
key = Fernet.generate_key()
print(key.decode())  # Use this as ENCRYPTION_KEY
```

### Face Recognition Tolerance
Default tolerance is 0.6. Lower = stricter matching. Can be adjusted in `app.py`:
```python
compare_faces(encoding1, encoding2, tolerance=0.6)
```

## 📝 Development

### Running in Development Mode
```bash
# With auto-reload
uvicorn app:app --host 127.0.0.1 --port 5001 --reload
```

### Testing
- Use browser developer tools to test API endpoints
- Check FastAPI docs at `/docs` for interactive testing
- Monitor server console for debug messages

### Adding Features
- Backend: Modify `app.py` (FastAPI routes)
- Frontend: Modify HTML files (registration.html, login.html, dashboard.html)
- Database: Firestore collections managed automatically

## 📄 License

This project is provided as-is for educational and development purposes.

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📞 Support

For issues and questions:
1. Check `TROUBLESHOOTING.md`
2. Review `FIREBASE_SETUP.md` for Firebase issues
3. Review `INSTALL_FACE_RECOGNITION.md` for installation issues
4. Check server console for error messages

## 🎯 Future Enhancements

- [ ] Multi-factor authentication
- [ ] Mobile app support
- [ ] Advanced liveness detection
- [ ] Face aging detection
- [ ] Batch user import
- [ ] Admin dashboard
- [ ] Analytics and reporting
- [ ] API rate limiting
- [ ] WebSocket support for real-time updates

---

**Seerror Z++** - Secure, Smart, Simple Facial Recognition Authentication System

Made with ❤️ using FastAPI, Firebase, and modern web technologies.
