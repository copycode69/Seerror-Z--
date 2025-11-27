import warnings
# Suppress pkg_resources deprecation warning from face_recognition_models
warnings.filterwarnings('ignore', message='.*pkg_resources is deprecated.*', category=UserWarning)

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
import numpy as np
import base64
import io
from PIL import Image
import firebase_admin
from firebase_admin import credentials, firestore
from cryptography.fernet import Fernet
import os
import json
from datetime import datetime
import threading
import time

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, skip .env loading

# Try to import face_recognition, handle gracefully if not installed
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    print("WARNING: face-recognition not installed. Face recognition features will be disabled.")
    print("Install CMake and dlib to enable face recognition:")
    print("1. Download CMake from https://cmake.org/download/")
    print("2. Install CMake (add to PATH)")
    print("3. Run: pip install dlib face-recognition")

# Initialize FastAPI app
app = FastAPI(title="Face Recognition API", version="1.0.0")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Firebase Admin SDK
db = None
try:
    cred = credentials.Certificate('firebase-credentials.json')
    firebase_admin.initialize_app(cred)
    db = firestore.client()
    print("Firebase initialized successfully!")
except Exception as e:
    print(f"Warning: Firebase credentials not found. Please add firebase-credentials.json")
    print(f"Error: {e}")
    print("Server will run but Firestore features will be disabled.")

# Encryption key - In production, store this securely
ENCRYPTION_KEY_ENV = os.environ.get('ENCRYPTION_KEY')
if ENCRYPTION_KEY_ENV:
    # Use provided key (should be base64 encoded string)
    ENCRYPTION_KEY = ENCRYPTION_KEY_ENV.encode() if isinstance(ENCRYPTION_KEY_ENV, str) else ENCRYPTION_KEY_ENV
else:
    # Generate new key (for development only)
    ENCRYPTION_KEY = Fernet.generate_key()
    # Only show warning in development (not in production)
    if os.environ.get('ENVIRONMENT') != 'production':
        print("⚠️  Warning: Using auto-generated encryption key. Set ENCRYPTION_KEY environment variable for production!")
        print("   To set it, create a .env file with: ENCRYPTION_KEY=<your-base64-key>")
        print("   Generate a key with: python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'")

cipher_suite = Fernet(ENCRYPTION_KEY)

# Store for active sessions (for high security mode)
active_sessions = {}

# In-memory user storage (fallback when Firebase is not available)
in_memory_users = {}

# Admin user IDs (can be set via environment variable or stored in Firebase)
# Format: ADMIN_USER_IDS="user_id1,user_id2,user_id3"
ADMIN_USER_IDS = os.environ.get('ADMIN_USER_IDS', '').split(',') if os.environ.get('ADMIN_USER_IDS') else []
ADMIN_USER_IDS = [uid.strip() for uid in ADMIN_USER_IDS if uid.strip()]

# Admin user IDs (can be stored in Firebase or environment variable)
ADMIN_USER_IDS = os.environ.get('ADMIN_USER_IDS', '').split(',') if os.environ.get('ADMIN_USER_IDS') else []
# Remove empty strings
ADMIN_USER_IDS = [uid.strip() for uid in ADMIN_USER_IDS if uid.strip()]

# Pydantic models for request/response
class RegisterRequest(BaseModel):
    user_id: str
    email: str
    name: str
    image_data: str
    liveness_data: Optional[Dict[str, Any]] = {}

class LoginRequest(BaseModel):
    image_data: str

class HighSecurityStartRequest(BaseModel):
    user_id: str
    image_data: str

class HighSecurityVerifyRequest(BaseModel):
    session_id: str
    image_data: str

class HighSecurityStopRequest(BaseModel):
    session_id: str

class AdminLoginRequest(BaseModel):
    image_data: str

def encrypt_image(image_bytes):
    """Encrypt image bytes before storing in Firestore"""
    encrypted_data = cipher_suite.encrypt(image_bytes)
    return base64.b64encode(encrypted_data).decode('utf-8')

def decrypt_image(encrypted_b64):
    """Decrypt image from Firestore"""
    encrypted_data = base64.b64decode(encrypted_b64.encode('utf-8'))
    decrypted_data = cipher_suite.decrypt(encrypted_data)
    return decrypted_data

