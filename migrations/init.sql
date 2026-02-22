-- ============================================
-- Personal AI Trainer Bot — Database Schema
-- ============================================

-- Users table
CREATE TABLE IF NOT EXISTS users (
    id BIGINT PRIMARY KEY,                     -- Telegram user ID
    username VARCHAR(64),
    full_name VARCHAR(128),
    name VARCHAR(64),                          -- Preferred name from registration
    age INTEGER,
    gender VARCHAR(10),                        -- male / female
    height_cm FLOAT NOT NULL DEFAULT 170,
    weight_kg FLOAT NOT NULL DEFAULT 70,
    lifestyle VARCHAR(32) NOT NULL DEFAULT 'moderate',
    -- lifestyle: sedentary | moderate | active (gym)
    goal VARCHAR(32) NOT NULL DEFAULT 'maintain',
    -- goal: lose_weight | maintain | gain_weight
    training_location VARCHAR(16) DEFAULT 'home',
    -- training_location: gym | home
    bmi FLOAT,
    daily_calories INTEGER,
    daily_protein_g INTEGER,
    daily_fat_g INTEGER,
    daily_carbs_g INTEGER,
    streak_days INTEGER DEFAULT 0,
    last_streak_date DATE,
    is_registered BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Daily nutrition logs
CREATE TABLE IF NOT EXISTS nutrition_logs (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    log_date DATE NOT NULL DEFAULT CURRENT_DATE,
    meal_type VARCHAR(16),                     -- breakfast | lunch | dinner | snack
    food_name VARCHAR(256),
    calories FLOAT DEFAULT 0,
    protein_g FLOAT DEFAULT 0,
    fat_g FLOAT DEFAULT 0,
    carbs_g FLOAT DEFAULT 0,
    photo_file_id VARCHAR(256),               -- Telegram file_id for photo
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, log_date, id)
);

-- Daily summary (aggregated per day)
CREATE TABLE IF NOT EXISTS daily_summaries (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    summary_date DATE NOT NULL DEFAULT CURRENT_DATE,
    total_calories FLOAT DEFAULT 0,
    total_protein_g FLOAT DEFAULT 0,
    total_fat_g FLOAT DEFAULT 0,
    total_carbs_g FLOAT DEFAULT 0,
    goal_reached BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, summary_date)
);

-- Workouts library
CREATE TABLE IF NOT EXISTS workout_plans (
    id SERIAL PRIMARY KEY,
    goal VARCHAR(32) NOT NULL,                 -- lose_weight | maintain | gain_weight
    location VARCHAR(16) NOT NULL,             -- gym | home
    name VARCHAR(128) NOT NULL,
    description TEXT,
    duration_min INTEGER DEFAULT 45,
    exercises JSONB NOT NULL,                  -- [{name, sets, reps, rest_sec}]
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- User workout assignments (daily)
CREATE TABLE IF NOT EXISTS user_workouts (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    workout_plan_id INTEGER REFERENCES workout_plans(id),
    assigned_date DATE NOT NULL DEFAULT CURRENT_DATE,
    completed BOOLEAN DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, assigned_date)
);

