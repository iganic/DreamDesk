# -*- coding: utf-8 -*-
"""
Переводы интерфейса DreamDesk: русский (исходный), украинский, английский.
Каждая строка: (русский текст, українська, English). {0}, {1}… — подстановки.
"""
import re

ROWS = [
    # ---- общие списки
    ("Картинки (*.jpg *.jpeg *.png *.bmp *.webp *.gif *.tif *.tiff)",
     "Зображення (*.jpg *.jpeg *.png *.bmp *.webp *.gif *.tif *.tiff)",
     "Images (*.jpg *.jpeg *.png *.bmp *.webp *.gif *.tif *.tiff)"),
    ("Доска желаний в виде обоев для рабочего стола. В центре — я, человек с фото: сохрани моё лицо и внешность точь-в-точь, я улыбаюсь и выгляжу уверенно. Вокруг меня красивым коллажем мои мечты: [впишите свои мечты через запятую — например: белый катамаран в океане, дом у моря, путешествие вокруг света]. Тёплый вдохновляющий свет, гармоничная композиция, без надписей.",
     "Дошка бажань у вигляді шпалер для робочого столу. У центрі — я, людина з фото: збережи моє обличчя й зовнішність точнісінько, я усміхаюся і виглядаю впевнено. Навколо мене гарним колажем мої мрії: [впишіть свої мрії через кому — наприклад: білий катамаран в океані, будинок біля моря, подорож навколо світу]. Тепле надихаюче світло, гармонійна композиція, без написів.",
     "A vision board as a desktop wallpaper. In the center is me, the person from the photo: keep my face and appearance exactly the same, I am smiling and look confident. Around me, a beautiful collage of my dreams: [list your dreams separated by commas — for example: a white catamaran in the ocean, a house by the sea, a trip around the world]. Warm inspiring light, harmonious composition, no text."),
    ("Без стиля", "Без стилю", "No style"),
    ("Космос", "Космос", "Space"),
    ("Природа", "Природа", "Nature"),
    ("Эзотерика", "Езотерика", "Esoteric"),
    ("Фэнтези", "Фентезі", "Fantasy"),
    ("Минимализм", "Мінімалізм", "Minimalism"),
    ("часов", "годин", "hours"),
    ("дней", "днів", "days"),
    ("недель", "тижнів", "weeks"),
    ("Из галереи (без интернета)", "З галереї (без інтернету)", "From the gallery (no internet)"),
    ("Только избранные", "Лише обрані", "Favorites only"),
    ("Создавать новые по теме", "Створювати нові за темою", "Create new ones on a theme"),
    ("Новые по теме, без интернета — из галереи", "Нові за темою, без інтернету — з галереї",
     "New on a theme, offline — from the gallery"),
    ("Официальные (Google, xAI, FLUX, OpenAI…)", "Офіційні (Google, xAI, FLUX, OpenAI…)",
     "Official (Google, xAI, FLUX, OpenAI…)"),
    ("Сообщество (тысячи моделей энтузиастов)", "Спільнота (тисячі моделей ентузіастів)",
     "Community (thousands of enthusiast models)"),
    ("Все", "Усі", "All"),
    ("Голубой", "Блакитний", "Light blue"),
    ("Серый", "Сірий", "Gray"),
    ("Тёмный", "Темний", "Dark"),
    ("Белый", "Білий", "White"),
    ("Фиолетовый", "Фіолетовий", "Purple"),
    ("Немного (75%)", "Трохи (75%)", "A little (75%)"),
    ("Средне (60%)", "Середньо (60%)", "Medium (60%)"),
    ("Сильно (45%)", "Сильно (45%)", "A lot (45%)"),
    ("Определять автоматически", "Визначати автоматично", "Detect automatically"),
    ("Русский", "Російська", "Russian"),
    ("Українська", "Українська", "Ukrainian"),
    ("Быстрая (≈150 МБ) — проще, но иногда ошибается", "Швидка (≈150 МБ) — простіша, але іноді помиляється",
     "Fast (≈150 MB) — simpler, sometimes makes mistakes"),
    ("Точная (≈500 МБ) — рекомендую", "Точна (≈500 МБ) — рекомендую", "Accurate (≈500 MB) — recommended"),
    ("FLUX schnell — быстро и дёшево", "FLUX schnell — швидко й дешево", "FLUX schnell — fast and cheap"),
    ("FLUX dev — хорошее качество", "FLUX dev — добра якість", "FLUX dev — good quality"),
    ("Nano Banana 2.1 (Google) — понимает сложные сюжеты", "Nano Banana 2.1 (Google) — розуміє складні сюжети",
     "Nano Banana 2.1 (Google) — understands complex scenes"),
    ("Grok Imagine (xAI) — дёшево, хорошо понимает запросы", "Grok Imagine (xAI) — дешево, добре розуміє запити",
     "Grok Imagine (xAI) — cheap, follows prompts well"),
    ("Мои прежние обои", "Мої попередні шпалери", "My previous wallpaper"),
    ("Своя картинка", "Своє зображення", "Own picture"),
    ("ComfyUI рисует слишком долго — попробуйте модель полегче.",
     "ComfyUI малює надто довго — спробуйте легшу модель.", "ComfyUI is taking too long — try a lighter model."),
    ("🔴 Запись {0} сек   {1}   — говорите, потом нажмите кнопку ещё раз",
     "🔴 Запис {0} с   {1}   — говоріть, потім натисніть кнопку ще раз",
     "🔴 Recording {0} s   {1}   — speak, then press the button again"),
    ("Добавлено картинок: {0}.", "Додано зображень: {0}.", "Pictures added: {0}."),
    ("Не удалось загрузить фото.", "Не вдалося завантажити фото.", "Could not upload the photo."),
    ("неизвестная ошибка", "невідома помилка", "unknown error"),
    ("Не указан ключ Runware. Откройте вкладку «Настройки».", "Не вказано ключ Runware. Відкрийте вкладку «Налаштування».",
     "No Runware key. Open the Settings tab."),
    ("Модель не приняла ни один размер.", "Модель не прийняла жодного розміру.", "The model did not accept any image size."),
    ("Вперёд", "Далі", "Next"),
    ("Распознаю речь на компьютере…", "Розпізнаю мовлення на комп'ютері…", "Recognizing speech on this computer…"),
    ("Добро пожаловать в DreamDesk", "Ласкаво просимо до DreamDesk", "Welcome to DreamDesk"),
    ("✨ Добро пожаловать в DreamDesk!", "✨ Ласкаво просимо до DreamDesk!", "✨ Welcome to DreamDesk!"),
    ("Опишите словами обои своей мечты — нейросеть нарисует их под ваш экран и сама поставит на рабочий стол. Можно надиктовать голосом, добавить свои фото, сделать доску желаний и включить карусель, чтобы обои менялись сами.",
     "Опишіть словами шпалери своєї мрії — нейромережа намалює їх під ваш екран і сама встановить на робочий стіл. Можна надиктувати голосом, додати свої фото, зробити дошку бажань і ввімкнути карусель, щоб шпалери змінювалися самі.",
     "Describe the wallpaper of your dreams in words — the AI will draw it for your screen and set it on your desktop. You can dictate by voice, add your own photos, make a vision board and turn on the carousel so the wallpaper changes by itself."),
    ("<b>Остался один шаг — ключ Runware.</b> Это сервис, который рисует картинки. Платите только за то, что нарисовали: обычно 1–5 центов за картинку.<br><br>1. Зайдите на <a style='color:#9d7bff' href='https://runware.ai'>runware.ai</a> и зарегистрируйтесь.<br>2. Пополните баланс (хватит и $5).<br>3. В личном кабинете откройте раздел <b>API Keys</b> и создайте ключ.<br>4. Скопируйте его и вставьте сюда:",
     "<b>Залишився один крок — ключ Runware.</b> Це сервіс, який малює зображення. Платите лише за те, що намалювали: зазвичай 1–5 центів за зображення.<br><br>1. Зайдіть на <a style='color:#9d7bff' href='https://runware.ai'>runware.ai</a> і зареєструйтеся.<br>2. Поповніть баланс (вистачить і $5).<br>3. В особистому кабінеті відкрийте розділ <b>API Keys</b> і створіть ключ.<br>4. Скопіюйте його та вставте сюди:",
     "<b>One step left — a Runware key.</b> Runware is the service that draws the pictures. You only pay for what you create: usually 1–5 cents per picture.<br><br>1. Go to <a style='color:#9d7bff' href='https://runware.ai'>runware.ai</a> and sign up.<br>2. Top up your balance ($5 is plenty).<br>3. In your dashboard open <b>API Keys</b> and create a key.<br>4. Copy it and paste it here:"),
    ("Вставьте ключ Runware", "Вставте ключ Runware", "Paste your Runware key"),
    ("🔒 Ключ хранится только на вашем компьютере, в защищённом хранилище Windows. Лимит трат по умолчанию — $3 в месяц, его можно изменить в Настройках.",
     "🔒 Ключ зберігається лише на вашому комп'ютері, у захищеному сховищі Windows. Ліміт витрат за замовчуванням — $3 на місяць, його можна змінити в Налаштуваннях.",
     "🔒 The key is stored only on your computer, in the secure Windows vault. The default spending limit is $3 per month; you can change it in Settings."),
    ("Позже", "Пізніше", "Later"),
    ("Проверить ключ и начать", "Перевірити ключ і почати", "Check the key and start"),
    ("Проверяю ключ…", "Перевіряю ключ…", "Checking the key…"),
    ("Каталог моделей Runware", "Каталог моделей Runware", "Runware model catalog"),
    ("Поиск (необязательно): grok, flux, realistic, anime…", "Пошук (необов'язково): grok, flux, realistic, anime…",
     "Search (optional): grok, flux, realistic, anime…"),
    ("🔍 Искать", "🔍 Шукати", "🔍 Search"),
    ("◀ Назад", "◀ Назад", "◀ Back"),
    ("Вперёд ▶", "Далі ▶", "Next ▶"),
    ("➕ Добавить отмеченные в мой список", "➕ Додати позначені до мого списку", "➕ Add checked to my list"),
    ("Загружаю…", "Завантажую…", "Loading…"),
    ("Страница {0} из {1}   ·   всего моделей: {2}", "Сторінка {0} з {1}   ·   усього моделей: {2}",
     "Page {0} of {1}   ·   models in total: {2}"),
    ("Каталог моделей Runware — отмечено: {0}", "Каталог моделей Runware — позначено: {0}",
     "Runware model catalog — checked: {0}"),
    ("Создать", "Створити", "Create"),
    ("Галерея", "Галерея", "Gallery"),
    ("Карусель", "Карусель", "Carousel"),
    ("Рамка", "Рамка", "Frame"),
    ("Сравнить", "Порівняти", "Compare"),
    ("Настройки", "Налаштування", "Settings"),
    ("ТРАТЫ ЗА МЕСЯЦ", "ВИТРАТИ ЗА МІСЯЦЬ", "SPENT THIS MONTH"),
    ("Версия {0}", "Версія {0}", "Version {0}"),
    ("Опишите обои своей мечты", "Опишіть шпалери своєї мрії", "Describe the wallpaper of your dreams"),
    ("Например: осенний лес в тумане, лучи солнца сквозь деревья, тишина",
     "Наприклад: осінній ліс у тумані, промені сонця крізь дерева, тиша",
     "For example: autumn forest in the mist, sunbeams through the trees, silence"),
    ("Надиктовать запрос голосом: нажмите, говорите, нажмите ещё раз",
     "Надиктувати запит голосом: натисніть, говоріть, натисніть ще раз",
     "Dictate by voice: press, speak, press again"),
    ("📎 Добавить фото", "📎 Додати фото", "📎 Add photo"),
    ("Своё фото или любая картинка — нейросеть возьмёт её за основу",
     "Своє фото або будь-яке зображення — нейромережа візьме його за основу",
     "Your photo or any picture — the AI will use it as a reference"),
    ("🌟 Доска желаний", "🌟 Дошка бажань", "🌟 Vision board"),
    ("Подставить шаблон запроса для доски желаний с вашим фото", "Підставити шаблон запиту для дошки бажань із вашим фото",
     "Insert a vision board prompt template for your photo"),
    ("Фото можно и просто перетащить в это окно", "Фото можна й просто перетягнути в це вікно",
     "You can also just drag photos into this window"),
    ("Сразу поставить на рабочий стол", "Одразу встановити на робочий стіл", "Set as desktop wallpaper right away"),
    ("Создать обои", "Створити шпалери", "Create wallpaper"),
    ("Здесь появится картинка", "Тут з'явиться зображення", "Your picture will appear here"),
    ("🖥 Поставить на рабочий стол", "🖥 Встановити на робочий стіл", "🖥 Set as wallpaper"),
    ("❤ В избранное", "❤ До обраного", "❤ Add to favorites"),
    ("бесплатно, без интернета", "безкоштовно, без інтернету", "free, offline"),
    ("≈ ${0} за картинку (по факту)", "≈ ${0} за зображення (фактично)", "≈ ${0} per picture (actual)"),
    ("цена узнается после первой картинки", "ціна стане відома після першого зображення",
     "price known after the first picture"),
    ("Всего потрачено: ${0}", "Усього витрачено: ${0}", "Total spent: ${0}"),
    ("Закончить запись", "Завершити запис", "Stop recording"),
    ("🔴 Говорите… Нажмите кнопку ещё раз, когда закончите.", "🔴 Говоріть… Натисніть кнопку ще раз, коли закінчите.",
     "🔴 Speak… Press the button again when you're done."),
    ("⚠ Микрофон не слышит звук! Проверьте, тот ли микрофон выбран в Настройках, и не выключен ли он в Windows.",
     "⚠ Мікрофон не чує звуку! Перевірте, чи той мікрофон вибрано в Налаштуваннях і чи не вимкнено його у Windows.",
     "⚠ The microphone hears nothing! Check that the right microphone is selected in Settings and that it isn't muted in Windows."),
    ("Отменить распознавание", "Скасувати розпізнавання", "Cancel recognition"),
    ("Голос: {0}", "Голос: {0}", "Voice: {0}"),
    ("✅ Текст добавлен. Можно поправить руками или надиктовать ещё.",
     "✅ Текст додано. Можна виправити вручну або надиктувати ще.",
     "✅ Text added. You can edit it or dictate more."),
    ("Выберите фото", "Виберіть фото", "Choose photos"),
    ("Что изменить? Например: добавь маршрут кругосветки и катамаран в Атлантике",
     "Що змінити? Наприклад: додай маршрут навколосвітньої подорожі й катамаран в Атлантиці",
     "What should change? For example: add a round-the-world route and a catamaran in the Atlantic"),
    ("Отдалить картинку", "Віддалити зображення", "Zoom out the picture"),
    ("Картинка уменьшится и встанет точно в центр, а специальная нейросеть дорисует вокруг неё края.\nЦентр (лица, машина) останется точно таким же, как был.",
     "Зображення зменшиться і стане точно в центр, а спеціальна нейромережа домалює навколо нього краї.\nЦентр (обличчя, машина) залишиться точно таким, як був.",
     "The picture will shrink into the exact center, and a dedicated AI will paint the edges around it.\nThe center (faces, car) stays exactly as it was."),
    ("Насколько отдалить:", "Наскільки віддалити:", "How far to zoom out:"),
    ("🔍 Отдалить", "🔍 Віддалити", "🔍 Zoom out"),
    ("Цена этой нейросети пока неизвестна — программа узнает её после первой картинки.\n\nПродолжить?",
     "Ціна цієї нейромережі поки невідома — програма дізнається її після першого зображення.\n\nПродовжити?",
     "The price of this model is not known yet — the app will learn it after the first picture.\n\nContinue?"),
    ("бесплатно", "безкоштовно", "free"),
    ("Рисую{0}", "Малюю{0}", "Drawing{0}"),
    ("Ошибка: {0}", "Помилка: {0}", "Error: {0}"),
    ("➕ Добавить свои", "➕ Додати свої", "➕ Add your own"),
    ("🖥 Добавить текущие обои", "🖥 Додати поточні шпалери", "🖥 Add current wallpaper"),
    ("Забрать в галерею картинку, которая сейчас стоит на рабочем столе",
     "Забрати до галереї зображення, яке зараз стоїть на робочому столі",
     "Copy the picture that is on your desktop now into the gallery"),
    ("📂 Открыть папку", "📂 Відкрити теку", "📂 Open folder"),
    ("Двойной щелчок — поставить на рабочий стол. Правая кнопка — меню. Свои картинки можно просто перетащить мышкой в это окно.",
     "Подвійне клацання — встановити на робочий стіл. Права кнопка — меню. Свої зображення можна просто перетягнути мишею в це вікно.",
     "Double-click to set as wallpaper. Right-click for the menu. You can drag your own pictures into this window."),
    ("{0}\nСтиль: {1}\n{2}", "{0}\nСтиль: {1}\n{2}", "{0}\nStyle: {1}\n{2}"),
    ("Всего обоев: {0}   ❤ избранных: {1}", "Усього шпалер: {0}   ❤ обраних: {1}", "Wallpapers: {0}   ❤ favorites: {1}"),
    ("✏ Доработать эту картинку…", "✏ Доопрацювати це зображення…", "✏ Edit this picture…"),
    ("🔍 Отдалить (дорисовать края)…", "🔍 Віддалити (домалювати краї)…", "🔍 Zoom out (paint the edges)…"),
    ("🔲 Рамка для этой картинки…", "🔲 Рамка для цього зображення…", "🔲 Frame for this picture…"),
    ("💾 Сохранить копию в папку…", "💾 Зберегти копію в теку…", "💾 Save a copy to a folder…"),
    ("🗑 Удалить", "🗑 Видалити", "🗑 Delete"),
    ("Сохранить копию", "Зберегти копію", "Save a copy"),
    (" Не удалось открыть: {0}.", " Не вдалося відкрити: {0}.", " Could not open: {0}."),
    ("Не удалось открыть: {0}.", "Не вдалося відкрити: {0}.", "Could not open: {0}."),
    ("Выберите свои картинки", "Виберіть свої зображення", "Choose your pictures"),
    ("Карусель — обои меняются сами", "Карусель — шпалери змінюються самі", "Carousel — the wallpaper changes by itself"),
    ("Включить карусель", "Увімкнути карусель", "Turn on the carousel"),
    ("Менять каждые:", "Змінювати кожні:", "Change every:"),
    ("Откуда брать:", "Звідки брати:", "Source:"),
    ("В случайном порядке", "У випадковому порядку", "In random order"),
    ("По очереди", "По черзі", "In order"),
    ("Порядок:", "Порядок:", "Order:"),
    ("Например: зимняя сказка, горы, уютный дом", "Наприклад: зимова казка, гори, затишний дім",
     "For example: winter fairy tale, mountains, cozy house"),
    ("Тема для новых:", "Тема для нових:", "Theme for new ones:"),
    ("Стиль для новых:", "Стиль для нових:", "Style for new ones:"),
    ("⏭ Сменить обои сейчас", "⏭ Змінити шпалери зараз", "⏭ Change wallpaper now"),
    ("Чтобы карусель работала, DreamDesk должен быть запущен — он тихо живёт значком возле часов. Включите автозапуск в настройках. Если компьютер был выключен в момент смены, обои сменятся сразу после включения.",
     "Щоб карусель працювала, DreamDesk має бути запущений — він тихо живе значком біля годинника. Увімкніть автозапуск у налаштуваннях. Якщо комп'ютер був вимкнений у момент зміни, шпалери зміняться одразу після ввімкнення.",
     "For the carousel to work, DreamDesk must be running — it lives quietly as an icon next to the clock. Turn on autostart in Settings. If the computer was off at change time, the wallpaper changes right after it starts."),
    ("Карусель включена ✅\nСледующая смена обоев: {0}", "Карусель увімкнена ✅\nНаступна зміна шпалер: {0}",
     "Carousel is on ✅\nNext wallpaper change: {0}"),
    ("Обязательно — ключ с сайта runware.ai", "Обов'язково — ключ із сайту runware.ai", "Required — key from runware.ai"),
    ("Ключ Runware:", "Ключ Runware:", "Runware key:"),
    ("📚 Каталог моделей Runware", "📚 Каталог моделей Runware", "📚 Runware model catalog"),
    ("или вставьте ID модели, например google:4@3", "або вставте ID моделі, наприклад google:4@3",
     "or paste a model ID, e.g. google:4@3"),
    ("➕ Добавить", "➕ Додати", "➕ Add"),
    ("Модели:", "Моделі:", "Models:"),
    ("Добавленные модели появляются со ⭐ в списке «Нейросеть» на вкладке «Создать». Каталог моделей с описаниями: runware.ai/models",
     "Додані моделі з'являються з ⭐ у списку «Нейромережа» на вкладці «Створити». Каталог моделей з описами: runware.ai/models",
     "Added models appear with ⭐ in the “AI model” list on the Create tab. Model catalog with descriptions: runware.ai/models"),
    ("Адрес ComfyUI, обычно http://127.0.0.1:8188", "Адреса ComfyUI, зазвичай http://127.0.0.1:8188",
     "ComfyUI address, usually http://127.0.0.1:8188"),
    ("🔌 Подключить ComfyUI", "🔌 Під'єднати ComfyUI", "🔌 Connect ComfyUI"),
    ("Адрес ComfyUI:", "Адреса ComfyUI:", "ComfyUI address:"),
    ("Необязательно: свой workflow ComfyUI (API JSON с %PROMPT% %WIDTH% %HEIGHT% %SEED%)",
     "Необов'язково: свій workflow ComfyUI (API JSON з %PROMPT% %WIDTH% %HEIGHT% %SEED%)",
     "Optional: your own ComfyUI workflow (API JSON with %PROMPT% %WIDTH% %HEIGHT% %SEED%)"),
    ("Рисуйте бесплатно и без интернета на своей видеокарте через ComfyUI. Запустите ComfyUI и нажмите «Подключить» — его модели появятся в списке «Нейросеть».",
     "Малюйте безкоштовно й без інтернету на своїй відеокарті через ComfyUI. Запустіть ComfyUI і натисніть «Під'єднати» — його моделі з'являться у списку «Нейромережа».",
     "Draw for free and offline on your own graphics card with ComfyUI. Start ComfyUI and press “Connect” — its models will appear in the “AI model” list."),
    ("Необязательно — для перевода и улучшения запросов", "Необов'язково — для перекладу й покращення запитів",
     "Optional — for translating and improving prompts"),
    ("Ключ Claude:", "Ключ Claude:", "Claude key:"),
    ("На компьютере — бесплатно, работает без интернета", "На комп'ютері — безкоштовно, працює без інтернету",
     "On this computer — free, works offline"),
    ("ElevenLabs — нужен ключ и интернет", "ElevenLabs — потрібні ключ та інтернет", "ElevenLabs — needs a key and internet"),
    ("Распознавание:", "Розпізнавання:", "Recognition:"),
    ("Модель на компьютере:", "Модель на комп'ютері:", "Local model:"),
    ("Модель на компьютере скачивается один раз при первом использовании, дальше распознавание работает даже без интернета.",
     "Модель на комп'ютері завантажується один раз під час першого використання, далі розпізнавання працює навіть без інтернету.",
     "The local model downloads once on first use; after that, recognition works even offline."),
    ("🎙 Проверить", "🎙 Перевірити", "🎙 Test"),
    ("Микрофон:", "Мікрофон:", "Microphone:"),
    ("Язык речи:", "Мова мовлення:", "Speech language:"),
    ("Нужен, только если выбран голосовой ввод через ElevenLabs", "Потрібен, лише якщо вибрано голосове введення через ElevenLabs",
     "Needed only if voice input via ElevenLabs is selected"),
    ("Ключ ElevenLabs:", "Ключ ElevenLabs:", "ElevenLabs key:"),
    ("Спрашивать, если картинка:", "Питати, якщо зображення:", "Ask if a picture costs:"),
    ("Лимит трат:", "Ліміт витрат:", "Spending limit:"),
    ("Вести журнал для поиска ошибок (вместе с последней записью голоса)",
     "Вести журнал для пошуку помилок (разом з останнім записом голосу)",
     "Keep a log for troubleshooting (including the last voice recording)"),
    ("Запускать DreamDesk вместе с Windows (нужно для карусели)", "Запускати DreamDesk разом з Windows (потрібно для каруселі)",
     "Start DreamDesk with Windows (needed for the carousel)"),
    ("💾 Сохранить настройки", "💾 Зберегти налаштування", "💾 Save settings"),
    ("{0} {1}\nОбои и настройки хранятся здесь:\n{2}", "{0} {1}\nШпалери й налаштування зберігаються тут:\n{2}",
     "{0} {1}\nWallpapers and settings are stored here:\n{2}"),
    ("Сохраняю…", "Зберігаю…", "Saving…"),
    ("Микрофон Windows по умолчанию", "Мікрофон Windows за замовчуванням", "Default Windows microphone"),
    ("Скажите что-нибудь… 3 секунды", "Скажіть що-небудь… 3 секунди", "Say something… 3 seconds"),
    ("Подключаюсь к ComfyUI…", "Під'єднуюся до ComfyUI…", "Connecting to ComfyUI…"),
    ("✅ ComfyUI подключён. Моделей: {0} — они в списке «Нейросеть» со значком 🖥. Рисуют бесплатно и без интернета.",
     "✅ ComfyUI під'єднано. Моделей: {0} — вони у списку «Нейромережа» зі значком 🖥. Малюють безкоштовно й без інтернету.",
     "✅ ComfyUI connected. Models: {0} — they're in the “AI model” list with the 🖥 icon. They draw for free and offline."),
    ("🔒 Ключи хранятся в защищённом хранилище Windows (Диспетчер учётных данных).",
     "🔒 Ключі зберігаються в захищеному сховищі Windows (Диспетчер облікових даних).",
     "🔒 Keys are stored in the secure Windows vault (Credential Manager)."),
    ("⚠ Защищённое хранилище недоступно — ключи хранятся в файле настроек.",
     "⚠ Захищене сховище недоступне — ключі зберігаються у файлі налаштувань.",
     "⚠ The secure vault is unavailable — keys are stored in the settings file."),
    ("Рамка под значками рабочего стола", "Рамка під значками робочого столу", "Frame behind desktop icons"),
    ("Полупрозрачная полоса по краям экрана — там, где стоят папки и ярлыки. Подписи значков на ней читаются лучше. Сами обои в галерее не меняются.",
     "Напівпрозора смуга по краях екрана — там, де стоять теки та ярлики. Підписи значків на ній читаються краще. Самі шпалери в галереї не змінюються.",
     "A translucent band along the screen edges where your folders and shortcuts sit. Icon labels are easier to read on it. The wallpapers in the gallery stay unchanged."),
    ("Включить рамку", "Увімкнути рамку", "Turn on the frame"),
    ("🎨 Свой цвет…", "🎨 Свій колір…", "🎨 Custom color…"),
    ("Цвет:", "Колір:", "Color:"),
    ("↔ Все стороны как «Слева»", "↔ Усі сторони як «Ліворуч»", "↔ All sides like “Left”"),
    ("🎯 Подобрать по моим значкам", "🎯 Підібрати за моїми значками", "🎯 Fit to my icons"),
    ("Программа сама выставит ширину каждой стороны так, чтобы закрыть все значки",
     "Програма сама виставить ширину кожної сторони так, щоб закрити всі значки",
     "The app sets each side's width so all your icons are covered"),
    ("🔄 Обновить значки", "🔄 Оновити значки", "🔄 Refresh icons"),
    ("Если вы переставили значки на рабочем столе", "Якщо ви переставили значки на робочому столі",
     "If you rearranged the icons on your desktop"),
    ("Прозрачность:", "Прозорість:", "Opacity:"),
    ("Размыть картинку под рамкой (эффект матового стекла)", "Розмити зображення під рамкою (ефект матового скла)",
     "Blur the picture under the frame (frosted glass)"),
    ("Тонкая светлая линия по краю рамки", "Тонка світла лінія по краю рамки", "Thin light line along the frame edge"),
    ("🖼 Выбрать другую картинку…", "🖼 Вибрати інше зображення…", "🖼 Choose another picture…"),
    ("Здесь будет предпросмотр текущих обоев с рамкой", "Тут буде попередній перегляд поточних шпалер з рамкою",
     "A preview of the current wallpaper with the frame will appear here"),
    ("✅ Применить к рабочему столу", "✅ Застосувати до робочого столу", "✅ Apply to desktop"),
    ("Сравнить нейросети на одном запросе", "Порівняти нейромережі на одному запиті", "Compare AI models on one prompt"),
    ("Отметьте 2–6 моделей — каждая нарисует картинку по одному и тому же запросу. Под каждой будет цена и время. Все картинки попадут в галерею.",
     "Позначте 2–6 моделей — кожна намалює зображення за одним і тим самим запитом. Під кожним буде ціна й час. Усі зображення потраплять до галереї.",
     "Check 2–6 models — each will draw a picture from the same prompt. Price and time are shown under each one. All pictures go to the gallery."),
    ("Например: тропический остров на закате, дом у моря с пирсом", "Наприклад: тропічний острів на заході сонця, будинок біля моря з пірсом",
     "For example: tropical island at sunset, a house by the sea with a pier"),
    ("Двойной щелчок — поставить на рабочий стол", "Подвійне клацання — встановити на робочий стіл", "Double-click to set as wallpaper"),
    ("⚖ Сравнить", "⚖ Порівняти", "⚖ Compare"),
    ("цена неизвестна", "ціна невідома", "price unknown"),
    ("{0}\n{1} · {2} сек", "{0}\n{1} · {2} с", "{0}\n{1} · {2} s"),
    ("Готово. Двойной щелчок по картинке — поставить на рабочий стол. Все картинки сохранены в галерее.",
     "Готово. Подвійне клацання по зображенню — встановити на робочий стіл. Усі зображення збережено в галереї.",
     "Done. Double-click a picture to set it as wallpaper. All pictures are saved in the gallery."),
    ("Цвет рамки", "Колір рамки", "Frame color"),
    ("Какую картинку взять?", "Яке зображення взяти?", "Which picture?"),
    ("Выбрать", "Вибрати", "Choose"),
    ("Открыть DreamDesk", "Відкрити DreamDesk", "Open DreamDesk"),
    ("⏭ Следующие обои", "⏭ Наступні шпалери", "⏭ Next wallpaper"),
    ("Выход", "Вихід", "Quit"),
    ("Нет связи с сервером. Проверьте интернет.", "Немає зв'язку з сервером. Перевірте інтернет.",
     "Can't reach the server. Check your internet connection."),
    ("Сервер ответил странно (код {0}).", "Сервер відповів дивно (код {0}).", "Unexpected server response (code {0})."),
    ("ComfyUI не отвечает. Запущен ли он и верный ли адрес?", "ComfyUI не відповідає. Чи він запущений і чи правильна адреса?",
     "ComfyUI is not responding. Is it running, and is the address correct?"),
    ("Рисует компьютер (ComfyUI)… {0} сек", "Малює комп'ютер (ComfyUI)… {0} с", "Drawing on this computer (ComfyUI)… {0} s"),
    ("ComfyUI не смог нарисовать картинку — посмотрите его окно.", "ComfyUI не зміг намалювати зображення — подивіться його вікно.",
     "ComfyUI couldn't draw the picture — check its window."),
    ("Фото-образцы с ComfyUI пока не работают — выберите облачную модель.",
     "Фото-зразки з ComfyUI поки не працюють — виберіть хмарну модель.",
     "Reference photos don't work with ComfyUI yet — choose a cloud model."),
    ("Нейросеть не вернула картинку. Попробуйте ещё раз.", "Нейромережа не повернула зображення. Спробуйте ще раз.",
     "The AI returned no picture. Please try again."),
    ("Загружаю картинку…", "Завантажую зображення…", "Uploading the picture…"),
    ("Дорисовываю края… (обычно 20–60 секунд)", "Домальовую краї… (зазвичай 20–60 секунд)", "Painting the edges… (usually 20–60 seconds)"),
    ("Рисую обои… (обычно 10–40 секунд)", "Малюю шпалери… (зазвичай 10–40 секунд)", "Drawing the wallpaper… (usually 10–40 seconds)"),
    ("Нет связи с ElevenLabs. Проверьте интернет.", "Немає зв'язку з ElevenLabs. Перевірте інтернет.",
     "Can't reach ElevenLabs. Check your internet connection."),
    ("Не установлен модуль распознавания (faster-whisper).", "Не встановлено модуль розпізнавання (faster-whisper).",
     "The speech recognition module (faster-whisper) is not installed."),
    ("Вставьте ключ.", "Вставте ключ.", "Paste the key."),
    ("Отметьте галочками модели, которые хотите попробовать (можно на разных страницах). ✓ — уже есть в вашем списке. Цену программа покажет после первой картинки этой моделью.",
     "Позначте галочками моделі, які хочете спробувати (можна на різних сторінках). ✓ — уже є у вашому списку. Ціну програма покаже після першого зображення цією моделлю.",
     "Check the models you want to try (across pages, too). ✓ means it's already in your list. The price is shown after the first picture with that model."),
    ("Ничего не нашлось — попробуйте другое слово.", "Нічого не знайшлося — спробуйте інше слово.", "Nothing found — try another word."),
    ("Рисует {0}… ({1} из {2})", "Малює {0}… ({1} з {2})", "{0} is drawing… ({1} of {2})"),
    ("✅ Ключ сохранён. Напишите или надиктуйте, какие обои хотите!",
     "✅ Ключ збережено. Напишіть або надиктуйте, які шпалери хочете!",
     "✅ Key saved. Type or dictate the wallpaper you want!"),
    ("<b>{0}</b>&nbsp;&nbsp;<span style='color:{1}'>из {2}</span>", "<b>{0}</b>&nbsp;&nbsp;<span style='color:{1}'>з {2}</span>",
     "<b>{0}</b>&nbsp;&nbsp;<span style='color:{1}'>of {2}</span>"),
    ("<b>{0}</b>&nbsp;&nbsp;<span style='color:{1}'>без лимита</span>",
     "<b>{0}</b>&nbsp;&nbsp;<span style='color:{1}'>без ліміту</span>",
     "<b>{0}</b>&nbsp;&nbsp;<span style='color:{1}'>no limit</span>"),
    ("Стиль:", "Стиль:", "Style:"),
    ("Нейросеть:", "Нейромережа:", "AI model:"),
    ("За месяц: {0}", "За місяць: {0}", "This month: {0}"),
    ("За месяц: {0} из {1}", "За місяць: {0} з {1}", "This month: {0} of {1}"),
    ("Подождите — модель распознавания ещё скачивается ({0} из ~{1} МБ).",
     "Зачекайте — модель розпізнавання ще завантажується ({0} з ~{1} МБ).",
     "Please wait — the recognition model is still downloading ({0} of ~{1} MB)."),
    ("Выбрано распознавание через ElevenLabs, но ключ не указан.\nВставьте ключ или выберите «На компьютере» во вкладке «Настройки».",
     "Вибрано розпізнавання через ElevenLabs, але ключ не вказано.\nВставте ключ або виберіть «На комп'ютері» у вкладці «Налаштування».",
     "Recognition via ElevenLabs is selected, but there's no key.\nPaste the key or choose “On this computer” in Settings."),
    ("⚠ В записи тишина — микрофон не слышит. Выберите другой микрофон в Настройках и нажмите «🎙 Проверить».",
     "⚠ У записі тиша — мікрофон не чує. Виберіть інший мікрофон у Налаштуваннях і натисніть «🎙 Перевірити».",
     "⚠ The recording is silent — the microphone hears nothing. Choose another microphone in Settings and press “🎙 Test”."),
    ("Ничего не записалось — попробуйте ещё раз.", "Нічого не записалося — спробуйте ще раз.", "Nothing was recorded — please try again."),
    ("⬇ Скачиваю модель распознавания: {0} из ~{1} МБ (только в первый раз). Нажмите кнопку, чтобы отменить.",
     "⬇ Завантажую модель розпізнавання: {0} з ~{1} МБ (лише першого разу). Натисніть кнопку, щоб скасувати.",
     "⬇ Downloading the recognition model: {0} of ~{1} MB (first time only). Press the button to cancel."),
    ("Распознаю речь… {0} сек. Нажмите кнопку, чтобы отменить.", "Розпізнаю мовлення… {0} с. Натисніть кнопку, щоб скасувати.",
     "Recognizing speech… {0} s. Press the button to cancel."),
    ("Отменено. Модель докачается в фоне — потом 🎤 будет работать сразу.",
     "Скасовано. Модель докачається у фоні — потім 🎤 працюватиме одразу.",
     "Cancelled. The model will finish downloading in the background — then 🎤 will work right away."),
    ("Отменено.", "Скасовано.", "Cancelled."),
    ("С фото работает Nano Banana — переключил на неё.", "З фото працює Nano Banana — перемкнув на неї.",
     "Nano Banana works with photos — switched to it."),
    ("{0}\nНажмите, чтобы убрать", "{0}\nНатисніть, щоб прибрати", "{0}\nClick to remove"),
    ("Теперь добавьте своё фото кнопкой «📎 Добавить фото» и впишите мечты вместо текста в квадратных скобках.",
     "Тепер додайте своє фото кнопкою «📎 Додати фото» і впишіть мрії замість тексту в квадратних дужках.",
     "Now add your photo with “📎 Add photo” and write your dreams instead of the text in square brackets."),
    ("Впишите свои мечты вместо текста в квадратных скобках.", "Впишіть свої мрії замість тексту в квадратних дужках.",
     "Write your dreams instead of the text in square brackets."),
    ("Сначала напишите, что нарисовать.", "Спочатку напишіть, що намалювати.", "First, describe what to draw."),
    ("Сначала вставьте ключ Runware во вкладке «Настройки».", "Спочатку вставте ключ Runware у вкладці «Налаштування».",
     "First paste your Runware key in Settings."),
    ("Нейросеть-художник плохо понимает русский и украинский — картинка может получиться совсем не той.\n\nДобавьте ключ Claude в настройках, и DreamDesk будет сам переводить и расписывать запрос. Или напишите запрос по-английски.\n\nВсё равно рисовать с русским запросом?",
     "Нейромережа-художник погано розуміє російську й українську — зображення може вийти зовсім не таким.\n\nДодайте ключ Claude у налаштуваннях, і DreamDesk сам перекладатиме й розписуватиме запит. Або напишіть запит англійською.\n\nВсе одно малювати з цим запитом?",
     "This image model understands Russian and Ukrainian poorly — the picture may turn out quite different.\n\nAdd a Claude key in Settings and DreamDesk will translate and expand your prompt. Or write the prompt in English.\n\nDraw with this prompt anyway?"),
    ("Подождите, пока закончится текущая генерация.", "Зачекайте, поки завершиться поточна генерація.",
     "Please wait until the current generation finishes."),
    ("В этом месяце потрачено: {0}", "Цього місяця витрачено: {0}", "Spent this month: {0}"),
    ("Готово! Обои стоят на рабочем столе.", "Готово! Шпалери на робочому столі.", "Done! The wallpaper is on your desktop."),
    ("Готово! Картинка сохранена в галерею.", "Готово! Зображення збережено в галерею.", "Done! The picture is saved to the gallery."),
    ("Карусель: не получилось — {0}", "Карусель: не вдалося — {0}", "Carousel: failed — {0}"),
    ("Убрать из избранного", "Прибрати з обраного", "Remove from favorites"),
    ("В избранное", "До обраного", "Add to favorites"),
    ("Нейросеть: {0}", "Нейромережа: {0}", "AI model: {0}"),
    ("цена: ${0}", "ціна: ${0}", "price: ${0}"),
    ("Запрос для нейросети:", "Запит для нейромережі:", "Prompt sent to the AI:"),
    ("💔 Убрать из избранного", "💔 Прибрати з обраного", "💔 Remove from favorites"),
    ("✨ Создать похожие (тот же запрос)", "✨ Створити схожі (той самий запит)", "✨ Create similar (same prompt)"),
    ("Сохранено:\n{0}", "Збережено:\n{0}", "Saved:\n{0}"),
    ("Не удалось найти текущие обои рабочего стола.\nДобавьте картинку кнопкой «Добавить свои».",
     "Не вдалося знайти поточні шпалери робочого столу.\nДодайте зображення кнопкою «Додати свої».",
     "Couldn't find the current desktop wallpaper.\nAdd a picture with “Add your own”."),
    ("Эти обои уже есть в галерее DreamDesk 🙂", "Ці шпалери вже є в галереї DreamDesk 🙂", "This wallpaper is already in the DreamDesk gallery 🙂"),
    ("⏸ Пауза карусели", "⏸ Пауза каруселі", "⏸ Pause carousel"),
    ("▶ Включить карусель", "▶ Увімкнути карусель", "▶ Turn on carousel"),
    ("Карусель выключена.", "Карусель вимкнена.", "The carousel is off."),
    ("В избранном пока пусто — отметьте ❤ понравившиеся обои.", "В обраному поки порожньо — позначте ❤ шпалери, що сподобалися.",
     "No favorites yet — mark the wallpapers you like with ❤."),
    ("В галерее пока нет обоев — создайте первые.", "У галереї поки немає шпалер — створіть перші.",
     "The gallery is empty — create your first wallpaper."),
    ("Облако — Runware", "Хмара — Runware", "Cloud — Runware"),
    ("На своём компьютере — ComfyUI", "На своєму комп'ютері — ComfyUI", "On your computer — ComfyUI"),
    ("Перевод и улучшение запросов", "Переклад і покращення запитів", "Prompt translation and improvement"),
    ("Голосовой ввод", "Голосове введення", "Voice input"),
    ("Деньги", "Гроші", "Money"),
    ("дороже $0.03", "дорожче $0.03", "more than $0.03"),
    ("дороже $0.05 (рекомендую)", "дорожче $0.05 (рекомендую)", "more than $0.05 (recommended)"),
    ("дороже $0.10", "дорожче $0.10", "more than $0.10"),
    ("дороже $0.25", "дорожче $0.25", "more than $0.25"),
    ("никогда не спрашивать", "ніколи не питати", "never ask"),
    ("${0} в месяц", "${0} на місяць", "${0} per month"),
    ("Система", "Система", "System"),
    ("Автозапуск настроить не удалось: {0}", "Не вдалося налаштувати автозапуск: {0}", "Couldn't set up autostart: {0}"),
    ("Не удалось сохранить: {0}", "Не вдалося зберегти: {0}", "Couldn't save: {0}"),
    ("Скажите что-нибудь…   {0}{1}", "Скажіть що-небудь…   {0}{1}", "Say something…   {0}{1}"),
    ("ComfyUI отвечает, но моделей в нём нет. Положите модель (.safetensors) в папку ComfyUI/models/checkpoints и нажмите ещё раз.",
     "ComfyUI відповідає, але моделей у ньому немає. Покладіть модель (.safetensors) у теку ComfyUI/models/checkpoints і натисніть ще раз.",
     "ComfyUI responds but has no models. Put a model (.safetensors) into ComfyUI/models/checkpoints and press again."),
    ("Модель {0} добавлена и выбрана.", "Модель {0} додано й вибрано.", "Model {0} added and selected."),
    ("Сначала вставьте ключ Runware.", "Спочатку вставте ключ Runware.", "First paste your Runware key."),
    ("Добавлено в список «Нейросеть»:\n{0}", "Додано до списку «Нейромережа»:\n{0}", "Added to the “AI model” list:\n{0}"),
    ("Ошибка", "Помилка", "Error"),
    ("Сохранено", "Збережено", "Saved"),
    ("Сохранить настройки", "Зберегти налаштування", "Save settings"),
    ("✅ сохранён (…{0})", "✅ збережено (…{0})", "✅ saved (…{0})"),
    ("✅ сохранён", "✅ збережено", "✅ saved"),
    ("❌ не указан", "❌ не вказано", "❌ not set"),
    ("Файл не найден.", "Файл не знайдено.", "File not found."),
    ("Слева", "Ліворуч", "Left"),
    ("Справа", "Праворуч", "Right"),
    ("Сверху", "Згори", "Top"),
    ("Снизу", "Знизу", "Bottom"),
    ("Слева:", "Ліворуч:", "Left:"),
    ("Справа:", "Праворуч:", "Right:"),
    ("Сверху:", "Згори:", "Top:"),
    ("Снизу:", "Знизу:", "Bottom:"),
    ("Напишите запрос.", "Напишіть запит.", "Type a prompt."),
    ("Отметьте хотя бы две модели слева.", "Позначте щонайменше дві моделі ліворуч.", "Check at least two models on the left."),
    ("Сначала вставьте ключ Runware в Настройках.", "Спочатку вставте ключ Runware у Налаштуваннях.", "First paste your Runware key in Settings."),
    ("Не хватит месячного лимита: потрачено {0} из {1}, а сравнение стоит около {2}.",
     "Не вистачить місячного ліміту: витрачено {0} з {1}, а порівняння коштує близько {2}.",
     "Not enough monthly limit: {0} of {1} spent, and the comparison costs about {2}."),
    ("Сначала поставьте какие-нибудь обои из галереи — тут появится предпросмотр.",
     "Спочатку встановіть якісь шпалери з галереї — тут з'явиться попередній перегляд.",
     "First set some wallpaper from the gallery — the preview will appear here."),
    ("Не удалось определить, где стоят значки. Подберите ширину ползунками.",
     "Не вдалося визначити, де стоять значки. Підберіть ширину повзунками.",
     "Couldn't detect where your icons are. Adjust the widths with the sliders."),
    ("Сначала поставьте обои из галереи.", "Спочатку встановіть шпалери з галереї.", "First set a wallpaper from the gallery."),
    ("Готово ✅", "Готово ✅", "Done ✅"),
    ("Рамка выключена — обои поставлены без неё.", "Рамку вимкнено — шпалери встановлено без неї.",
     "The frame is off — the wallpaper was set without it."),
    ("DreamDesk продолжает работать здесь, возле часов. Выход — через правую кнопку на значке.",
     "DreamDesk продовжує працювати тут, біля годинника. Вихід — через праву кнопку на значку.",
     "DreamDesk keeps running here, next to the clock. To quit, right-click the icon."),
    ("Отдалить", "Віддалити", "Zoom out"),
    ("Загружаю фото {0} из {1}…", "Завантажую фото {0} з {1}…", "Uploading photo {0} of {1}…"),
    ("Перевожу и улучшаю запрос…", "Перекладаю й покращую запит…", "Translating and improving the prompt…"),
    ("Загружаю модель распознавания…", "Завантажую модель розпізнавання…", "Loading the recognition model…"),
    ("Первый раз скачиваю модель распознавания (нужен интернет, один раз)…",
     "Уперше завантажую модель розпізнавання (потрібен інтернет, один раз)…",
     "Downloading the recognition model for the first time (needs internet, once)…"),
    ("Не удалось загрузить модель распознавания: {0}", "Не вдалося завантажити модель розпізнавання: {0}",
     "Couldn't load the recognition model: {0}"),
    ("Распознаю речь (ElevenLabs)…", "Розпізнаю мовлення (ElevenLabs)…", "Recognizing speech (ElevenLabs)…"),
    ("Не получилось: {0}", "Не вийшло: {0}", "Failed: {0}"),
    ("Не получилось включить микрофон.\n\n{0}", "Не вдалося ввімкнути мікрофон.\n\n{0}", "Couldn't turn on the microphone.\n\n{0}"),
    ("⚠ В записи тишина — микрофон не слышит. Выберите другой микрофон в Настройках.",
     "⚠ У записі тиша — мікрофон не чує. Виберіть інший мікрофон у Налаштуваннях.",
     "⚠ The recording is silent — the microphone hears nothing. Choose another microphone in Settings."),
    ("Звук записался, но слова не разобрались. Говорите чуть громче и ближе к микрофону, или выберите язык в Настройках.",
     "Звук записався, але слова не розібрано. Говоріть трохи гучніше й ближче до мікрофона або виберіть мову в Налаштуваннях.",
     "Sound was recorded but no words were recognized. Speak a bit louder and closer to the mic, or choose the language in Settings."),
    ("Достигнут лимит трат на этот месяц: потрачено {0} из {1}.\n\nЛимит можно увеличить во вкладке «Настройки».",
     "Досягнуто ліміту витрат на цей місяць: витрачено {0} з {1}.\n\nЛіміт можна збільшити у вкладці «Налаштування».",
     "This month's spending limit is reached: {0} of {1} spent.\n\nYou can raise the limit in Settings."),
    ("Продолжить?", "Продовжити?", "Continue?"),
    ("Начать?", "Почати?", "Start?"),
    ("Нет связи — обои взяты из галереи.", "Немає зв'язку — шпалери взято з галереї.", "No connection — wallpaper taken from the gallery."),
    ("Укажите тему для новых обоев.", "Вкажіть тему для нових шпалер.", "Set a theme for new wallpapers."),
    ("без лимита", "без ліміту", "no limit"),
    ("Не удалось получить список микрофонов: {0}", "Не вдалося отримати список мікрофонів: {0}", "Couldn't get the list of microphones: {0}"),
    ("⚠ Микрофон не включился: {0}", "⚠ Мікрофон не ввімкнувся: {0}", "⚠ The microphone didn't turn on: {0}"),
    ("🖥 {0} (на компьютере)", "🖥 {0} (на комп'ютері)", "🖥 {0} (on this computer)"),
    ("⚠ Нет связи с Runware — проверьте интернет.", "⚠ Немає зв'язку з Runware — перевірте інтернет.",
     "⚠ Can't reach Runware — check your internet connection."),
    ("⚠ Ключ не подошёл: {0}", "⚠ Ключ не підійшов: {0}", "⚠ The key didn't work: {0}"),
    ("Сравнение", "Порівняння", "Comparison"),
    ("Эта нейросеть дороже обычного: примерно {0} за картинку.", "Ця нейромережа дорожча за звичайну: приблизно {0} за зображення.",
     "This model costs more than usual: about {0} per picture."),
    ("Эта нейросеть дороже обычного: примерно {0} за картинку, всего около {1}.",
     "Ця нейромережа дорожча за звичайну: приблизно {0} за зображення, усього близько {1}.",
     "This model costs more than usual: about {0} per picture, about {1} in total."),
    ("Сравнение {0} моделей обойдётся примерно в {1}.", "Порівняння {0} моделей коштуватиме приблизно {1}.",
     "Comparing {0} models will cost about {1}."),
    ("Сравнение {0} моделей обойдётся примерно в {1} (плюс {2} с пока неизвестной ценой).",
     "Порівняння {0} моделей коштуватиме приблизно {1} (плюс {2} з поки невідомою ціною).",
     "Comparing {0} models will cost about {1} (plus {2} with an unknown price)."),
    ("%d.%m.%Y в %H:%M", "%d.%m.%Y о %H:%M", "%d.%m.%Y at %H:%M"),
    ("Лимит трат или дорогая модель — новые обои не созданы.", "Ліміт витрат або дорога модель — нові шпалери не створено.",
     "Spending limit or an expensive model — no new wallpaper was created."),
    ("⚠ «{0}» не слышит звук — выберите другой микрофон.", "⚠ «{0}» не чує звуку — виберіть інший мікрофон.",
     "⚠ “{0}” hears nothing — choose another microphone."),
    ("✅ «{0}» слышит вас. Не забудьте сохранить настройки.", "✅ «{0}» чує вас. Не забудьте зберегти налаштування.",
     "✅ “{0}” hears you. Don't forget to save the settings."),
    ("🔑 Ключ Runware: {0}", "🔑 Ключ Runware: {0}", "🔑 Runware key: {0}"),
    ("🔑 Ключ Claude: {0}", "🔑 Ключ Claude: {0}", "🔑 Claude key: {0}"),
    ("🔑 Ключ Claude: {0}  — без него для FLUX пишите по-английски",
     "🔑 Ключ Claude: {0}  — без нього для FLUX пишіть англійською",
     "🔑 Claude key: {0}  — without it, write FLUX prompts in English"),
    ("🎤 Голос: распознаётся на компьютере, бесплатно", "🎤 Голос: розпізнається на комп'ютері, безкоштовно",
     "🎤 Voice: recognized on this computer, free"),
    ("🎤 Голос через ElevenLabs, ключ: {0}", "🎤 Голос через ElevenLabs, ключ: {0}", "🎤 Voice via ElevenLabs, key: {0}"),
    ("Сейчас на рабочем столе: {0}", "Зараз на робочому столі: {0}", "On the desktop now: {0}"),
    ("Выбрана: {0}", "Вибрано: {0}", "Selected: {0}"),
    ("Удалить эти обои из галереи?", "Видалити ці шпалери з галереї?", "Delete this wallpaper from the gallery?"),
    ("Отдалено: {0}", "Віддалено: {0}", "Zoomed out: {0}"),
    ("Отдалено: ", "Віддалено: ", "Zoomed out: "),
    # ---- выбор языка
    ("Язык интерфейса:", "Мова інтерфейсу:", "Interface language:"),
    ("Как в Windows", "Як у Windows", "Same as Windows"),
    ("Язык интерфейса изменится после перезапуска DreamDesk.", "Мова інтерфейсу зміниться після перезапуску DreamDesk.",
     "The interface language will change after restarting DreamDesk."),
    ("Перезапустить сейчас?", "Перезапустити зараз?", "Restart now?"),
]

