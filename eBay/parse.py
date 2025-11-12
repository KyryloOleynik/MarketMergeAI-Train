import json, re, os, pandas as pd, asyncio, aiohttp
from difflib import get_close_matches
from token_interacting import update_token, get_token
from utils import get_course

ACCESS_TOKEN = get_token()
URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
processed_item_ids = set()

class PandasManager():
    def __init__(self, fields, save_every = 100, filename='eBay/output/results_ebay.csv'):
        self.filename = filename
        self.save_every = save_every
        self.fields = fields
        self.buffer = []
        os.makedirs(os.path.dirname(self.filename) or ".", exist_ok=True)
        if not os.path.exists(filename):
            pd.DataFrame(columns=fields).to_csv(filename, index=False, encoding='utf-8')

    def push_buffer(self):
        if not self.buffer:
            return
        clean_buffer = []
        for item in self.buffer:
            clean_item = {fn: item.get(fn, "") for fn in self.fields}
            clean_buffer.append(clean_item)
        df_new = pd.DataFrame(clean_buffer)
        df_new.to_csv(self.filename, mode='a', header=False, index=False, encoding='utf-8')
        self.buffer.clear()

    def add_item_buffer(self, item):
        self.buffer.append(item)
        if len(self.buffer) >= self.save_every:
            self.push_buffer()

    async def add_item_buffer_async(self, item):
        self.buffer.append(item)
        if len(self.buffer) >= self.save_every:
            loop = asyncio.get_running_loop()
            await loop.run_in_executor(None, self.push_buffer)

    async def aclose(self):
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, self.push_buffer)

SPLIT_RE = re.compile(r"\s*(?:,|/|;|\||\band\b|\&)\s*", flags=re.IGNORECASE)

def split_and_clean(value):
    if value is None:
        return []
    if isinstance(value, list):
        parts = []
        for v in value:
            parts += split_and_clean(v)
        return parts
    s = str(value)
    return [p.strip() for p in SPLIT_RE.split(s) if p.strip()]

def normalize_key(name):
    if not name:
        return ""
    k = name.strip().lower()
    k = re.sub(r"[^0-9a-zA-Zа-яА-ЯёЁ]+", "_", k)
    k = re.sub(r"_+", "_", k).strip("_")
    return k

def extract_aspects_from_detail(detail_json):
    aspects = {}
    loc = detail_json.get("localizedAspects")
    if isinstance(loc, list):
        for asp in loc:
            raw_name = asp.get("name") or ""
            key = normalize_key(raw_name)
            if not key:
                continue
            raw_vals = asp.get("value") or asp.get("values") or []
            values = split_and_clean(raw_vals)
            if not values:
                continue
            s = aspects.setdefault(key, set())
            for vv in values:
                if vv:
                    s.add(vv.strip())
    ispec = detail_json.get("itemSpecifics", {}).get("nameValueList")
    if isinstance(ispec, list):
        for asp in ispec:
            raw_name = asp.get("name") or ""
            key = normalize_key(raw_name)
            if not key:
                continue
            raw_vals = asp.get("value") or asp.get("values") or []
            values = split_and_clean(raw_vals)
            if not values:
                continue
            s = aspects.setdefault(key, set())
            for vv in values:
                if vv:
                    s.add(vv.strip())
    prod_aspects = detail_json.get("product", {}).get("aspects") or {}
    if isinstance(prod_aspects, dict):
        for raw_name, vals in prod_aspects.items():
            key = normalize_key(raw_name)
            if not key:
                continue
            values = split_and_clean(vals)
            if not values:
                continue
            s = aspects.setdefault(key, set())
            for vv in values:
                if vv:
                    s.add(vv.strip())
    return {k: ", ".join(sorted(s, key=lambda x: x.lower())) for k, s in aspects.items() if s}

def load_seen_ids(path):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data if isinstance(data, list) else [])
        except Exception:
            return set()
    return set()

def save_seen_ids(ids, path):
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(list(ids), f, ensure_ascii=False)
    except Exception:
        pass

