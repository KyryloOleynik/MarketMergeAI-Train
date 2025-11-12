import spacy, re, pandas as pd, os
from rapidfuzz import fuzz
from concurrent.futures import ProcessPoolExecutor, as_completed
from progress.bar import Bar

TYPES = {
  "sneakers": [
    "sneakers","snikers","sneaker","sneekers","running shoes","basketball shoes",
    "tennis shoes","trail running shoes","sports shoes","trainers","tenisky",
    "athletic shoes","gym shoes","running sneakers","sports trainers",
    "high-top sneakers","low-top sneakers","cleats","football boots","soccer shoes",
    "futsal shoes","indoor soccer shoes","agility shoes","turf shoes",
    "бутсы","футзалки","бутси","кроссовки","кросовки","кеды",
    "футбольні бутси","спортивні бутси","спортивне взуття","кросівки для бігу",
    "баскетбольні кросівки","тенісні кросівки","снікерcи","slip-on sneakers"
  ],

  "boots": [
    "boots","boot","ankle boots","chelsea boots","cowboy boots","hiking boots",
    "rain boots","snow boots","dress boots","combat boots","work boots","military boots",
    "ботинки","ботінки","черевики","чоботи","ботфорти","ботфорти жіночі","сапоги",
    "високі черевики","сапоги до коліна","ботинки на шнуровке","сапоги зимние",
    "високі чоботи","чоботи жіночі","берці","combat boots"
  ],

  "slippers": [
    "slippers","house slippers","fuzzy slippers","тапочки","капці","шльопанці",
    "домашні тапочки","домашние тапки","м’які тапочки","slip-ons","сліпони"
  ],

  "loafers": [
    "loafer","loafers","driving shoes","penny loafers","tassel loafers","dress loafers",
    "лоферы","лофери","туфли-лоферы","лофери чоловічі","лофери жіночі",
    "мокасины","макасіни","moccasins",
    "oxford shoes","derby shoes","monk strap shoes","cap-toe oxford","wingtip oxford",
    "оксфорды","оксфорди","дерби","дербі","монки","туфлі","туфли","dress shoes",
    "mules","backless mules","heelless mules","clogs","клоги","кломпы","мюли","мюлі"
  ],

  "sandals": [
    "sandals","flip-flops","hiking sandals","slide sandals","sport sandals","toe-ring sandals",
    "сандалии","сандалі","вьетнамки","в'єтнамки","літні сандалі","спортивні сандалі","сандалии на плоской подошве",
    "кроксы","crocs",
    "espadrilles","canvas espadrilles","rope-soled espadrilles","эспадрильи","еспадрилли","еспадрильї"
  ],

  "pants": [
    "pants","trousers","брюки","штаны","штани","cargo pants","chinos",
    "dress pants","palazzo pants","leggings","yoga pants","джогери","joggers",
    "бриджи","бріджі"
  ],

  "sweater": [
    "sweater","свитер","светр","pullover","crewneck","v-neck","jumper",
    "джемпер","cardigan","hoodie","худі","худи","толстовка","turtleneck",
    "гольф","батник","батнік","кофта","sweatshirt","лонгслив","longsleeve","свитшот"
  ],

  "jacket": [
    "jacket","куртка","куртку","куртки","курточка","bomber jacket","denim jacket",
    "leather jacket","windbreaker","parka","anorak","анорак","puffer jacket",
    "shell jacket","softshell jacket","fleece jacket","goretex jacket","шкірянка",
    "овершот","overshirt","куртка-вітровка","куртка-ветровка","вітровка",
    "зіпка","зипка","zip","zip jacket","zipper jacket",
    "track jacket","tracksuit top","олимпийка","олімпійка",
    "бомбер","бомберка","бомпер","bomber","windbreaker jacket",
    "мікропуховик","микропуховик","light puffer jacket","фліска","fleece jacket"
  ],

  "coat": [
    "coat","пальто","overcoat","trench coat","тренч плащ","pea coat","duffle coat",
    "shearling coat","fur coat","wrap coat","cocoon coat","пальтишко","пуховик",
    "down jacket","down coat","камзол","сюртук","stompunk coat","дублянка","sheepskin coat",
    "шуба","fur coat","шуба"
  ],

  "swimwear": [
    "swimsuit","купальник","one-piece swimsuit","tankini","cover-up","beach shorts",
    "bikini","плавки","swim trunks"
  ],

  "sleepwear": [
    "pajamas","пижама","піжама"
  ],

  "shirt": [
    "shirt","рубашка","сорочка","henley shirt","сорочечка","сорочка чоловіча",
    "регбійка","регбийка","rugby shirt","шведка","шведка сорочка",
    "гавайка","hawaiian shirt"
  ],

  "blazer": [
    "blazer", "пиджак", "жакет", "піджак",
    "suit", "костюм", "смокинг", "smoking", "tuxedo", "dinner jacket",
    "вечерний костюм", "вечірній костюм", "офисный костюм", "офісний костюм",
    "деловой костюм", "бізнес-костюм"
  ],

  "t_shirt": [
    "t-shirt","tee","футболка","футболочка","т-шот","топ","топік",
    "tank top","майка","футболка без рукавов","tube top","bandeau","топ","безорукавка","футболка без рукавів","безрукавка"
  ],

  "polo": [
    "polo shirt","поло","футболка-поло","теніска","тениска","тениска-поло"
  ],

  "blouse": [
      "blouse", "блузка", "sheer blouse", "блузочка", "блузон", "блуза",
      "вишиванка", "вышиванка", "embroidered shirt", "ukrainian blouse"
  ],

  "hat": [
    "hat","шляпа","шапка","beanie","cap","visor","bucket hat","beret","панама","капелюх","біні"
  ],

  "bag": [
    "bag","сумка","backpack","рюкзак","tote bag","shoulder bag","crossbody bag","duffle bag",
    "suitcase","luggage","belt bag","waist bag","fanny pack","clutch","purse","wallet"
  ],

  "socks": [
    "socks","носки","шкарпетки","leg warmers","spats"
  ],

  "jewelry": [
    "ring","кольцо","перстень","earrings","серьги","necklace","ожерелье","pendant","браслет","anklet","чарм"
  ],

  "watch": [
    "watch","часы","годинник","watch band"
  ],

  "lingerie": [
    "lingerie","бельё","camisole","chemise","bodice","corset","slip","nightgown","robe","garter belt",
    "bodysuit","body","боді","боди"
  ],

  "belt": [
    "belt","ремень","ремінь"
  ],

  "tie": [
    "tie","галстук","краватка","bow tie","бабочка","метелик"
  ],

  "skirt": [
    "skirt","юбка","спідниця","maxi skirt","mini skirt","pleated skirt","pencil skirt","skort","culotte skirt"
  ],

  "jeans": [
    "jeans","джинсы","джинси","skinny jeans","straight jeans","flare jeans","mom jeans","boyfriend jeans","bootcut jeans","jeggings"
  ],

  "shorts": [
    "shorts","шорты","шорти","cycling shorts","cargo shorts","bermuda shorts","bike shorts"
  ],

  "dress": [
    "dress","платье","сукня","maxi dress","midi dress","mini dress","sundress","wrap dress","sheath dress","cocktail dress","evening gown","ball gown","prom dress"
  ],

  "uniform": [
    "uniform","униформа","scrubs","lab coat","work overalls","hi-vis jacket"
  ]
}