LANGS = {"ru": "Русский", "uk": "Українська", "en": "English"}
STATE = {"lang": "ru"}
_exact = {}
_patterns = []


def _compile(src):
    parts = re.split(r"(\{\d+\})", src)
    rx = "".join("(?P<g%s>.+?)" % p[1:-1] if re.fullmatch(r"\{\d+\}", p) else re.escape(p) for p in parts)
    return re.compile("^" + rx + "$", re.S)


def setup(lang):
    lang = lang if lang in LANGS else "en"
    STATE["lang"] = lang
    _exact.clear()
    _patterns.clear()
    if lang == "ru":
        return
    col = 1 if lang == "uk" else 2
    for row in ROWS:
        src, dst = row[0], row[col]
        if re.search(r"\{\d+\}", src):
            _patterns.append((_compile(src), dst, src.count("{")))
        else:
            _exact[src] = dst
    _patterns.sort(key=lambda p: -len(p[0].pattern))  # сначала более длинные шаблоны


def detect_windows_lang():
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        return {0x22: "uk", 0x19: "ru"}.get(lid, "en")
    except Exception:
        import locale
        code = (locale.getlocale()[0] or "").lower()
        return "uk" if code.startswith("uk") else "ru" if code.startswith("ru") else "en"


_LEAD = re.compile(r"^([^\wА-Яа-яЁёІіЇїЄєҐґ«“\[<(]+)")


