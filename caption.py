import json
import os
import requests
from pathlib import Path

from city_config import load_city_config

CONFIG_PATH = "config.json"


def load_config():
    defaults = {
        "isAI": False,
        "aiModel": "gpt-5.6-luna",
        "bilingual": True,
        "timezone": "Asia/Taipei",
    }
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            defaults.update(json.load(f))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"Config fallback: {exc}")
    return defaults


def theme(w):
    """Choose artwork from the actual forecast condition code.

    Rain probability stays informational and must not force rainy artwork.
    WMO 0-1 = clear/mainly clear, 2-3/45/48 = cloudy/fog,
    and precipitation codes 51+ use rainy artwork.
    """
    code=int(w["code"])
    if code >= 51:
        return "rainy"
    if code in (0, 1):
        return "sunny"
    return "cloudy"


def temperature_label(w):
    """Secondary temperature label based on the day's forecast high."""
    if w["high"] >= 32:
        return "Hot"
    if w["high"] <= 18:
        return "Cold"
    return ""


LINES = {
    "sunny": ("sunny", "晴朗"),
    "rainy": ("rainy with showers", "有雨，可能有陣雨"),
    "cloudy": ("cloudy", "多雲"),
}


def _tags(city, extras=""):
    base=" ".join(city.get("hashtags",[]))
    return (base + extras).strip()


HUMOR_LINES = {
    "taipei": {
        "morning": {
            "sunny": [
                [
                    "太陽今天有打卡。我也有，只是打完就想躺回去。",
                    "The sun clocked in. So did I. My next meeting is with a cushion."
                ],
                [
                    "今日行程：你忙你的，我負責把窗邊那格陽光躺滿。",
                    "You handle your schedule. I'll handle occupying the entire sunny patch."
                ],
                [
                    "陽光到貨，貓肚準備簽收。你出門記得防曬，別跟我比誰比較會曬。",
                    "Sunshine delivery! My belly is ready to sign for it. Sunscreen for you, a window seat for me."
                ]
            ],
            "cloudy": [
                [
                    "雲很多，待辦也很多。建議先喝口水，別急著跟天空一起皺眉。",
                    "Plenty of clouds, plenty of tasks. Have some water before joining the sky in looking serious."
                ],
                [
                    "天空開了柔焦，我的起床速度也順便調成慢動作。",
                    "The sky has switched to soft focus. I've switched to slow-motion mornings."
                ],
                [
                    "太陽暫時躲起來。別催，我躲棉被時也不喜歡被催。",
                    "The sun is keeping a low profile. As a duvet enthusiast, I respect that."
                ]
            ],
            "rainy": [
                [
                    "雨天出門三件事：帶傘、看路、別踩水坑。第三件主要是我本人很介意。",
                    "Rainy-day checklist: umbrella, careful steps, no puddles. My paws are very particular about that last one."
                ],
                [
                    "傘是你的隨身屋頂。我有毛，但這不代表我想試用淋浴功能。",
                    "Your umbrella is a portable roof. I have fur, but that doesn't mean I ordered a shower."
                ],
                [
                    "今天鞋子不想游泳，貓掌也不想。帶把傘，我在乾的地方精神支持你。",
                    "Your shoes didn't sign up for swimming. Neither did my paws. Bring an umbrella; I'll cheer from somewhere dry."
                ]
            ]
        },
        "evening": {
            "sunny": [
                [
                    "晚間預報偏晴，適合把步調放慢。我的步調已經慢到沙發認不出我有移動。",
                    "A clear evening calls for a slower pace. Mine is so slow the sofa hasn't detected movement."
                ],
                [
                    "今天辛苦了，晚間天空偏晴。你可以收工，我還有一場很重要的晚飯要出席。",
                    "You've earned a break under this clear evening sky. I still have a very important dinner appointment."
                ],
                [
                    "今晚偏晴，回家路上慢慢走。我的散步路線是飯碗到沙發，導航不用開。",
                    "A clear evening for taking your time on the way home. My route is bowl to sofa. No navigation required."
                ]
            ],
            "cloudy": [
                [
                    "今晚天空蓋雲被。你也可以找條毯子，但先確認下面沒有一隻已經下班的貓。",
                    "The sky has a cloud blanket tonight. Get yourself a real one, after checking for an off-duty cat underneath."
                ],
                [
                    "雲還在值班，我準備交班給沙發。你也別把所有待辦帶進被窩。",
                    "The clouds are still on duty. I'm handing over to the sofa. Try leaving your to-do list outside the duvet."
                ],
                [
                    "晚間多雲，天空今晚走低調路線。我也低調，只是在飯碗空了的時候例外。",
                    "A cloudy evening: the sky is keeping things low-key. So am I, unless the food bowl is empty."
                ]
            ],
            "rainy": [
                [
                    "今晚有雨，回家記得帶傘。至於我，已經把沙發列為防水避難所。",
                    "Rain this evening: take an umbrella home. I've designated the sofa as my dry retreat."
                ],
                [
                    "雨天回家先擦乾，再躺平。別問順序，沙發跟我都很在意。",
                    "Home in the rain? Dry off, then flop. The sofa and I are very invested in that order."
                ],
                [
                    "今晚的雨聲留給窗外，疲累留在門口。雨傘也留門口，別甩到我。",
                    "Leave the rain outside and your workday at the door. The wet umbrella too, preferably away from me."
                ]
            ]
        }
    },
    "melbourne": {
        "morning": {
            "sunny": [
                [
                    "Window-seat weather. I have no ticket, but I do have excellent squatters' rights.",
                    ""
                ],
                [
                    "Sunshine on the forecast, absolutely no ambition on the cat. A balanced start.",
                    ""
                ],
                [
                    "Your morning commute has stops. Mine has one: the sunny patch by the window.",
                    ""
                ]
            ],
            "cloudy": [
                [
                    "The sky is wearing grey. Very Melbourne. I've dressed for the occasion in my usual fur.",
                    ""
                ],
                [
                    "Clouds overhead, coffee on your mind, breakfast on mine. We all have priorities.",
                    ""
                ],
                [
                    "The sun is working behind the scenes. I'm working from the cushions. Flexible arrangements all round.",
                    ""
                ]
            ],
            "rainy": [
                [
                    "Take a brolly. Your shoes aren't boats, and my paws have a strict no-puddles policy.",
                    ""
                ],
                [
                    "Rain on the forecast. My outdoor ambitions have been redirected to an indoor nap.",
                    ""
                ],
                [
                    "Melbourne has booked a rinse cycle. Bring a brolly; your outfit didn't volunteer.",
                    ""
                ]
            ]
        },
        "evening": {
            "sunny": [
                [
                    "A clear evening and a full calendar: dinner, sofa, stare at nothing. Fully booked.",
                    ""
                ],
                [
                    "Clear skies tonight. Take the scenic route home; I'll take the extremely scenic route to my bowl.",
                    ""
                ],
                [
                    "You can clock off. Under this clear evening sky, my night shift starts with dinner and ends with more dinner negotiations.",
                    ""
                ]
            ],
            "cloudy": [
                [
                    "The sky's got a cloud blanket. I'll take the one on your sofa. Ownership is a flexible concept.",
                    ""
                ],
                [
                    "Cloudy tonight. Excellent atmosphere for doing very little with tremendous confidence.",
                    ""
                ],
                [
                    "The clouds are staying late. You don't have to. Your sofa and its resident cat await.",
                    ""
                ]
            ],
            "rainy": [
                [
                    "Rain tonight. Bring a brolly, dry your shoes, and please don't shake the umbrella near management. I'm management.",
                    ""
                ],
                [
                    "Tonight's rain gets the window seat. I get the dry seat. A fair arrangement.",
                    ""
                ],
                [
                    "A wet evening outside, a very serious nap inside. Bring a brolly; I'll handle sofa security.",
                    ""
                ]
            ]
        }
    }
}

