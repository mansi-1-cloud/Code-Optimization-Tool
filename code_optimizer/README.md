# Code Optimizer - Multi-Language Code Optimization Tool

A comprehensive code optimization tool that supports **C, C++ and Java**. This tool analyzes and optimizes code using industry-standard optimization techniques while maintaining program logic and behavior.

## 📋 Features

### Optimization Techniques

1. **Constant Folding**
   - Evaluates constant arithmetic expressions at compile time
   - Example: `a = 2 + 3` → `a = 5`
   - Supported expressions: addition, subtraction, multiplication, division, modulo

2. **Dead Code Elimination**
   - Removes unreachable code after return statements, break statements, etc.
   - Example: Code after `return` statement is removed
   - Helps reduce binary size and improves readability

3. **Unused Variable Removal**
   - Identifies and comments out variables assigned but never used
   - Helps clean up unnecessary variable declarations
   - Preserves code functionality by commenting instead of deleting

4. **Redundant Assignment Removal**
   - Detects variables that are assigned multiple times without being used between assignments
   - Example: Removes first assignment if variable is immediately reassigned
   - Reduces memory operations and improves performance

### Supported Languages
-  **Python** (.py)
-  **Java** (.java)
-  **C++** (.cpp, .cc, .cxx)
-  **C** (.c)

### Additional Features
- **Auto Language Detection**: Automatically detects the programming language with confidence scoring
- **Side-by-Side Comparison**: View original and optimized code simultaneously
- **Detailed Reports**: Comprehensive optimization statistics and categorization
- **REST API**: Backend API for programmatic access
- **Interactive UI**: Modern, responsive web interface

## Project Structure

```
code_optimizer/
├── backend/
│   ├── optimizer/
│   │   ├── __init__.py
│   │   ├── analyzer.py          # Code parsing and analysis
│   │   ├── optimizations.py     # Optimization implementations
│   │   └── language_detector.py # Language detection
│   ├── app.py                   # Flask API server
│   └── requirements.txt          # Python dependencies
├── frontend/
│   ├── index.html               # UI markup
│   ├── style.css                # Styling
│   └── script.js                # Client-side logic
└── README.md                    # This file
```

## Start Project 

### Prerequisites
- Python 3.8+
- pip
- Modern browser (Chrome/Edge/Firefox)

### Step 1: Open project root
```powershell
cd "C:\Users\hp\Desktop\compiler-tool-main\code_optimizer"

### Step 2: Install backend dependencies
```powershell
cd backend
py -m pip install -r requirements.txt
```

If `py` is unavailable:
```powershell
python -m pip install -r requirements.txt
```

### Step 3: Start backend API (Terminal 1)
```powershell
cd "C:\Users\hp\Desktop\compiler-tool-main\code_optimizer\backend"
py app.py
```

### Step 4: Start frontend (Terminal 2)
```powershell
cd "C:\Users\hp\Desktop\compiler-tool-main\code_optimizer\frontend"
py -m http.server 8000
```

Open:
```text
http://localhost:8000
```

Then press `Ctrl+F5` once to hard-refresh latest JS/CSS.

### Step 5: Use the app
1. Select language (Java/C++/C).
2. Paste code in Original Code.
3. Click Optimize Code.
4. Check:
   - Optimized Code
   - Optimized Code Output
   - Line reduction stats
   - Optimizations Applied (line-wise before/after)
   - Detected expression parse trees

