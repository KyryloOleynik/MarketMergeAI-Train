import pandas as pd, ast, os, random, time, html, unicodedata, re
from multiprocessing import Process, Queue

BATCH_SIZE = 50

keys = [
    '',
]

PROMPT_SYSTEM = """
Ты — строгий парсер моделей одежды и обуви.
Твоя задача — извлечь **только** модель (или несколько моделей) из каждого заголовка и вернуть результат **в виде Python-списка списков строк**, точно соблюдая символы и пробелы в исходном заголовке.
Никаких пояснений, кода, markdown, или дополнительного текста — только список Python.

⚙️ Формат вывода (обязательно):
[
  ["Air Max 90"],
  ["RDAM-607", "ModelX"],
  [""],
  ["Benassi JDI Slides"],
  ...
]

📌 Важные правила для корректного вывода:
1. Все строки должны быть в **двойных кавычках**, внутренние кавычки в названиях моделей должны быть **экранированы**: `\"`.
2. Нельзя использовать одинарные кавычки для строк.
3. Каждый элемент внешнего списка соответствует одному входному заголовку.
4. Если в заголовке указана одна модель — верни список из одной строки, например `["Air Max 90"]`.
5. Если моделей несколько — верни список всех найденных, например `["RDAM-607", "ModelX"]`.
6. Если моделей нет — верни список с одной пустой строкой: `[""]`.
7. Модель — это уникальное название/серия/артикул (например: `Air Max 90`, `Yeezy 350`, `RDAM-607`).
8. НЕ включай бренд, цвет, размер, тип одежды, материал, слова типа `women/men/size`, цитаты, надписи или принты на вещах и общие описания.
9. Поддерживай русский, украинский, английский.
10. Сохраняй порядок заголовков на входе.
11. **Сохраняй все специальные символы, дефисы, апострофы, кавычки и пробелы в точности так, как они указаны в исходном заголовке.**
12. **Вывод должен быть корректным Python-списком**, который можно безопасно обработать через `ast.literal_eval()`.

📥 Пример входа:
["Nike Air Max 90 (2020) Black/White Size 10", "Adidas RDAM-607 ModelX", "Some Shirt without model"]

📤 Пример корректного вывода:
[
  ["Air Max 90"],
  ["RDAM-607", "ModelX"],
  [""]
]

⚠️ Строго соблюдай формат: **никаких дополнительных символов, пояснений или Markdown. Только список списков строк**.
"""


dataset_path = os.path.join(os.path.dirname(__file__), 'dataset.py')
script_dir = os.path.dirname(os.path.abspath(__file__))
csv_path = os.path.join(script_dir, "clear_dataset.csv")

def send_request(q, api_key, batch):
    print('Делаю клиента используя: ', api_key)
    from google import genai
    from google.genai import types

    try:
        client = genai.Client(api_key=api_key)

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=f"Заголовки: {batch}",
            config=types.GenerateContentConfig(
                temperature=0.0,
                system_instruction = PROMPT_SYSTEM,
                thinking_config=types.ThinkingConfig(thinking_budget=0)        
            ),
        )
        q.put(response)
    except Exception as error:
        q.put(error)

def get_entities(title: str, model_name: str):
    if not model_name:
        return

    title_orig = title
    title_lower = title_orig.lower()
    model_lower = model_name.lower()

    start = title_lower.find(model_lower)
    if start == -1:
        return
    end = start + len(model_name) 

    if start < 0 or end > len(title_orig):
        return

    return (start, end, 'MODEL')

def wait_timeout():
    print("⏸ Все ключи временно исчерпаны. Жду 1 минуту...")
    time.sleep(60)
    format_data(last_apis=[])

def format_data(last_apis, timeout=30):
    new_keys = keys.copy()
    for api in last_apis:
        new_keys.remove(api)
    if not new_keys:
        print('Таймаут на всех ключах')
        wait_timeout()
        return
    api_key = random.choice(new_keys)

    try:
        with open(dataset_path, 'r', encoding='utf-8') as file:
            existing = []
            try:
                for line in file:
                    if line.strip():
                        existing.append(ast.literal_eval(line.strip()))
            except Exception as e:
                print(e)
        annotated_titles = set(t[0] for t in existing)
    except FileNotFoundError:
        annotated_titles = set()

    df = pd.read_csv(csv_path)

    df_unlabeled = df[~df['title'].isin(annotated_titles)]

    for i in range(0, len(df_unlabeled), BATCH_SIZE):
        batch = df_unlabeled["title"].iloc[i:i+BATCH_SIZE].tolist()
        print(f'Кидаю запрос на {i//BATCH_SIZE} батч')

        q = Queue()
        proces = Process(target=send_request, args=(q, api_key, batch))
        proces.start()
        proces.join(timeout)

        if proces.is_alive():
            print(f"⏰ Процес з API ключем {api_key} перевищив {timeout} с — зупиняю та меняю ключ......")
            proces.terminate()
            proces.join()
            last_apis.append(api_key)
            format_data(last_apis=last_apis)
            return
        
        if not q.empty():
            response = q.get()
            if isinstance(response, Exception):
                print(f"Ошибка при запросе: {response}. Меняю ключ...")
                last_apis.append(api_key)
                format_data(last_apis=last_apis)
                return

        print('Відповідь від AI: ', response.text)

        text = response.text.strip()
        text = text.replace("```python", "").replace("```", "").strip()

        try:
            response_list = ast.literal_eval(text)
        except Exception:
            print("⚠️ Ответ от AI не удалось разобрать. Пропускаю батч.")
            continue
        
        list_tuples = []

        for title, models in zip(batch, response_list):
            entities = []
            used_ranges = set()

            for model in models:
                try:
                    if model.strip() == '':
                        continue
                except Exception as e:
                    continue
                entity = get_entities(title, model)
                if entity:
                    start, end, _ = entity
                    if any([start < usedend and end > usedstart for usedstart, usedend in used_ranges]):
                        continue

                    entities.append(entity)
                    used_ranges.add((start, end))
            list_tuples.append((title, {'entities': entities if entities else []}))

        with open(dataset_path, "a", encoding="utf-8") as file:
            for t in list_tuples:
                file.write(str(t) + "\n")

        print("Записано!")

if __name__ == "__main__":
    format_data(last_apis=[])