WEEKDAY_LINES = {
    "taipei": {
        "morning": [
            ["本貓今天有打卡，只是打完就想躺回去。週一先求生存，不求完美。", "This cat clocked in, then wanted to lie down again. Monday is for survival, not perfection."],
            ["週二沒有週一那麼可怕，但離週五也沒有你想像中那麼近。", "Tuesday is less scary than Monday, but Friday is not as close as you think."],
            ["撐過今天就過一半了。連本貓都已經連續上班三天。", "Halfway day. Even this cat has clocked in three days in a row."],
            ["週末已經出現在雷達邊緣。衣服穿對、雨傘帶對，剩下的人生問題本貓不負責。", "The weekend is on the radar. Dress right, pack smart; the rest is above my pay grade."],
            ["星期五到了。本貓今天播天氣的速度都比較快，靈魂已經先進入週末模式。", "Friday has arrived. Even this forecast feels faster; my soul is already on weekend mode."],
            ["今天唯一合理的早起理由：早餐、旅行，或被貓踩醒。睡到自然醒也是一種安排。", "Valid reasons to wake early on Saturday: breakfast, travel, or a cat. Sleeping in is also a plan."],
            ["今天請慢慢來。因為明天的事情，本貓決定明天再想。", "Take Sunday slowly. Tomorrow's problems have been officially postponed until tomorrow."]
        ],
        "evening": [
            ["恭喜，今天最困難的任務已完成：活過星期一。回家、吃飯、洗澡、躺平。", "Monday survived. Go home, eat, shower, flop. Tomorrow belongs to tomorrow's cat."],
            ["本貓已完成今日第二次氣象勤務，現在準備進入沙發值勤模式。你也可以下班了。", "Second weather shift complete. I'm transferring to sofa duty. You may clock off too."],
            ["這個星期已經走完一半。如果你現在很累，非常合理。剩下的一半明天再處理。", "Half the week is done. If you're tired, that's reasonable. The other half can wait until tomorrow."],
            ["本貓精密計算：再睡一次，醒來就是星期五。請保存體力。", "Precise cat maths: one more sleep and it's Friday. Conserve your energy."],
            ["星期五晚間模式啟動。工作訊息：不接受。週末正式開始。", "Friday night mode: on. Work messages: declined. The weekend is officially open."],
            ["沒有鬧鐘，沒有 Monday meeting，沒有理由太早睡。這就是本貓理解的自由。", "No alarm, no Monday meeting, no reason to rush. This is my definition of freedom."],
            ["如果你突然想起明天是星期一，請不要驚慌。先睡好，明早本貓會先去上班。", "If you suddenly remember tomorrow is Monday, don't panic. Sleep first; I'll clock in before you."]
        ]
    },
    "melbourne": {
        "morning": [
            ["Monday loading: coffee first, weather second, existential questions after lunch.", ""],
            ["Good news: it's not Monday. Bad news: it's somehow only Tuesday.", ""],
            ["Happy halfway day. We've made it through half the week; even this cat is impressed.", ""],
            ["Thursday detected. Weekend proximity: increasing. Motivation: questionable. Dress in layers—because Melbourne.", ""],
            ["Friday has arrived. Today's forecast includes a strong chance of mentally checking out after 3 PM.", ""],
            ["Saturday priorities: coffee, brunch, perhaps another coffee. Take your time.", ""],
            ["Sunday schedule: do less, eat something nice, pretend Monday doesn't exist. Excellent plan.", ""]
        ],
        "evening": [
            ["Monday survived. Go home, eat something, become horizontal. You've earned it.", ""],
            ["Tuesday weather shift complete: humans informed, couch calling. Good night, Melbourne.", ""],
            ["Wednesday done. Three days survived, two workdays remaining. Cat mathematics never lies.", ""],
            ["Important Thursday announcement: when you wake up, it's Friday. Rest accordingly.", ""],
            ["Friday night: work emails absolutely not. This cat now accepts payment exclusively in snacks.", ""],
            ["Saturday night: stay out late, stay home early, order dessert. There are no wrong answers.", ""],
            ["Yes, tomorrow is Monday. No, we don't need to discuss it yet. I'll clock in again at 7 AM.", ""]
        ]
    }
}