def t(text):
    """Перевод строки интерфейса. Неизвестный текст возвращается как есть."""
    if STATE["lang"] == "ru" or not isinstance(text, str) or not text:
        return text
    if text in _exact:
        return _exact[text]
    for rx, dst, _n in _patterns:
        m = rx.match(text)
        if m:
            groups = {k[1:]: t(v) for k, v in m.groupdict().items()}
            return re.sub(r"\{(\d+)\}", lambda mm: groups.get(mm.group(1), mm.group(0)), dst)
    if "\n" in text:
        out = "\n".join(t(line) for line in text.split("\n"))
        if out != text:
            return out
    if "   ·   " in text:
        out = "   ·   ".join(t(part) for part in text.split("   ·   "))
        if out != text:
            return out
    m = _LEAD.match(text)
    if m and len(m.group(1)) < len(text):
        rest = text[len(m.group(1)):]
        out = t(rest)
        if out != rest:
            return m.group(1) + out
    return text


def install():
    """Подключает перевод ко всем окнам, кнопкам и сообщениям программы."""
    from PySide6 import QtWidgets as W, QtGui as G

    def wrap(cls, name, index=0):
        orig = getattr(cls, name)

        def f(self, *args, **kw):
            args = list(args)
            if len(args) > index and isinstance(args[index], str):
                args[index] = t(args[index])
            return orig(self, *args, **kw)
        setattr(cls, name, f)

    for cls in (W.QLabel, W.QAbstractButton, G.QAction):
        wrap(cls, "setText")
    for cls in (W.QLineEdit, W.QTextEdit):
        wrap(cls, "setPlaceholderText")
    wrap(W.QWidget, "setToolTip")
    wrap(W.QWidget, "setWindowTitle")
    wrap(W.QSystemTrayIcon, "setToolTip")

    orig_add = W.QComboBox.addItem

    def add_item(self, *args):
        args = list(args)
        for i, v in enumerate(args):
            if isinstance(v, str):
                args[i] = t(v)
                break
        return orig_add(self, *args)
    W.QComboBox.addItem = add_item

    orig_menu_add = W.QMenu.addAction

    def menu_add(self, *args):
        args = [t(a) if isinstance(a, str) else a for a in args]
        return orig_menu_add(self, *args)
    W.QMenu.addAction = menu_add

    orig_show = W.QSystemTrayIcon.showMessage

    def show_message(self, title, msg, *rest):
        return orig_show(self, t(title), t(msg), *rest)
    W.QSystemTrayIcon.showMessage = show_message

    for name in ("question", "warning", "information", "critical"):
        orig = getattr(W.QMessageBox, name)

        def make(orig):
            def f(parent, title, text, *rest, **kw):
                return orig(parent, t(title), t(text), *rest, **kw)
            return staticmethod(f)
        setattr(W.QMessageBox, name, make(orig))

    for name in ("getOpenFileNames", "getOpenFileName", "getSaveFileName"):
        orig = getattr(W.QFileDialog, name)

        def make(orig):
            def f(parent=None, caption="", directory="", filter="", *rest, **kw):
                return orig(parent, t(caption), directory, t(filter), *rest, **kw)
            return staticmethod(f)
        setattr(W.QFileDialog, name, make(orig))


def translate_tree(root):
    """Переводит тексты, заданные при создании окна (до того, как подключился перевод)."""
    if STATE["lang"] == "ru":
        return
    from PySide6 import QtWidgets as W
    widgets = [root] + root.findChildren(W.QWidget)
    for w in widgets:
        if isinstance(w, (W.QLabel, W.QAbstractButton)):
            w.setText(w.text())
        if isinstance(w, (W.QLineEdit, W.QTextEdit)):
            w.setPlaceholderText(w.placeholderText())
        if isinstance(w, W.QComboBox):
            for i in range(w.count()):
                w.setItemText(i, t(w.itemText(i)))
        if w.toolTip():
            w.setToolTip(w.toolTip())
        if w.isWindow() and w.windowTitle():
            w.setWindowTitle(w.windowTitle())
