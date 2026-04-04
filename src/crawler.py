import base64
import re
import requests
import os
from bs4 import BeautifulSoup
import pytesseract
from PIL import Image, ImageOps
from util import print_captcha_error, string_to_hex

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
TMP_DIR = os.path.join(PROJECT_DIR, "tmp")
os.makedirs(TMP_DIR, exist_ok=True)

output_path = os.path.join(TMP_DIR, "captcha")
url = "https://zimuku.org/dld/228268.html"

def submit_captcha(session, url, captcha_solution):
    # same cookie logic as the page JS
    session.cookies.set("srcurl", string_to_hex(url), path="/")

    # same submit logic as YunsuoAutoJump()
    verify_url = f"{url}?security_verify_img={string_to_hex(captcha_solution)}"

    resp = session.get(verify_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    text = resp.text
    if "网站访问认证页面" in text or "verifyimg" in text or "security_verify_img" in text:
        print_captcha_error(resp)
        return False

    if "cookie_custom.removeItem('srcurl')" in text and "YunSuoAutoJump" in text:
        session.cookies.pop("srcurl", None)
        return True

def fetch_page(url):
    session = requests.Session()
    response = session.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)

    soup = BeautifulSoup(response.text, "html.parser")
    if check_captcha(soup, output_path):
        print("Captcha image saved. Solving captcha...")
        captcha_solution = solve_captcha(f"{output_path}.bmp")
        print(f"Captcha solution: {captcha_solution}")
        if not submit_captcha(session, url, captcha_solution):
            raise Exception("Captcha submission failed.")
        response = session.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)

    return response

def parse_download_link(response):
    from urllib.parse import urljoin
    soup = BeautifulSoup(response.text, "html.parser")
    results = []
    for a in soup.select("div.down a[href]"):
        href = a["href"].strip()
        text = a.get_text(" ", strip=True)

        if href.startswith("/download/"):
            full_url = urljoin(url, href)
            results.append({
                "text": text,
                "href": href,
                "full_url": full_url,
            })

    for item in results:
        print(item["text"], "->", item["full_url"])
    return results

# Check if there is captcha image and saved locally
def check_captcha(soup, print_path):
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
    config = (
        "--oem 3 "
        "--psm 8 "
        "-c tessedit_char_whitelist=0123456789 "
        "-c load_system_dawg=0 "
        "-c load_freq_dawg=0"
    )
    
    text = pytesseract.image_to_string(img, config=config)

    digits = "".join(re.findall(r"\d", text))
    
    if len(digits) != 5:
        print(f"Warning: Captcha code length is not 5, got '{digits}'")
        return None

    return digits

if __name__ == "__main__":
    response = fetch_page(url)
    link_list = parse_download_link(response)
    download_link(link_list)

