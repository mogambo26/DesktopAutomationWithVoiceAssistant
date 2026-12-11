"""Every sentence Sutradhar shows or speaks, in English / Hindi / Marathi.

``echo.<intent>``  – describes what is about to happen (the trilingual "Intent Contract").
``r.<key>``        – results spoken after execution.
``ui.<key>``       – labels in the interface.
Missing translations fall back to English, never to a blank.
"""
from __future__ import annotations

from . import lexicon as lx

LANG_CODES = ("en", "hi", "mr")
LANG_LABEL = {"en": "English", "hi": "हिन्दी", "mr": "मराठी", "auto": "Auto"}

S: dict[str, dict[str, str]] = {}


def _s(key: str, en: str, hi: str = "", mr: str = ""):
    S[key] = {"en": en, "hi": hi or en, "mr": mr or hi or en}


# ----------------------------------------------------------------- echo (what I understood)
_s("echo.app.open", "Open {app}", "{app} खोल रहा हूँ", "{app} उघडत आहे")
_s("echo.bluetooth.status", "Check Bluetooth status", "ब्लूटूथ स्टेटस देख रहा हूँ", "ब्लूटूथ स्थिती पाहत आहे")
_s("echo.bluetooth.on", "Turn on Bluetooth", "ब्लूटूथ चालू कर रहा हूँ", "ब्लूटूथ चालू करत आहे")
_s("echo.bluetooth.off", "Turn off Bluetooth", "ब्लूटूथ बंद कर रहा हूँ", "ब्लूटूथ बंद करत आहे")
_s("echo.wifi.status", "Check WiFi status", "वाईफाई स्टेटस देख रहा हूँ", "वायफाय स्थिती पाहत आहे")
_s("echo.wifi.on", "Turn on WiFi", "वाईफाई चालू कर रहा हूँ", "वायफाय चालू करत आहे")
_s("echo.wifi.off", "Turn off WiFi", "वाईफाई बंद कर रहा हूँ", "वायफाय बंद करत आहे")
_s("echo.airplane_mode.status", "Check airplane mode status", "एयरप्लेन मोड स्टेटस देख रहा हूँ", "एअरप्लेन मोड स्थिती पाहत आहे")
_s("echo.airplane_mode.on", "Turn on airplane mode", "एयरप्लेन मोड चालू कर रहा हूँ", "एअरप्लेन मोड चालू करत आहे")
_s("echo.airplane_mode.off", "Turn off airplane mode", "एयरप्लेन मोड बंद कर रहा हूँ", "एअरप्लेन मोड बंद करत आहे")
_s("echo.app.close", "Close {app}", "{app} बंद कर रहा हूँ", "{app} बंद करत आहे")
_s("echo.web.search", "Search the web for “{query}”", "“{query}” के लिए वेब पर खोज रहा हूँ", "“{query}” साठी वेबवर शोधत आहे")
_s("echo.web.youtube_search", "Search YouTube for “{query}”", "YouTube पर “{query}” खोज रहा हूँ", "YouTube वर “{query}” शोधत आहे")
_s("echo.web.youtube_play", "Play “{query}” on YouTube", "YouTube पर “{query}” चला रहा हूँ", "YouTube वर “{query}” लावत आहे")
_s("echo.web.open", "Open website {site}", "वेबसाइट {site} खोल रहा हूँ", "वेबसाइट {site} उघडत आहे")
_s("echo.media.play_pause", "Play / pause media", "मीडिया प्ले / पॉज", "मीडिया प्ले / पॉज")
_s("echo.media.next", "Next track", "अगला गाना", "पुढचे गाणे")
_s("echo.media.prev", "Previous track", "पिछला गाना", "मागचे गाणे")
_s("echo.volume.up", "Volume up", "आवाज बढ़ा रहा हूँ", "आवाज वाढवत आहे")
_s("echo.volume.down", "Volume down", "आवाज कम कर रहा हूँ", "आवाज कमी करत आहे")
_s("echo.volume.set", "Set volume to {level}%", "आवाज {level}% कर रहा हूँ", "आवाज {level}% करत आहे")
_s("echo.volume.mute", "Mute the sound", "आवाज म्यूट कर रहा हूँ", "आवाज म्यूट करत आहे")
_s("echo.volume.unmute", "Unmute the sound", "आवाज चालू कर रहा हूँ", "आवाज चालू करत आहे")
_s("echo.brightness.up", "Brightness up", "ब्राइटनेस बढ़ा रहा हूँ", "ब्राइटनेस वाढवत आहे")
_s("echo.brightness.down", "Brightness down", "ब्राइटनेस कम कर रहा हूँ", "ब्राइटनेस कमी करत आहे")
_s("echo.brightness.set", "Set brightness to {level}%", "ब्राइटनेस {level}% कर रहा हूँ", "ब्राइटनेस {level}% करत आहे")
_s("echo.window.minimize", "Minimise this window", "विंडो छोटी कर रहा हूँ", "विंडो लहान करत आहे")
_s("echo.window.maximize", "Maximise this window", "विंडो बड़ी कर रहा हूँ", "विंडो मोठी करत आहे")
_s("echo.window.close", "Close this window", "यह विंडो बंद कर रहा हूँ", "ही विंडो बंद करत आहे")
_s("echo.window.show_desktop", "Show the desktop", "डेस्कटॉप दिखा रहा हूँ", "डेस्कटॉप दाखवत आहे")
_s("echo.window.switch", "Switch window", "विंडो बदल रहा हूँ", "विंडो बदलत आहे")
_s("echo.window.focus", "Switch to {app}", "{app} पर जा रहा हूँ", "{app} वर जात आहे")
_s("echo.window.snap_left", "Snap window to the left", "विंडो बाईं तरफ कर रहा हूँ", "विंडो डावीकडे करत आहे")
_s("echo.window.snap_right", "Snap window to the right", "विंडो दाईं तरफ कर रहा हूँ", "विंडो उजवीकडे करत आहे")
_s("echo.screen.screenshot", "Take a screenshot", "स्क्रीनशॉट ले रहा हूँ", "स्क्रीनशॉट घेत आहे")
_s("echo.screen.read", "Read the text on the screen", "स्क्रीन का टेक्स्ट पढ़ रहा हूँ", "स्क्रीनवरील मजकूर वाचत आहे")
_s("echo.screen.click_text", "Find “{text}” on screen and click it", "स्क्रीन पर “{text}” ढूंढकर क्लिक कर रहा हूँ", "स्क्रीनवर “{text}” शोधून क्लिक करत आहे")
_s("echo.input.click", "Mouse click", "माउस क्लिक", "माउस क्लिक")
_s("echo.input.type", "Type “{text}”", "“{text}” टाइप कर रहा हूँ", "“{text}” टाइप करत आहे")
_s("echo.input.press", "Press {key}", "{key} दबा रहा हूँ", "{key} दाबत आहे")
_s("echo.input.scroll", "Scroll {dir}", "स्क्रोल कर रहा हूँ ({dir})", "स्क्रोल करत आहे ({dir})")
_s("echo.clipboard.read", "Read the clipboard", "क्लिपबोर्ड पढ़ रहा हूँ", "क्लिपबोर्ड वाचत आहे")
_s("echo.system.lock", "Lock the computer", "कंप्यूटर लॉक कर रहा हूँ", "कॉम्प्युटर लॉक करत आहे")
_s("echo.system.sleep", "Put the computer to sleep", "कंप्यूटर को स्लीप में डाल रहा हूँ", "कॉम्प्युटर स्लीपमध्ये टाकत आहे")
_s("echo.system.shutdown", "SHUT DOWN the computer", "कंप्यूटर बंद कर रहा हूँ (शटडाउन)", "कॉम्प्युटर बंद करत आहे (शटडाउन)")
_s("echo.system.restart", "RESTART the computer", "कंप्यूटर रीस्टार्ट कर रहा हूँ", "कॉम्प्युटर रीस्टार्ट करत आहे")
_s("echo.system.cancel_shutdown", "Cancel the pending shutdown", "शटडाउन रद्द कर रहा हूँ", "शटडाउन रद्द करत आहे")
_s("echo.system.battery", "Check the battery", "बैटरी देख रहा हूँ", "बॅटरी पाहत आहे")
_s("echo.system.stats", "Check CPU and memory", "CPU और मेमोरी देख रहा हूँ", "CPU आणि मेमरी पाहत आहे")
_s("echo.files.open_folder", "Open the {folder} folder", "{folder} फोल्डर खोल रहा हूँ", "{folder} फोल्डर उघडत आहे")
_s("echo.files.search", "Find files named “{query}”", "“{query}” नाम की फाइलें ढूंढ रहा हूँ", "“{query}” नावाच्या फाइल्स शोधत आहे")
_s("echo.notes.add", "Save note: “{text}”", "नोट सेव कर रहा हूँ: “{text}”", "नोंद सेव्ह करत आहे: “{text}”")
_s("echo.notes.list", "Read your notes", "आपके नोट्स पढ़ रहा हूँ", "तुमच्या नोट्स वाचत आहे")
_s("echo.notes.clear", "Delete ALL notes", "सारे नोट्स मिटा रहा हूँ", "सर्व नोट्स पुसत आहे")
_s("echo.timer.set", "Start a timer for {duration}", "{duration} का टाइमर लगा रहा हूँ", "टायमर लावत आहे: {duration}")
_s("echo.reminder.set", "Remind you in {duration}: “{text}”", "{duration} बाद याद दिलाऊँगा: “{text}”", "{duration} नंतर आठवण करून देईन: “{text}”")
_s("echo.timer.cancel", "Cancel timers", "टाइमर रद्द कर रहा हूँ", "टायमर रद्द करत आहे")
_s("echo.info.time", "Tell the time", "समय बता रहा हूँ", "वेळ सांगत आहे")
_s("echo.info.date", "Tell the date", "तारीख बता रहा हूँ", "तारीख सांगत आहे")
_s("echo.info.weather", "Get the weather {city}", "मौसम देख रहा हूँ {city}", "हवामान पाहत आहे {city}")
_s("echo.info.calc", "Calculate {expr}", "{expr} का हिसाब लगा रहा हूँ", "{expr} चे गणित करत आहे")
_s("echo.macro.run", "Replay macro “{name}”", "मैक्रो “{name}” चला रहा हूँ", "मॅक्रो “{name}” चालवत आहे")
_s("echo.macro.record", "Start recording macro “{name}”", "मैक्रो “{name}” रिकॉर्ड कर रहा हूँ", "मॅक्रो “{name}” रेकॉर्ड करत आहे")
_s("echo.macro.stop", "Stop recording", "रिकॉर्डिंग रोक रहा हूँ", "रेकॉर्डिंग थांबवत आहे")
_s("echo.macro.list", "List macros", "मैक्रो की सूची", "मॅक्रोची यादी")
_s("echo.code.generate", "Write {language} code: “{prompt}”", "{language} कोड लिख रहा हूँ: “{prompt}”", "{language} कोड लिहित आहे: “{prompt}”")
_s("echo.llm.ask", "Ask the local AI: “{question}”", "लोकल AI से पूछ रहा हूँ: “{question}”", "लोकल AI ला विचारत आहे: “{question}”")
_s("echo.assistant.help", "Show what I can do", "मैं क्या कर सकता हूँ दिखा रहा हूँ", "मी काय करू शकतो ते दाखवत आहे")
_s("echo.assistant.language", "Switch language to {lang}", "भाषा {lang} कर रहा हूँ", "भाषा {lang} करत आहे")
_s("echo.assistant.repeat", "Repeat the last command", "पिछला कमांड दोहरा रहा हूँ", "मागचा कमांड पुन्हा करत आहे")
_s("echo.assistant.stop", "Stop", "रुक रहा हूँ", "थांबत आहे")
_s("echo.assistant.greet", "Say hello", "नमस्ते", "नमस्कार")
_s("echo.assistant.thanks", "You're welcome", "आपका स्वागत है", "आपले स्वागत आहे")
_s("echo.assistant.about", "Introduce myself", "अपना परिचय दे रहा हूँ", "माझी ओळख करून देत आहे")
_s("echo.shell.run", "Run shell command: {cmd}", "शेल कमांड चला रहा हूँ: {cmd}", "शेल कमांड चालवत आहे: {cmd}")

