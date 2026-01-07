import os
import telebot
from telebot import types
import json
import random
import sqlite3

bot = telebot.TeleBot('7559044900:AAFnEGp9rmwaSx5NbpeS68W6Z37rbpTpM9M')


class JokeBot:
    def __init__(self):
        self.jokes_by_category = self.load_data('jokes.json')
        self.memes_by_category = self.load_data('memes.json')
        self.init_database()

    def load_data(self, filename):
        try:
            with open(filename, 'r', encoding='utf-8') as file:
                data = json.load(file)
            print(f"Загружено {filename}")
            return data
        except:
            return {}

    def init_database(self):
        self.conn = sqlite3.connect('bot_data.db', check_same_thread=False)
        cursor = self.conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS favorites (
                user_id INTEGER,
                content TEXT,
                type TEXT,
                category TEXT,
                added_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, content)
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS ratings (
                content TEXT PRIMARY KEY,
                likes INTEGER DEFAULT 0,
                dislikes INTEGER DEFAULT 0
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_ratings (
                user_id INTEGER,
                content TEXT,
                rating INTEGER,
                PRIMARY KEY(user_id, content)
            )
        ''')

        self.conn.commit()

    def get_random_joke(self, category=None):
        if category and category in self.jokes_by_category:
            jokes = self.jokes_by_category[category]
        else:
            jokes = []
            for cat in self.jokes_by_category.values():
                jokes.extend(cat)

        return random.choice(jokes) if jokes else "Пока нет шуток"

    def get_random_meme(self, category=None):
        if not self.memes_by_category:
            return None

        if category and category in self.memes_by_category:
            memes = self.memes_by_category[category]
        else:
            memes = []
            for cat in self.memes_by_category.values():
                memes.extend(cat)

        return random.choice(memes) if memes else None

    def get_categories(self, content_type='jokes'):
        data = self.jokes_by_category if content_type == 'jokes' else self.memes_by_category
        return list(data.keys())

    def add_to_favorites(self, user_id, content, content_type, category):
        cursor = self.conn.cursor()
        try:
            cursor.execute(
                "INSERT OR IGNORE INTO favorites (user_id, content, type, category) VALUES (?, ?, ?, ?)",
                (user_id, content, content_type, category)
            )
            self.conn.commit()
            return cursor.rowcount > 0
        except:
            return False

    def remove_from_favorites(self, user_id, content):
        cursor = self.conn.cursor()
        cursor.execute(
            "DELETE FROM favorites WHERE user_id = ? AND content = ?",
            (user_id, content)
        )
        deleted = cursor.rowcount > 0
        self.conn.commit()
        return deleted

    def is_in_favorites(self, user_id, content):
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT 1 FROM favorites WHERE user_id = ? AND content = ?",
            (user_id, content)
        )
        return cursor.fetchone() is not None

    def get_favorites(self, user_id):
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT content, type, category FROM favorites WHERE user_id = ? ORDER BY added_date DESC LIMIT 50",
            (user_id,)
        )
        return cursor.fetchall()

    def clear_favorites(self, user_id):
        cursor = self.conn.cursor()
        cursor.execute(
            "DELETE FROM favorites WHERE user_id = ?",
            (user_id,)
        )
        deleted_count = cursor.rowcount
        self.conn.commit()
        return deleted_count

    def get_user_rating(self, user_id, content):
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT rating FROM user_ratings WHERE user_id = ? AND content = ?",
            (user_id, content)
        )
        result = cursor.fetchone()
        return result[0] if result else 0

    def rate_content(self, user_id, content, is_like=True):
        cursor = self.conn.cursor()

        current_rating = self.get_user_rating(user_id, content)
        rating_value = 1 if is_like else -1

        if current_rating == rating_value:
            cursor.execute(
                "DELETE FROM user_ratings WHERE user_id = ? AND content = ?",
                (user_id, content)
            )

            if rating_value == 1:
                cursor.execute(
                    "UPDATE ratings SET likes = likes - 1 WHERE content = ?",
                    (content,)
                )
            else:
                cursor.execute(
                    "UPDATE ratings SET dislikes = dislikes - 1 WHERE content = ?",
                    (content,)
                )

            cursor.execute(
                "SELECT likes, dislikes FROM ratings WHERE content = ?",
                (content,)
            )
            result = cursor.fetchone()
            if result and result[0] == 0 and result[1] == 0:
                cursor.execute(
                    "DELETE FROM ratings WHERE content = ?",
                    (content,)
                )

            self.conn.commit()
            return "removed"

        elif current_rating != 0:
            cursor.execute(
                "UPDATE user_ratings SET rating = ? WHERE user_id = ? AND content = ?",
                (rating_value, user_id, content)
            )

            if current_rating == 1:
                cursor.execute(
                    "UPDATE ratings SET likes = likes - 1 WHERE content = ?",
                    (content,)
                )
            else:
                cursor.execute(
                    "UPDATE ratings SET dislikes = dislikes - 1 WHERE content = ?",
                    (content,)
                )

            if is_like:
                cursor.execute(
                    "INSERT OR REPLACE INTO ratings (content, likes, dislikes) VALUES (?, COALESCE((SELECT likes FROM ratings WHERE content = ?), 0) + 1, COALESCE((SELECT dislikes FROM ratings WHERE content = ?), 0))",
                    (content, content, content)
                )
            else:
                cursor.execute(
                    "INSERT OR REPLACE INTO ratings (content, likes, dislikes) VALUES (?, COALESCE((SELECT likes FROM ratings WHERE content = ?), 0), COALESCE((SELECT dislikes FROM ratings WHERE content = ?), 0) + 1)",
                    (content, content, content)
                )

            self.conn.commit()
            return "changed"

        else:
            cursor.execute(
                "INSERT INTO user_ratings (user_id, content, rating) VALUES (?, ?, ?)",
                (user_id, content, rating_value)
            )

            if is_like:
                cursor.execute(
                    "INSERT OR REPLACE INTO ratings (content, likes, dislikes) VALUES (?, COALESCE((SELECT likes FROM ratings WHERE content = ?), 0) + 1, COALESCE((SELECT dislikes FROM ratings WHERE content = ?), 0))",
                    (content, content, content)
                )
            else:
                cursor.execute(
                    "INSERT OR REPLACE INTO ratings (content, likes, dislikes) VALUES (?, COALESCE((SELECT likes FROM ratings WHERE content = ?), 0), COALESCE((SELECT dislikes FROM ratings WHERE content = ?), 0) + 1)",
                    (content, content, content)
                )

            self.conn.commit()
            return "added"

    def get_rating(self, content):
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT likes, dislikes FROM ratings WHERE content = ?",
            (content,)
        )
        result = cursor.fetchone()
        return {"likes": result[0], "dislikes": result[1]} if result else {"likes": 0, "dislikes": 0}


joke_bot = JokeBot()


@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    welcome_text = """
🎭 *Бот-шутник с мемами* 🎭

*Основные команды:*
/joke - случайная шутка
/meme - случайный мем
/favorites - избранное
/top - топ по рейтингу

*Шутки по категориям:*
/jokeschool - школа
/jokework - работа
/jokefamily - семья
/jokedark - черный юмор
/jokefriends - дружба
/jokestudents - студенты

*Мемы по категориям:*
/memeschool - школа
/memework - работа
/memefamily - семья
/memedark - черный юмор
/memefriends - дружба
/memestudents - студенты
"""

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn1 = types.KeyboardButton('🎭 Шутка')
    btn2 = types.KeyboardButton('🖼️ Мем')
    btn3 = types.KeyboardButton('⭐ Избранное')
    btn4 = types.KeyboardButton('📊 Топ')
    markup.add(btn1, btn2, btn3, btn4)

    bot.send_message(message.chat.id, welcome_text,
                     parse_mode='Markdown', reply_markup=markup)


@bot.message_handler(commands=['joke'])
def send_random_joke(message):
    joke = joke_bot.get_random_joke()
    send_joke_with_buttons(message.chat.id, joke, 'random', message.from_user.id)


@bot.message_handler(commands=['meme'])
def send_random_meme(message):
    meme_path = joke_bot.get_random_meme()
    send_meme_with_buttons(message.chat.id, meme_path, 'random', message.from_user.id)


@bot.message_handler(commands=['jokeschool'])
def send_school_joke(message):
    send_category_joke(message, 'школа')


@bot.message_handler(commands=['jokework'])
def send_work_joke(message):
    send_category_joke(message, 'работа')


@bot.message_handler(commands=['jokefamily'])
def send_family_joke(message):
    send_category_joke(message, 'семья')


@bot.message_handler(commands=['jokedark'])
def send_dark_joke(message):
    send_category_joke(message, 'черный_юмор')


@bot.message_handler(commands=['jokefriends'])
def send_friends_joke(message):
    send_category_joke(message, 'про_дружбу')


@bot.message_handler(commands=['jokestudents'])
def send_students_joke(message):
    send_category_joke(message, 'студенты')


@bot.message_handler(commands=['memeschool'])
def send_school_meme(message):
    send_category_meme(message, 'школа')


@bot.message_handler(commands=['memework'])
def send_work_meme(message):
    send_category_meme(message, 'работа')


@bot.message_handler(commands=['memefamily'])
def send_family_meme(message):
    send_category_meme(message, 'семья')


@bot.message_handler(commands=['memedark'])
def send_dark_meme(message):
    send_category_meme(message, 'черный_юмор')


@bot.message_handler(commands=['memefriends'])
def send_friends_meme(message):
    send_category_meme(message, 'про_дружбу')


@bot.message_handler(commands=['memestudents'])
def send_students_meme(message):
    send_category_meme(message, 'студенты')


def send_category_joke(message, category):
    joke = joke_bot.get_random_joke(category)
    send_joke_with_buttons(message.chat.id, joke, category, message.from_user.id)


def send_category_meme(message, category):
    meme_path = joke_bot.get_random_meme(category)
    send_meme_with_buttons(message.chat.id, meme_path, category, message.from_user.id)


def send_joke_with_buttons(chat_id, joke, category, user_id=None):
    rating = joke_bot.get_rating(joke)
    is_favorite = joke_bot.is_in_favorites(chat_id, joke) if chat_id else False

    user_rating = joke_bot.get_user_rating(chat_id, joke) if user_id else 0

    markup = types.InlineKeyboardMarkup(row_width=4)

    if category != 'random':
        btn_more = types.InlineKeyboardButton(
            f"Ещё {get_emoji(category)}",
            callback_data=f"more_joke_{category}"
        )
        markup.add(btn_more)

    like_icon = "✅👍" if user_rating == 1 else "👍"
    dislike_icon = "✅👎" if user_rating == -1 else "👎"

    btn_like = types.InlineKeyboardButton(f"{like_icon} {rating['likes']}", callback_data=f"like_{hash(joke)}")
    btn_dislike = types.InlineKeyboardButton(f"{dislike_icon} {rating['dislikes']}",
                                             callback_data=f"dislike_{hash(joke)}")

    fav_icon = "❌" if is_favorite else "⭐"
    btn_fav = types.InlineKeyboardButton(fav_icon, callback_data=f"fav_joke_{hash(joke)}_{category}")

    btn_next = types.InlineKeyboardButton("🎭 Следующая", callback_data="next_joke")

    markup.add(btn_like, btn_dislike, btn_fav, btn_next)

    if category != 'random':
        text = f"*{get_category_name(category)}*\n\n{joke}"
    else:
        text = joke

    bot.send_message(chat_id, text, parse_mode='Markdown' if category != 'random' else None, reply_markup=markup)


def send_meme_with_buttons(chat_id, meme_path, category, user_id=None):
    if not meme_path:
        bot.send_message(chat_id, "Мемы пока не загружены")
        return

    rating = joke_bot.get_rating(meme_path)
    is_favorite = joke_bot.is_in_favorites(chat_id, meme_path) if chat_id else False

    user_rating = joke_bot.get_user_rating(chat_id, meme_path) if user_id else 0

    markup = types.InlineKeyboardMarkup(row_width=4)

    if category != 'random':
        btn_more = types.InlineKeyboardButton(
            f"Ещё {get_emoji(category)}",
            callback_data=f"more_meme_{category}"
        )
        markup.add(btn_more)

    like_icon = "✅👍" if user_rating == 1 else "👍"
    dislike_icon = "✅👎" if user_rating == -1 else "👎"

    btn_like = types.InlineKeyboardButton(f"{like_icon} {rating['likes']}", callback_data=f"like_{hash(meme_path)}")
    btn_dislike = types.InlineKeyboardButton(f"{dislike_icon} {rating['dislikes']}",
                                             callback_data=f"dislike_{hash(meme_path)}")

    fav_icon = "❌" if is_favorite else "⭐"
    btn_fav = types.InlineKeyboardButton(fav_icon, callback_data=f"fav_meme_{hash(meme_path)}_{category}")

    btn_next = types.InlineKeyboardButton("🖼️ Следующий", callback_data="next_meme")

    markup.add(btn_like, btn_dislike, btn_fav, btn_next)

    try:
        if os.path.exists(meme_path):
            with open(meme_path, 'rb') as photo:
                if category != 'random':
                    caption = f"*{get_category_name(category)} мем*"
                else:
                    caption = "*Мем*"

                bot.send_photo(
                    chat_id,
                    photo,
                    caption=caption,
                    parse_mode='Markdown',
                    reply_markup=markup
                )
        else:
            bot.send_message(
                chat_id,
                f"*{get_category_name(category)} мем*\n\n(Файл не найден)",
                parse_mode='Markdown',
                reply_markup=markup
            )
    except Exception as e:
        print(f"Ошибка отправки мема: {e}")
        bot.send_message(
            chat_id,
            f"*{get_category_name(category)} мем*\n\nОшибка загрузки картинки",
            parse_mode='Markdown',
            reply_markup=markup
        )


@bot.message_handler(commands=['favorites'])
def show_favorites(message):
    favorites = joke_bot.get_favorites(message.chat.id)

    if not favorites:
        bot.send_message(message.chat.id, "⭐ Избранное пусто")
        return

    text = "⭐ *Избранное:*\n\n"
    for i, (content, content_type, category) in enumerate(favorites, 1):
        type_emoji = "🎭" if content_type == 'joke' else "🖼️"
        # Для мемов показываем имя файла, для шуток - текст
        if content_type == 'meme':
            short_content = os.path.basename(content)[:50]
        else:
            short_content = content[:50] + "..." if len(content) > 50 else content
        text += f"{i}. {type_emoji} {short_content}\n"

    markup = types.InlineKeyboardMarkup(row_width=2)
    markup.add(
        types.InlineKeyboardButton("🗑️ Удалить все", callback_data="clear_favorites"),
        types.InlineKeyboardButton("📋 Список для удаления", callback_data="show_delete_list")
    )

    bot.send_message(message.chat.id, text, parse_mode='Markdown', reply_markup=markup)


@bot.message_handler(commands=['top'])
def show_top(message):
    cursor = joke_bot.conn.cursor()
    cursor.execute(
        "SELECT content, likes FROM ratings WHERE likes > 0 ORDER BY likes DESC LIMIT 10"
    )
    top = cursor.fetchall()

    if not top:
        bot.send_message(message.chat.id, "Пока нет оценок")
        return

    text = "🏆 *Топ 10:*\n\n"
    for i, (content, likes) in enumerate(top, 1):
        # Для мемов показываем имя файла, для шуток - текст
        if content.endswith(('.jpg', '.jpeg', '.png', '.gif')):
            short_content = os.path.basename(content)[:40] + "..."
        else:
            short_content = content[:40] + "..." if len(content) > 40 else content
        text += f"{i}. {short_content}\n   👍 {likes}\n\n"

    bot.send_message(message.chat.id, text, parse_mode='Markdown')


@bot.callback_query_handler(func=lambda call: True)
def handle_callback(call):
    user_id = call.message.chat.id
    data = call.data

    try:
        if data == "back_to_main":
            welcome_text = """
🎭 *Бот-шутник с мемами* 🎭

*Основные команды:*
/joke - случайная шутка
/meme - случайный мем
/favorites - избранное
/top - топ по рейтингу

*Шутки по категориям:*
/jokeschool - школа
/jokework - работа
/jokefamily - семья
/jokedark - черный юмор
/jokefriends - дружба
/jokestudents - студенты

*Мемы по категориям:*
/memeschool - школа
/memework - работа
/memefamily - семья
/memedark - черный юмор
/memefriends - дружба
/memestudents - студенты
"""

            markup = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
            btn1 = types.KeyboardButton('🎭 Шутка')
            btn2 = types.KeyboardButton('🖼️ Мем')
            btn3 = types.KeyboardButton('⭐ Избранное')
            btn4 = types.KeyboardButton('📊 Топ')
            markup.add(btn1, btn2, btn3, btn4)

            bot.edit_message_text(
                welcome_text,
                user_id,
                call.message.message_id,
                parse_mode='Markdown',
                reply_markup=None
            )

            bot.send_message(user_id, welcome_text, parse_mode='Markdown', reply_markup=markup)
            bot.answer_callback_query(call.id)
            return

        elif data.startswith('like_'):
            joke_hash = int(data.split('_')[1])
            # Получаем контент из caption или текста сообщения
            if call.message.photo:
                content = call.message.caption
                # Убираем заголовок категории если есть
                if content and "\n\n" in content:
                    content = content.split("\n\n")[0]
            else:
                content = extract_content(call.message)

            result = joke_bot.rate_content(user_id, content, is_like=True)

            if result == "removed":
                bot.answer_callback_query(call.id, "👍 Лайк убран")
            elif result == "changed":
                bot.answer_callback_query(call.id, "👍 Лайк поставлен, дизлайк убран")
            else:
                bot.answer_callback_query(call.id, "👍 Лайк поставлен")

            update_rating_buttons(call.message, content, user_id)

        elif data.startswith('dislike_'):
            joke_hash = int(data.split('_')[1])
            if call.message.photo:
                content = call.message.caption
                if content and "\n\n" in content:
                    content = content.split("\n\n")[0]
            else:
                content = extract_content(call.message)

            result = joke_bot.rate_content(user_id, content, is_like=False)

            if result == "removed":
                bot.answer_callback_query(call.id, "👎 Дизлайк убран")
            elif result == "changed":
                bot.answer_callback_query(call.id, "👎 Дизлайк поставлен, лайк убран")
            else:
                bot.answer_callback_query(call.id, "👎 Дизлайк поставлен")

            update_rating_buttons(call.message, content, user_id)

        elif data.startswith('fav_'):
            parts = data.split('_')
            content_type = parts[1]
            joke_hash = int(parts[2])
            category = parts[3] if len(parts) > 3 else ""

            if call.message.photo:
                content = call.message.caption
                if content and "\n\n" in content:
                    content = content.split("\n\n")[0]
            else:
                content = extract_content(call.message)

            if joke_bot.is_in_favorites(user_id, content):
                joke_bot.remove_from_favorites(user_id, content)
                bot.answer_callback_query(call.id, "❌ Удалено из избранного")
                update_favorite_button(call.message, content, False)
            else:
                joke_bot.add_to_favorites(user_id, content, content_type, category)
                bot.answer_callback_query(call.id, "⭐ Добавлено в избранное")
                update_favorite_button(call.message, content, True)

        elif data.startswith('more_joke_'):
            category = data.split('_', 2)[2]
            joke = joke_bot.get_random_joke(category)

            rating = joke_bot.get_rating(joke)
            is_favorite = joke_bot.is_in_favorites(user_id, joke)
            user_rating = joke_bot.get_user_rating(user_id, joke)

            markup = types.InlineKeyboardMarkup(row_width=4)
            btn_more = types.InlineKeyboardButton(
                f"Ещё {get_emoji(category)}",
                callback_data=f"more_joke_{category}"
            )
            markup.add(btn_more)

            like_icon = "✅👍" if user_rating == 1 else "👍"
            dislike_icon = "✅👎" if user_rating == -1 else "👎"

            btn_like = types.InlineKeyboardButton(f"{like_icon} {rating['likes']}", callback_data=f"like_{hash(joke)}")
            btn_dislike = types.InlineKeyboardButton(f"{dislike_icon} {rating['dislikes']}",
                                                     callback_data=f"dislike_{hash(joke)}")
            fav_icon = "❌" if is_favorite else "⭐"
            btn_fav = types.InlineKeyboardButton(fav_icon, callback_data=f"fav_joke_{hash(joke)}_{category}")
            btn_next = types.InlineKeyboardButton("🎭 Следующая", callback_data="next_joke")

            markup.add(btn_like, btn_dislike, btn_fav, btn_next)

            text = f"*{get_category_name(category)}*\n\n{joke}"
            bot.edit_message_text(
                text,
                user_id,
                call.message.message_id,
                parse_mode='Markdown',
                reply_markup=markup
            )

        elif data.startswith('more_meme_'):
            category = data.split('_', 2)[2]
            meme_path = joke_bot.get_random_meme(category)

            if not meme_path:
                bot.answer_callback_query(call.id, "Нет мемов в этой категории")
                return

            # Удаляем старое сообщение с мемом
            bot.delete_message(user_id, call.message.message_id)

            # Отправляем новый мем
            rating = joke_bot.get_rating(meme_path)
            is_favorite = joke_bot.is_in_favorites(user_id, meme_path)
            user_rating = joke_bot.get_user_rating(user_id, meme_path)

            markup = types.InlineKeyboardMarkup(row_width=4)
            btn_more = types.InlineKeyboardButton(
                f"Ещё {get_emoji(category)}",
                callback_data=f"more_meme_{category}"
            )
            markup.add(btn_more)

            like_icon = "✅👍" if user_rating == 1 else "👍"
            dislike_icon = "✅👎" if user_rating == -1 else "👎"

            btn_like = types.InlineKeyboardButton(f"{like_icon} {rating['likes']}",
                                                  callback_data=f"like_{hash(meme_path)}")
            btn_dislike = types.InlineKeyboardButton(f"{dislike_icon} {rating['dislikes']}",
                                                     callback_data=f"dislike_{hash(meme_path)}")
            fav_icon = "❌" if is_favorite else "⭐"
            btn_fav = types.InlineKeyboardButton(fav_icon, callback_data=f"fav_meme_{hash(meme_path)}_{category}")
            btn_next = types.InlineKeyboardButton("🖼️ Следующий", callback_data="next_meme")

            markup.add(btn_like, btn_dislike, btn_fav, btn_next)

            try:
                if os.path.exists(meme_path):
                    with open(meme_path, 'rb') as photo:
                        caption = f"*{get_category_name(category)} мем*"
                        bot.send_photo(
                            user_id,
                            photo,
                            caption=caption,
                            parse_mode='Markdown',
                            reply_markup=markup
                        )
                else:
                    bot.send_message(
                        user_id,
                        f"*{get_category_name(category)} мем*\n\n(Файл не найден)",
                        parse_mode='Markdown',
                        reply_markup=markup
                    )
            except Exception as e:
                print(f"Ошибка отправки мема: {e}")
                bot.send_message(
                    user_id,
                    f"*{get_category_name(category)} мем*\n\nОшибка загрузки картинки",
                    parse_mode='Markdown',
                    reply_markup=markup
                )

        elif data == "next_joke":
            joke = joke_bot.get_random_joke()
            send_joke_with_buttons(user_id, joke, 'random', user_id)

        elif data == "next_meme":
            meme_path = joke_bot.get_random_meme()
            send_meme_with_buttons(user_id, meme_path, 'random', user_id)

        elif data == "clear_favorites":
            count = joke_bot.clear_favorites(user_id)
            bot.answer_callback_query(call.id, f"🗑️ Удалено {count} шуток/мемов")
            bot.delete_message(user_id, call.message.message_id)
            show_favorites(call.message)

        elif data == "show_delete_list":
            favorites = joke_bot.get_favorites(user_id)
            if not favorites:
                bot.answer_callback_query(call.id, "Избранное пусто")
                return

            show_favorites_for_deletion(user_id, favorites, 0)

        elif data.startswith('del_'):
            parts = data.split('_')
            content_index = int(parts[1])
            page = int(parts[2]) if len(parts) > 2 else 0

            favorites = joke_bot.get_favorites(user_id)
            if 0 <= content_index < len(favorites):
                content, content_type, category = favorites[content_index]
                joke_bot.remove_from_favorites(user_id, content)
                bot.answer_callback_query(call.id, "🗑️ Удалено из избранного")

                favorites = joke_bot.get_favorites(user_id)
                if favorites:
                    show_favorites_for_deletion(user_id, favorites, page)
                else:
                    bot.edit_message_text(
                        "⭐ Избранное пусто",
                        user_id,
                        call.message.message_id
                    )

        elif data.startswith('page_'):
            page = int(data.split('_')[1])
            favorites = joke_bot.get_favorites(user_id)
            show_favorites_for_deletion(user_id, favorites, page)

    except Exception as e:
        print(f"Ошибка: {e}")
        bot.answer_callback_query(call.id, "Ошибка")


def show_favorites_for_deletion(user_id, favorites, page=0):
    items_per_page = 10
    start_idx = page * items_per_page
    end_idx = start_idx + items_per_page
    page_favorites = favorites[start_idx:end_idx]

    if not page_favorites:
        bot.send_message(user_id, "Избранное пусто")
        return

    text = f"🗑️ *Выберите для удаления (стр. {page + 1}):*\n\n"
    for i, (content, content_type, category) in enumerate(page_favorites, start_idx):
        type_emoji = "🎭" if content_type == 'joke' else "🖼️"
        if content_type == 'meme':
            short_content = os.path.basename(content)[:40]
        else:
            short_content = content[:40] + "..." if len(content) > 40 else content
        text += f"{i + 1}. {type_emoji} {short_content}\n"

    markup = types.InlineKeyboardMarkup(row_width=5)

    for i, (content, content_type, category) in enumerate(page_favorites, start_idx):
        btn = types.InlineKeyboardButton(
            f"❌ {i + 1}",
            callback_data=f"del_{i}_{page}"
        )
        markup.add(btn)

    nav_buttons = []
    if page > 0:
        nav_buttons.append(types.InlineKeyboardButton("⬅️ Назад", callback_data=f"page_{page - 1}"))

    if end_idx < len(favorites):
        nav_buttons.append(types.InlineKeyboardButton("Вперед ➡️", callback_data=f"page_{page + 1}"))

    if nav_buttons:
        markup.add(*nav_buttons)

    markup.add(types.InlineKeyboardButton("🏠 Главная", callback_data="back_to_main"))

    try:
        bot.send_message(user_id, text, parse_mode='Markdown', reply_markup=markup)
    except:
        pass


def update_rating_buttons(message, content, user_id):
    rating = joke_bot.get_rating(content)
    user_rating = joke_bot.get_user_rating(user_id, content)

    if message.reply_markup:
        markup = message.reply_markup
        new_markup = types.InlineKeyboardMarkup()

        for row in markup.keyboard:
            new_row = []
            for btn in row:
                if btn.callback_data.startswith('like_'):
                    like_icon = "✅👍" if user_rating == 1 else "👍"
                    new_btn = types.InlineKeyboardButton(
                        f"{like_icon} {rating['likes']}",
                        callback_data=btn.callback_data
                    )
                    new_row.append(new_btn)
                elif btn.callback_data.startswith('dislike_'):
                    dislike_icon = "✅👎" if user_rating == -1 else "👎"
                    new_btn = types.InlineKeyboardButton(
                        f"{dislike_icon} {rating['dislikes']}",
                        callback_data=btn.callback_data
                    )
                    new_row.append(new_btn)
                else:
                    new_row.append(btn)
            new_markup.add(*new_row)

        bot.edit_message_reply_markup(
            message.chat.id,
            message.message_id,
            reply_markup=new_markup
        )


def update_favorite_button(message, content, is_favorite):
    if message.reply_markup:
        markup = message.reply_markup
        new_markup = types.InlineKeyboardMarkup()

        for row in markup.keyboard:
            new_row = []
            for btn in row:
                if btn.callback_data.startswith('fav_'):
                    fav_icon = "❌" if is_favorite else "⭐"
                    new_btn = types.InlineKeyboardButton(
                        fav_icon,
                        callback_data=btn.callback_data
                    )
                    new_row.append(new_btn)
                else:
                    new_row.append(btn)
            new_markup.add(*new_row)

        bot.edit_message_reply_markup(
            message.chat.id,
            message.message_id,
            reply_markup=new_markup
        )


def extract_content(message):
    text = message.text
    if "\n\n" in text:
        return text.split("\n\n", 1)[1]
    return text


@bot.message_handler(func=lambda message: True)
def handle_all_messages(message):
    if message.text == '🎭 Шутка':
        send_random_joke(message)
    elif message.text == '🖼️ Мем':
        send_random_meme(message)
    elif message.text == '⭐ Избранное':
        show_favorites(message)
    elif message.text == '📊 Топ':
        show_top(message)


def get_emoji(category):
    emojis = {
        'школа': '🏫',
        'работа': '💼',
        'семья': '👨‍👩‍👧‍👦',
        'черный_юмор': '⚫',
        'про_дружбу': '🫂',
        'студенты': '🎓'
    }
    return emojis.get(category, '🎭')


def get_category_name(category):
    names = {
        'школа': '🏫 Школа',
        'работа': '💼 Работа',
        'семья': '👨‍👩‍👧‍👦 Семья',
        'черный_юмор': '⚫ Чёрный юмор',
        'про_дружбу': '🫂 Про дружбу',
        'студенты': '🎓 Студенты'
    }
    return names.get(category, '🎭 Случайная')


if __name__ == "__main__":
    print("Бот запущен...")
    bot.polling(none_stop=True)