# Weekday and forecast hooks are separate from the longer cat commentary.
OPENING_WEEKDAYS = {
    "morning": [
        ("星期一，靈魂還在棉被裡。", "Monday: my soul is still under the duvet."),
        ("星期二，本貓開機速度依然很慢。", "Tuesday: this cat is still booting up."),
        ("星期三，先看天氣，再撐過半週。", "Wednesday: forecast first, halfway through the week next."),
        ("星期四，貓耳已經收到週末的訊號。", "Thursday: my ears have picked up a weekend signal."),
        ("星期五，貓貓的週末模式正在載入。", "Friday: weekend mode is loading."),
        ("星期六，出門玩之前先問貓。", "Saturday: check with the cat before heading out."),
        ("星期日，今天的行程可以慢慢決定。", "Sunday: there's time to decide today's plans."),
    ],
    "evening": [
        ("星期一晚班，辛苦了，貓貓陪你收尾。", "Monday evening: a long day deserves some cat company."),
        ("星期二晚班，本貓準備把工作交給沙發。", "Tuesday evening: I'm handing my duties over to the sofa."),
        ("星期三晚班，半週的疲累先放下。", "Wednesday evening: put down that half-week of worries."),
        ("星期四晚班，再睡一次就到星期五。", "Thursday evening: one more sleep until Friday."),
        ("星期五晚班，貓貓準備收工，飯碗準備開工。", "Friday evening: the cat clocks off, the food bowl clocks on."),
        ("星期六晚班，續攤或回家，先看這份喵報。", "Saturday evening: heading out or heading home? Check the pawcast."),
        ("星期日晚班，明天的待辦先別搬進被窩。", "Sunday evening: leave tomorrow's to-do list outside the duvet."),
    ],
}
OPENING_WEATHER = {
    "morning": {
        "sunny": ("預報偏晴，窗邊好位置本貓先預約。", "Sunshine in the forecast; I've reserved the window seat."),
        "cloudy": ("預報多雲，天空和本貓一起走低調路線。", "Clouds in the forecast; the sky and I are keeping things low-key."),
        "rainy": ("預報有雨，傘要帶，鞋子沒有報名游泳。", "Rain in the forecast: pack a brolly. Your shoes didn't sign up for swimming."),
    },
    "evening": {
        "sunny": ("晚間預報偏晴，我的下一站是飯碗。", "A clear evening forecast; my next stop is the food bowl."),
        "cloudy": ("晚間預報多雲，天空蓋雲被，本貓找棉被。", "A cloudy evening forecast: a blanket for the sky, a duvet for me."),
        "rainy": ("晚間預報有雨，回家帶傘，貓貓在乾的地方等你。", "Rain in the evening forecast: bring a brolly. I'll wait somewhere dry."),
    },
}