async def collect(categories, total_needed=100, per_request_limit=50, out_csv="eBay/output/results_ebay.csv", save_every=250):
    global ACCESS_TOKEN, processed_item_ids
    headers = {"Authorization": f"Bearer {ACCESS_TOKEN}", "Content-Type": "application/json"}
    fieldnames = [
        "title", "itemWebUrl", "price", "condition",
        "color", "size", "season", "type", "model",
    ]
    base = os.path.splitext(out_csv)[0]
    offsets_file = f"{base}.offsets.json"
    seen_file = f"{base}.seen_ids.json"

    def _save_offsets_sync(offsets_dict, path):
        try:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(offsets_dict, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    try:
        processed_item_ids = load_seen_ids(seen_file)
    except Exception:
        processed_item_ids = set()

    try:
        if os.path.exists(offsets_file):
            with open(offsets_file, "r", encoding="utf-8") as f:
                offsets = json.load(f)
        else:
            offsets = {}
    except Exception:
        offsets = {}

    for c in categories:
        offsets.setdefault(str(c), 0)

    per_category_needed = total_needed // len(categories)
    remainder = total_needed - per_category_needed * len(categories)
    per_category_target = {c: per_category_needed + (1 if i < remainder else 0) for i, c in enumerate(categories)}
    writer = PandasManager(fields=fieldnames, filename=out_csv, save_every=save_every)
    loop = asyncio.get_running_loop()
    done = False
    exhausted = {c: False for c in categories}
    collected_per_cat = {c: 0 for c in categories}
    total_collected = 0

    try:
        async with aiohttp.ClientSession() as session:
            while not done:
                progress = False
                for cat in categories:
                    if exhausted.get(cat):
                        continue
                    target = per_category_target.get(cat, 0)
                    cat_count = collected_per_cat.get(cat, 0)
                    offset = int(offsets.get(str(cat), 0) or 0)
                    while cat_count < target:
                        params = {
                            "q": "",
                            "limit": per_request_limit,
                            "offset": offset,
                            "category_ids": cat,
                            "filter": "availability:IN_STOCK",
                        }
                        max_token_refreshes = 3
                        token_refreshes = 0
                        got_response = False
                        data_batch = None
                        while token_refreshes <= max_token_refreshes and not got_response:
                            try:
                                async with session.get(URL, headers=headers, params=params, timeout=15) as r:
                                    if r.status == 401:
                                        ACCESS_TOKEN = update_token()
                                        headers["Authorization"] = f"Bearer {ACCESS_TOKEN}"
                                        token_refreshes += 1
                                        await asyncio.sleep(1)
                                        continue
                                    if r.status == 429:
                                        print('Too many requests!')
                                        retry = int(r.headers.get("Retry-After", 60))
                                        await asyncio.sleep(retry)
                                        token_refreshes += 1
                                        continue
                                    if r.status >= 500:
                                        await asyncio.sleep(5)
                                        token_refreshes += 1
                                        continue
                                    if r.status == 400:
                                        raise ValueError(f'Неверный offset={offset} для limit={per_request_limit}. Offset должен быть кратен limit.')
                                    if r.status != 200:
                                        got_response = True
                                        data_batch = []
                                        break
                                    payload = await r.json()
                                    data_batch = payload.get("itemSummaries", []) or []
                                    got_response = True
                                    break
                            except asyncio.CancelledError:
                                raise
                            except Exception:
                                await loop.run_in_executor(None, _save_offsets_sync, offsets, offsets_file)
                                save_seen_ids(processed_item_ids, seen_file)
                                await writer.aclose()
                                raise
                        if not got_response:
                            await loop.run_in_executor(None, _save_offsets_sync, offsets, offsets_file)
                            save_seen_ids(processed_item_ids, seen_file)
                            await writer.aclose()
                            raise RuntimeError("Failed to get response after token refreshes")
                        batch = data_batch or []
                        if not batch:
                            exhausted[cat] = True
                            break
                        filtered = []
                        for item in batch:
                            item_id = item.get("itemId")
                            if not item_id:
                                continue
                            if item.get("parentItemId"):
                                continue
                            group_id = item.get("itemGroupHref") or (item.get("primaryItemGroup") or {}).get("itemGroupHref") or item.get("itemGroupId") or (item.get("primaryItemGroup") or {}).get("itemGroupId")
                            key_id = f"id:{item_id}"
                            key_group = f"group:{group_id}" if group_id else None
                            if key_id in processed_item_ids:
                                continue
                            if key_group and key_group in processed_item_ids:
                                continue
                            if key_group:
                                processed_item_ids.add(key_group)
                            processed_item_ids.add(key_id)
                            filtered.append(item)
                        if not filtered:
                            offset += per_request_limit
                            offsets[str(cat)] = offset
                            await loop.run_in_executor(None, _save_offsets_sync, offsets, offsets_file)
                            save_seen_ids(processed_item_ids, seen_file)
                            await asyncio.sleep(0.05)
                            continue
                        tasks = [build_item(item, headers, session, writer, get_category.get(cat)) for item in filtered]
                        if tasks:
                            await asyncio.gather(*tasks)
                        added = len(filtered)
                        cat_count += added
                        collected_per_cat[cat] = cat_count
                        total_collected += added
                        offset += per_request_limit
                        offsets[str(cat)] = offset
                        await loop.run_in_executor(None, _save_offsets_sync, offsets, offsets_file)
                        save_seen_ids(processed_item_ids, seen_file)
                        await asyncio.sleep(0.05)
                        progress = True
                        if total_collected >= total_needed:
                            break
                    if total_collected >= total_needed:
                        break
                if not progress or total_collected >= total_needed:
                    done = True
    finally:
        try:
            await loop.run_in_executor(None, _save_offsets_sync, offsets, offsets_file)
        except Exception:
            pass
        save_seen_ids(processed_item_ids, seen_file)
        try:
            await writer.aclose()
        except Exception:
            pass
    print(f"Done. Collected {total_collected} items. Saved items to {out_csv}")

async def build_item(item, headers, session: aiohttp.ClientSession, writer, category):
    global ACCESS_TOKEN
    rec = {}
    rec["title"] = item.get("title", "").strip()
    rec["itemWebUrl"] = item.get("itemWebUrl", "")
    rec["category"] = category
    price_dict = item.get("price", {})
    try:
        rate = await get_course(price_dict.get("currency", "USD"), session)
        rec["price"] = int(float(price_dict.get("value", 0)) * rate)
    except Exception:
        rec["price"] = ""
    rec["condition"] = (item.get("condition") or "").lower()
    if item.get("color"):
        rec["color"] = item.get("color")
    if item.get("size"):
        rec["size"] = item.get("size")
    item_id = item.get("itemId")
    if item_id:
        detail_url = f"https://api.ebay.com/buy/browse/v1/item/{item_id}"
        detail_params = {"fieldgroups": "PRODUCT"}
        detail_tries = 0
        while detail_tries < 3:
            try:
                async with session.get(detail_url, headers=headers, params=detail_params, timeout=15) as rd:
                    if rd.status == 401:
                        ACCESS_TOKEN = update_token()
                        headers["Authorization"] = f"Bearer {ACCESS_TOKEN}"
                        detail_tries += 1
                        await asyncio.sleep(1)
                        continue
                    if rd.status == 429:
                        await asyncio.sleep(2)
                        detail_tries += 1
                        continue
                    if rd.status >= 500:
                        await asyncio.sleep(1)
                        detail_tries += 1
                        continue
                    if rd.status == 200:
                        detail = await rd.json()
                        detail_aspects = extract_aspects_from_detail(detail)
                        for k, v in detail_aspects.items():
                            if k not in rec:
                                rec[k] = v
                        break
                    else:
                        if rd.status == 401:
                            ACCESS_TOKEN = update_token()
                            headers["Authorization"] = f"Bearer {ACCESS_TOKEN}"
                        break
            except asyncio.CancelledError:
                raise
            except Exception:
                break
            finally:
                detail_tries += 1
        await asyncio.sleep(0.12)
    rec_out = {fn: rec.get(fn, "") for fn in writer.fields}
    await writer.add_item_buffer_async(rec_out)

get_category = {
    "1059": "mens_clothes",
    "93427": "mens_shoes",
    "15724": "womens_clothes",
    "3034": "womens_shoes"
}

if __name__ == "__main__":
    categories = ["1059", "93427", "15724", "3034"]
    total = input("Сколько товаров собрать? Введите число (например 75000): ").strip()
    try:
        total_needed = int(total)
    except Exception:
        total_needed = 100
    out_file = input("Имя выходного CSV (например results_ebay.csv) или Enter для results_ebay.csv: ").strip() or "eBay/output/results_ebay.csv"
    input("Нажмите Enter чтобы начать сбор... ")
    asyncio.run(collect(categories=categories, total_needed=total_needed, per_request_limit=min(total_needed//len(categories), 100), out_csv=out_file, save_every=100))