# ----------------------------------------------------------------- results
_s("r.done", "Done.", "हो गया।", "झाले.")
_s("r.fail", "That didn't work: {why}", "यह नहीं हो पाया: {why}", "हे जमले नाही: {why}")
_s("r.opened", "Opened {name}.", "{name} खोल दिया।", "{name} उघडले.")
_s("r.closed", "Closed {name}.", "{name} बंद कर दिया।", "{name} बंद केले.")
_s("r.app_missing", "I couldn't find an app called “{name}”.", "“{name}” नाम का ऐप नहीं मिला।", "“{name}” नावाचे ॲप सापडले नाही.")
_s("r.app_not_running", "{name} isn't running.", "{name} चल नहीं रहा है।", "{name} सुरू नाही.")
_s("r.volume", "Volume {level} percent.", "आवाज {level} प्रतिशत।", "आवाज {level} टक्के.")
_s("r.muted", "Muted.", "म्यूट कर दिया।", "म्यूट केले.")
_s("r.unmuted", "Sound is back on.", "आवाज चालू है।", "आवाज चालू आहे.")
_s("r.brightness", "Brightness {level} percent.", "ब्राइटनेस {level} प्रतिशत।", "ब्राइटनेस {level} टक्के.")
_s("r.brightness_unsupported", "Windows could not verify a brightness change. Try the display’s own controls.", "ब्राइटनेस में बदलाव की पुष्टि नहीं हुई। डिस्प्ले के बटन आज़माएँ।", "ब्राइटनेस बदलल्याची खात्री झाली नाही. डिस्प्लेची बटणे वापरा.")
_s("r.am_settings", "Use the Airplane mode switch in Windows Settings.", "Windows सेटिंग्स में एयरप्लेन मोड का स्विच इस्तेमाल करें।", "Windows सेटिंग्जमधील एअरप्लेन मोडचा स्विच वापरा.")
_s("r.screenshot", "Screenshot saved: {path}", "स्क्रीनशॉट सेव हुआ: {path}", "स्क्रीनशॉट सेव्ह झाला: {path}")
_s("r.screenshot_blank", "The screenshot came out blank. Some protected or GPU-only windows can't be captured; try again with the window in front.", "स्क्रीनशॉट खाली आया। कुछ सुरक्षित या GPU वाली विंडो कैप्चर नहीं होतीं; विंडो को सामने लाकर फिर कोशिश करें।", "स्क्रीनशॉट रिकामा आला. काही सुरक्षित किंवा GPU विंडो कॅप्चर होत नाहीत; विंडो समोर आणून पुन्हा प्रयत्न करा.")
_s("r.screenshot_short", "Screenshot saved.", "स्क्रीनशॉट सेव हो गया।", "स्क्रीनशॉट सेव्ह झाला.")
_s("r.screen_text", "I can see: {text}", "मुझे दिख रहा है: {text}", "मला दिसत आहे: {text}")
_s("r.screen_empty", "I couldn't read any text on the screen.", "स्क्रीन पर कोई टेक्स्ट नहीं पढ़ पाया।", "स्क्रीनवर मजकूर वाचता आला नाही.")
_s("r.clicked", "Clicked “{text}”.", "“{text}” पर क्लिक कर दिया।", "“{text}” वर क्लिक केले.")
_s("r.text_missing", "I couldn't find “{text}” on the screen.", "स्क्रीन पर “{text}” नहीं मिला।", "स्क्रीनवर “{text}” सापडले नाही.")
_s("r.need_ocr", "Screen reading needs Tesseract OCR. Run setup_translation.bat in the extracted Sutradhar folder, then retry.", "स्क्रीन पढ़ने के लिए Tesseract OCR (मुफ़्त) चाहिए। README देखें।", "स्क्रीन वाचण्यासाठी Tesseract OCR (मोफत) लागेल. README पहा.")
_s("r.battery", "Battery is at {pct} percent{plug}.", "बैटरी {pct} प्रतिशत है{plug}।", "बॅटरी {pct} टक्के आहे{plug}.")
_s("r.battery_none", "This computer has no battery.", "इस कंप्यूटर में बैटरी नहीं है।", "या कॉम्प्युटरमध्ये बॅटरी नाही.")
_s("r.plugged", ", charging", " और चार्ज हो रही है", " आणि चार्ज होत आहे")
_s("r.stats", "CPU {cpu} percent, memory {ram} percent, disk {disk} percent.", "CPU {cpu} प्रतिशत, मेमोरी {ram} प्रतिशत, डिस्क {disk} प्रतिशत।", "CPU {cpu} टक्के, मेमरी {ram} टक्के, डिस्क {disk} टक्के.")
_s("r.time", "It's {time}.", "अभी {time} बजे हैं।", "आत्ता {time} वाजले आहेत.")
_s("r.date", "Today is {date}.", "आज {date} है।", "आज {date} आहे.")
_s("r.weather", "{city}: {temp}°C, {desc}. Wind {wind} km/h.", "{city}: {temp}°C, {desc}। हवा {wind} किमी/घं।", "{city}: {temp}°C, {desc}. वारा {wind} किमी/तास.")
_s("r.weather_no_city", "Tell me a city, or set your home city in Settings.", "कोई शहर बताइए, या सेटिंग्स में अपना शहर चुनिए।", "एखादे शहर सांगा, किंवा सेटिंग्जमध्ये तुमचे शहर निवडा.")
_s("r.calc", "{expr} equals {value}.", "{expr} बराबर {value}।", "{expr} बरोबर {value}.")
_s("r.note_saved", "Saved your note.", "नोट सेव कर लिया।", "नोंद सेव्ह केली.")
_s("r.notes_list", "You have {n} notes: {notes}", "आपके {n} नोट्स हैं: {notes}", "तुमच्याकडे {n} नोट्स आहेत: {notes}")
_s("r.notes_none", "You have no notes.", "आपका कोई नोट नहीं है।", "तुमची एकही नोंद नाही.")
_s("r.notes_cleared", "All notes deleted.", "सारे नोट्स मिटा दिए।", "सर्व नोट्स पुसल्या.")
_s("r.timer_set", "Timer set for {duration}.", "{duration} का टाइमर लग गया।", "टायमर लावला: {duration}.")
_s("r.timer_fired", "Time's up! {label}", "समय पूरा हुआ! {label}", "वेळ संपली! {label}")
_s("r.timer_cancelled", "Cancelled {n} timer(s).", "{n} टाइमर रद्द किए।", "{n} टायमर रद्द केले.")
_s("r.folder", "Opened {name} folder.", "{name} फोल्डर खोल दिया।", "{name} फोल्डर उघडले.")
_s("r.files_found", "Found {n} file(s): {names}", "{n} फाइलें मिलीं: {names}", "{n} फाइल्स सापडल्या: {names}")
_s("r.files_none", "No file matched “{query}”.", "“{query}” से मिलती कोई फाइल नहीं मिली।", "“{query}” शी जुळणारी फाइल सापडली नाही.")
_s("r.typed", "Typed it.", "टाइप कर दिया।", "टाइप केले.")
_s("r.pressed", "Pressed {key}.", "{key} दबा दिया।", "{key} दाबले.")
_s("r.clipboard", "Clipboard says: {text}", "क्लिपबोर्ड में है: {text}", "क्लिपबोर्डमध्ये आहे: {text}")
_s("r.clipboard_empty", "The clipboard is empty.", "क्लिपबोर्ड खाली है।", "क्लिपबोर्ड रिकामा आहे.")
_s("r.offline_needed", "That needs the internet, and I'm offline right now.", "इसके लिए इंटरनेट चाहिए, और अभी मैं ऑफ़लाइन हूँ।", "यासाठी इंटरनेट लागते, आणि आत्ता मी ऑफलाइन आहे.")
_s("r.shutdown_pending", "Shutting down in 30 seconds. Say “cancel shutdown” to stop it.", "30 सेकंड में शटडाउन होगा। रोकने के लिए “शटडाउन रद्द करो” बोलिए।", "30 सेकंदात शटडाउन होईल. थांबवण्यासाठी “शटडाउन रद्द कर” म्हणा.")
_s("r.restart_pending", "Restarting in 30 seconds. Say “cancel shutdown” to stop it.", "30 सेकंड में रीस्टार्ट होगा। रोकने के लिए “शटडाउन रद्द करो” बोलिए।", "30 सेकंदात रीस्टार्ट होईल. थांबवण्यासाठी “शटडाउन रद्द कर” म्हणा.")
_s("r.shutdown_cancelled", "Shutdown cancelled.", "शटडाउन रद्द हो गया।", "शटडाउन रद्द झाला.")
_s("r.lang_set", "Okay, I'll speak {lang}.", "ठीक है, अब मैं {lang} में बोलूँगा।", "ठीक आहे, आता मी {lang} मध्ये बोलेन.")
_s("r.macro_recording", "Recording macro “{name}”. Do your steps, then say “stop recording”.", "मैक्रो “{name}” रिकॉर्ड हो रहा है। स्टेप्स करें, फिर “रिकॉर्डिंग बंद करो” बोलें।", "मॅक्रो “{name}” रेकॉर्ड होत आहे. स्टेप्स करा, मग “रेकॉर्डिंग बंद कर” म्हणा.")
_s("r.macro_saved", "Macro “{name}” saved with {n} steps.", "मैक्रो “{name}” {n} स्टेप्स के साथ सेव हुआ।", "मॅक्रो “{name}” {n} स्टेप्ससह सेव्ह झाला.")
_s("r.macro_missing", "I don't have a macro called “{name}”.", "“{name}” नाम का कोई मैक्रो नहीं है।", "“{name}” नावाचा मॅक्रो नाही.")
_s("r.macro_list", "Your macros: {names}", "आपके मैक्रो: {names}", "तुमचे मॅक्रो: {names}")
_s("r.macro_none", "You haven't recorded any macros yet.", "आपने अभी कोई मैक्रो रिकॉर्ड नहीं किया।", "तुम्ही अजून कोणताही मॅक्रो रेकॉर्ड केला नाही.")
_s("r.macro_not_recording", "I'm not recording right now.", "अभी रिकॉर्डिंग नहीं चल रही।", "आत्ता रेकॉर्डिंग सुरू नाही.")
_s("r.code_saved", "Code written and saved to {path}.", "कोड लिखकर {path} में सेव किया।", "कोड लिहून {path} मध्ये सेव्ह केला.")
_s("r.llm_missing", "The local AI (Ollama) isn't running, so I searched the web instead.", "लोकल AI (Ollama) चालू नहीं है, इसलिए वेब पर खोज दिया।", "लोकल AI (Ollama) सुरू नाही, म्हणून वेबवर शोधले.")
_s("r.stopped", "Stopped.", "रुक गया।", "थांबलो.")
_s("r.nothing_running", "Nothing is running right now.", "अभी कुछ नहीं चल रहा।", "आत्ता काहीही सुरू नाही.")
_s("r.repeat_none", "There's nothing to repeat yet.", "दोहराने के लिए अभी कुछ नहीं है।", "पुन्हा करण्यासाठी अजून काही नाही.")
_s("r.greet", "Namaste! How can I help?", "नमस्ते! मैं आपकी क्या मदद करूँ?", "नमस्कार! मी तुमची काय मदत करू?")
_s("r.thanks", "Always happy to help.", "हमेशा मदद के लिए तैयार हूँ।", "मदतीसाठी नेहमी तयार आहे.")
_s("r.about", "I'm Sutradhar, your desktop director. I understand Marathi, Hindi and English, online or offline.", "मैं सूत्रधार हूँ, आपके डेस्कटॉप का निर्देशक। मैं मराठी, हिंदी और अंग्रेज़ी समझता हूँ, ऑनलाइन भी और ऑफ़लाइन भी।", "मी सूत्रधार आहे, तुमच्या डेस्कटॉपचा दिग्दर्शक. मला मराठी, हिंदी आणि इंग्रजी समजते, ऑनलाइन आणि ऑफलाइनही.")
_s("r.help", "Try: “open Chrome”, “volume 40”, “5 minute timer”, “weather in Pune”, “take a screenshot”. Open the Commands page for everything.", "बोलकर देखिए: “क्रोम खोलो”, “आवाज 40 करो”, “5 मिनट का टाइमर लगाओ”, “पुणे का मौसम”, “स्क्रीनशॉट लो”। सब कमांड Commands पेज पर हैं।", "म्हणून पहा: “क्रोम उघड”, “आवाज 40 कर”, “5 मिनिटांचा टायमर लाव”, “पुणे चे हवामान”, “स्क्रीनशॉट घे”. सर्व कमांड Commands पेजवर आहेत.")
_s("r.shell_off", "Shell commands are switched off. Enable “Advanced mode” in Settings if you really want this.", "शेल कमांड बंद हैं। ज़रूरत हो तो सेटिंग्स में “Advanced mode” चालू करें।", "शेल कमांड बंद आहेत. गरज असल्यास सेटिंग्जमध्ये “Advanced mode” चालू करा.")
_s("r.shell_out", "Command finished: {out}", "कमांड पूरा हुआ: {out}", "कमांड पूर्ण झाला: {out}")

