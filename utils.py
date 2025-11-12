import os, base64, requests, pandas as pd, numpy as np, cv2, time
from sklearn.cluster import KMeans
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from progress.bar import Bar
from skimage import color
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.chrome.options import Options

color_dict = {
    'black': np.array([0., 0., 0.]),
    'white': np.array([100., 0., 0.]),
    'gray': np.array([53.7254902, 0., 0.]),
    'red': np.array([53.33333333, 80., 67.]),
    'maroon': np.array([25.49019608, 48., 38.]),
    'pink': np.array([83.52941176, 24., 3.]),
    'purple': np.array([29.80392157, 59., -36.]),
    'orange': np.array([74.90196078, 24., 79.]),
    'yellow': np.array([97.25490196, -22., 94.]),
    'gold': np.array([87.05882353, -2., 87.]),
    'brown': np.array([37.64705882, 50., 31.]),
    'tan': np.array([74.90196078, 5., 24.]),
    'beige': np.array([96.07843137, -4., 12.]),
    'green': np.array([46.2745098, -52., 50.]),
    'olive': np.array([51.76470588, -13., 57.]),
    'blue': np.array([32.15686275, 79., -108.]),
    'navy': np.array([12.94117647, 48., -65.]),
    'cyan': np.array([90.98039216, -48., -14.]),
    'magenta': np.array([60.39215686, 98., -61.])
}

SAVE_BATCH = 3000
num_cores = max(1, os.cpu_count() - 1)
CROP_X = 0.4
CROP_Y = 0.4
RESIZE_WIDTH = 50 
GAUSSIAN_BLUR_KSIZE = (5, 5)
KMEANS_CLUSTERS = 5
SECOND_COLOR_RATIO = 0.3
KMEANS_N_INIT = 10
TIMEOUT_REQUESTS = 10

