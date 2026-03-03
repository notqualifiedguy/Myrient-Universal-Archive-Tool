import os
import requests
from bs4 import BeautifulSoup
import re
import threading
import time
import customtkinter as ctk
from datetime import datetime
import shutil

# --- UNIVERSAL CONFIGURATION ---
# Replace with the Myrient directory you want to archive
BASE_URL = "INSERT_MYRIENT_URL_HERE"
TARGET_ROOT = r"C:\Myrient_Archive" # Path to your external Drive
MIN_FREE_SPACE_GB = 5  # Safety margin for your disk

# PRIORITY LIST (Matches filenames to download top titles first)
PRIORITY_TITLES = [
    "Title 1", "Title 2", "Title 3", "Title 4", "Title 5",
    "Greatest Hit 1", "Essential Game 2"
]

class UniversalDownloader(ctk.CTk):
    def __init__(self):
        super().__init__()
        # Initialize modern Sun Valley / Win11 UI
        self.title("Myrient Universal Archiver")
        self.geometry("900x650")
        ctk.set_appearance_mode("dark")
        
        self.grid_columnconfigure(0, weight=1)
        self.label = ctk.CTkLabel(self, text="Myrient Archive Tool", font=("Segoe UI", 24, "bold"))
        self.label.pack(pady=15)

        self.status_label = ctk.CTkLabel(self, text="System Idle", font=("Consolas", 14), text_color="#3b8ed0")
        self.status_label.pack()

        self.progress_bar = ctk.CTkProgressBar(self, width=700, height=15)
        self.progress_bar.set(0)
        self.progress_bar.pack(pady=10)

        # Reactive log for high-verbosity monitoring
        self.log_box = ctk.CTkTextbox(self, width=850, height=350, font=("Consolas", 11), fg_color="#1a1a1a")
        self.log_box.pack(pady=10)

        self.start_button = ctk.CTkButton(self, text="START ARCHIVE PROCESS", command=self.start_thread, 
                                         fg_color="#1f6aa5", hover_color="#144870", font=("Segoe UI", 14, "bold"))
        self.start_button.pack(pady=20)

    def log(self, msg, level="INFO"):
        # Real-time console-style logging
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_box.insert("end", f"[{timestamp}] [{level}] {msg}\n")
        self.log_box.see("end")

    def start_thread(self):
        # Run in thread to prevent UI freezing
        self.start_button.configure(state="disabled", text="RUNNING...")
        threading.Thread(target=self.orchestrator, daemon=True).start()

    def check_storage(self):
        # Prevent disk overflow using shutil
        try:
            _, _, free = shutil.disk_usage(TARGET_ROOT[:3])
            return (free // (2**30)) > MIN_FREE_SPACE_GB
        except:
            return True

    def orchestrator(self):
        # Core automation logic
        if BASE_URL == "INSERT_MYRIENT_URL_HERE":
            self.log("ERROR: Please provide a valid BASE_URL in the script!", "CRITICAL")
            return

        if not os.path.exists(TARGET_ROOT):
            os.makedirs(TARGET_ROOT)

        self.log(f"Scanning directory: {BASE_URL}", "NETWORK")
        try:
            r = requests.get(BASE_URL, timeout=30)
            soup = BeautifulSoup(r.text, 'html.parser')
            all_links = [a['href'] for a in soup.find_all('a', href=True)]
        except Exception as e:
            self.log(f"Connection error: {e}", "ERROR")
            return

        # Separate files into Priority and Secondary queues
        priority_q, other_q = [], []
        for link in all_links:
            fn = requests.utils.unquote(link)
            # Supported extensions
            if not fn.lower().endswith(('.zip', '.iso', '.7z', '.chd', '.rvz')): continue
            # Filter trash/demos
            if any(m in fn.lower() for m in ["demo", "preview", "trailer", "bonus"]): continue

            if any(p.lower() in fn.lower() for p in PRIORITY_TITLES):
                priority_q.append(link)
            else:
                other_q.append(link)

        self.log(f"Queue: {len(priority_q)} Priority / {len(other_q)} Others", "STRATEGY")
        
        # Download execution
        for link in (priority_q + other_q):
            if not self.check_storage():
                self.log("Storage Limit reached (5GB left). Stopping.", "DISK")
                break

            filename = requests.utils.unquote(link)
            # Clean folder name (remove tags like (Europe) for cleaner structure)
            clean_folder = re.sub(r'\(.*?\)', '', filename).split('.')[0].strip()
            dest_dir = os.path.join(TARGET_ROOT, clean_folder)
            
            if not os.path.exists(dest_dir): os.makedirs(dest_dir)
            save_path = os.path.join(dest_dir, filename)

            if os.path.exists(save_path):
                self.log(f"File exists, skipping: {filename}", "SKIP")
                continue

            self.download_engine(BASE_URL + link, save_path, clean_folder)

    def download_engine(self, url, path, name):
        # Robust stream download with progress updates
        try:
            # WINDOWS LONG PATH FIX: Prepends \\?\ to absolute path to bypass 260 char limit
            abs_path = os.path.abspath(path)
            if os.name == 'nt' and not abs_path.startswith("\\\\?\\"):
                abs_path = "\\\\?\\" + abs_path

            with requests.get(url, stream=True, timeout=60) as r:
                r.raise_for_status()
                total = int(r.headers.get('content-length', 0))
                self.log(f"Starting: {name} ({total/(1024**3):.2f} GB)", "IO")
                
                downloaded = 0
                # Open with fixed absolute path
                with open(abs_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=1024*1024):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total > 0:
                                self.progress_bar.set(downloaded / total)
                                self.status_label.configure(text=f"Progress: {downloaded/total:.1%}")
                self.log(f"Finished: {name}", "SUCCESS")
        except PermissionError:
            self.log(f"Permission denied: {name}. Run as Administrator!", "ERROR")
        except Exception as e:
            self.log(f"Failed {name}: {e}", "RETRY")

if __name__ == "__main__":
    app = UniversalDownloader()
    app.mainloop()