# ----------------------------------------------------------------- WhatsApp voice messaging
_s("echo.whatsapp.voice_send", "Send a WhatsApp message to {contact}", "{contact} को व्हाट्सएप संदेश भेज रहा हूँ", "{contact} ला व्हाट्सअॅप मेसेज पाठवत आहे")
_s("echo.whatsapp.voice_compose", "Compose a WhatsApp message", "व्हाट्सएप संदेश लिख रहा हूँ", "व्हाट्सअॅप मेसेज लिहित आहे")

# ----------------------------------------------------------------- WhatsApp voice messaging questions
_s("q.wa_voice_recipient", "Who should I message on WhatsApp?", "व्हाट्सएप पर किसे संदेश भेजूँ?", "व्हाट्सअॅपवर कुणाला मेसेज पाठवायचे?")
_s("q.wa_voice_body", "What should I say to {chat_name}?", "{chat_name} से क्या कहूँ?", "{chat_name} ला काय सांगायचे?")
_s("q.wa_voice_confirm", "Send this to {contact}?\n\n“{message}”", "यह {contact} को भेजूँ?\n\n“{message}”", "हे {contact} ला पाठवायचे?\n\n“{message}”")

# ----------------------------------------------------------------- WhatsApp result messages
_s("r.wa_sent", "Message sent to {contact}.", "{contact} को संदेश भेज दिया।", "{contact} ला मेसेज पाठवले.")
_s("m.wa_chat_failed", "Could not open WhatsApp chat with {contact}: {why}", "व्हाट्सएप चैट नहीं खोल सका {contact}: {why}", "व्हाट्सअॅप चॅट उघडू शकलो नाही {contact}: {why}")
_s("m.wa_send_failed", "Could not send: {why}", "भेज नहीं सका: {why}", "पाठवू शकलो नाही: {why}")
_s("m.wa_invalid_message", "Please provide a valid message (1-4000 characters).", "कृपया मान्य संदेश दें (1-4000 अक्षर)।", "कृपया वैध मेसेज द्या (1-4000 अक्षरे).")