ENCOURAGEMENT_LINES = {
    "morning": [
        ("今天不用一口氣解決所有事，先完成眼前的一小步就很棒。", "You don't have to solve everything today. One small step counts."),
        ("進度慢一點也沒關係，貓走路不趕，還不是很有氣勢。", "A slower pace still moves you forward. Cats know that."),
        ("走到星期三已經很不簡單，今天也給自己一點信心。", "You've made it to Wednesday. Give yourself some credit."),
        ("不用等到萬事俱備才開始，先踏出一步就有新風景。", "You don't need perfect conditions to begin. Take the first step."),
        ("這週努力到現在值得拍拍手，剩下的照自己的節奏來。", "You've put in the effort this week. Finish at your own pace."),
        ("今天想探索或休息都可以，選擇適合自己的步調就好。", "Explore or rest today. Your pace is a good pace."),
        ("把力氣留給真正重要的事，休息也是在替明天充電。", "Save energy for what matters. Rest helps tomorrow too."),
    ],
    "evening": [
        ("今天不管完成多少，都值得好好吃飯、安心休息。", "Whatever you finished today, you deserve dinner and rest."),
        ("有些努力不會立刻被看見，但它們仍然算數。", "Not every effort is visible right away, but it still counts."),
        ("走到一週中間了，累了就休息，不用跟誰比速度。", "Halfway through the week. Rest when you need to; it's not a race."),
        ("今天已經盡力就很好，明天再繼續也來得及。", "Doing your best today is enough. Tomorrow can wait."),
        ("辛苦一週了，今晚把掌聲留給努力生活的自己。", "You've worked hard this week. Give yourself some credit tonight."),
        ("平凡的一天也值得珍惜，謝謝自己好好走到現在。", "Even an ordinary day matters. Thanks for making it through."),
        ("新的一週還沒開始，今晚先把自己照顧好。", "Next week can wait. Take care of yourself tonight."),
    ],
}


LEGACY_DAILY_JOKES = [
    ("為什麼貓咪不需要行事曆？因為每天都是星期喵。", "Why don't cats need calendars? Every day is Caturday."),
    ("貓咪為什麼不去健身房？因為牠每天都在練躺臥起坐。", "Why don't cats go to the gym? They already practise lie-downs."),
    ("貓咪最擅長哪一科？地理，因為家裡每個紙箱都被牠圈為領土。", "What is a cat's best subject? Geography. Every box is its territory."),
    ("貓咪為什麼不設鬧鐘？因為牠就是全家的鬧鐘。", "Why don't cats set alarms? They are the household alarm."),
    ("貓咪開公司會做什麼？專門提供無限期午休。", "What business would a cat start? Unlimited lunch breaks."),
    ("為什麼貓咪不需要存錢筒？因為牠只存罐頭。", "Why don't cats need piggy banks? They save tins instead."),
    ("貓咪最怕哪種會議？沒有點心的會議。", "What meeting do cats dread most? One without snacks."),
    ("貓咪的理財目標是什麼？每天有足夠的罐頭可以退休。", "What's a cat's financial goal? Enough tins to retire every afternoon."),
    ("為什麼貓咪很適合當主管？牠只要坐著，大家就會自動來服務。", "Why are cats great managers? They sit still and everyone comes to serve them."),
    ("貓咪最喜歡哪種交通工具？紙箱，雖然它從來沒開過。", "What's a cat's favourite transport? A cardboard box that never moves."),
    ("貓咪怎麼做時間管理？把一天分成睡覺前和睡覺後。", "How do cats manage time? Before the nap and after the nap."),
    ("貓咪為什麼不怕週一？因為牠根本沒有週末。", "Why aren't cats afraid of Mondays? They don't have weekends."),
    ("貓咪最喜歡哪種音樂？罐頭打開時的交響樂。", "What's a cat's favourite music? The symphony of a tin opening."),
    ("貓咪的履歷為什麼很短？專長只有一項：讓人類心甘情願加班。", "Why is a cat's CV so short? One skill: making humans work overtime willingly."),
    ("為什麼貓咪不玩躲貓貓？因為牠躲起來以後通常直接睡著。", "Why don't cats finish hide-and-seek? They fall asleep while hiding."),
    ("貓咪最擅長哪種運動？從沙發跳到另一張沙發。", "What's a cat's favourite sport? The sofa-to-sofa jump."),
    ("貓咪的密碼是什麼？喵喵喵。因為牠堅持使用聲紋辨識。", "What's a cat's password? Meow, meow, meow. It insists on voice recognition."),
    ("貓咪為什麼不寫日記？因為每天都寫『今天睡得很好』。", "Why don't cats keep diaries? Every entry would say, 'Slept well today.'"),
    ("貓咪的夢想工作是什麼？床墊試睡員，而且拒絕輪班。", "What's a cat's dream job? Mattress tester, with no rotating shifts."),
    ("貓咪怎麼看待遠距工作？只要能遠離工作，都很支持。", "How do cats feel about remote work? The further from work, the better."),
    ("貓咪為什麼坐在鍵盤上？因為牠想把所有待辦事項暫停。", "Why do cats sit on keyboards? They're trying to pause everyone's to-do list."),
]