def extract_facial_features(image_path_or_array):
    """
    Extract comprehensive facial features:
    - Face encoding (128-dimensional vector)
    - Face landmarks (eyes, nose, mouth, etc.)
    - Face location and dimensions
    """
    if not FACE_RECOGNITION_AVAILABLE:
        raise ImportError("face-recognition library is not installed. Please install CMake and dlib first.")
    
    try:
        # Load image
        if isinstance(image_path_or_array, np.ndarray):
            # Convert numpy array to RGB format if needed
            if len(image_path_or_array.shape) == 3:
                # If RGBA (4 channels), convert to RGB (3 channels)
                if image_path_or_array.shape[2] == 4:
                    # Convert RGBA to RGB
                    rgb_image = image_path_or_array[:, :, :3]
                elif image_path_or_array.shape[2] == 3:
                    rgb_image = image_path_or_array
                else:
                    raise ValueError(f"Unsupported image format: {image_path_or_array.shape}")
            else:
                rgb_image = image_path_or_array
            
            # Ensure the image is in uint8 format (0-255) as expected by face_recognition
            if rgb_image.dtype != np.uint8:
                # Normalize if needed (assuming values are 0-1 or 0-255)
                if rgb_image.max() <= 1.0:
                    rgb_image = (rgb_image * 255).astype(np.uint8)
                else:
                    rgb_image = rgb_image.astype(np.uint8)
            
            # Resize image if too small (face_recognition works better with larger images)
            height, width = rgb_image.shape[:2]
            min_dimension = min(height, width)
            if min_dimension < 200:
                # Scale up small images
                scale_factor = 200 / min_dimension
                new_width = int(width * scale_factor)
                new_height = int(height * scale_factor)
                pil_image = Image.fromarray(rgb_image)
                pil_image = pil_image.resize((new_width, new_height), Image.LANCZOS)
                rgb_image = np.array(pil_image)
                print(f"DEBUG: Image resized from {width}x{height} to {new_width}x{new_height}")
        else:
            image = face_recognition.load_image_file(image_path_or_array)
            rgb_image = image
        
        # Debug: Check image properties
        print(f"DEBUG: Image shape: {rgb_image.shape}, dtype: {rgb_image.dtype}, min: {rgb_image.min()}, max: {rgb_image.max()}")
        
        # Try different face detection models for better detection
        # First try with HOG (faster, less accurate)
        print("DEBUG: Trying HOG model for face detection...")
        try:
            face_locations = face_recognition.face_locations(rgb_image, model='hog')
            print(f"DEBUG: HOG model found {len(face_locations)} face(s)")
        except Exception as e:
            print(f"DEBUG: HOG model error: {e}")
            face_locations = []
        
        # If no face found with HOG, try CNN (slower but more accurate)
        if len(face_locations) == 0:
            print("DEBUG: No face found with HOG model, trying CNN model...")
            try:
                face_locations = face_recognition.face_locations(rgb_image, model='cnn')
                print(f"DEBUG: CNN model found {len(face_locations)} face(s)")
            except Exception as e:
                print(f"DEBUG: CNN model error: {e}")
                face_locations = []
        
        if len(face_locations) == 0:
            print("DEBUG: No face locations found with any model")
            print(f"DEBUG: Image stats - shape: {rgb_image.shape}, dtype: {rgb_image.dtype}")
            return None
        
        # Get face encodings (128-dimensional facial embedding)
        # Use the detected face location for encoding
        print(f"DEBUG: Extracting face encodings from {len(face_locations)} face location(s)...")
        try:
            face_encodings = face_recognition.face_encodings(rgb_image, face_locations)
            print(f"DEBUG: Extracted {len(face_encodings)} face encoding(s)")
        except Exception as e:
            print(f"DEBUG: Error extracting face encodings: {e}")
            import traceback
            print(traceback.format_exc())
            return None
        
        if len(face_encodings) == 0:
            print("DEBUG: Face location found but encoding failed")
            return None
        
        # Get face landmarks (eyes, nose, mouth, chin, eyebrows)
        print("DEBUG: Extracting face landmarks...")
        try:
            face_landmarks_list = face_recognition.face_landmarks(rgb_image, face_locations)
            print(f"DEBUG: Extracted {len(face_landmarks_list)} face landmark set(s)")
        except Exception as e:
            print(f"DEBUG: Error extracting face landmarks: {e}")
            import traceback
            print(traceback.format_exc())
            return None
        
        if len(face_landmarks_list) == 0:
            print("DEBUG: Face encoding found but landmarks failed")
            return None
        
        # Extract detailed features
        face_encoding = face_encodings[0]
        landmarks = face_landmarks_list[0]
        location = face_locations[0]
        
        # Calculate additional features
        features = {
            'encoding': face_encoding.tolist(),  # 128-dim facial embedding
            'landmarks': landmarks,  # Eyes, nose, mouth, etc.
            'location': location,  # (top, right, bottom, left)
            'face_width': location[1] - location[3],
            'face_height': location[2] - location[0],
            'eye_distance': calculate_eye_distance(landmarks),
            'face_structure': calculate_face_structure(landmarks, location),
            'ear_position': calculate_ear_position(landmarks, location),
            'facial_contours': extract_contours(landmarks)
        }
        
        return features
    except Exception as e:
        print(f"Error extracting facial features: {e}")
        return None

def calculate_eye_distance(landmarks):
    """Calculate distance between eyes"""
    left_eye = landmarks.get('left_eye', [])
    right_eye = landmarks.get('right_eye', [])
    
    if left_eye and right_eye:
        left_center = np.mean(left_eye, axis=0)
        right_center = np.mean(right_eye, axis=0)
        distance = np.linalg.norm(left_center - right_center)
        return float(distance)
    return None

