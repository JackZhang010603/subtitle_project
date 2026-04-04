import base64
import requests
import os
from bs4 import BeautifulSoup

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
TMP_DIR = os.path.join(PROJECT_DIR, "tmp")
os.makedirs(TMP_DIR, exist_ok=True)

output_path = os.path.join(TMP_DIR, "captcha")
url = "https://zimuku.org/dld/228268.html"

# Check if there is captcha image and saved locally
def check_captcha(url, print_path):
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)

    soup = BeautifulSoup(resp.text, "html.parser")
    img = soup.find("img", {"class": "verifyimg"})

    if not img:
        return False

    src = img["src"]  # data:image/bmp;base64,...
    header, b64_data = src.split(",", 1)
    image_type = header.split("/")[1].split(";")[0]

    with open(f"{print_path}.{image_type}", "wb") as f:
        f.write(base64.b64decode(b64_data))

    return True

if __name__ == "__main__":
    if check_captcha(url, output_path):
        print("Captcha image saved as captcha.png")
    else:
        print("No captcha image found.")