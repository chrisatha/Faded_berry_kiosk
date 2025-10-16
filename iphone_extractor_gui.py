#!/usr/bin/env python3
"""
Simplified iPhone Forensic Extractor for Raspberry Pi
Based on UFADE but streamlined for dedicated hardware use
"""

import tkinter as tk
from tkinter import ttk
import threading
import time
import subprocess
from datetime import datetime
from pathlib import Path
import sys

# Try to import pymobiledevice3 - will need to be installed
try:
    from pymobiledevice3 import usbmux
    from pymobiledevice3.lockdown import create_using_usbmux
    from pymobiledevice3.services.mobilebackup2 import Mobilebackup2Service
    PYMOBILEDEVICE_AVAILABLE = True
except ImportError:
    PYMOBILEDEVICE_AVAILABLE = False
    print("Warning: pymobiledevice3 not available. Running in demo mode.")

# Try to import iOSbackup for simpler backup operations
try:
    import iOSbackup
    IOSBACKUP_AVAILABLE = True
except ImportError:
    IOSBACKUP_AVAILABLE = False
    if PYMOBILEDEVICE_AVAILABLE:
        print("Note: iOSbackup not available. Install with: pip install iOSbackup")


class SimplifiedExtractorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("iPhone Forensic Extractor")
        self.root.attributes('-fullscreen', True)
        self.root.configure(bg='#1a1a2e')
        
        # State management
        self.device_connected = False
        self.extraction_running = False
        self.monitoring_thread = None
        self.extraction_thread = None
        self.stop_monitoring = False
        
        # Output directory
        self.output_dir = Path.home() / "iPhone_Extractions"
        self.output_dir.mkdir(exist_ok=True)
        
        # Setup UI
        self.setup_ui()
        
        # Start device monitoring
        self.start_device_monitoring()
        
    def setup_ui(self):
        """Create the main UI elements"""
        # Main container
        main_frame = tk.Frame(self.root, bg='#1a1a2e')
        main_frame.pack(expand=True, fill='both', padx=40, pady=40)
        
        # Title
        title_label = tk.Label(
            main_frame,
            text="iPhone Forensic Extractor",
            font=('Arial', 36, 'bold'),
            bg='#1a1a2e',
            fg='#ffffff'
        )
        title_label.pack(pady=(0, 60))
        
        # Status icon/indicator
        self.status_canvas = tk.Canvas(
            main_frame,
            width=200,
            height=200,
            bg='#1a1a2e',
            highlightthickness=0
        )
        self.status_canvas.pack(pady=20)
        self.draw_status_icon()
        
        # Main status message
        self.status_label = tk.Label(
            main_frame,
            text="Connect iPhone",
            font=('Arial', 42, 'bold'),
            bg='#1a1a2e',
            fg='#00d4ff'
        )
        self.status_label.pack(pady=30)
        
        # Secondary status message
        self.info_label = tk.Label(
            main_frame,
            text="Unlock device and trust this computer",
            font=('Arial', 20),
            bg='#1a1a2e',
            fg='#888888'
        )
        self.info_label.pack(pady=10)
        
        # Progress bar (hidden initially)
        self.progress_frame = tk.Frame(main_frame, bg='#1a1a2e')
        self.progress_bar = ttk.Progressbar(
            self.progress_frame,
            length=600,
            mode='indeterminate',
            style='Custom.Horizontal.TProgressbar'
        )
        
        # Progress text
        self.progress_text = tk.Label(
            self.progress_frame,
            text="",
            font=('Arial', 16),
            bg='#1a1a2e',
            fg='#ffffff'
        )
        
        # Action button (Start/Cancel)
        self.action_button = tk.Button(
            main_frame,
            text="Start Extraction",
            font=('Arial', 24, 'bold'),
            bg='#00d4ff',
            fg='#1a1a2e',
            activebackground='#00a8cc',
            activeforeground='#1a1a2e',
            relief='flat',
            padx=60,
            pady=20,
            cursor='hand2',
            state='disabled',
            command=self.start_extraction
        )
        self.action_button.pack(pady=40)
        
        # Exit button (small, in corner)
        exit_button = tk.Button(
            self.root,
            text="✕",
            font=('Arial', 20),
            bg='#ff4444',
            fg='#ffffff',
            activebackground='#cc0000',
            relief='flat',
            width=3,
            command=self.exit_app,
            cursor='hand2'
        )
        exit_button.place(x=10, y=10)
        
        # Style configuration for progress bar
        style = ttk.Style()
        style.theme_use('default')
        style.configure(
            'Custom.Horizontal.TProgressbar',
            troughcolor='#2a2a3e',
            background='#00d4ff',
            bordercolor='#1a1a2e',
            lightcolor='#00d4ff',
            darkcolor='#00d4ff'
        )
        
    def draw_status_icon(self, status='waiting'):
        """Draw status icon on canvas"""
        self.status_canvas.delete('all')
        
        if status == 'waiting':
            # Draw iPhone outline
            self.status_canvas.create_rectangle(
                60, 20, 140, 180,
                outline='#00d4ff',
                width=4,
                fill='#1a1a2e'
            )
            # Home button
            self.status_canvas.create_oval(
                85, 155, 115, 165,
                outline='#00d4ff',
                width=2
            )
            # Lightning bolt (waiting)
            points = [100, 60, 90, 100, 105, 100, 95, 140, 115, 100, 105, 100]
            self.status_canvas.create_line(
                points,
                fill='#555555',
                width=3,
                joinstyle='miter'
            )
            
        elif status == 'connected':
            # iPhone with checkmark
            self.status_canvas.create_rectangle(
                60, 20, 140, 180,
                outline='#00ff88',
                width=4,
                fill='#1a1a2e'
            )
            self.status_canvas.create_oval(
                85, 155, 115, 165,
                outline='#00ff88',
                width=2
            )
            # Checkmark
            self.status_canvas.create_line(
                75, 90, 95, 110,
                fill='#00ff88',
                width=5,
                capstyle='round'
            )
            self.status_canvas.create_line(
                95, 110, 125, 70,
                fill='#00ff88',
                width=5,
                capstyle='round'
            )
            
        elif status == 'extracting':
            # iPhone with loading animation
            self.status_canvas.create_rectangle(
                60, 20, 140, 180,
                outline='#00d4ff',
                width=4,
                fill='#1a1a2e'
            )
            self.status_canvas.create_oval(
                85, 155, 115, 165,
                outline='#00d4ff',
                width=2
            )
            
        elif status == 'complete':
            # iPhone with success icon
            self.status_canvas.create_rectangle(
                60, 20, 140, 180,
                outline='#00ff88',
                width=4,
                fill='#1a1a2e'
            )
            self.status_canvas.create_oval(
                85, 155, 115, 165,
                outline='#00ff88',
                width=2
            )
            # Large checkmark
            self.status_canvas.create_line(
                70, 90, 90, 115,
                fill='#00ff88',
                width=8,
                capstyle='round'
            )
            self.status_canvas.create_line(
                90, 115, 130, 65,
                fill='#00ff88',
                width=8,
                capstyle='round'
            )
            
        elif status == 'error':
            # iPhone with error X
            self.status_canvas.create_rectangle(
                60, 20, 140, 180,
                outline='#ff4444',
                width=4,
                fill='#1a1a2e'
            )
            self.status_canvas.create_oval(
                85, 155, 115, 165,
                outline='#ff4444',
                width=2
            )
            # X mark
            self.status_canvas.create_line(
                75, 75, 125, 125,
                fill='#ff4444',
                width=8,
                capstyle='round'
            )
            self.status_canvas.create_line(
                125, 75, 75, 125,
                fill='#ff4444',
                width=8,
                capstyle='round'
            )
    
    def start_device_monitoring(self):
        """Start background thread to monitor for device connections"""
        self.stop_monitoring = False
        self.monitoring_thread = threading.Thread(
            target=self.monitor_devices,
            daemon=True
        )
        self.monitoring_thread.start()
    
    def monitor_devices(self):
        """Background thread that checks for device connections"""
        while not self.stop_monitoring:
            if not self.extraction_running:
                connected = self.check_device_connection()
                if connected != self.device_connected:
                    self.device_connected = connected
                    self.root.after(0, self.update_connection_status)
            time.sleep(2)
    
    def check_device_connection(self):
        """Check if an iPhone is connected"""
        if not PYMOBILEDEVICE_AVAILABLE:
            # Demo mode - simulate connection after 5 seconds
            return False
        
        try:
            devices = usbmux.list_devices()
            return len(devices) > 0
        except Exception as e:
            print(f"Error checking devices: {e}")
            return False
    
    def update_connection_status(self):
        """Update UI based on device connection status"""
        if self.device_connected:
            self.status_label.config(
                text="iPhone Connected",
                fg='#00ff88'
            )
            self.info_label.config(
                text="Device detected and ready for extraction"
            )
            self.action_button.config(state='normal')
            self.draw_status_icon('connected')
        else:
            self.status_label.config(
                text="Connect iPhone",
                fg='#00d4ff'
            )
            self.info_label.config(
                text="Unlock device and trust this computer"
            )
            self.action_button.config(state='disabled')
            self.draw_status_icon('waiting')
    
    def start_extraction(self):
        """Start the extraction process"""
        if self.extraction_running:
            return
        
        self.extraction_running = True
        
        # Update UI
        self.status_label.config(
            text="Extracting Data...",
            fg='#00d4ff'
        )
        self.info_label.config(
            text="Please keep device connected"
        )
        self.action_button.config(
            text="Extracting...",
            state='disabled',
            bg='#555555'
        )
        
        # Show progress bar
        self.progress_frame.pack(pady=20)
        self.progress_bar.pack(pady=10)
        self.progress_text.pack()
        self.progress_bar.start(10)
        
        self.draw_status_icon('extracting')
        
        # Start extraction in background thread
        self.extraction_thread = threading.Thread(
            target=self.run_extraction,
            daemon=True
        )
        self.extraction_thread.start()
    
    def run_extraction(self):
        """Background thread that performs the actual extraction"""
        try:
            self.update_progress("Connecting to device...")
            time.sleep(1)
            
            if PYMOBILEDEVICE_AVAILABLE:
                # Real extraction using pymobiledevice3
                self.perform_real_extraction()
            else:
                # Demo mode extraction
                self.perform_demo_extraction()
            
            # Success
            self.root.after(0, self.extraction_complete, True)
            
        except Exception as e:
            print(f"Extraction error: {e}")
            self.root.after(0, self.extraction_complete, False, str(e))
    
    def perform_real_extraction(self):
        """Perform actual iPhone extraction using pymobiledevice3"""
        self.update_progress("Initializing connection...")
        
        # Get device
        devices = usbmux.list_devices()
        if not devices:
            raise Exception("No device found")
        
        device = devices[0]
        
        # Create lockdown client
        self.update_progress("Establishing secure connection...")
        lockdown = create_using_usbmux(serial=device.serial)
        
        # Get device info
        device_name = lockdown.display_name or "iPhone"
        device_udid = lockdown.udid
        
        # Create output directory with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = self.output_dir / f"{device_name}_{timestamp}"
        output_path.mkdir(exist_ok=True)
        
        self.update_progress(f"Creating backup for {device_name}...")
        
        if IOSBACKUP_AVAILABLE:
            # Use iOSbackup library (simpler and more reliable)
            self.update_progress("Starting backup (this may take several minutes)...")
            
            # Create backup using iOSbackup
            backup = iOSbackup.iOSbackup(
                udid=device_udid,
                backup_directory=str(self.output_dir)
            )
            
            # Perform the backup
            backup.create_backup()
            
            self.update_progress("Backup created successfully!")
            
        else:
            # Fallback to direct pymobiledevice3
            self.update_progress("Starting backup service...")
            
            # Try using command-line approach
            import subprocess
            
            cmd = [
                'python3', '-m', 'pymobiledevice3',
                'backup2', 'backup',
                '--full',
                str(output_path)
            ]
            
            self.update_progress("Creating backup via CLI...")
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                raise Exception(f"Backup failed: {result.stderr}")
            
            self.update_progress("Backup created successfully!")
        
        self.update_progress("Extraction complete!")
        time.sleep(1)
    
    def perform_demo_extraction(self):
        """Demo extraction for testing without device"""
        steps = [
            "Connecting to device...",
            "Reading device information...",
            "Creating backup structure...",
            "Extracting system files...",
            "Extracting user data...",
            "Extracting media files...",
            "Extracting app data...",
            "Finalizing backup...",
            "Extraction complete!"
        ]
        
        for step in steps:
            self.update_progress(step)
            time.sleep(2)
    
    def update_progress(self, message):
        """Update progress text"""
        self.root.after(0, lambda: self.progress_text.config(text=message))
    
    def extraction_complete(self, success, error_message=None):
        """Handle extraction completion"""
        self.extraction_running = False
        self.progress_bar.stop()
        self.progress_frame.pack_forget()
        
        if success:
            self.status_label.config(
                text="Extraction Complete!",
                fg='#00ff88'
            )
            self.info_label.config(
                text=f"Data saved to {self.output_dir}"
            )
            self.action_button.config(
                text="Extract Again",
                state='normal' if self.device_connected else 'disabled',
                bg='#00d4ff'
            )
            self.draw_status_icon('complete')
            
            # Auto-reset after 10 seconds
            self.root.after(10000, self.reset_ui)
        else:
            self.status_label.config(
                text="Extraction Failed",
                fg='#ff4444'
            )
            self.info_label.config(
                text=error_message or "An error occurred during extraction"
            )
            self.action_button.config(
                text="Try Again",
                state='normal' if self.device_connected else 'disabled',
                bg='#00d4ff'
            )
            self.draw_status_icon('error')
            
            # Auto-reset after 10 seconds
            self.root.after(10000, self.reset_ui)
    
    def reset_ui(self):
        """Reset UI to initial state"""
        if not self.extraction_running:
            self.update_connection_status()
            self.action_button.config(
                text="Start Extraction",
                bg='#00d4ff'
            )
    
    def exit_app(self):
        """Clean exit"""
        self.stop_monitoring = True
        self.root.destroy()


def main():
    root = tk.Tk()
    app = SimplifiedExtractorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