def calculate_face_structure(landmarks, location):
    """Calculate face geometry and structure"""
    chin = landmarks.get('chin', [])
    nose_tip = landmarks.get('nose_tip', [])
    
    structure = {
        'face_width_ratio': (location[1] - location[3]) / (location[2] - location[0]) if (location[2] - location[0]) > 0 else 0,
        'chin_width': float(np.linalg.norm(np.array(chin[0]) - np.array(chin[-1]))) if len(chin) >= 2 else 0,
        'nose_position': float(np.mean([p[1] for p in nose_tip])) if nose_tip else 0
    }
    return structure

def calculate_ear_position(landmarks, location):
    """Estimate ear position based on face structure"""
    chin = landmarks.get('chin', [])
    face_width = location[1] - location[3]
    
    if len(chin) >= 2:
        ear_left = {
            'x': float(chin[0][0]),
            'y': float(chin[0][1]),
            'estimated_width': float(face_width * 0.15)
        }
        ear_right = {
            'x': float(chin[-1][0]),
            'y': float(chin[-1][1]),
            'estimated_width': float(face_width * 0.15)
        }
        return {'left': ear_left, 'right': ear_right}
    return None

def extract_contours(landmarks):
    """Extract facial edges and contours"""
    contours = {}
    for feature_name, points in landmarks.items():
        if points:
            contours[feature_name] = [[float(p[0]), float(p[1])] for p in points]
    return contours

def compare_faces(encoding1, encoding2, tolerance=0.6):
    """Compare two face encodings"""
    if not FACE_RECOGNITION_AVAILABLE:
        raise ImportError("face-recognition library is not installed. Please install CMake and dlib first.")
    distance = face_recognition.face_distance([encoding1], encoding2)[0]
    return distance <= tolerance, float(distance)

