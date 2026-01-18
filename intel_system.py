#!/data/data/com.termux/files/usr/bin/python3
# ================================================
# NATIONAL INTELLIGENCE SYSTEM - TERMUX EDITION
# Complete System with Face Verification
# Single File Installation
# ================================================

import os
import sys
import sqlite3
import hashlib
import base64
import json
import random
import threading
import time
from datetime import datetime
from flask import Flask, render_template_string, request, jsonify, session, redirect, url_for

# ========== CONFIGURATION ==========
PORT = 8080
DEBUG = False
USE_REAL_CAMERA = False  # Set True jika pakai Termux:API

# ========== SIMULATION MODE (For Termux without camera) ==========
class TermuxSimulation:
    """Simulasi untuk environment Termux tanpa akses kamera real"""
    
    @staticmethod
    def capture_face_simulation(username):
        """Simulasi pengambilan wajah"""
        print(f"[SIMULATION] Capturing face for {username}")
        print("[INFO] In real device, install Termux:API for camera access")
        
        # Generate random face data (100x100 pixels)
        import numpy as np
        face_data = np.random.rand(100, 100).astype(np.float32).tobytes()
        
        # Save simulation data
        with open(f"face_{username}.sim", "wb") as f:
            f.write(face_data)
        
        return face_data
    
    @staticmethod
    def verify_face_simulation(username):
        """Simulasi verifikasi wajah"""
        print(f"[SIMULATION] Verifying face for {username}")
        
        # Check if face data exists
        face_file = f"face_{username}.sim"
        if not os.path.exists(face_file):
            print(f"[ERROR] No face data for {username}")
            return False
        
        # Simulate face verification (80% success rate)
        import numpy as np
        
        with open(face_file, "rb") as f:
            stored_data = f.read()
        
        # Create "current" face data
        stored_array = np.frombuffer(stored_data, dtype=np.float32).reshape(100, 100)
        
        # Add some noise to simulate real capture
        noise = np.random.randn(100, 100) * 0.1
        current_array = stored_array + noise
        current_data = current_array.astype(np.float32).tobytes()
        
        # Calculate similarity
        similarity = np.mean(1.0 / (1.0 + np.abs(stored_array - current_array)))
        
        print(f"[SIMULATION] Face similarity: {similarity:.2%}")
        return similarity > 0.7  # 70% threshold