-- Meal plans library
CREATE TABLE IF NOT EXISTS meal_plans (
    id SERIAL PRIMARY KEY,
    goal VARCHAR(32) NOT NULL,
    meal_type VARCHAR(16) NOT NULL,            -- breakfast | lunch | dinner | pre_workout
    name VARCHAR(128) NOT NULL,
    description TEXT,
    calories INTEGER,
    protein_g FLOAT,
    fat_g FLOAT,
    carbs_g FLOAT,
    products JSONB,                            -- [{name, amount_g, can_skip: true/false}]
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Food knowledge base (learned from photos)
CREATE TABLE IF NOT EXISTS food_knowledge (
    id SERIAL PRIMARY KEY,
    food_name VARCHAR(256) UNIQUE NOT NULL,
    aliases TEXT[],                            -- Alternative names / synonyms
    calories_per_100g FLOAT,
    protein_per_100g FLOAT,
    fat_per_100g FLOAT,
    carbs_per_100g FLOAT,
    times_recognized INTEGER DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Notifications schedule
CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    notify_type VARCHAR(32) NOT NULL,          -- morning_workout | evening_reminder | streak
    send_at TIME NOT NULL DEFAULT '10:00:00',
    timezone VARCHAR(64) DEFAULT 'Europe/Kyiv',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_nutrition_logs_user_date ON nutrition_logs(user_id, log_date);
CREATE INDEX IF NOT EXISTS idx_daily_summaries_user_date ON daily_summaries(user_id, summary_date);
CREATE INDEX IF NOT EXISTS idx_user_workouts_user_date ON user_workouts(user_id, assigned_date);
CREATE INDEX IF NOT EXISTS idx_workout_plans_goal_location ON workout_plans(goal, location);
CREATE INDEX IF NOT EXISTS idx_meal_plans_goal_type ON meal_plans(goal, meal_type);

-- ============================================
-- Seed workout plans
-- ============================================
INSERT INTO workout_plans (goal, location, name, description, duration_min, exercises) VALUES
('lose_weight', 'home', '🔥 Жиросжигаюче тренування вдома', 'Кардіо + сила без обладнання', 40,
 '[{"name":"Джампінг Джекс","sets":3,"reps":"40 сек","rest_sec":20},
   {"name":"Берпі","sets":3,"reps":"10","rest_sec":30},
   {"name":"Присідання","sets":4,"reps":"20","rest_sec":30},
   {"name":"Гірський альпініст","sets":3,"reps":"30 сек","rest_sec":20},
   {"name":"Планка","sets":3,"reps":"40 сек","rest_sec":20},
   {"name":"Стрибки на місці","sets":3,"reps":"60 сек","rest_sec":30}]'),
('lose_weight', 'gym', '🔥 Жиросжигаюче тренування в залі', 'Кардіо + силові вправи', 60,
 '[{"name":"Бігова доріжка (кардіо)","sets":1,"reps":"15 хв","rest_sec":0},
   {"name":"Жим ногами","sets":4,"reps":"15","rest_sec":45},
   {"name":"Тяга верхнього блоку","sets":4,"reps":"12","rest_sec":45},
   {"name":"Еліптичний тренажер","sets":1,"reps":"10 хв","rest_sec":0},
   {"name":"Скручування на прес","sets":3,"reps":"20","rest_sec":30}]'),
('gain_weight', 'home', '💪 Набір маси вдома', 'Силові вправи з власною вагою', 50,
 '[{"name":"Відтискання (широкий хват)","sets":4,"reps":"15","rest_sec":60},
   {"name":"Відтискання (вузький хват)","sets":3,"reps":"12","rest_sec":60},
   {"name":"Присідання з паузою","sets":4,"reps":"15","rest_sec":60},
   {"name":"Підтягування (або австралійські)","sets":3,"reps":"10","rest_sec":90},
   {"name":"Підйом ніг лежачи","sets":3,"reps":"15","rest_sec":45},
   {"name":"Дипси на стільцях","sets":3,"reps":"12","rest_sec":60}]'),
('gain_weight', 'gym', '💪 Набір маси в залі', 'Класична програма сплітів', 70,
 '[{"name":"Жим штанги лежачи","sets":4,"reps":"8-10","rest_sec":90},
   {"name":"Присідання зі штангою","sets":4,"reps":"8","rest_sec":120},
   {"name":"Тяга штанги в нахилі","sets":4,"reps":"10","rest_sec":90},
   {"name":"Жим гантелей на похилій","sets":3,"reps":"10","rest_sec":60},
   {"name":"Підтягування з вагою","sets":3,"reps":"8","rest_sec":90},
   {"name":"Підйом на біцепс","sets":3,"reps":"12","rest_sec":60}]'),
('maintain', 'home', '🌟 Підтримка форми вдома', 'Функціональне тренування', 35,
 '[{"name":"Розминка — стрибки","sets":1,"reps":"3 хв","rest_sec":0},
   {"name":"Присідання","sets":3,"reps":"15","rest_sec":30},
   {"name":"Відтискання","sets":3,"reps":"12","rest_sec":30},
   {"name":"Випади","sets":3,"reps":"12 кожна нога","rest_sec":30},
   {"name":"Планка з підйомом руки","sets":3,"reps":"30 сек","rest_sec":20},
   {"name":"Скручування","sets":3,"reps":"15","rest_sec":30}]'),
('maintain', 'gym', '🌟 Підтримка форми в залі', 'Повнотіловий тренінг', 55,
 '[{"name":"Жим штанги лежачи","sets":3,"reps":"12","rest_sec":60},
   {"name":"Присідання","sets":3,"reps":"12","rest_sec":60},
   {"name":"Тяга блоку до грудей","sets":3,"reps":"12","rest_sec":60},
   {"name":"Жим гантелей стоячи","sets":3,"reps":"12","rest_sec":45},
   {"name":"Розгинання ніг","sets":3,"reps":"15","rest_sec":45},
   {"name":"Планка","sets":3,"reps":"45 сек","rest_sec":30}]')
ON CONFLICT DO NOTHING;

-- Seed meal plans
INSERT INTO meal_plans (goal, meal_type, name, description, calories, protein_g, fat_g, carbs_g, products) VALUES
('lose_weight','breakfast','🌅 Легкий сніданок для схуднення','Білковий сніданок з мінімумом вуглеводів',350,28,12,25,
 '[{"name":"Яйця варені","amount_g":150,"can_skip":false},{"name":"Огірок","amount_g":100,"can_skip":true},{"name":"Нежирний сир","amount_g":80,"can_skip":false},{"name":"Чай без цукру","amount_g":200,"can_skip":true}]'),
('lose_weight','lunch','🥗 Обід для схуднення','Курка з овочами',450,35,15,30,
 '[{"name":"Куряча грудка (варена)","amount_g":200,"can_skip":false},{"name":"Броколі або зелений горошок","amount_g":150,"can_skip":false},{"name":"Бурий рис","amount_g":80,"can_skip":false},{"name":"Оливкова олія","amount_g":10,"can_skip":true}]'),
('lose_weight','dinner','🌙 Вечеря для схуднення','Легкий і ситний варіант',300,30,10,15,
 '[{"name":"Риба (хек/тиляпія)","amount_g":200,"can_skip":false},{"name":"Овочевий салат","amount_g":200,"can_skip":false},{"name":"Лимонний сік","amount_g":20,"can_skip":true}]'),
('gain_weight','breakfast','🌅 Сніданок для набору маси','Висококалорійний старт дня',650,35,20,70,
 '[{"name":"Вівсянка","amount_g":100,"can_skip":false},{"name":"Банан","amount_g":120,"can_skip":false},{"name":"Яйця (омлет)","amount_g":200,"can_skip":false},{"name":"Мед","amount_g":20,"can_skip":true},{"name":"Молоко 3.2%","amount_g":200,"can_skip":true}]'),
('gain_weight','lunch','🥩 Обід для набору маси','Максимум білка та вуглеводів',750,50,22,80,
 '[{"name":"Куряча грудка або стегно","amount_g":300,"can_skip":false},{"name":"Рис або гречка","amount_g":150,"can_skip":false},{"name":"Хліб цільнозерновий","amount_g":60,"can_skip":true},{"name":"Овочі тушковані","amount_g":150,"can_skip":true}]'),
('gain_weight','dinner','🌙 Вечеря для набору маси','Білок перед сном',550,40,18,40,
 '[{"name":"Сир кисломолочний 5%","amount_g":200,"can_skip":false},{"name":"Яйця","amount_g":150,"can_skip":false},{"name":"Горіхи (мигдаль)","amount_g":30,"can_skip":true}]'),
('gain_weight','pre_workout','⚡ Їжа перед тренуванням','Енергія для залу',400,25,8,55,
 '[{"name":"Банан","amount_g":120,"can_skip":false},{"name":"Хліб з арахісовою пастою","amount_g":100,"can_skip":false},{"name":"Молоко або протеїн","amount_g":250,"can_skip":true}]'),
('maintain','breakfast','🌅 Збалансований сніданок','Ідеальний старт дня',500,25,16,55,
 '[{"name":"Яйця (2 шт)","amount_g":120,"can_skip":false},{"name":"Вівсянка","amount_g":80,"can_skip":false},{"name":"Ягоди або фрукти","amount_g":100,"can_skip":true},{"name":"Нежирний кефір","amount_g":150,"can_skip":true}]'),
('maintain','lunch','🥙 Збалансований обід','Повноцінний обід',600,35,18,60,
 '[{"name":"М''ясо або риба","amount_g":200,"can_skip":false},{"name":"Картопля або паста","amount_g":150,"can_skip":false},{"name":"Овочевий салат","amount_g":150,"can_skip":false}]'),
('maintain','dinner','🌙 Збалансована вечеря','Легка але поживна',420,28,12,40,
 '[{"name":"Риба або курка","amount_g":180,"can_skip":false},{"name":"Овочі на грилі","amount_g":200,"can_skip":false},{"name":"Нежирний сир","amount_g":80,"can_skip":true}]')
ON CONFLICT DO NOTHING;

-- Default food knowledge
INSERT INTO food_knowledge (food_name, aliases, calories_per_100g, protein_per_100g, fat_per_100g, carbs_per_100g) VALUES
('Куряча грудка', ARRAY['chicken breast','курка','грудка'], 165, 31, 3.6, 0),
('Яйце куряче', ARRAY['egg','яйце','яйця'], 155, 13, 11, 1.1),
('Рис варений', ARRAY['rice','рис'], 130, 2.7, 0.3, 28),
('Гречка варена', ARRAY['buckwheat','гречка'], 110, 4.2, 1, 21),
('Вівсянка', ARRAY['oatmeal','овес','вівсяна каша'], 350, 13, 7, 62),
('Банан', ARRAY['banana'], 89, 1.1, 0.3, 23),
('Броколі', ARRAY['broccoli'], 34, 2.8, 0.4, 7),
('Нежирний сир', ARRAY['cottage cheese','сир','творог'], 80, 14, 1, 3),
('Лосось', ARRAY['salmon','риба лосось'], 208, 20, 13, 0),
('Авокадо', ARRAY['avocado'], 160, 2, 15, 9)
ON CONFLICT (food_name) DO NOTHING;