# ----------------------------------------------------------------- Bluetooth / WiFi / Airplane mode
_s("r.bt_on", "Bluetooth is on.", "ब्लूटूथ चालू है।", "ब्लूटूथ चालू आहे.")
_s("r.bt_off", "Bluetooth is off.", "ब्लूटूथ बंद है।", "ब्लूटूथ बंद आहे.")
_s("r.bt_unknown", "Bluetooth status unknown.", "ब्लूटूथ स्थिती अज्ञात।", "ब्लूटूथ स्थिती अज्ञात.")
_s("r.wifi_connected", "WiFi is connected.", "वाईफाई कनेक्टेड है।", "वायफाय कनेक्टेड आहे.")
_s("r.wifi_disconnected", "WiFi is disconnected.", "वाईफाई डिस्कनेक्टेड है।", "वायफाय डिस्कनेक्टेड आहे.")
_s("r.wifi_enabled", "WiFi is enabled but not connected.", "वाईफाई चालू है पर कनेक्टेड नहीं।", "वायफाय चालू आहे पण कनेक्टेड नाही.")
_s("r.wifi_disabled", "WiFi is disabled.", "वाईफाई बंद है।", "वायफाय बंद आहे.")
_s("r.wifi_on", "WiFi turned on.", "वाईफाई चालू कर दिया।", "वायफाय चालू केले.")
_s("r.wifi_off", "WiFi turned off.", "वाईफाई बंद कर दिया।", "वायफाय बंद केले.")
_s("r.bt_on", "Bluetooth turned on.", "ब्लूटूथ चालू कर दिया।", "ब्लूटूथ चालू केले.")
_s("r.bt_off", "Bluetooth turned off.", "ब्लूटूथ बंद कर दिया।", "ब्लूटूथ बंद केले.")
_s("r.am_on", "Airplane mode enabled.", "एयरप्लेन मोड चालू है।", "एअरप्लेन मोड चालू आहे.")
_s("r.am_off", "Airplane mode disabled.", "एयरप्लेन मोड बंद है।", "एअरप्लेन मोड बंद आहे.")