def init_worker():
    global nlp
    try:
        nlp = spacy.load('fashion_model')
    except OSError:
        print("Нету доступа к модели spaCy в процессе.")
        nlp = None

def get_type(title_lower):
    threshold = 85
    for typ, features in TYPES.items():
        if any(fuzz.partial_ratio(feature.lower(), title_lower) >= threshold for feature in features):
            return typ
    return None

def get_model(title):
    if nlp:
        doc = nlp(title)
        models = [ent.text for ent in doc.ents if ent.label_ == "MODEL" and len(ent.text) > 1]
        return ', '.join(models) if models else None
    return None

def process_part(chunk):
    results = []
    for idx, title in chunk:
        if not isinstance(title, str) or not title.strip():
            results.append((idx, None, None))
            continue
        title_lower = title.lower()
        typ = get_type(title_lower)
        model = get_model(title)
        results.append((idx, typ, model))
    return results

if __name__ == "__main__":
    user_input = input('Введіть шлях до файлу csv: ').strip()
    if not user_input:
        print("Путь не введен, выходим.")
        exit(1)
    path_to_file = user_input
    replaceble = [field.strip() for field in input("Полностью заменить поля, ввод через запятую названий полей: ").split(',') if field.strip()]
    
    df = pd.read_csv(path_to_file, low_memory=False)
    if 'title' not in df.columns:
        print("Колонка 'title' отсутствует.")
        exit(1)
    
    NUMBER_PROCESSES = max(1, os.cpu_count() - 1)
    rows = list(enumerate(df['title'].dropna().astype(str).tolist())) 
    if not rows:
        print("Нет данных в 'title'.")
        exit(1)
    
    chunks_size = 2000
    chunks = [rows[i:i + chunks_size] for i in range(0, len(rows), chunks_size)]
    
    for col in ["type", "model"]:
        if col not in df.columns:
            df[col] = None
    
    bar = Bar('Processing', max=len(chunks))
    
    with ProcessPoolExecutor(max_workers=NUMBER_PROCESSES, initializer=init_worker) as executor:
        futures = [executor.submit(process_part, chunk) for chunk in chunks]
        
        for future in as_completed(futures):
            try:
                for idx, typ, model in future.result(): 
                    if (pd.isna(df.at[idx, 'type']) or str(df.at[idx, 'type']).strip() == '') or 'type' in replaceble:
                        if typ:
                            df.at[idx, 'type'] = typ
                    if (pd.isna(df.at[idx, 'model']) or str(df.at[idx, 'model']).strip() == '') or 'model' in replaceble:
                        if model:
                            df.at[idx, 'model'] = model
            except Exception as e:
                print(f"Ошибка в чанке: {e}")
            bar.next()
    
    base_path = path_to_file.rsplit('.csv', 1)[0] if path_to_file.endswith('.csv') else path_to_file
    output_path = f'{base_path}.csv'
    df.to_csv(output_path, index=False)
    bar.finish()
    print(f"Обработка завершена. Сохранено в: {output_path}")