def crop_center(img, cropx=CROP_X, cropy=CROP_Y):
    h, w = img.shape[:2]
    new_w, new_h = int(w * cropx), int(h * cropy)
    startx = max(0, w // 2 - new_w // 2)
    starty = max(0, h // 2 - new_h // 2)
    return img[starty:starty + new_h, startx:startx + new_w]

def read_image_from_url(url):
    try:
        resp = requests.get(url, timeout=TIMEOUT_REQUESTS)
        resp.raise_for_status()
        image_array = np.frombuffer(resp.content, np.uint8)
        img = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
        return img
    
    except Exception as e:
        driver = None

        if url.startswith('https://images.vestiairecollective.com/') or url.startswith("https://www.ebay.com/"):
            try:
                chrome_options = Options()
                chrome_options.add_argument("--headless")
                chrome_options.add_argument("--window-size=1920,1080")
                chrome_options.add_argument("--disable-gpu")
                chrome_options.add_argument("--disable-logging")
                chrome_options.add_argument("--log-level=3")
                chrome_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36")  # Реальный UA
                driver = webdriver.Chrome(options=chrome_options)
                driver.get(url)


                if url.startswith('https://images.vestiairecollective.com/'):
                    time.sleep(0.5)

                    img_element = driver.find_element(By.CSS_SELECTOR, "img")

                    img_base64 = driver.execute_async_script("""
                        const img = arguments[0];
                        const callback = arguments[1];
                        const canvas = document.createElement('canvas');
                        canvas.width = img.naturalWidth;
                        canvas.height = img.naturalHeight;
                        const ctx = canvas.getContext('2d');
                        ctx.drawImage(img, 0, 0);
                        callback(canvas.toDataURL('image/png'));
                    """, img_element)

                    img_base64 = img_base64.split(",")[1]
                    img_data = base64.b64decode(img_base64)
                elif url.startswith("https://www.ebay.com/"):
                    time.sleep(5)

                    try:
                        img_element = driver.find_element(By.CSS_SELECTOR, "div.ux-image-carousel-item.image-treatment.active.image img")
                    except NoSuchElementException:
                        try:
                            img_element = driver.find_element(By.CSS_SELECTOR, "span.ux-image.image-treatment img")
                        except NoSuchElementException:
                            img_element = driver.find_element(By.CSS_SELECTOR, "img")

                    img_url = img_element.get_attribute("src")
                    resp = requests.get(img_url, timeout=10)
                    resp.raise_for_status()
                    img_data = resp.content

                img_array = np.frombuffer(img_data, np.uint8)
                img = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
                return img

            except Exception as e2:
                print(f"Ошибка при загрузке через Selenium: {e2}")
                return None

            finally:
                if driver:
                    driver.quit()

        return None

def opencv_lab_to_skimage_lab(opencv_lab_tuple):#
    L_op, a_op, b_op = opencv_lab_tuple
    L = float(L_op) * (100.0 / 255.0)
    a = float(a_op) - 128.0
    b = float(b_op) - 128.0
    return np.array([L, a, b], dtype=np.float64)

def closest_color_from_lab(color_lab):
    min_delta_e = float("inf")
    color_name = None
    for name, lab_val in color_dict.items():
        dE = color.deltaE_ciede2000(color_lab.reshape(1, 3), lab_val.reshape(1, 3))[0]
        if dE < min_delta_e:
            min_delta_e = dE
            color_name = name
    return color_name

def get_color_by_image(image_path):
    if image_path.startswith("http"):
        img = read_image_from_url(image_path)
    else:
        img = cv2.imread(image_path)
    if img is None:
        return None
    img = crop_center(img)
    img = cv2.GaussianBlur(img, GAUSSIAN_BLUR_KSIZE, 0)
    h, w = img.shape[:2]
    new_w = RESIZE_WIDTH
    new_h = max(10, int(h * (new_w / float(w))))
    img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
    img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB) / 255.0
    img_lab = color.rgb2lab(img_rgb)
    pixels = img_lab.reshape(-1, 3)
    kmeans = KMeans(n_clusters=KMEANS_CLUSTERS, random_state=42, n_init=KMEANS_N_INIT)
    kmeans.fit(pixels)
    labels = kmeans.labels_
    centers = kmeans.cluster_centers_
    counts = Counter(labels)
    most_common = counts.most_common()
    if not most_common:
        return None
    colors_found = []
    top_idx, top_count = most_common[0]
    for cluster_idx, cluster_count in most_common:
        center_lab = centers[cluster_idx]
        name = closest_color_from_lab(center_lab)
        if name not in colors_found:
            if len(colors_found) == 0:
                colors_found.append(name)
            elif len(colors_found) == 1:
                if (cluster_count / float(top_count)) >= SECOND_COLOR_RATIO:
                    colors_found.append(name)
                else:
                    break
        if len(colors_found) >= 2:
            break
    if not colors_found:
        return None
    elif len(colors_found) == 1:
        return colors_found[0]
    else:
        return f"{colors_found[0]}/{colors_found[1]}"

def get_colors(results_file, update_all):
    print('Старт!')
    df = pd.read_csv(results_file, low_memory=False)
    df = df.reset_index(drop=True)

    if 'color' not in df.columns:
        df['color'] = None

    batch_size = 100000
    for batch_start in range(0, len(df), batch_size):
        print(f'Batch {batch_start//batch_size}/{len(df)//batch_size} started')
        batch_df = df.iloc[batch_start: batch_start+batch_size]
        with ProcessPoolExecutor(max_workers=num_cores) as executor:
            if update_all:
                futures = {executor.submit(get_color_by_image, row['image']): idx for idx, row in batch_df.iterrows()}
                colors = [None] * len(batch_df)  
            else:
                futures = {executor.submit(get_color_by_image, row['image']): idx for idx, row in batch_df.iterrows() if pd.isna(row['color'])}
                colors = [row['color'] if pd.notna(row['color']) else None for idx, row in batch_df.iterrows()]
            total = len(futures)
            bar = Bar('Processing', max=total)
            compleated = 0
            for future in as_completed(futures):
                idx = futures[future]-batch_start
                try:
                    colors[idx] = future.result()
                    compleated += 1
                    if compleated % SAVE_BATCH == 0 or compleated == total:
                        try:
                            df.iloc[batch_start: batch_start+batch_size, df.columns.get_loc('color')] = colors
                            tmp_results_file = results_file + '.part'
                            df.to_csv(tmp_results_file, index=False)
                            os.replace(tmp_results_file, results_file)
                        except Exception as save_e:
                            print(f"Ошибка при промежуточном сохранении: {save_e}")
                except Exception as e:
                    colors[idx] = None
                    print(f"Ошибка при обработке строки {idx}: {e}")
                bar.next()
        bar.finish()
        print(f'Batch {batch_start//batch_size}/{len(df)//batch_size} completed')
    print('Цвета записаны!')

if __name__ == "__main__":
    results_file = input('Введи путь от корневой папки где межит этот файл к целевому файлу csv: ')
    update_all = True if input('Update all? (Y/n):').lower() == 'y' else False
    get_colors(results_file, update_all)