@app.post('/register')
async def register(request: RegisterRequest):
    """Register a new user with facial features"""
    try:
        print("DEBUG: Registration request received")
        print(f"DEBUG: User ID: {request.user_id}, Email: {request.email}, Name: {request.name}")
        
        # Decode base64 image
        try:
            image_data = request.image_data.split(',')[1] if ',' in request.image_data else request.image_data
            image_bytes = base64.b64decode(image_data)
            print(f"DEBUG: Image decoded, size: {len(image_bytes)} bytes")
        except Exception as e:
            print(f"DEBUG: Error decoding image: {e}")
            raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")
        
        # Encrypt image
        encrypted_image = encrypt_image(image_bytes)
        
        # Extract facial features
        try:
            image = Image.open(io.BytesIO(image_bytes))
            print(f"DEBUG: Image opened, mode: {image.mode}, size: {image.size}")
            # Convert to RGB if necessary (handles RGBA, P, etc.)
            if image.mode != 'RGB':
                image = image.convert('RGB')
                print("DEBUG: Image converted to RGB")
            image_array = np.array(image)
            print(f"DEBUG: Image array created, shape: {image_array.shape}")
        except Exception as e:
            print(f"DEBUG: Error processing image: {e}")
            import traceback
            print(traceback.format_exc())
            raise HTTPException(status_code=400, detail=f"Error processing image: {str(e)}")
        
        print("DEBUG: Extracting facial features...")
        features = extract_facial_features(image_array)
        
        if not features:
            print("DEBUG: No face detected in image")
            error_detail = (
                'No face detected in image. Please ensure:\n'
                '1. Your face is clearly visible and centered\n'
                '2. Good lighting (avoid shadows on your face)\n'
                '3. Face the camera directly\n'
                '4. Remove glasses or hat if possible\n'
                '5. Ensure your entire face is in the frame\n'
                '6. Try moving closer or further from the camera'
            )
            raise HTTPException(status_code=400, detail=error_detail)
        
        # Prepare user data
        # For Firestore, store facial_features as JSON string to avoid nested structure issues
        # Keep only essential data in the main document
        try:
            facial_features_json = json.dumps(features, default=str)
        except Exception as e:
            print(f"Error serializing facial_features: {e}")
            facial_features_json = json.dumps({'encoding': features.get('encoding', [])}, default=str)
        
        # Ensure encoding is a simple list of floats (not nested)
        encoding_list = features.get('encoding', [])
        if isinstance(encoding_list, np.ndarray):
            encoding_list = encoding_list.tolist()
        elif not isinstance(encoding_list, list):
            encoding_list = list(encoding_list)
        # Ensure all elements are Python floats, not numpy types
        encoding_list = [float(x) for x in encoding_list]
        
        # Prepare simplified user data for Firestore (avoid deeply nested structures)
        user_data = {
            'user_id': str(request.user_id),
            'email': str(request.email),
            'name': str(request.name),
            'encrypted_image': str(encrypted_image),
            'facial_features_json': str(facial_features_json),  # Store as JSON string
            'encoding': encoding_list,  # Store encoding as simple list of floats
            'face_width': float(features.get('face_width', 0)),
            'face_height': float(features.get('face_height', 0)),
            'registered_at': str(datetime.now().isoformat()),
        }
        
        # Add eye_distance only if it's a number
        eye_dist = features.get('eye_distance')
        if eye_dist is not None:
            try:
                user_data['eye_distance'] = float(eye_dist)
            except (ValueError, TypeError):
                pass
        
        # Add liveness_data if provided (as JSON string if complex)
        if request.liveness_data:
            try:
                if isinstance(request.liveness_data, dict) and any(isinstance(v, (dict, list)) for v in request.liveness_data.values()):
                    user_data['liveness_data_json'] = str(json.dumps(request.liveness_data, default=str))
                else:
                    user_data['liveness_data'] = request.liveness_data
            except Exception as e:
                print(f"Warning: Could not serialize liveness_data: {e}")
        
        # Store in Firebase if available, otherwise use in-memory storage
        if db:
            # Store in Firestore - ensure all values are Firestore-compatible
            try:
                doc_ref = db.collection('users').document(request.user_id)
                print(f"DEBUG: Storing user data with keys: {list(user_data.keys())}")
                doc_ref.set(user_data)
                storage_type = "Firebase"
            except Exception as e:
                print(f"DEBUG: Firestore error: {e}")
                import traceback
                print(traceback.format_exc())
                raise
        else:
            # Store in memory (temporary, lost on server restart)
            # For in-memory, we can keep the full features object
            in_memory_user_data = {
                'user_id': request.user_id,
                'email': request.email,
                'name': request.name,
                'encrypted_image': encrypted_image,
                'facial_features': features,  # Keep full object for in-memory
                'liveness_data': request.liveness_data,
                'registered_at': datetime.now().isoformat(),
                'encoding': features['encoding']
            }
            in_memory_users[request.user_id] = in_memory_user_data
            storage_type = "in-memory (temporary)"
        
        return JSONResponse(content={
            'success': True,
            'message': f'User registered successfully ({storage_type})',
            'user_id': request.user_id,
            'storage_type': storage_type
        }, status_code=200)
        
    except HTTPException:
        raise
    except ImportError as e:
        error_msg = str(e)
        if "face-recognition" in error_msg.lower():
            error_msg = "Face recognition library not installed. Please install CMake and dlib first. See README.md for instructions."
        raise HTTPException(status_code=500, detail=error_msg)
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Registration error: {e}")
        print(f"Traceback: {error_trace}")
        error_detail = str(e)
        if "face-recognition" in error_detail.lower() or "dlib" in error_detail.lower():
            error_detail = "Face recognition library not installed. Please install CMake and dlib first."
        raise HTTPException(status_code=500, detail=f"Registration failed: {error_detail}")

