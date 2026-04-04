def string_to_hex(s):
    return s.encode("utf-8").hex()

def print_captcha_error(response):
    from bs4 import BeautifulSoup
    response.encoding = response.apparent_encoding
    soup = BeautifulSoup(response.text, "html.parser")
    print(soup.get_text("\n", strip=True)[:1000])