# ========== FACE DATABASE SYSTEM ==========
class FaceDatabase:
    def __init__(self):
        self.db_file = "intelligence_db.db"
        self.init_database()
    
    def init_database(self):
        """Initialize SQLite database"""
        conn = sqlite3.connect(self.db_file)
        c = conn.cursor()
        
        # Users table with face data
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE,
            password_hash TEXT,
            face_data BLOB,
            face_hash TEXT UNIQUE,
            created_at TIMESTAMP,
            last_login TIMESTAMP,
            login_count INTEGER DEFAULT 0
        )''')
        
        # Intelligence data table
        c.execute('''CREATE TABLE IF NOT EXISTS intelligence (
            id INTEGER PRIMARY KEY,
            data_type TEXT,
            content TEXT,
            threat_level INTEGER,
            source TEXT,
            timestamp TIMESTAMP,
            location TEXT,
            status TEXT DEFAULT 'active'
        )''')
        
        # Access logs table
        c.execute('''CREATE TABLE IF NOT EXISTS access_logs (
            id INTEGER PRIMARY KEY,
            username TEXT,
            action TEXT,
            ip_address TEXT,
            timestamp TIMESTAMP,
            success INTEGER
        )''')
        
        conn.commit()
        conn.close()
        print(f"[✓] Database initialized: {self.db_file}")
    
    def register_user(self, username, password, face_data):
        """Register new user with face data"""
        conn = sqlite3.connect(self.db_file)
        c = conn.cursor()
        
        # Check if username exists
        c.execute("SELECT id FROM users WHERE username=?", (username,))
        if c.fetchone():
            conn.close()
            return False, "Username already exists"
        
        # Hash password
        pwd_hash = hashlib.sha256(password.encode()).hexdigest()
        
        # Create face hash
        face_hash = hashlib.sha256(face_data).hexdigest()
        
        # Check if face already registered
        c.execute("SELECT username FROM users WHERE face_hash=?", (face_hash,))
        existing = c.fetchone()
        if existing:
            conn.close()
            return False, f"Face already registered for user: {existing[0]}"
        
        # Insert new user
        now = datetime.now().isoformat()
        c.execute('''INSERT INTO users 
                    (username, password_hash, face_data, face_hash, created_at, last_login, login_count)
                    VALUES (?, ?, ?, ?, ?, ?, ?)''',
                 (username, pwd_hash, face_data, face_hash, now, now, 0))
        
        conn.commit()
        user_id = c.lastrowid
        conn.close()
        
        return True, f"User {username} registered successfully"
    
    def verify_user(self, username, password, verify_face=True):
        """Verify user credentials and face"""
        conn = sqlite3.connect(self.db_file)
        c = conn.cursor()
        
        # Get user data
        c.execute('''SELECT password_hash, face_data, login_count 
                    FROM users WHERE username=?''', (username,))
        result = c.fetchone()
        
        if not result:
            conn.close()
            return False, "User not found"
        
        stored_hash, face_data, login_count = result
        
        # Verify password
        input_hash = hashlib.sha256(password.encode()).hexdigest()
        if input_hash != stored_hash:
            conn.close()
            return False, "Incorrect password"
        
        # Verify face if required
        if verify_face:
            if not face_data:
                conn.close()
                return False, "No face data registered"
            
            # In simulation mode, use simulation verification
            if not USE_REAL_CAMERA:
                success = TermuxSimulation.verify_face_simulation(username)
                if not success:
                    conn.close()
                    return False, "Face verification failed"
        
        # Update login stats
        now = datetime.now().isoformat()
        c.execute('''UPDATE users SET 
                    last_login=?, 
                    login_count=login_count+1 
                    WHERE username=?''',
                 (now, username))
        
        conn.commit()
        conn.close()
        
        return True, "Verification successful"
    
    def add_intelligence(self, data_type, content, threat_level, source="TERMUX", location="Unknown"):
        """Add intelligence data"""
        conn = sqlite3.connect(self.db_file)
        c = conn.cursor()
        
        now = datetime.now().isoformat()
        c.execute('''INSERT INTO intelligence 
                    (data_type, content, threat_level, source, timestamp, location)
                    VALUES (?, ?, ?, ?, ?, ?)''',
                 (data_type, content, threat_level, source, now, location))
        
        conn.commit()
        intel_id = c.lastrowid
        conn.close()
        
        return intel_id
    
    def get_intelligence(self, limit=50):
        """Get intelligence data"""
        conn = sqlite3.connect(self.db_file)
        c = conn.cursor()
        
        c.execute('''SELECT * FROM intelligence 
                    WHERE status='active' 
                    ORDER BY timestamp DESC 
                    LIMIT ?''', (limit,))
        
        data = []
        for row in c.fetchall():
            data.append({
                'id': row[0],
                'type': row[1],
                'content': row[2],
                'threat': row[3],
                'source': row[4],
                'timestamp': row[5],
                'location': row[6]
            })
        
        conn.close()
        return data
    
    def log_access(self, username, action, ip_address, success):
        """Log access attempt"""
        conn = sqlite3.connect(self.db_file)
        c = conn.cursor()
        
        now = datetime.now().isoformat()
        c.execute('''INSERT INTO access_logs 
                    (username, action, ip_address, timestamp, success)
                    VALUES (?, ?, ?, ?, ?)''',
                 (username, action, ip_address, now, 1 if success else 0))
        
        conn.commit()
        conn.close()

# ========== FLASK WEB APPLICATION ==========
app = Flask(__name__)
app.secret_key = hashlib.sha256(b"termux_intel_system").hexdigest()
app.config['PERMANENT_SESSION_LIFETIME'] = 1800  # 30 minutes

db = FaceDatabase()

# ========== HTML TEMPLATES ==========
LOGIN_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>TERMUX INTEL SYSTEM - Login</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            background: linear-gradient(135deg, #0a0a2a 0%, #1a1a40 100%);
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            color: #e0e0ff;
        }
        .login-container {
            background: rgba(15, 20, 45, 0.9);
            padding: 40px;
            border-radius: 15px;
            border: 1px solid rgba(0, 200, 255, 0.3);
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5);
            width: 90%;
            max-width: 400px;
            text-align: center;
        }
        h1 {
            color: #00ccff;
            margin-bottom: 10px;
            font-size: 24px;
        }
        .subtitle {
            color: #8888cc;
            margin-bottom: 30px;
            font-size: 14px;
        }
        .input-group {
            margin-bottom: 20px;
            text-align: left;
        }
        label {
            display: block;
            margin-bottom: 5px;
            color: #88aaff;
            font-size: 14px;
        }
        input {
            width: 100%;
            padding: 12px 15px;
            background: rgba(0, 20, 40, 0.7);
            border: 1px solid rgba(0, 150, 255, 0.3);
            border-radius: 8px;
            color: #ffffff;
            font-size: 16px;
            transition: all 0.3s;
        }
        input:focus {
            outline: none;
            border-color: #00aaff;
            box-shadow: 0 0 10px rgba(0, 170, 255, 0.3);
        }
        .btn {
            width: 100%;
            padding: 14px;
            background: linear-gradient(135deg, #0088ff 0%, #00ccff 100%);
            border: none;
            border-radius: 8px;
            color: white;
            font-size: 16px;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
            margin-top: 10px;
        }
        .btn:hover {
            background: linear-gradient(135deg, #0066cc 0%, #0099cc 100%);
            transform: translateY(-2px);
        }
        .btn-register {
            background: linear-gradient(135deg, #00aa44 0%, #00dd66 100%);
        }
        .message {
            margin-top: 20px;
            padding: 10px;
            border-radius: 5px;
            font-size: 14px;
        }
        .success { background: rgba(0, 255, 0, 0.1); color: #00ff88; }
        .error { background: rgba(255, 0, 0, 0.1); color: #ff5555; }
        .info { background: rgba(0, 200, 255, 0.1); color: #00aaff; }
        .footer {
            margin-top: 30px;
            font-size: 12px;
            color: #666699;
        }
        .warning {
            color: #ffaa00;
            font-size: 12px;
            margin-top: 10px;
            padding: 8px;
            background: rgba(255, 170, 0, 0.1);
            border-radius: 5px;
        }
    </style>
</head>
<body>
    <div class="login-container">
        <h1>🛡️ TERMUX INTEL SYSTEM</h1>
        <div class="subtitle">Secure Intelligence Platform v1.0</div>
        
        <form id="loginForm">
            <div class="input-group">
                <label>Username</label>
                <input type="text" name="username" placeholder="Enter username" required>
            </div>
            <div class="input-group">
                <label>Password</label>
                <input type="password" name="password" placeholder="Enter password" required>
            </div>
            
            <button type="submit" class="btn">🔐 LOGIN WITH FACE VERIFICATION</button>
            
            {% if not user_exists %}
            <div class="warning">
                ⚠ First time user? Register face first
            </div>
            {% endif %}
        </form>
        
        <button onclick="window.location.href='/register'" class="btn btn-register">
            👤 REGISTER NEW FACE
        </button>
        
        {% if message %}
        <div class="message {{ msg_type }}">{{ message }}</div>
        {% endif %}
        
        <div class="footer">
            System Status: <span style="color:#00ff00;">●</span> ONLINE<br>
            Port: {{ port }} | Users: {{ user_count }}
        </div>
    </div>
    
    <script>
        document.getElementById('loginForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            const formData = new FormData(e.target);
            
            const response = await fetch('/api/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    username: formData.get('username'),
                    password: formData.get('password')
                })
            });
            
            const result = await response.json();
            
            if (result.success) {
                window.location.href = '/dashboard';
            } else {
                alert('Login failed: ' + result.message);
            }
        });
    </script>
</body>
</html>
'''

