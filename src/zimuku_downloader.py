'''
用于下载字幕库的字幕文件，支持验证码识别和下载链接解析。
使用方法：
1. 修改 `url` 变量为目标字幕页面的 URL。这应该是找到字幕后的网页
2. 运行脚本，验证码图片会被保存到 `tmp/captcha.bmp`，并尝试识别验证码。
3. 成功识别后会自动提交验证码并获取下载链接，最后下载字幕文件到 `tmp/` 目录。

Example usage:
    python src/zimuku_downloader.py
    url = "https://zimuku.org/dld/228268.html"  # 替换为实际的字幕页面 URL
    这个将会下载：片名为[KRSUB][假面骑士Zeztz][28][WEBDL][AMZN][1080P][官方中文]
    最终保存为 tmp/KRSUB_假面骑士Zeztz_28_WEBDL_AMZN_1080P_官方中文.srt
'''

import base64
from email.header import decode_header
import re
from urllib.parse import unquote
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

def fetch_page(session, url):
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

def get_download_filename(response, href):
    def decode_filename(value):
        parts = decode_header(value)
        decoded = []
        for chunk, encoding in parts:
            if isinstance(chunk, bytes):
                decoded.append(chunk.decode(encoding or "utf-8", errors="replace"))
            else:
                decoded.append(chunk)
        return unquote("".join(decoded))

    content_disposition = response.headers.get("Content-Disposition", "")
    if content_disposition:
        # RFC 5987 form, e.g. filename*=UTF-8''name.zip
        match = re.search(r"filename\*\s*=\s*([^']*)''([^;]+)", content_disposition, re.IGNORECASE)
        if match:
            return unquote(match.group(2), encoding=match.group(1) or "utf-8", errors="replace")

        match = re.search(r'filename\s*=\s*"([^"]+)"', content_disposition, re.IGNORECASE)
        if match:
            return decode_filename(match.group(1))

        match = re.search(r"filename\s*=\s*([^;]+)", content_disposition, re.IGNORECASE)
        if match:
            return decode_filename(match.group(1).strip().strip('"'))

    return os.path.basename(unquote(href.rstrip("/")))

def download_link(session, link_list):
    for item in link_list:
        href = item["full_url"]
        print(f"Downloading from {href}...")
        try:
            response = session.get(href, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if response.status_code == 200:
                filename = get_download_filename(response, href)
                with open(os.path.join(TMP_DIR, filename), "wb") as f:
                    f.write(response.content)
                print(f"Saved to {filename}")
                return True
            else:
                print(f"Failed to download {href}, status code: {response.status_code}")
                return False
        except Exception as e:
            print(f"Error downloading {href}: {e}")

def download_wrapper(url):
    session = requests.Session()
    response = fetch_page(session, url)
    link_list = parse_download_link(response)
    download_link(session, link_list)

if __name__ == "__main__":
    download_wrapper(url)