@app.post('/login')
async def login(request: LoginRequest):
    """Standard login mode: Face detection → Compare with DB → Grant access"""
    try:
        print("DEBUG: Login request received")
        
        # Check if we have any storage (Firebase or in-memory)
        if not db and len(in_memory_users) == 0:
            print("DEBUG: No storage available and no users registered")
            raise HTTPException(
                status_code=404, 
                detail="No users registered yet. Please register a user first using the /register endpoint. Registration works without Firebase (uses temporary in-memory storage)."
            )
        
        print("DEBUG: Decoding image data")
        # Decode and process image
        try:
            image_data = request.image_data.split(',')[1] if ',' in request.image_data else request.image_data
            image_bytes = base64.b64decode(image_data)
            print(f"DEBUG: Image decoded, size: {len(image_bytes)} bytes")
        except Exception as e:
            print(f"DEBUG: Error decoding image: {e}")
            raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")
        
        try:
            image = Image.open(io.BytesIO(image_bytes))
            print(f"DEBUG: Image opened, mode: {image.mode}, size: {image.size}")
            # Convert to RGB if necessary (handles RGBA, P, etc.)
            if image.mode != 'RGB':
                image = image.convert('RGB')
                print("DEBUG: Image converted to RGB")
            image_array = np.array(image)
            print(f"DEBUG: Image array created, shape: {image_array.shape}")
        except Exception as e:
            print(f"DEBUG: Error processing image: {e}")
            import traceback
            print(traceback.format_exc())
            raise HTTPException(status_code=400, detail=f"Error processing image: {str(e)}")
        
        print("DEBUG: Extracting facial features")
        # Extract facial features from login attempt
        try:
            login_features = extract_facial_features(image_array)
            print(f"DEBUG: Facial features extracted: {login_features is not None}")
        except Exception as e:
            print(f"DEBUG: Error extracting features: {e}")
            import traceback
            print(traceback.format_exc())
            raise HTTPException(status_code=500, detail=f"Error extracting facial features: {str(e)}")
        
        if not login_features:
            print("DEBUG: No face detected")
            raise HTTPException(status_code=400, detail='No face detected')
        
        print("DEBUG: Querying users from database")
        # Compare with all registered users
        users_list = []
        
        if db:
            # Use Firebase
            try:
                users_ref = db.collection('users')
                users = users_ref.stream()
                print("DEBUG: Users query executed from Firebase")
                for user_doc in users:
                    users_list.append(user_doc.to_dict())
            except Exception as e:
                print(f"DEBUG: Error querying users from Firebase: {e}")
                import traceback
                print(traceback.format_exc())
                raise HTTPException(status_code=500, detail=f"Error querying database: {str(e)}")
        else:
            # Use in-memory storage
            print("DEBUG: Using in-memory user storage")
            users_list = list(in_memory_users.values())
        
        best_match = None
        best_distance = float('inf')
        user_count = 0
        
        print(f"DEBUG: Comparing with {len(users_list)} registered users")
        for user_data in users_list:
            try:
                user_count += 1
                user_id = user_data.get('user_id', 'unknown')
                stored_encoding_data = user_data.get('encoding', [])
                
                if not stored_encoding_data or len(stored_encoding_data) == 0:
                    print(f"DEBUG: User {user_id} has no encoding")
                    continue
                
                stored_encoding = np.array(stored_encoding_data)
                
                if len(stored_encoding) != 128:  # Face encoding should be 128-dimensional
                    print(f"DEBUG: User {user_id} has invalid encoding length: {len(stored_encoding)}")
                    continue
                
                # Convert login_features encoding from list to numpy array
                login_encoding = np.array(login_features['encoding'])
                
                if len(login_encoding) != 128:
                    print(f"DEBUG: Login encoding has invalid length: {len(login_encoding)}")
                    raise ValueError("Login encoding has invalid dimensions")
                
                print(f"DEBUG: Comparing with user {user_id}")
                match, distance = compare_faces(
                    login_encoding,
                    stored_encoding
                )
                
                print(f"DEBUG: Match result for user {user_id}: match={match}, distance={distance}")
                
                if match and distance < best_distance:
                    best_distance = distance
                    best_match = {
                        'user_id': user_data.get('user_id'),
                        'name': user_data.get('name'),
                        'email': user_data.get('email'),
                        'confidence': 1 - distance  # Convert distance to confidence
                    }
                    print(f"DEBUG: Found match with user {user_id}, distance: {distance}")
            except Exception as e:
                # Skip users with invalid encoding data
                print(f"Warning: Error processing user {user_data.get('user_id', 'unknown')}: {e}")
                import traceback
                print(traceback.format_exc())
                import traceback
                print(traceback.format_exc())
                continue
        
        print(f"DEBUG: Processed {user_count} users, best_match: {best_match is not None}")
        
        if best_match:
            return JSONResponse(content={
                'success': True,
                'authenticated': True,
                'user': best_match
            }, status_code=200)
        else:
            return JSONResponse(content={
                'success': False,
                'authenticated': False,
                'message': 'Face not recognized'
            }, status_code=401)
            
    except HTTPException:
        raise
    except ImportError as e:
        error_msg = str(e)
        if "face-recognition" in error_msg.lower():
            error_msg = "Face recognition library not installed. Please install CMake and dlib first. See README.md for instructions."
        raise HTTPException(status_code=500, detail=error_msg)
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Login error: {e}")
        print(f"Traceback: {error_trace}")
        error_detail = str(e)
        if "face-recognition" in error_detail.lower() or "dlib" in error_detail.lower():
            error_detail = "Face recognition library not installed. Please install CMake and dlib first."
        raise HTTPException(status_code=500, detail=f"Login failed: {error_detail}")