# Versioned launch: preserve already-published captions through Dec 11 morning.
# Keep this pool's order stable; a future replacement needs a new launch boundary.
JOKE_ROTATION_START = "2026-12-11"
with Path(__file__).with_name("daily_jokes.json").open(encoding="utf-8") as joke_file:
    DAILY_JOKES = [tuple(pair) for pair in json.load(joke_file)]


def _daily_joke_lines(w):
    """Advance once per local edition, including across month/year boundaries."""
    from datetime import date
    day = date.fromisoformat(w["date"])
    evening = w.get("period") == "evening"
    slot = (day - date.fromisoformat(JOKE_ROTATION_START)).days * 2 + int(evening) - 1
    if slot < 0:
        offset = len(LEGACY_DAILY_JOKES) // 2 if evening else 0
        zh, en = LEGACY_DAILY_JOKES[(day.toordinal() + offset) % len(LEGACY_DAILY_JOKES)]
    else:
        zh, en = DAILY_JOKES[slot % len(DAILY_JOKES)]
    return f"🐾 Daily cat joke\n{en}", f"😹 每日笑話\n{zh}"


def _joke_allowed(w, event=None):
    from calendar_events import event_for_date
    for entry in (event, event_for_date(w["date"])):
        if not entry:
            continue
        name = f"{entry.get('name_zh', '')} {entry.get('name_en', '')}".lower()
        if any(word in name for word in ("清明", "紀念日", "追思", "悼念", "qingming", "memorial", "remembrance", "commemoration", "anzac")):
            return False
    return w["date"][5:] != "02-28"


def _caption_override(w, city):
    """Date-specific Taipei copy lives in the shared calendar."""
    if city.get("id") != "taipei":
        return {}
    with open("calendar.json", encoding="utf-8") as f:
        calendar = json.load(f)
    period = "evening" if w.get("period") == "evening" else "morning"
    return calendar.get("caption_overrides", {}).get(w["date"], {}).get(period, {})


def _opening_lines(w, city=None):
    """Use the city's forecast date, edition and condition, never runner time."""
    from datetime import date
    period = "evening" if w.get("period") == "evening" else "morning"
    weekday = date.fromisoformat(w["date"]).weekday()
    zh_day, en_day = OPENING_WEEKDAYS[period][weekday]
    override = _caption_override(w, city or load_city_config())
    zh_day = override.get("opening_zh", zh_day)
    en_day = override.get("opening_en", en_day)
    zh_weather, en_weather = OPENING_WEATHER[period][theme(w)]
    lift_zh, lift_en = ENCOURAGEMENT_LINES[period][weekday]
    return f"{lift_en} {en_day} {en_weather} 🐱", f"{lift_zh}{zh_day}{zh_weather} 🐱"


def _voice_lines(w, city):
    """Choose deterministic copy by each city's local forecast date weekday."""
    from datetime import date
    period = "evening" if w.get("period") == "evening" else "morning"
    voice = "taipei" if city.get("id") == "taipei" else "melbourne"
    local_date = date.fromisoformat(w["date"])
    weekday = local_date.weekday()  # Monday=0 ... Sunday=6
    first, second = WEEKDAY_LINES[voice][period][weekday]
    weekday_name = local_date.strftime("%A")
    template_id = f"{voice}-{period}-{weekday_name.lower()}"
    print(f"Caption template: {voice} / {w['date']} / {weekday_name} / {period} / template={template_id}")
    if voice == "taipei":
        # Use the forecast date to rotate weather scenes across weeks.
        # Morning and evening have separate copy pools.
        scenes = HUMOR_LINES["taipei"][period][theme(w)]
        scene_index = (local_date.toordinal() + (1 if period == "evening" else 0)) % len(scenes)
        zh, en = scenes[scene_index]
    else:
        en, zh = first, ""
    override = _caption_override(w, city)
    en = override.get("caption_en", en)
    zh = override.get("caption_zh", zh)
    # Keep useful weather-dependent reminders on top of the weekday personality.
    temp = w.get("temperature", w["high"]) if period == "evening" else w["high"]
    if temp >= 32:
        en += " Drink water and take breaks in the shade. Being fluffy is not a cooling strategy."
        zh += " 記得補水、找陰涼處休息。毛茸茸不是散熱設備。"
    elif temp <= 18:
        en += " Bring a layer. Sadly, my fur coat is not available to borrow."
        zh += " 出門加件衣服。我的毛外套恕不外借。"
    if w["rain"] >= 50 and theme(w) != "rainy":
        en += " The rain chance still calls for an umbrella in your bag. The sky has options."
        zh += " 降雨機率仍偏高，包包放把傘。天空也有備案。"
    return en, zh