# ----------------------------------------------------------------- engine messages
_s("m.not_understood", "I didn't understand “{text}”.", "मुझे “{text}” समझ नहीं आया।", "मला “{text}” समजले नाही.")
_s("m.did_you_mean", "Did you mean: {options}?", "क्या आपका मतलब था: {options}?", "तुम्हाला म्हणायचे होते का: {options}?")
_s("m.confirm", "Did you mean: {echo}? Say yes or no.", "क्या आपका मतलब है: {echo}? हाँ या नहीं बोलिए।", "तुम्हाला म्हणायचे आहे: {echo}? हो किंवा नाही म्हणा.")
_s("m.confirm_high", "This is a serious action: {echo}. Say yes to confirm, or no to cancel.", "यह गंभीर कार्य है: {echo}। पक्का करने के लिए हाँ, रद्द करने के लिए नहीं बोलिए।", "ही गंभीर कृती आहे: {echo}. पक्के करण्यासाठी हो, रद्द करण्यासाठी नाही म्हणा.")
_s("m.cancelled", "Okay, cancelled.", "ठीक है, रद्द कर दिया।", "ठीक आहे, रद्द केले.")
_s("m.countdown", "Starting in {sec}… say “stop” to cancel.", "{sec} में शुरू हो रहा है… रोकने के लिए “रुको” बोलें।", "{sec} मध्ये सुरू होत आहे… थांबवण्यासाठी “थांब” म्हणा.")
_s("m.aborted", "Stopped before it ran.", "चलने से पहले ही रोक दिया।", "सुरू होण्याआधीच थांबवले.")
_s("m.confirm_expired", "That confirmation timed out, so I cancelled it.", "पुष्टि का समय निकल गया, इसलिए रद्द कर दिया।", "पुष्टीची वेळ संपली, म्हणून रद्द केले.")
_s("m.step", "Step {i} of {n}", "स्टेप {i} / {n}", "स्टेप {i} / {n}")
_s("m.listening", "Listening…", "सुन रहा हूँ…", "ऐकत आहे…")
_s("m.no_speech", "I didn't hear anything.", "कुछ सुनाई नहीं दिया।", "काही ऐकू आले नाही.")
_s("m.stt_missing", "No speech engine is ready. Install the voice extras (see README).", "कोई स्पीच इंजन तैयार नहीं है। वॉइस पैकेज इंस्टॉल करें (README देखें)।", "कोणतेही स्पीच इंजिन तयार नाही. व्हॉइस पॅकेजेस इन्स्टॉल करा (README पहा).")
_s("m.skill_missing", "I understood that, but I don't have the skill to do it yet.", "मैं समझ गया, पर यह करने की क्षमता अभी मुझमें नहीं है।", "मला समजले, पण हे करण्याची क्षमता अजून माझ्यात नाही.")
_s("m.error", "Something went wrong: {why}", "कुछ गड़बड़ हुई: {why}", "काहीतरी चुकले: {why}")
_s("m.wake_ready", "Wake word is on. Say “{word}”.", "वेक वर्ड चालू है। “{word}” बोलिए।", "वेक वर्ड चालू आहे. “{word}” म्हणा.")

