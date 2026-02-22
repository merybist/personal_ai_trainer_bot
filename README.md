# 🏋️ Personal AI Trainer Bot

Telegram бот-тренер з ШІ-аналізом їжі за фото.

## 🚀 Швидкий старт

1. **Заповни `.env`:**
```bash
cp .env .env.local
nano .env
```
Встав свій `BOT_TOKEN` і `ANTHROPIC_API_KEY`.

2. **Запуск через Docker:**
```bash
docker-compose up -d --build
```

3. **Перевірка логів:**
```bash
docker-compose logs -f bot
```

## 🏗 Структура проекту
```
personal_ai_trainer_bot/
├── app/
│   ├── handlers/        # Обробники команд і кнопок
│   ├── keyboards/       # Inline та Reply клавіатури
│   ├── middlewares/     # Middleware (авто-реєстрація)
│   ├── services/        # БД сервіси, ШІ-аналіз, планувальник
│   └── utils/           # Тексти, розрахунки ІМТ та КБЖУ
├── migrations/
│   └── init.sql         # Структура БД PostgreSQL
├── logs/
├── .env                 # Конфіг (не комітити!)
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## ⚙️ Функціонал
- 📋 Реєстрація з розрахунком ІМТ та макронутрієнтів
- 💪 Щоденні тренування (зал / вдома, змінюються щодня)
- 🥗 Харчовий план під ціль (схуднення / набір / форма)
- 📸 **Калькулятор КБЖУ за фото** (Claude Vision AI)
- 📊 Денна статистика і стрік
- ☀️ Щоранкові нагадування (10:00)
- 🧠 Самонавчання — бот запам'ятовує їжу