def _seasonal_copy(event):
    if not event:
        return "", "", ""
    en_name = event.get("name_en", "")
    zh_name = event.get("name_zh", "")
    en_note = event.get("caption_en") or event.get("note_en", "")
    zh_note = event.get("caption_zh", "")
    en = f"🐾 {en_name}\n{en_note}\n\n" if en_name else ""
    zh = f"🐱 {zh_name}\n{zh_note}\n\n" if zh_name else ""
    tags = []
    for name in (en_name, zh_name):
        safe = "".join(ch for ch in name if ch.isalnum() or ch == "_")
        if safe:
            tags.append("#" + safe)
    if event.get("type") == "solar_term":
        tags.append("#二十四節氣")
    return en, zh, (" " + " ".join(tags)) if tags else ""


ENGAGEMENT_ZH = "你負責出門，我負責看天氣喵 🐾\n追蹤台北天氣貓，每天早晚，用一點天氣提醒和貓式幽默陪你出門、回家。\n如果今天的貓貓讓你笑了一下，或幫你想起要帶傘，按個愛心 ❤️，給幕後用心創作的人一點鼓勵。謝謝你陪貓貓一起上班！"
ENGAGEMENT_EN = "You head out. I’ll handle the pawcast. 🐾\nFollow for morning and evening weather reminders with a little cat humour.\nIf today’s cat made you smile or reminded you to pack a brolly, tap the heart ❤️ to encourage the creator behind the whiskers. Thanks for keeping this cat company!"


def _simple_english_caption(w, city, event=None):
    t = theme(w)
    en_condition, _ = LINES[t]
    date = w["date"].replace("-", "/")
    name = city["display_name"]
    cat = city["cat_name"]
    brand = city.get("brand", f"{name} Meowcast")
    country = city.get("country", "")
    evening = w.get("period") == "evening"
    note, _ = _voice_lines(w, city)
    seasonal, _, extra_tags = _seasonal_copy(event)
    if evening:
        title = f"{date} {brand} | Evening pawcast 🌙"
        weather = (
            f"🌡️ Around 17:00: {w.get('temperature', w['high'])}°C / Tonight’s low {w['low']}°C\n"
            f"🌧️ Highest rain chance this evening: {w['rain']}%\n"
            f"Evening forecast: {en_condition}."
        )
        hello, _ = _opening_lines(w, city)
        closing = "Clock off when you can. The sofa won't sit on itself. 🐾"
        extra_tags += f" #{name}Evening"
    else:
        title = f"{date} {brand} | Morning pawcast ☀️"
        weather = (
            f"🌡️ High {w['high']}°C / Low {w['low']}°C\n"
            f"🌧️ Rain chance: {w['rain']}%\n"
            f"Morning forecast: {en_condition}."
        )
        hello, _ = _opening_lines(w, city)
        closing = "Go easy on yourself. Even cats take a break from taking breaks. 🐾"
    return t, f"{hello}\n\n{title}\n📍 {name}, {country}\n{weather}\n\n{seasonal}🐾 The cat’s verdict\n{note}\n\n{closing}\n\n{ENGAGEMENT_EN}\n\n{_tags(city, extra_tags)}"


