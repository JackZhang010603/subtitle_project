import base64
import re
import requests
import os
from bs4 import BeautifulSoup
import pytesseract
from PIL import Image, ImageOps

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

def solve_captcha(image_path):
    img = Image.open(image_path).convert("L")

    # simple preprocessing
    img = ImageOps.autocontrast(img)
    img = img.resize((img.width * 3, img.height * 3))

    # binary threshold
    img = img.point(lambda p: 255 if p > 160 else 0)

    # OCR: one line, digits only
    config = r"--psm 7 -c tessedit_char_whitelist=0123456789"
    text = pytesseract.image_to_string(img, config=config)

    digits = "".join(re.findall(r"\d", text))
    
    if len(digits) != 5:
        print(f"Warning: Captcha code length is not 5, got '{digits}'")
    else:
        return digits

if __name__ == "__main__":
    # if check_captcha(url, output_path):
    #     print("Captcha image saved as captcha.png")
    # else:
    #     print("No captcha image found.")
    captcha_code = solve_captcha(f"{output_path}.bmp")
    print(f"Captcha code: {captcha_code}")
    