# ----------------------------------------------------------------- UI labels
_s("ui.idle", "READY", "तैयार", "तयार")
_s("ui.listening", "LISTENING", "सुन रहा है", "ऐकत आहे")
_s("ui.processing", "UNDERSTANDING", "समझ रहा है", "समजून घेत आहे")
_s("ui.executing", "EXECUTING", "कर रहा है", "करत आहे")
_s("ui.speaking", "SPEAKING", "बोल रहा है", "बोलत आहे")
_s("ui.error", "ERROR", "त्रुटि", "त्रुटी")
_s("ui.online", "ONLINE", "ऑनलाइन", "ऑनलाइन")
_s("ui.offline", "OFFLINE", "ऑफ़लाइन", "ऑफलाइन")
_s("ui.understood", "WHAT I UNDERSTOOD", "मैंने क्या समझा", "मी काय समजलो")
_s("ui.confidence", "confidence", "विश्वास", "खात्री")
_s("ui.run_now", "Run now", "अभी चलाओ", "आत्ता चालव")
_s("ui.cancel", "Cancel", "रद्द करो", "रद्द कर")
_s("ui.stop", "STOP", "रुको", "थांब")
_s("ui.yes", "Yes", "हाँ", "हो")
_s("ui.no", "No", "नहीं", "नाही")
_s("ui.type_here", "Type or press the mic…", "यहाँ लिखें या माइक दबाएँ…", "इथे लिहा किंवा माइक दाबा…")
_s("ui.quick_actions", "QUICK ACTIONS", "त्वरित कार्य", "झटपट कृती")
_s("ui.system", "SYSTEM", "सिस्टम", "सिस्टम")
_s("ui.pinned", "PINNED APPS", "पिन किए ऐप", "पिन केलेले ॲप्स")
_s("ui.history", "RECENT", "हाल के", "अलीकडील")
_s("ui.dashboard", "Dashboard", "डैशबोर्ड", "डॅशबोर्ड")
_s("ui.settings", "Settings", "सेटिंग्स", "सेटिंग्ज")
_s("ui.commands", "Commands", "कमांड", "कमांड")
_s("ui.apps", "Apps", "ऐप्स", "ॲप्स")
_s("ui.macros", "Macros", "मैक्रो", "मॅक्रो")
_s("ui.notes", "Notes & Timers", "नोट्स और टाइमर", "नोट्स आणि टायमर")
_s("ui.home", "Home", "होम", "होम")
_s("ui.quit", "Quit", "बाहर निकलें", "बाहेर पडा")
_s("ui.show_hud", "Show panel", "पैनल दिखाएँ", "पॅनल दाखवा")
_s("ui.listen", "Listen", "सुनो", "ऐका")


