"""Time, date, weather (Open-Meteo, free, no API key), calculator."""
from __future__ import annotations

import datetime as dt
import json
import urllib.parse
import urllib.request

from ..nlu.parser import safe_calc
from .base import Ctx, fail, ok, skill

WEEKDAYS = {"en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
            "hi": "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार".split(),
            "mr": "सोमवार मंगळवार बुधवार गुरुवार शुक्रवार शनिवार रविवार".split()}
MONTHS = {"en": "January February March April May June July August September October November December".split(),
          "hi": "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
          "mr": "जानेवारी फेब्रुवारी मार्च एप्रिल मे जून जुलै ऑगस्ट सप्टेंबर ऑक्टोबर नोव्हेंबर डिसेंबर".split()}


@skill("info.time")
def time_now(ctx: Ctx, **_):
    n = dt.datetime.now()
    return ok("r.time", answer=True, time=n.strftime("%I:%M %p").lstrip("0"))


@skill("info.date")
def date_now(ctx: Ctx, **_):
    n = dt.datetime.now()
    lang = ctx.lang
    return ok("r.date", answer=True, date=f"{WEEKDAYS[lang][n.weekday()]}, {n.day} {MONTHS[lang][n.month - 1]} {n.year}")


_WMO = [((0,), ("clear sky", "आसमान साफ़", "आकाश निरभ्र")),
        ((1, 2, 3), ("partly cloudy", "आंशिक बादल", "अंशतः ढगाळ")),
        ((45, 48), ("foggy", "कोहरा", "धुके")),
        ((51, 53, 55, 56, 57), ("drizzle", "बूंदाबांदी", "रिमझिम")),
        ((61, 63, 65, 66, 67, 80, 81, 82), ("rain", "बारिश", "पाऊस")),
        ((71, 73, 75, 77, 85, 86), ("snow", "बर्फ़बारी", "बर्फवृष्टी")),
        ((95, 96, 99), ("thunderstorm", "आंधी-तूफ़ान", "वादळी पाऊस"))]


def _get(url: str, timeout: int = 6):
    req = urllib.request.Request(url, headers={"User-Agent": "Sutradhar/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _describe(code: int, lang: str) -> str:
    idx = {"en": 0, "hi": 1, "mr": 2}[lang]
    for codes, names in _WMO:
        if code in codes:
            return names[idx]
    return "—"


@skill("info.weather", online=True)
def weather(ctx: Ctx, city: str = "", **_):
    city = city or ctx.settings["home_city"]
    try:
        if city:
            g = _get("https://geocoding-api.open-meteo.com/v1/search?count=1&name=" + urllib.parse.quote(city))
            if not g.get("results"):
                return fail("r.fail", why=city)
            lat, lon, name = g["results"][0]["latitude"], g["results"][0]["longitude"], g["results"][0]["name"]
        else:
            ip = _get("https://ipapi.co/json/")
            lat, lon, name = ip["latitude"], ip["longitude"], ip.get("city", "")
        w = _get(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                 "&current=temperature_2m,weather_code,wind_speed_10m")["current"]
    except Exception as exc:
        return fail("r.fail", why=type(exc).__name__)
    return ok("r.weather", answer=True, city=name, temp=round(w["temperature_2m"]), desc=_describe(w["weather_code"], ctx.lang),
              wind=round(w["wind_speed_10m"]))


@skill("info.calc")
def calc(ctx: Ctx, expr: str, **_):
    val = safe_calc(expr)
    if val is None:
        return fail("r.fail", why=expr)
    val = int(val) if float(val).is_integer() else round(val, 6)
    return ok("r.calc", answer=True, expr=expr.replace("*", "×").replace("/", "÷"), value=val)
