import time, json, aiohttp

CURRENCY_CACHE = "eBay/resources/currency.txt"

def save_currency(currency, value):
    try:
        with open(CURRENCY_CACHE, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (FileNotFoundError, json.JSONDecodeError):
        data = {}
    data[currency] = {"value": value, "time": time.time()}
    with open(CURRENCY_CACHE, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=4)


def get_currency(currency):
    try:
        with open(CURRENCY_CACHE, "r", encoding="utf-8") as file:
            data = json.load(file)
            if currency in data and time.time() - data[currency]["time"] < 24 * 60 * 60:
                return data[currency]["value"]
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    return None

async def get_course(currency, session: aiohttp.ClientSession):
    cached = get_currency(currency)
    if cached is not None:
        return cached
    try:
        async with session.get(
            "https://api.privatbank.ua/p24api/pubinfo?exchange&json&coursid=11",
            timeout=10,
        ) as res:
            if res.status == 200:
                data = await res.json()
                for item in data:
                    if item["ccy"] == currency:
                        buy_rate = float(item["buy"])
                        save_currency(currency, buy_rate)
                        return buy_rate
    except Exception:
        pass
    return 1.0