def t(key: str, lang: str = "en", /, **kw) -> str:
    entry = S.get(key)
    if not entry:
        return key
    text = entry.get(lang) or entry["en"]
    try:
        return text.format(**kw)
    except (KeyError, IndexError):
        return text


def localized_slots(slots: dict, lang: str) -> dict:
    """Turn canonical slot values into display text in `lang` (app keys -> names, etc.)."""
    out = {}
    for k, v in slots.items():
        if k == "app" and isinstance(v, list):
            out[k] = ", ".join(lx.display_name("app", a, lang) if a in lx.APPS else a for a in v)
        elif k == "wa":
            out[k] = "WhatsApp"
        elif k == "app" and isinstance(v, str):
            out[k] = lx.display_name("app", v, lang) if v in lx.APPS else (
                lx.display_name("site", v, lang) if v in lx.SITES else (
                    lx.display_name("folder", v, lang) if v in lx.FOLDERS else v))
        elif k == "folder":
            out[k] = lx.display_name("folder", v, lang)
        elif k == "site":
            out[k] = lx.display_name("site", v, lang) if v in lx.SITES else v
        elif k == "lang":
            out[k] = LANG_LABEL.get(v, v)
        elif k == "duration":
            from .normalize import format_duration
            out[k] = format_duration(int(v), lang)
        elif k == "dir":
            out[k] = {"up": {"en": "up", "hi": "ऊपर", "mr": "वर"}, "down": {"en": "down", "hi": "नीचे", "mr": "खाली"}}[v][lang]
        elif k == "fmt":
            out[k] = str(v).upper()
        elif k == "gender":
            out[k] = {"male": {"en": "male", "hi": "पुरुष", "mr": "पुरुष"}, "female": {"en": "female", "hi": "महिला", "mr": "स्त्री"}}[v][lang]
        elif k == "state":
            out[k] = {"on": {"en": "on", "hi": "चालू", "mr": "चालू"}, "off": {"en": "off", "hi": "बंद", "mr": "बंद"}}[v][lang]
        elif k == "language":
            out[k] = {"cpp": "C++"}.get(v, str(v).capitalize())
        else:
            out[k] = v
    out.setdefault("city", "")
    if "size" in slots:                                    # doc.font_size: where does it apply?
        sc, sl = slots.get("scope", "all"), slots.get("slide")
        where = {"title": {"en": " (titles)", "hi": " (टाइटल)", "mr": " (टायटल)"}, "body": {"en": " (body text)", "hi": " (बॉडी टेक्स्ट)", "mr": " (बॉडी टेक्स्ट)"}}.get(sc, {}).get(lang, "")
        if sl:
            where += {"en": f" on slide {sl}", "hi": f" स्लाइड {sl} पर", "mr": f" स्लाइड {sl} वर"}[lang]
        out["where"] = where
    if "sign" in slots or ("delta" in slots and "size" not in slots):
        neg = int(slots.get("sign", 1)) < 0
        out["delta"] = int(slots.get("delta", 2))
        out["step"] = {"en": "smaller" if neg else "bigger", "hi": "छोटा" if neg else "बड़ा", "mr": "लहान" if neg else "मोठा"}[lang]
    return out


