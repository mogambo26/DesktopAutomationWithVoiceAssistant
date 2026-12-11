"""Example plugin: two new commands in three languages. Copy this file and edit it.

Plugins are plain Python. ``phrases`` teaches the parser, ``@skill`` does the work.
"""
import random

from sutradhar.plugin_api import ok, phrases, say, skill

# 1) a joke — different language of reply follows the user automatically via ctx.lang
phrases("fun.joke",
        "en: tell me a joke | make me laugh\n"
        "hi: एक जोक सुनाओ | मुझे हँसाओ\n"
        "mr: एक विनोद सांग | मला हसव\n"
        "rom: ek joke sunao | ek vinod sang",
        echo={"en": "Tell a joke", "hi": "जोक सुना रहा हूँ", "mr": "विनोद सांगत आहे"})

JOKES = {
    "en": ["Why do programmers prefer dark mode? Because light attracts bugs."],
    "hi": ["प्रोग्रामर डार्क मोड क्यों पसंद करते हैं? क्योंकि रोशनी से बग आते हैं।"],
    "mr": ["प्रोग्रामर्सना डार्क मोड का आवडतो? कारण उजेडाकडे बग्स आकर्षित होतात."],
}


@skill("fun.joke")
def joke(ctx):
    return say(random.choice(JOKES[ctx.lang]))


# 2) focus mode: composes existing abilities (mute + timer) and takes a {duration} slot
phrases("focus.start",
        "en: focus mode for {duration} | start focus mode for {duration}\n"
        "hi: {duration} के लिए फोकस मोड चालू करो\n"
        "mr: {duration} साठी फोकस मोड सुरू कर",
        echo={"en": "Focus mode for {duration}", "hi": "{duration} के लिए फोकस मोड", "mr": "{duration} साठी फोकस मोड"})


@skill("focus.start")
def focus(ctx, duration):
    from sutradhar.platform_win import win
    win.set_mute(True)
    ctx.engine.scheduler.add(duration, "Focus time is over")
    return say("Focus mode on — sound muted, timer running." if ctx.lang == "en" else
               "फोकस मोड चालू — आवाज बंद, टाइमर शुरू।" if ctx.lang == "hi" else
               "फोकस मोड सुरू — आवाज बंद, टायमर सुरू.")