@app.post('/high_security/start')
async def start_high_security(request: HighSecurityStartRequest):
    """Start high security mode session"""
    try:
        # Verify initial face
        image_data = request.image_data.split(',')[1] if ',' in request.image_data else request.image_data
        image_bytes = base64.b64decode(image_data)
        image = Image.open(io.BytesIO(image_bytes))
        # Convert to RGB if necessary (handles RGBA, P, etc.)
        if image.mode != 'RGB':
            image = image.convert('RGB')
        image_array = np.array(image)
        
        login_features = extract_facial_features(image_array)
        if not login_features:
            raise HTTPException(status_code=400, detail='No face detected')
        
        # Get user from database (Firebase or in-memory)
        user_data = None
        
        if db:
            # Use Firebase
            user_ref = db.collection('users').document(request.user_id)
            user_doc = user_ref.get()
            
            if not user_doc.exists:
                raise HTTPException(status_code=404, detail='User not found')
            
            user_data = user_doc.to_dict()
        else:
            # Use in-memory storage
            if request.user_id not in in_memory_users:
                raise HTTPException(status_code=404, detail='User not found')
            
            user_data = in_memory_users[request.user_id]
        
        stored_encoding = np.array(user_data.get('encoding', []))
        
        # Convert login_features encoding from list to numpy array
        login_encoding = np.array(login_features['encoding'])
        match, distance = compare_faces(login_encoding, stored_encoding)
        
        if not match:
            raise HTTPException(status_code=401, detail='Face verification failed')
        
        # Create session
        session_id = f"{request.user_id}_{int(time.time())}"
        active_sessions[session_id] = {
            'user_id': request.user_id,
            'last_face_detected': time.time(),
            'countdown_start': None,
            'active': True
        }
        
        # Start continuous verification thread
        thread = threading.Thread(
            target=continuous_verification,
            args=(session_id,),
            daemon=True
        )
        thread.start()
        
        # Return user data along with session info for dashboard redirect
        return JSONResponse(content={
            'success': True,
            'authenticated': True,
            'session_id': session_id,
            'user': {
                'user_id': request.user_id,
                'name': user_data.get('name', 'User'),
                'email': user_data.get('email', ''),
                'confidence': 1.0 - distance  # Use actual distance for confidence
            },
            'message': 'High security mode activated'
        }, status_code=200)
        
    except HTTPException:
        raise
    except ImportError as e:
        error_msg = str(e)
        if "face-recognition" in error_msg.lower():
            error_msg = "Face recognition library not installed. Please install CMake and dlib first. See README.md for instructions."
        raise HTTPException(status_code=500, detail=error_msg)
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"High security start error: {e}")
        print(f"Traceback: {error_trace}")
        error_detail = str(e)
        if "face-recognition" in error_detail.lower() or "dlib" in error_detail.lower():
            error_detail = "Face recognition library not installed. Please install CMake and dlib first."
        raise HTTPException(status_code=500, detail=f"High security start failed: {error_detail}")

@app.post('/high_security/verify')
async def verify_face(request: HighSecurityVerifyRequest):
    """Verify face for high security mode (called every 5 seconds)"""
    try:
        if request.session_id not in active_sessions:
            raise HTTPException(status_code=404, detail='Invalid session')
        
        session = active_sessions[request.session_id]
        
        if not session['active']:
            return JSONResponse(content={
                'success': False,
                'logged_out': True,
                'message': 'Session expired'
            }, status_code=200)
        
        # Process image
        image_data = request.image_data.split(',')[1] if ',' in request.image_data else request.image_data
        image_bytes = base64.b64decode(image_data)
        image = Image.open(io.BytesIO(image_bytes))
        # Convert to RGB if necessary (handles RGBA, P, etc.)
        if image.mode != 'RGB':
            image = image.convert('RGB')
        image_array = np.array(image)
        
        # Check if face is present
        face_features = extract_facial_features(image_array)
        
        if face_features:
            # Verify it's the same user
            user_data = None
            
            if db:
                # Use Firebase
                user_ref = db.collection('users').document(session['user_id'])
                user_doc = user_ref.get()
                if not user_doc.exists:
                    raise HTTPException(status_code=404, detail='User not found')
                user_data = user_doc.to_dict()
            else:
                # Use in-memory storage
                if session['user_id'] not in in_memory_users:
                    raise HTTPException(status_code=404, detail='User not found')
                user_data = in_memory_users[session['user_id']]
            
            stored_encoding = np.array(user_data.get('encoding', []))
            
            # Convert face_features encoding from list to numpy array
            face_encoding = np.array(face_features['encoding'])
            match, distance = compare_faces(face_encoding, stored_encoding)
            
            if match:
                session['last_face_detected'] = time.time()
                session['countdown_start'] = None
                return JSONResponse(content={
                    'success': True,
                    'face_detected': True,
                    'verified': True
                }, status_code=200)
            else:
                # Face detected but not matching
                return JSONResponse(content={
                    'success': False,
                    'face_detected': True,
                    'verified': False,
                    'message': 'Face mismatch'
                }, status_code=401)
        else:
            # No face detected
            current_time = time.time()
            time_since_last_detection = current_time - session['last_face_detected']
            
            if time_since_last_detection > 5:  # 5 seconds without face
                if session['countdown_start'] is None:
                    session['countdown_start'] = current_time
                
                countdown_elapsed = current_time - session['countdown_start']
                remaining_time = max(0, 30 - countdown_elapsed)
                
                if remaining_time <= 0:
                    # Auto logout
                    session['active'] = False
                    del active_sessions[request.session_id]
                    return JSONResponse(content={
                        'success': False,
                        'face_detected': False,
                        'logged_out': True,
                        'message': 'Auto logout: Face not detected for 30 seconds'
                    }, status_code=200)
                else:
                    return JSONResponse(content={
                        'success': False,
                        'face_detected': False,
                        'countdown': remaining_time,
                        'message': f'Face not detected. Logging out in {int(remaining_time)} seconds'
                    }, status_code=200)
        
        return JSONResponse(content={
            'success': True,
            'face_detected': False
        }, status_code=200)
        
    except HTTPException:
        raise
    except ImportError as e:
        error_msg = str(e)
        if "face-recognition" in error_msg.lower():
            error_msg = "Face recognition library not installed. Please install CMake and dlib first. See README.md for instructions."
        raise HTTPException(status_code=500, detail=error_msg)
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Verify face error: {e}")
        print(f"Traceback: {error_trace}")
        error_detail = str(e)
        if "face-recognition" in error_detail.lower() or "dlib" in error_detail.lower():
            error_detail = "Face recognition library not installed. Please install CMake and dlib first."
        raise HTTPException(status_code=500, detail=f"Face verification failed: {error_detail}")

