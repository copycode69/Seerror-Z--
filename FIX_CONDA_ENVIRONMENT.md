# Fix Conda Environment Activation

## Problem
Even after `conda activate facerec`, it's still using system Python instead of conda Python.

## Solution: Use Anaconda Prompt

### Option 1: Use Anaconda Prompt (Easiest)

1. **Close current PowerShell**
2. **Open "Anaconda Prompt"** from Start Menu
3. Run:
   ```bash
   conda activate facerec
   cd C:\Users\LENOVO\Desktop\testing
   python --version  # Should show Python 3.11.x
   python -c "import dlib; print('dlib OK')"
   pip install face-recognition --no-deps
   pip install face-recognition-models
   pip install -r requirements.txt
   python app.py
   ```

### Option 2: Initialize Conda in PowerShell

If you want to use regular PowerShell:

1. **Run this once** to initialize conda:
   ```powershell
   conda init powershell
   ```
2. **Close and reopen PowerShell**
3. Then activate:
   ```powershell
   conda activate facerec
   ```

## Verify Environment is Active

After activating, check:
```bash
python --version  # Should be 3.11.x (not 3.13)
where python       # Should point to conda environment
python -c "import dlib; print('OK')"
```

## Recommended: Use Anaconda Prompt

Anaconda Prompt automatically handles conda activation correctly.



