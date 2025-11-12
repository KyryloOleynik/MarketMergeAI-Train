import time, os, json
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException 

def get_url(url, driver, max_attempts=5):
    attempts = 0
    while attempts < max_attempts:
        try:
            driver.get(url)
            return True
        except TimeoutException:
            time.sleep(5)
            print(f"\nTimeoutError, retrying!!\n")
            
    print("Failed to load URL after multiple attempts.")
    return False

def make_driver(headless=True, timeout=True):
    opts = Options()
    if headless:
        opts.add_argument("--headless=new")
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-web-security")
    opts.add_argument("--allow-running-insecure-content")
    opts.add_argument("--window-size=1366,1200")
    opts.add_argument('--enable-unsafe-swiftshader')
    opts.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36")
    driver = webdriver.Chrome(options=opts)
    if timeout:
        driver.set_page_load_timeout(30)
    return driver

def scroll_down(driver, step=1000, pause=0.5):
    height = driver.execute_script("return document.body.scrollHeight")
    new_height = driver.execute_script('return window.innerHeight')
    while new_height < height:
        driver.execute_script(f"window.scrollBy(0, {step});")
        time.sleep(pause)
        height = driver.execute_script("return document.body.scrollHeight")
        new_height = driver.execute_script("return window.scrollY + window.innerHeight")

def _load_offsets(path):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def _save_offsets_atomic(offsets_dict, path):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(offsets_dict, f, ensure_ascii=False, indent=4)
        os.replace(tmp, path)
    except Exception as e:
        print("Ошибка записи offsets:", e)

def _acquire_lock(lock_path, timeout=15):
    start = time.time()
    while True:
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            return True
        except FileExistsError:
            if time.time() - start > timeout:
                return False
            time.sleep(0.1)

def _release_lock(lock_path):
    try:
        if os.path.exists(lock_path):
            os.remove(lock_path)
    except Exception:
        pass

def update_offset(slug, page_num, OFFSET_FILE, OFFSET_LOCK):
    if not _acquire_lock(OFFSET_LOCK, timeout=15):
        offsets = _load_offsets(OFFSET_FILE)
        offsets[slug] = page_num
        _save_offsets_atomic(offsets, OFFSET_FILE)
        return
    try:
        offsets = _load_offsets(OFFSET_FILE)
        offsets[slug] = page_num
        _save_offsets_atomic(offsets, OFFSET_FILE)
    finally:
        _release_lock(OFFSET_LOCK)