@app.post('/high_security/stop')
async def stop_high_security(request: HighSecurityStopRequest):
    """Stop high security mode session"""
    try:
        if request.session_id in active_sessions:
            active_sessions[request.session_id]['active'] = False
            del active_sessions[request.session_id]
        
        return JSONResponse(content={
            'success': True,
            'message': 'Session stopped'
        }, status_code=200)
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

def continuous_verification(session_id):
    """Background thread for continuous verification"""
    while session_id in active_sessions and active_sessions[session_id]['active']:
        time.sleep(5)  # Check every 5 seconds
        # Actual verification happens via API calls from client

@app.post('/admin/login')
async def admin_login(request: AdminLoginRequest):
    """Admin login: Face authentication for admin access"""
    try:
        print("DEBUG: Admin login request received")
        
        # Decode and process image
        try:
            image_data = request.image_data.split(',')[1] if ',' in request.image_data else request.image_data
            image_bytes = base64.b64decode(image_data)
            print(f"DEBUG: Admin image decoded, size: {len(image_bytes)} bytes")
        except Exception as e:
            print(f"DEBUG: Error decoding admin image: {e}")
            raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")
        
        try:
            image = Image.open(io.BytesIO(image_bytes))
            if image.mode != 'RGB':
                image = image.convert('RGB')
            image_array = np.array(image)
            print(f"DEBUG: Admin image processed, shape: {image_array.shape}")
        except Exception as e:
            print(f"DEBUG: Error processing admin image: {e}")
            raise HTTPException(status_code=400, detail=f"Error processing image: {str(e)}")
        
        # Extract facial features
        try:
            admin_features = extract_facial_features(image_array)
            print(f"DEBUG: Admin facial features extracted: {admin_features is not None}")
        except Exception as e:
            print(f"DEBUG: Error extracting admin features: {e}")
            raise HTTPException(status_code=500, detail=f"Error extracting facial features: {str(e)}")
        
        if not admin_features:
            print("DEBUG: No face detected in admin login")
            raise HTTPException(status_code=400, detail='Fuck u noob, ur are not admin! No face detected.')
        
        # Get all users and check if any match admin IDs
        users_list = []
        
        if db:
            try:
                users_ref = db.collection('users')
                users = users_ref.stream()
                for user_doc in users:
                    users_list.append(user_doc.to_dict())
            except Exception as e:
                print(f"DEBUG: Error querying users: {e}")
                raise HTTPException(status_code=500, detail=f"Error querying database: {str(e)}")
        else:
            users_list = list(in_memory_users.values())
        
        # Check against admin users
        admin_match = None
        best_distance = float('inf')
        
        print(f"DEBUG: Checking against {len(users_list)} users for admin access")
        print(f"DEBUG: ADMIN_USER_IDS from env: {ADMIN_USER_IDS}")
        for user_data in users_list:
            try:
                user_id = user_data.get('user_id', '')
                
                # Check if user is admin - ONLY from ADMIN_USER_IDS environment variable
                # This ensures only explicitly configured admins can access
                is_admin = user_id in ADMIN_USER_IDS
                
                print(f"DEBUG: User {user_id} - is_admin check: {is_admin} (in ADMIN_USER_IDS: {user_id in ADMIN_USER_IDS}, has is_admin flag: {user_data.get('is_admin', False)}, role: {user_data.get('role')})")
                
                if not is_admin:
                    continue
                
                stored_encoding_data = user_data.get('encoding', [])
                if not stored_encoding_data or len(stored_encoding_data) == 0:
                    continue
                
                stored_encoding = np.array(stored_encoding_data)
                if len(stored_encoding) != 128:
                    continue
                
                admin_encoding = np.array(admin_features['encoding'])
                if len(admin_encoding) != 128:
                    continue
                
                match, distance = compare_faces(admin_encoding, stored_encoding)
                
                if match and distance < best_distance:
                    best_distance = distance
                    admin_match = {
                        'user_id': user_id,
                        'name': user_data.get('name', 'Admin'),
                        'email': user_data.get('email', ''),
                        'confidence': 1 - distance
                    }
                    print(f"DEBUG: Found admin match: {user_id}, distance: {distance}")
            except Exception as e:
                print(f"Warning: Error processing admin user {user_data.get('user_id', 'unknown')}: {e}")
                continue
        
        if admin_match:
            return JSONResponse(content={
                'success': True,
                'authenticated': True,
                'admin': True,
                'user': admin_match
            }, status_code=200)
        else:
            return JSONResponse(content={
                'success': False,
                'authenticated': False,
                'admin': False,
                'message': 'Fuck u noob, ur are not admin! Access denied.'
            }, status_code=403)
            
    except HTTPException:
        raise
    except ImportError as e:
        error_msg = str(e)
        if "face-recognition" in error_msg.lower():
            error_msg = "Face recognition library not installed. Please install CMake and dlib first."
        raise HTTPException(status_code=500, detail=error_msg)
    except Exception as e:
        import traceback
        error_trace = traceback.format_exc()
        print(f"Admin login error: {e}")
        print(f"Traceback: {error_trace}")
        raise HTTPException(status_code=500, detail=f"Admin login failed: {str(e)}")

