"""Download and extract libimobiledevice Windows USB tools."""
import urllib.request
import zipfile
import os

url = "https://github.com/jrjr/libimobiledevice-windows/releases/download/v20260726-74585f8/libimobile-suite-latest_w64.zip"
zip_path = "usb_tools.zip"
target_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "usb_tools")

print(f"[*] Downloading libimobiledevice USB Suite from:\n    {url}")
urllib.request.urlretrieve(url, zip_path)

print(f"[*] Extracting to: {target_dir}")
os.makedirs(target_dir, exist_ok=True)
with zipfile.ZipFile(zip_path, 'r') as zip_ref:
    zip_ref.extractall(target_dir)

if os.path.exists(zip_path):
    os.remove(zip_path)

print("[*] Complete! USB tools extracted successfully.")