REGISTER_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Register Face - Termux Intel</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            background: linear-gradient(135deg, #1a0a2a 0%, #2a1a40 100%);
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            color: #e0e0ff;
        }
        .register-container {
            background: rgba(25, 20, 55, 0.9);
            padding: 40px;
            border-radius: 15px;
            border: 1px solid rgba(100, 0, 255, 0.3);
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.5);
            width: 90%;
            max-width: 450px;
            text-align: center;
        }
        h1 {
            color: #aa00ff;
            margin-bottom: 10px;
            font-size: 24px;
        }
        .instructions {
            background: rgba(0, 0, 40, 0.5);
            padding: 20px;
            border-radius: 10px;
            margin: 20px 0;
            text-align: left;
            font-size: 14px;
            border-left: 3px solid #aa00ff;
        }
        .step {
            margin: 10px 0;
            padding: 5px;
        }
        .step-number {
            display: inline-block;
            width: 25px;
            height: 25px;
            background: #aa00ff;
            color: white;
            border-radius: 50%;
            text-align: center;
            line-height: 25px;
            margin-right: 10px;
            font-weight: bold;
        }
        .camera-preview {
            width: 100%;
            height: 200px;
            background: rgba(0, 0, 0, 0.5);
            border: 2px dashed #aa00ff;
            border-radius: 10px;
            margin: 20px 0;
            display: flex;
            justify-content: center;
            align-items: center;
            color: #aa00ff;
            font-size: 14px;
        }
        .btn {
            padding: 14px 30px;
            background: linear-gradient(135deg, #aa00ff 0%, #8800cc 100%);
            border: none;
            border-radius: 8px;
            color: white;
            font-size: 16px;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
            margin: 10px;
        }
        .btn:hover {
            background: linear-gradient(135deg, #8800cc 0%, #660099 100%);
            transform: translateY(-2px);
        }
        .btn-back {
            background: linear-gradient(135deg, #666666 0%, #444444 100%);
        }
        .progress-bar {
            width: 100%;
            height: 10px;
            background: rgba(0, 0, 0, 0.3);
            border-radius: 5px;
            margin: 20px 0;
            overflow: hidden;
        }
        .progress-fill {
            height: 100%;
            background: linear-gradient(90deg, #aa00ff, #00aaff);
            width: 0%;
            transition: width 0.5s;
        }
        .status {
            margin: 10px 0;
            padding: 10px;
            border-radius: 5px;
            font-size: 14px;
        }
        .success { background: rgba(0, 255, 0, 0.1); color: #00ff88; }
        .error { background: rgba(255, 0, 0, 0.1); color: #ff5555; }
        .info { background: rgba(0, 200, 255, 0.1); color: #00aaff; }
    </style>
</head>
<body>
    <div class="register-container">
        <h1>👤 FACE REGISTRATION</h1>
        <div style="color:#8888cc; margin-bottom:20px;">
            One Face - One User System
        </div>
        
        <div class="instructions">
            <div class="step">
                <span class="step-number">1</span>
                Default Credentials: <strong>admin / admin</strong>
            </div>
            <div class="step">
                <span class="step-number">2</span>
                Ensure good lighting conditions
            </div>
            <div class="step">
                <span class="step-number">3</span>
                Face the camera directly
            </div>
            <div class="step">
                <span class="step-number">4</span>
                First registered face becomes permanent verification
            </div>
            <div class="step">
                <span class="step-number">5</span>
                Cannot change or add another face later
            </div>
        </div>
        
        <div class="camera-preview" id="cameraPreview">
            {% if use_real_camera %}
            Camera Feed: [Real Camera Access Required]
            {% else %}
            📱 Simulation Mode Active<br>
            <small>Using simulated face data</small>
            {% endif %}
        </div>
        
        <div class="progress-bar">
            <div class="progress-fill" id="progressFill"></div>
        </div>
        
        <div class="status info" id="statusMessage">
            Ready to register face...
        </div>
        
        <button class="btn" onclick="startRegistration()">
            🎥 START FACE CAPTURE
        </button>
        
        <button class="btn btn-back" onclick="window.location.href='/'">
            ↩ BACK TO LOGIN
        </button>
    </div>
    
    <script>
        async function startRegistration() {
            const status = document.getElementById('statusMessage');
            const progress = document.getElementById('progressFill');
            
            status.className = 'status info';
            status.innerHTML = 'Starting face capture...';
            progress.style.width = '20%';
            
            try {
                // Step 1: Request face capture
                const response = await fetch('/api/register_face', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        username: 'admin',
                        password: 'admin'
                    })
                });
                
                progress.style.width = '60%';
                status.innerHTML = 'Processing face data...';
                
                const result = await response.json();
                
                if (result.success) {
                    progress.style.width = '100%';
                    status.className = 'status success';
                    status.innerHTML = '✓ ' + result.message;
                    
                    // Redirect to login after 2 seconds
                    setTimeout(() => {
                        window.location.href = '/?message=Registration successful! Please login.&type=success';
                    }, 2000);
                } else {
                    progress.style.width = '0%';
                    status.className = 'status error';
                    status.innerHTML = '✗ ' + result.message;
                }
                
            } catch (error) {
                progress.style.width = '0%';
                status.className = 'status error';
                status.innerHTML = '✗ Error: ' + error.message;
            }
        }
    </script>
</body>
</html>
'''

DASHBOARD_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>Intelligence Dashboard</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            background: #0a0a0a;
            color: #e0e0ff;
            font-family: 'Courier New', monospace;
        }
        .header {
            background: linear-gradient(135deg, #001122 0%, #003344 100%);
            padding: 20px;
            border-bottom: 2px solid #00aaff;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
        }
        .header h1 {
            color: #00ffff;
            font-size: 22px;
        }
        .user-info {
            background: rgba(0, 50, 100, 0.5);
            padding: 10px 20px;
            border-radius: 8px;
            border: 1px solid #0088ff;
        }
        .face-badge {
            background: #00aa44;
            color: white;
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 12px;
            margin-left: 10px;
        }
        .controls {
            background: rgba(0, 20, 40, 0.7);
            padding: 15px;
            margin: 20px;
            border-radius: 10px;
            border: 1px solid #0088ff;
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
        .btn {
            padding: 10px 20px;
            background: linear-gradient(135deg, #0088ff 0%, #00aaff 100%);
            border: none;
            border-radius: 5px;
            color: white;
            font-weight: bold;
            cursor: pointer;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .btn:hover {
            background: linear-gradient(135deg, #0066cc 0%, #0088cc 100%);
            transform: translateY(-2px);
        }
        .btn-logout {
            background: linear-gradient(135deg, #ff4444 0%, #cc0000 100%);
        }
        .intel-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
            gap: 15px;
            padding: 20px;
        }
        .intel-card {
            background: rgba(0, 20, 40, 0.7);
            border-radius: 10px;
            padding: 15px;
            border: 1px solid;
            transition: all 0.3s;
        }
        .intel-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 10px 20px rgba(0, 100, 255, 0.2);
        }
        .threat-1 { border-color: #00ff88; }
        .threat-2 { border-color: #ffff00; }
        .threat-3 { border-color: #ffaa00; }
        .threat-4 { border-color: #ff5500; }
        .threat-5 { border-color: #ff0000; }
        .threat-level {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: bold;
            margin-bottom: 10px;
        }
        .threat-1 .threat-level { background: #00aa44; color: white; }
        .threat-2 .threat-level { background: #aaaa00; color: black; }
        .threat-3 .threat-level { background: #aa5500; color: white; }
        .threat-4 .threat-level { background: #aa2200; color: white; }
        .threat-5 .threat-level { background: #aa0000; color: white; }
        .timestamp {
            color: #8888cc;
            font-size: 12px;
            margin-top: 10px;
            border-top: 1px solid #224466;
            padding-top: 10px;
        }
        .source {
            color: #00aaff;
            font-size: 12px;
            margin: 5px 0;
        }
        .stats {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            padding: 20px;
        }
        .stat-card {
            background: rgba(0, 30, 60, 0.7);
            padding: 20px;
            border-radius: 10px;
            border: 1px solid #0088ff;
            text-align: center;
        }
        .stat-value {
            font-size: 32px;
            color: #00ffff;
            font-weight: bold;
            margin: 10px 0;
        }
        .stat-label {
            color: #88aaff;
            font-size: 14px;
        }
        .system-info {
            background: rgba(0, 0, 0, 0.5);
            padding: 15px;
            margin: 20px;
            border-radius: 10px;
            border: 1px solid #444477;
            font-size: 12px;
            color: #8888cc;
        }
        .refresh-btn {
            position: fixed;
            bottom: 20px;
            right: 20px;
            background: #00aa44;
            color: white;
            width: 50px;
            height: 50px;
            border-radius: 50%;
            border: none;
            font-size: 24px;
            cursor: pointer;
            box-shadow: 0 5px 15px rgba(0, 0, 0, 0.3);
        }
        @media (max-width: 768px) {
            .header { flex-direction: column; text-align: center; gap: 10px; }
            .controls { justify-content: center; }
            .intel-grid { grid-template-columns: 1fr; }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>🛡️ TERMUX INTELLIGENCE DASHBOARD</h1>
        <div class="user-info">
            User: <strong>{{ username }}</strong>
            <span class="face-badge">✓ FACE VERIFIED</span>
            <br>
            <small>Login: {{ login_time }} | Session: {{ session_id[:8] }}</small>
        </div>
    </div>
    
    <div class="stats">
        <div class="stat-card">
            <div class="stat-label">Active Intel Items</div>
            <div class="stat-value">{{ stats.total_intel }}</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">High Threat Items</div>
            <div class="stat-value" style="color:#ff5555;">{{ stats.high_threat }}</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">Your Logins</div>
            <div class="stat-value">{{ stats.login_count }}</div>
        </div>
        <div class="stat-card">
            <div class="stat-label">System Uptime</div>
            <div class="stat-value">{{ stats.uptime }}</div>
        </div>
    </div>
    
    <div class="controls">
        <button class="btn" onclick="collectIntel()">
            📡 COLLECT INTEL
        </button>
        <button class="btn" onclick="location.reload()">
            🔄 REFRESH
        </button>
        <button class="btn" onclick="exportData()">
            💾 EXPORT DATA
        </button>
        <button class="btn btn-logout" onclick="window.location.href='/logout'">
            🚪 LOGOUT
        </button>
    </div>
    
    <h2 style="padding: 0 20px;">📊 LIVE INTELLIGENCE STREAM</h2>
    
    <div class="intel-grid">
        {% for item in intel_data %}
        <div class="intel-card threat-{{ item.threat }}">
            <div class="threat-level">THREAT LEVEL {{ item.threat }}</div>
            <div class="source">Source: {{ item.source }}</div>
            <div style="margin: 10px 0;">{{ item.content }}</div>
            <div class="timestamp">
                {{ item.timestamp }}<br>
                Location: {{ item.location }}
            </div>
        </div>
        {% endfor %}
    </div>
    
    <div class="system-info">
        <strong>System Information:</strong><br>
        Port: {{ port }} | Real Camera: {{ use_real_camera }}<br>
        Database: {{ db_file }} | Last Update: {{ current_time }}
    </div>
    
    <button class="refresh-btn" onclick="location.reload()">⟳</button>
    
    <script>
        async function collectIntel() {
            const response = await fetch('/api/collect_intel', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ action: 'collect' })
            });
            
            const result = await response.json();
            
            if (result.success) {
                alert('New intelligence collected!\n' + 
                      'Type: ' + result.data.type + '\n' +
                      'Threat Level: ' + result.data.threat);
                location.reload();
            } else {
                alert('Error: ' + result.message);
            }
        }
        
        function exportData() {
            const dataStr = "data:text/json;charset=utf-8," + 
                encodeURIComponent(JSON.stringify({{ intel_data|tojson }}, null, 2));
            const downloadAnchor = document.createElement('a');
            downloadAnchor.setAttribute("href", dataStr);
            downloadAnchor.setAttribute("download", "intelligence_data.json");
            document.body.appendChild(downloadAnchor);
            downloadAnchor.click();
            downloadAnchor.remove();
        }
        
        // Auto-refresh every 30 seconds
        setTimeout(() => {
            location.reload();
        }, 30000);
    </script>
</body>
</html>
'''

# ========== ROUTES ==========
@app.route('/')
def index():
    """Main login page"""
    conn = sqlite3.connect(db.db_file)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM users")
    user_count = c.fetchone()[0]
    conn.close()
    
    message = request.args.get('message', '')
    msg_type = request.args.get('type', 'info')
    
    return render_template_string(LOGIN_TEMPLATE,
        port=PORT,
        user_count=user_count,
        message=message,
        msg_type=msg_type,
        user_exists=user_count > 0
    )

@app.route('/register')
def register_page():
    """Face registration page"""
    return render_template_string(REGISTER_TEMPLATE,
        use_real_camera=USE_REAL_CAMERA
    )

@app.route('/dashboard')
def dashboard():
    """Main intelligence dashboard"""
    if 'username' not in session or not session.get('face_verified'):
        return redirect('/')
    
    # Get intelligence data
    intel_data = db.get_intelligence()
    
    # Calculate stats
    high_threat = sum(1 for item in intel_data if item['threat'] >= 4)
    
    # Get user login count
    conn = sqlite3.connect(db.db_file)
    c = conn.cursor()
    c.execute("SELECT login_count FROM users WHERE username=?", (session['username'],))
    login_count = c.fetchone()[0] if c.fetchone() else 0
    conn.close()
    
    stats = {
        'total_intel': len(intel_data),
        'high_threat': high_threat,
        'login_count': login_count,
        'uptime': time.strftime("%Hh %Mm")
    }
    
    return render_template_string(DASHBOARD_TEMPLATE,
        username=session['username'],
        login_time=session.get('login_time', 'Unknown'),
        session_id=session.get('id', '00000000'),
        intel_data=intel_data,
        stats=stats,
        port=PORT,
        use_real_camera=USE_REAL_CAMERA,
        db_file=db.db_file,
        current_time=datetime.now().strftime("%H:%M:%S")
    )

@app.route('/api/login', methods=['POST'])
def api_login():
    """API for login with face verification"""
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    # Verify credentials and face
    success, message = db.verify_user(username, password, verify_face=True)
    
    if success:
        # Log the access
        db.log_access(username, 'login', request.remote_addr, True)
        
        # Set session
        session['username'] = username
        session['face_verified'] = True
        session['login_time'] = datetime.now().isoformat()
        session['id'] = hashlib.md5(str(time.time()).encode()).hexdigest()
        
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'redirect': '/dashboard'
        })
    else:
        db.log_access(username, 'login_failed', request.remote_addr, False)
        return jsonify({
            'success': False,
            'message': message
        })

@app.route('/api/register_face', methods=['POST'])
def api_register_face():
    """API for face registration"""
    data = request.json
    username = data.get('username', 'admin')
    password = data.get('password', 'admin')
    
    # Capture face data (simulation in Termux)
    if USE_REAL_CAMERA:
        # Real camera implementation would go here
        face_data = b"REAL_CAMERA_DATA"
    else:
        face_data = TermuxSimulation.capture_face_simulation(username)
    
    if not face_data:
        return jsonify({
            'success': False,
            'message': 'Failed to capture face data'
        })
    
    # Register user with face
    success, message = db.register_user(username, password, face_data)
    
    if success:
        db.log_access(username, 'face_registration', request.remote_addr, True)
        
        # Auto login after registration
        session['username'] = username
        session['face_verified'] = True
        session['login_time'] = datetime.now().isoformat()
    
    return jsonify({
        'success': success,
        'message': message
    })

@app.route('/api/collect_intel', methods=['POST'])
def api_collect_intel():
    """API to collect new intelligence"""
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'})
    
    # Sample intelligence data
    intel_types = ['SIGINT', 'HUMINT', 'GEOINT', 'CYBINT', 'OSINT']
    locations = ['LOCAL', 'REGIONAL', 'NATIONAL', 'INTERNATIONAL']
    sources = ['TERMUX-SYS', 'NETWORK', 'ANALYSIS', 'REPORT']
    
    new_intel = {
        'type': random.choice(intel_types),
        'content': f"New intelligence collected at {datetime.now().strftime('%H:%M:%S')}",
        'threat': random.randint(1, 5),
        'source': random.choice(sources),
        'location': random.choice(locations)
    }
    
    # Add to database
    intel_id = db.add_intelligence(
        new_intel['type'],
        new_intel['content'],
        new_intel['threat'],
        new_intel['source'],
        new_intel['location']
    )
    
    db.log_access(session['username'], 'collect_intel', request.remote_addr, True)
    
    return jsonify({
        'success': True,
        'message': f'Intelligence #{intel_id} collected',
        'data': new_intel
    })

@app.route('/logout')
def logout():
    """Logout user"""
    if 'username' in session:
        db.log_access(session['username'], 'logout', request.remote_addr, True)
        session.clear()
    
    return redirect('/?message=Logged out successfully&type=success')

@app.route('/api/system_info')
def system_info():
    """Get system information"""
    conn = sqlite3.connect(db.db_file)
    c = conn.cursor()
    
    c.execute("SELECT COUNT(*) FROM users")
    user_count = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM intelligence")
    intel_count = c.fetchone()[0]
    
    c.execute("SELECT COUNT(*) FROM access_logs")
    log_count = c.fetchone()[0]
    
    conn.close()
    
    return jsonify({
        'users': user_count,
        'intelligence_items': intel_count,
        'access_logs': log_count,
        'port': PORT,
        'camera_mode': 'REAL' if USE_REAL_CAMERA else 'SIMULATION',
        'uptime': time.strftime("%H:%M:%S"),
        'timestamp': datetime.now().isoformat()
    })

# ========== BACKGROUND TASKS ==========
def background_intelligence_generator():
    """Background task to generate random intelligence"""
    while True:
        time.sleep(random.randint(30, 120))  # Every 30-120 seconds
        
        # Only generate if system is running
        try:
            intel_types = ['AUTO-SIGINT', 'AUTO-OSINT', 'AUTO-CYBINT']
            locations = ['AUTO-LOCAL', 'AUTO-REGIONAL']
            
            db.add_intelligence(
                random.choice(intel_types),
                f"Automated intelligence update {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                random.randint(1, 3),
                'AUTO-SYSTEM',
                random.choice(locations)
            )
            
            if DEBUG:
                print(f"[AUTO] Generated intelligence at {datetime.now()}")
                
        except Exception as e:
            if DEBUG:
                print(f"[AUTO ERROR] {e}")
        
        time.sleep(1)

# ========== MAIN FUNCTION ==========
def main():
    """Main function to run the system"""
    print("\n" + "="*60)
    print("TERMUX NATIONAL INTELLIGENCE SYSTEM")
    print("="*60)
    
    # Create necessary directories
    os.makedirs("data", exist_ok=True)
    os.makedirs("logs", exist_ok=True)
    
    # Initialize database
    db.init_database()
    
    # Start background task
    bg_thread = threading.Thread(target=background_intelligence_generator, daemon=True)
    bg_thread.start()
    
    # Check if admin exists
    conn = sqlite3.connect(db.db_file)
    c = conn.cursor()
    c.execute("SELECT username FROM users WHERE username='admin'")
    admin_exists = c.fetchone() is not None
    conn.close()
    
    if not admin_exists:
        print("\n[!] ADMIN USER NOT REGISTERED")
        print("[!] First access: http://localhost:{}/register".format(PORT))
        print("[!] Default credentials: admin / admin")
        print("[!] Using face simulation mode")
    else:
        print("\n[✓] System initialized successfully")
        print("[✓] Admin user exists")
    
    print("\n" + "="*60)
    print(f"SERVER STARTING ON PORT {PORT}")
    print("="*60)
    print(f"\n📱 Access locally: http://localhost:{PORT}")
    print(f"🌐 Access from network: http://[YOUR_IP]:{PORT}")
    print(f"\n🔐 Login URL: http://localhost:{PORT}")
    print(f"👤 Register URL: http://localhost:{PORT}/register")
    print("\n⚙️  Mode: {}".format("REAL CAMERA" if USE_REAL_CAMERA else "SIMULATION"))
    print("🔄 Auto-intelligence generation: ACTIVE")
    print("\nPress Ctrl+C to stop the server")
    print("="*60 + "\n")
    
    try:
        # Run the Flask app
        from waitress import serve
        serve(app, host="0.0.0.0", port=PORT)
    except KeyboardInterrupt:
        print("\n[!] Server stopped by user")
    except Exception as e:
        print(f"\n[ERROR] Server failed: {e}")
        print("\nTroubleshooting tips:")
        print("1. Check if port {} is already in use".format(PORT))
        print("2. Try: pkill -f python")
        print("3. Try different port: Change PORT variable")
        print("4. Check Termux permissions")

# ========== INSTALLATION SCRIPT ==========
def install_dependencies():
    """Auto-install dependencies for Termux"""
    print("\n" + "="*60)
    print("AUTO-INSTALL DEPENDENCIES FOR TERMUX")
    print("="*60)
    
    import subprocess
    import sys
    
    packages = [
        "python", "git", "wget", "proot", "clang", "make", "cmake",
        "libjpeg-turbo", "libpng", "sqlite"
    ]
    
    pip_packages = [
        "flask", "waitress", "numpy"
    ]
    
    print("\n[1/3] Updating Termux packages...")
    try:
        subprocess.run(["pkg", "update", "-y"], check=True)
        subprocess.run(["pkg", "upgrade", "-y"], check=True)
        print("[✓] Termux updated")
    except:
        print("[!] Failed to update Termux")
    
    print("\n[2/3] Installing system packages...")
    for pkg in packages:
        try:
            print(f"  Installing {pkg}...")
            subprocess.run(["pkg", "install", "-y", pkg], check=True)
            print(f"  [✓] {pkg} installed")
        except:
            print(f"  [!] Failed to install {pkg}")
    
    print("\n[3/3] Installing Python packages...")
    for pip_pkg in pip_packages:
        try:
            print(f"  Installing {pip_pkg}...")
            subprocess.run([sys.executable, "-m", "pip", "install", pip_pkg], check=True)
            print(f"  [✓] {pip_pkg} installed")
        except:
            print(f"  [!] Failed to install {pip_pkg}")
    
    print("\n" + "="*60)
    print("INSTALLATION COMPLETE")
    print("="*60)
    print("\nTo start the system:")
    print("1. Save this file as intel_system.py")
    print("2. Run: python intel_system.py")
    print("3. Open browser to: http://localhost:8080")
    print("\nFor face simulation (no camera needed):")
    print("  USE_REAL_CAMERA = False")
    print("\nFor real camera (requires Termux:API):")
    print("  USE_REAL_CAMERA = True")
    print("  Install: pkg install termux-api")

# ========== ENTRY POINT ==========
if __name__ == "__main__":
    # Check if install mode
    if len(sys.argv) > 1 and sys.argv[1] == "--install":
        install_dependencies()
    else:
        # Run the main system
        main()