def echo(intent: str, slots: dict, lang: str) -> str:
    key = f"echo.{intent}"
    if key not in S:
        return intent.replace(".", " ")
    import re
    needed = set(re.findall(r"\{(\w+)\}", S[key]["en"]))
    ls = localized_slots(slots, lang)
    if f"{key}.plain" in S and not needed <= set(slots) | set(ls):
        key = f"{key}.plain"
    return t(key, lang, **ls).replace("  ", " ").strip()


YES = {w for w in (
    "yes", "yeah", "yep", "yup", "ok", "okay", "sure", "confirm", "do it", "go ahead", "proceed", "correct", "right",
    "हाँ", "हां", "हा", "जी", "जी हाँ", "ठीक है", "ठीक", "सही", "करो", "कर दो", "बिल्कुल", "होय", "हो", "ठीक आहे", "कर",
    "haan", "ha", "haa", "theek hai", "ji", "ho", "hoy", "kar do")}
NO = {w for w in (
    "no", "nope", "cancel", "stop", "don't", "dont", "negative", "abort", "never mind",
    "नहीं", "नही", "ना", "मत करो", "रुको", "रद्द करो", "रद्द", "नको", "नाही", "नका", "थांब", "रद्द कर",
    "nahi", "nahin", "na", "mat karo", "nako", "nahi karo")}


def yes_no(text: str) -> bool | None:
    from .normalize import normalize
    n = normalize(text)
    if n in {normalize(w) for w in YES}:
        return True
    if n in {normalize(w) for w in NO}:
        return False
    return None


class _Keep(dict):
    def __missing__(self, k):
        return f"‹{k}›"


def echo_template(intent: str, lang: str) -> str:
    """Echo sentence with ‹slot› placeholders (used by the Commands help page)."""
    entry = S.get(f"echo.{intent}")
    return entry[lang].format_map(_Keep()) if entry else intent


from . import strings_pro  # noqa: E402,F401
from . import strings_more  # noqa: E402,F401

S.update({
    "echo.web.wikipedia": {
        "en": "Look up {query} on Wikipedia",
        "hi": "विकिपीडिया पर {query} खोजें",
        "mr": "विकिपीडियावर {query} शोधा",
    },
    "echo.desktop.visual_click": {
        "en": "Locate {label} in the active window for approval",
        "hi": "पुष्टि के लिए सक्रिय विंडो में {label} ढूँढें",
        "mr": "पुष्टीसाठी सक्रिय विंडोमध्ये {label} शोधा",
    },
    "echo.workflow.codewords": {
        "en": "Preview CodeWords workflow {workflow}",
        "hi": "कोडवर्ड्स वर्कफ़्लो {workflow} की समीक्षा करें",
        "mr": "कोडवर्ड्स वर्कफ्लो {workflow} चे पूर्वावलोकन करा",
    },
})

S.update({
    "echo.desktop.focus_window": {"en": "Select the window matching {title}", "hi": "{title} विंडो चुनें", "mr": "{title} विंडो निवडा"},
    "echo.browser.links": {"en": "List links in the active browser", "hi": "ब्राउज़र के लिंक दिखाएँ", "mr": "ब्राउझरच्या लिंक दाखवा"},
    "echo.desktop.describe": {"en": "Describe the active window locally", "hi": "सक्रिय विंडो का वर्णन करें", "mr": "सक्रिय विंडोचे वर्णन करा"},
    "echo.llm.gemini": {"en": "Ask the configured AI: {prompt}", "hi": "कॉन्फ़िगर किए गए AI से पूछें: {prompt}", "mr": "कॉन्फिगर केलेल्या AI ला विचारा: {prompt}"},
    "echo.mail.compose": {"en": "Compose an email to {contact} about {topic}", "hi": "{contact} को {topic} पर ईमेल लिखें", "mr": "{contact} ला {topic} बद्दल ईमेल लिहा"},
})