def _simple_taipei_caption(w, city, event=None):
    t = theme(w)
    en_condition, zh_condition = LINES[t]
    date = w["date"].replace("-", "/")
    evening = w.get("period") == "evening"
    en_note, zh_note = _voice_lines(w, city)
    seasonal_en, seasonal_zh, extra_tags = _seasonal_copy(event)
    if evening:
        title = f"{date} 台北天氣貓｜晚班喵報 | Taipei Meowcast 🌙"
        temp = w.get("temperature", w["high"])
        weather_zh = (
            f"🌡️ 17:00 約 {temp}°C / 今晚低溫 {w['low']}°C\n"
            f"🌧️ 傍晚至今晚最高降雨機率：{w['rain']}%\n"
            f"晚間預報：{zh_condition}。"
        )
        weather_en = (
            f"🌡️ Around 17:00: {temp}°C / Tonight’s low {w['low']}°C\n"
            f"🌧️ Highest rain chance this evening: {w['rain']}%\n"
            f"Evening forecast: {en_condition}."
        )
        hello_en, hello_zh = _opening_lines(w, city)
        close_zh = "今天辛苦了。能收工就收工，沙發不會自己坐。🐾"
        close_en = "You've done enough for today. The sofa won't sit on itself. 🐾"
        extra_tags += " #TaipeiEvening #台北夜晚"
    else:
        title = f"{date} 台北天氣貓｜早班喵報 | Taipei Meowcast ☀️"
        weather_zh = (
            f"🌡️ 最高 {w['high']}°C / 最低 {w['low']}°C\n"
            f"🌧️ 降雨機率：{w['rain']}%\n"
            f"早間預報：{zh_condition}。"
        )
        weather_en = (
            f"🌡️ High {w['high']}°C / Low {w['low']}°C\n"
            f"🌧️ Rain chance: {w['rain']}%\n"
            f"Morning forecast: {en_condition}."
        )
        hello_en, hello_zh = _opening_lines(w, city)
        close_zh = "今天照自己的步調走。貓都會休息，你也可以。🐾"
        close_en = "Take today at your own pace. Even cats take breaks from taking breaks. 🐾"
    override = _caption_override(w, city)
    close_zh = override.get("closing_zh", close_zh)
    close_en = override.get("closing_en", close_en)
    joke_en, joke_zh = _daily_joke_lines(w) if _joke_allowed(w, event) else ("", "")
    joke_en = f"{joke_en}\n\n" if joke_en else ""
    joke_zh = f"{joke_zh}\n\n" if joke_zh else ""
    engagement_zh = ENGAGEMENT_ZH
    if override:
        engagement_zh = engagement_zh.replace("謝謝你陪貓貓一起上班！", "謝謝你讓貓貓陪你一起過連假！")
    return t, (
        f"{hello_zh}\n\n{title}\n📍 台北，台灣\n{weather_zh}\n\n"
        f"{seasonal_zh}🐱 台北貓的碎念\n{zh_note}\n\n{joke_zh}{close_zh}\n\n{engagement_zh}\n\n"
        f"— English pawcast —\n{hello_en}\n📍 Taipei, Taiwan\n{weather_en}\n\n"
        f"{seasonal_en}🐾 The cat’s verdict\n{en_note}\n\n{joke_en}{close_en}\n\n{ENGAGEMENT_EN}\n\n"
        f"{_tags(city, extra_tags)}"
    )



def _typhoon_taipei_caption(w, city, override):
    """Use dated, reviewed safety copy without implying a live storm observation."""
    period = "晚班" if w.get("period") == "evening" else "早班"
    date = w["date"].replace("-", "/")
    title = f"{date} 台北天氣貓｜{period}防颱特別版"
    if w.get("period") == "evening":
        weather_zh = (
            f"🌡️ 17:00 約 {w.get('temperature', w['high'])}°C / 今晚低溫 {w['low']}°C\n"
            f"🌧️ 傍晚至今晚最高降雨機率：{w['rain']}%"
        )
        weather_en = (
            f"🌡️ Around 17:00: {w.get('temperature', w['high'])}°C / Tonight's low {w['low']}°C\n"
            f"🌧️ Highest rain chance this evening: {w['rain']}%"
        )
    else:
        weather_zh = f"🌡️ 最高 {w['high']}°C / 最低 {w['low']}°C\n🌧️ 降雨機率：{w['rain']}%"
        weather_en = f"🌡️ High {w['high']}°C / Low {w['low']}°C\n🌧️ Rain chance: {w['rain']}%"
    version_zh = (
        f"📌 颱風預報參考：{override['reference_time']}；非即時颱風定位。\n"
        "上述降雨機率是一般天氣預報，不代表颱風侵襲機率或風雨強度。\n"
        f"最新風雨與警戒範圍：{override['source_url']}\n"
        "停班停課：https://www.dgpa.gov.tw/typh/daily/nds.html"
    )
    version_en = (
        f"Typhoon outlook reference: {override['reference_time']}; not a live storm position.\n"
        "The rain chance above is a routine forecast, not a typhoon-impact probability or severity estimate.\n"
        f"Latest warnings and forecasts: {override['source_url']}"
    )
    return theme(w), (
        f"{override['opening_zh']}\n\n{title}\n📍 台北，台灣\n{weather_zh}\n\n"
        f"{override['caption_zh']}\n\n{override['safety_zh']}\n\n{override['closing_zh']}\n\n"
        f"{version_zh}\n\n追蹤台北天氣貓，早晚一起看天氣；按個愛心或分享，把防颱提醒送給需要的喵友。❤️\n\n"
        f"— English pawcast —\n{override['opening_en']}\n📍 Taipei, Taiwan\n{weather_en}\n\n"
        f"{override['caption_en']}\n\n{override['safety_en']}\n\n{override['closing_en']}\n\n"
        f"{version_en}\n\nFollow for morning and evening weather reminders. Tap the heart or share this safety reminder. ❤️\n\n"
        f"{_tags(city, ' #薔琵颱風 #防颱提醒 #喵友平安 #TyphoonChampi')}"
    )


