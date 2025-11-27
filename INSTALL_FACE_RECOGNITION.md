# Install face-recognition in Conda Environment

## The Problem
You're getting 500 errors because `face-recognition` is not installed. You installed `dlib` via conda, but you need to install `face-recognition` in the same conda environment.

## Solution

### Step 1: Activate Conda Environment
Open **Anaconda Prompt** (not regular PowerShell) and run:
```bash
conda activate facerec
```

### Step 2: Navigate to Project
```bash
cd C:\Users\LENOVO\Desktop\testing
```

### Step 3: Install face-recognition
```bash
pip install face-recognition
```

This will use the dlib already installed via conda, so it won't try to compile dlib again.

### Step 4: Install Other Dependencies
```bash
pip install -r requirements.txt
```

### Step 5: Run Server
```bash
python app.py
```

## Why This Works
- Conda environment has dlib pre-built (no compilation needed)
- pip installs face-recognition which uses the conda dlib
- Everything works together!

## Alternative: Use Anaconda Prompt
If regular PowerShell doesn't recognize `conda`, use **Anaconda Prompt** from Start Menu.