@app.post('/admin/promote')
async def promote_to_admin(user_id: str):
    """Promote a user to admin (for initial setup)"""
    try:
        if db:
            user_ref = db.collection('users').document(user_id)
            user_doc = user_ref.get()
            
            if not user_doc.exists:
                raise HTTPException(status_code=404, detail='User not found')
            
            # Update user to admin
            user_ref.update({
                'is_admin': True,
                'role': 'admin',
                'promoted_at': datetime.now().isoformat()
            })
            
            return JSONResponse(content={
                'success': True,
                'message': f'User {user_id} promoted to admin'
            }, status_code=200)
        else:
            # In-memory storage
            if user_id not in in_memory_users:
                raise HTTPException(status_code=404, detail='User not found')
            
            in_memory_users[user_id]['is_admin'] = True
            in_memory_users[user_id]['role'] = 'admin'
            
            return JSONResponse(content={
                'success': True,
                'message': f'User {user_id} promoted to admin (in-memory)'
            }, status_code=200)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error promoting user: {str(e)}")

@app.get('/admin/users')
async def get_all_users():
    """Get all registered users (admin only)"""
    try:
        users_list = []
        
        if db:
            users_ref = db.collection('users')
            users = users_ref.stream()
            for user_doc in users:
                user_data = user_doc.to_dict()
                # Don't send sensitive data
                users_list.append({
                    'user_id': user_data.get('user_id'),
                    'name': user_data.get('name'),
                    'email': user_data.get('email'),
                    'registered_at': user_data.get('registered_at'),
                    'is_admin': user_data.get('user_id') in ADMIN_USER_IDS
                })
        else:
            for user_id, user_data in in_memory_users.items():
                users_list.append({
                    'user_id': user_data.get('user_id'),
                    'name': user_data.get('name'),
                    'email': user_data.get('email'),
                    'registered_at': user_data.get('registered_at'),
                    'is_admin': user_data.get('user_id') in ADMIN_USER_IDS
                })
        
        return JSONResponse(content={
            'success': True,
            'users': users_list,
            'total': len(users_list)
        }, status_code=200)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching users: {str(e)}")

@app.get('/')
async def root():
    """Root endpoint"""
    return {
        'message': 'Face Recognition API',
        'version': '1.0.0',
        'endpoints': {
            'register': '/register',
            'login': '/login',
            'high_security_start': '/high_security/start',
            'high_security_verify': '/high_security/verify',
            'high_security_stop': '/high_security/stop'
        }
    }

if __name__ == '__main__':
    import uvicorn
    import sys
    import socket
    
    def find_free_port(start_port=5001, max_attempts=20):
        """Find a free port starting from start_port"""
        for i in range(max_attempts):
            port = start_port + i
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                sock.bind(('127.0.0.1', port))
                sock.close()
                return port
            except OSError:
                continue
        return None
    
    # Check if port is provided as argument
    if len(sys.argv) > 1:
        port = int(sys.argv[1])
    else:
        # Auto-find free port
        port = find_free_port(5001)
        if port is None:
            print("ERROR: Could not find a free port. Please close some applications or specify a port:")
            print("Usage: python app.py <port_number>")
            sys.exit(1)
    
    print("Starting Face Recognition Server...")
    print(f"Registration endpoint: http://localhost:{port}/register")
    print(f"Login endpoint: http://localhost:{port}/login")
    print(f"High Security endpoints: http://localhost:{port}/high_security/*")
    print(f"API Documentation: http://localhost:{port}/docs")
    print(f"\nServer running on: http://localhost:{port}")
    print(f"\n⚠️  IMPORTANT: Update HTML files to use port {port}")
    print(f"   Search for 'localhost:5001' and replace with 'localhost:{port}'")
    # Use 127.0.0.1 instead of 0.0.0.0 to avoid Windows permission issues
    uvicorn.run(app, host='127.0.0.1', port=port)