def make_simple_caption(w,event=None,city=None):
    city=city or load_city_config()
    if city.get("language")=="bilingual" and city.get("id")=="taipei":
        override = _caption_override(w, city)
        if override.get("kind") == "typhoon":
            return _typhoon_taipei_caption(w, city, override)
        return _simple_taipei_caption(w,city,event=event)
    return _simple_english_caption(w,city,event=event)


def _extract_response_text(data):
    parts=[]
    for item in data.get("output",[]):
        for content in item.get("content",[]):
            if content.get("type")=="output_text" and content.get("text"):
                parts.append(content["text"])
    return "\n".join(parts).strip()


def make_ai_caption(w,simple_caption,config,city=None):
    city=city or load_city_config()
    api_key=os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured")
    language_instruction=(
        "Use Traditional Chinese first, then English. All Chinese content, including the like-and-follow reminder, must precede the English section."
        if city.get("language")=="bilingual"
        else "Use English only."
    )
    prompt=f"""You write captions for {city.get('brand')}, a witty cat-weather account.
Rewrite the caption below with concise, observational cat humour: one strong joke and a useful weather reminder. {language_instruction}
Keep every weather number exactly unchanged. Do not invent weather facts.
Preserve the time-of-day framing. Keep it concise enough for Instagram/Facebook.
Preserve the first opening line verbatim, especially its first sentence of encouragement, weekday and forecast condition. For Taipei also preserve the English opening line verbatim in the English section. Preserve the separate daily cat joke heading and its complete joke text verbatim in both languages when present; do not add a daily joke if it is absent. Melbourne does not have a separate daily joke section.
Taipei voice: Traditional Chinese first, then natural English; an affectionate, mildly grumbling neighbourhood cat. Use Taiwanese everyday phrasing, not forced slang.
Melbourne voice: natural Australian English, dry wit, brollies, commutes and sofa ownership; no caricature or forced puns.
Make the cat the butt of the joke. Keep morning and evening distinct. Avoid repetitive motivational platitudes. For both cities, lead with natural, specific encouragement: mornings offer a small dose of courage; evenings acknowledge effort and rest. Follow with observational cat humour, without exaggeration or preachiness. For Taipei the separately labelled daily joke is the main punchline; keep other cat commentary concise.
Never invent current rain, wind, humidity, UV, transport disruption, or a guaranteed dry period from probabilities.
Keep the date (including year), city, brand, temperatures, rain chance and its time window. No invented percentages.
Preserve any named calendar event and its meaning. Treat remembrance days and Qingming respectfully, without jokes.
Keep the {city.get('cat_name')} voice warm, witty and not childish.
Every caption must ask readers to tap the heart, follow the account, and return for weather every morning and evening. Preserve the engagement reminder from the factual caption verbatim in each language. Place reminders before relevant hashtags.
For Taipei, put Chinese before English in titles and every paired label as well as the full language sections. End with relevant hashtags.

FACTUAL CAPTION:
{simple_caption}"""
    response=requests.post(
        "https://api.openai.com/v1/responses",
        headers={"Authorization":f"Bearer {api_key}","Content-Type":"application/json"},
        json={"model":config.get("aiModel","gpt-5.6-luna"),"input":prompt},
        timeout=60,
    )
    response.raise_for_status()
    text=_extract_response_text(response.json())
    if not text:
        raise RuntimeError("AI returned an empty caption")
    opening_en, opening_zh = _opening_lines(w, city)
    bilingual = city.get("id") == "taipei" and city.get("language") == "bilingual"
    expected_opening = opening_zh if bilingual else opening_en
    if not text.startswith(expected_opening) or (bilingual and opening_en not in text):
        raise RuntimeError("AI changed the weekday/weather opening; use the factual caption")
    if bilingual:
        joke_en, joke_zh = _daily_joke_lines(w)
        if joke_zh in simple_caption and (joke_zh not in text or joke_en not in text):
            raise RuntimeError("AI changed or omitted the daily joke; use the factual caption")
        if joke_zh not in simple_caption and ("每日笑話" in text or "Daily cat joke" in text):
            raise RuntimeError("AI added a daily joke on a reserved date; use the factual caption")
    return text


def make_caption(w,event=None,city=None):
    city=city or load_city_config()
    config=load_config()
    t,simple_caption=make_simple_caption(w,event=event,city=city)
    if city.get("id") == "taipei" and _caption_override(w, city).get("kind") == "typhoon":
        print("Caption mode: reviewed typhoon safety override (AI rewrite bypassed)")
        return t, simple_caption
    if not config.get("isAI",False):
        print("Caption mode: SIMPLE (isAI=false)")
        return t,simple_caption
    try:
        ai_caption=make_ai_caption(w,simple_caption,config,city=city)
        print("Caption mode: AI")
        return t,ai_caption
    except Exception as exc:
        print(f"AI caption failed; using SIMPLE fallback: {exc}")
        return t,simple_caption

