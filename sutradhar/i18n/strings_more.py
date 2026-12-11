"""Strings for translation, window control, WhatsApp, files and teaching."""
from .strings import _s

_s("echo.translate.screen", "Translate the screen into {lang}", "स्क्रीन का {lang} में अनुवाद कर रहा हूँ", "स्क्रीनचे {lang} मध्ये भाषांतर करत आहे")
_s("echo.translate.live", "Start live translation into {lang}", "{lang} में लाइव अनुवाद शुरू कर रहा हूँ", "{lang} मध्ये लाइव्ह भाषांतर सुरू करत आहे")
_s("echo.translate.stop", "Stop the translation overlay", "अनुवाद ओवरले बंद कर रहा हूँ", "भाषांतर ओव्हरले बंद करत आहे")
_s("echo.translate.text", "Translate “{text}” into {lang}", "“{text}” का {lang} में अनुवाद कर रहा हूँ", "“{text}” चे {lang} मध्ये भाषांतर करत आहे")
_s("echo.window.close_all", "Close ALL open windows", "सारी खुली विंडो बंद कर रहा हूँ", "सर्व उघड्या विंडो बंद करत आहे")
_s("echo.window.close_except", "Close everything except {app}", "{app} को छोड़कर सब बंद कर रहा हूँ", "{app} सोडून सर्व बंद करत आहे")
_s("echo.whatsapp.send", "Send on {wa} to {contact}: “{text}”", "{wa} पर {contact} को भेज रहा हूँ: “{text}”", "{wa} वर {contact} ला पाठवत आहे: “{text}”")
_s("echo.whatsapp.open", "Open the {wa} chat with {contact}", "{wa} पर {contact} की चैट खोल रहा हूँ", "{wa} वर {contact} ची चॅट उघडत आहे")
_s("echo.contacts.add", "Save {name}: {number}", "{name} का नंबर सेव कर रहा हूँ: {number}", "{name} चा नंबर सेव्ह करत आहे: {number}")
_s("echo.file.attach", "Choose a file for me to work on", "काम के लिए फाइल चुन रहा हूँ", "कामासाठी फाइल निवडत आहे")
_s("echo.file.current", "Tell which file I have", "कौन सी फाइल है बता रहा हूँ", "कोणती फाइल आहे ते सांगत आहे")
_s("echo.file.clear", "Forget the attached file", "अटैच की गई फाइल भूल रहा हूँ", "अटॅच केलेली फाइल विसरत आहे")
_s("echo.learn.teach", "Learn: “{phrase}” means “{actions}”", "सीख रहा हूँ: “{phrase}” यानी “{actions}”", "शिकत आहे: “{phrase}” म्हणजे “{actions}”")

_s("r.translated", "Translated {n} text blocks into {lang}.", "{n} टेक्स्ट ब्लॉक का {lang} में अनुवाद हुआ।", "{n} टेक्स्ट ब्लॉक्सचे {lang} मध्ये भाषांतर झाले.")
_s("r.translate_live_on", "Starting live translation into {lang}. Say “stop translation” to remove it.", "{lang} में लाइव अनुवाद चालू है। हटाने के लिए “अनुवाद बंद करो” बोलिए।", "{lang} मध्ये लाइव्ह भाषांतर चालू आहे. काढण्यासाठी “भाषांतर बंद कर” म्हणा.")
_s("r.translate_off", "Translation removed.", "अनुवाद हटा दिया।", "भाषांतर काढले.")
_s("r.translate_none", "I couldn't find any text to translate on the screen.", "स्क्रीन पर अनुवाद के लिए कोई टेक्स्ट नहीं मिला।", "स्क्रीनवर भाषांतरासाठी मजकूर सापडला नाही.")
_s("r.translate_no_engine", "I have no translation engine right now: go online, install an offline model, or start Ollama.", "अभी कोई अनुवाद इंजन नहीं है: ऑनलाइन हों, ऑफ़लाइन मॉडल इंस्टॉल करें, या Ollama चालू करें।", "सध्या भाषांतर इंजिन नाही: ऑनलाइन व्हा, ऑफलाइन मॉडेल इन्स्टॉल करा, किंवा Ollama सुरू करा.")
_s("r.windows_closed", "Requested closing {n} windows: {names}.", "{n} विंडो बंद करने का अनुरोध भेजा: {names}।", "{n} विंडो बंद करण्याची विनंती पाठवली: {names}.")
_s("r.windows_none", "There are no other windows to close.", "बंद करने के लिए कोई और विंडो नहीं है।", "बंद करण्यासाठी दुसरी विंडो नाही.")
_s("r.wa_sent", "Pressed Send for {name}. Check WhatsApp for delivery.", "व्हाट्सऐप पर {name} को भेज दिया। (पक्का करने के लिए चैट देखें।)", "व्हॉट्सॲपवर {name} ला पाठवले. (खात्रीसाठी चॅट पहा.)")
_s("r.wa_opened", "Opened the chat with {name}.", "{name} की चैट खोल दी।", "{name} ची चॅट उघडली.")
_s("r.wa_no_whatsapp", "I couldn't open WhatsApp. Install WhatsApp Desktop, or go online for WhatsApp Web.", "व्हाट्सऐप नहीं खुला। WhatsApp Desktop इंस्टॉल करें, या WhatsApp Web के लिए ऑनलाइन हों।", "व्हॉट्सॲप उघडले नाही. WhatsApp Desktop इन्स्टॉल करा, किंवा WhatsApp Web साठी ऑनलाइन व्हा.")
_s("r.wa_bad_number", "That doesn't look like a phone number.", "यह फ़ोन नंबर जैसा नहीं लग रहा।", "हा फोन नंबर वाटत नाही.")
_s("r.contact_saved", "Saved {name}.", "{name} सेव हो गया।", "{name} सेव्ह झाले.")
_s("r.file_attached", "Got your file: {name}.", "आपकी फाइल मिल गई: {name}।", "तुमची फाइल मिळाली: {name}.")
_s("r.file_current", "Yes — I have {name} ({kind}).", "हाँ — मेरे पास {name} ({kind}) है।", "हो — माझ्याकडे {name} ({kind}) आहे.")
_s("r.file_none", "No file yet. Drop one on the orb, or say “attach a file”.", "अभी कोई फाइल नहीं। ऑर्ब पर फाइल छोड़ें, या “फाइल अटैच करो” बोलें।", "अजून फाइल नाही. ऑर्बवर फाइल टाका, किंवा “फाइल अटॅच कर” म्हणा.")
_s("r.file_cleared", "Okay, I've let go of that file.", "ठीक है, वह फाइल छोड़ दी।", "ठीक आहे, ती फाइल सोडली.")
_s("r.rec_need_deps", "The built-in recorder needs two small packages: pip install mss imageio-ffmpeg.", "बिल्ट-इन रिकॉर्डर के लिए दो छोटे पैकेज चाहिए: pip install mss imageio-ffmpeg।", "बिल्ट-इन रेकॉर्डरसाठी दोन छोटे पॅकेज लागतात: pip install mss imageio-ffmpeg.")
_s("r.teach_unparsed", "I couldn't understand those steps: “{actions}”.", "मैं वे स्टेप्स नहीं समझ पाया: “{actions}”।", "मला त्या स्टेप्स समजल्या नाहीत: “{actions}”.")
_s("q.wa_number", "I don't have a number for {name}. Say it or type it, or let me search by name in WhatsApp.", "{name} का नंबर मेरे पास नहीं है। बोलें या लिखें, या मैं व्हाट्सऐप में नाम से खोज लूँ।", "{name} चा नंबर माझ्याकडे नाही. सांगा किंवा लिहा, किंवा मी व्हॉट्सॲपमध्ये नावाने शोधतो.")
_s("q.rec_fallback", "I couldn't reach OBS. Use the built-in recorder instead?", "OBS से नहीं जुड़ पाया। इसके बजाय बिल्ट-इन रिकॉर्डर इस्तेमाल करूँ?", "OBS शी जोडता आले नाही. त्याऐवजी बिल्ट-इन रेकॉर्डर वापरू का?")
_s("ui.wa_search", "Search by name in WhatsApp", "व्हाट्सऐप में नाम से खोजें", "व्हॉट्सॲपमध्ये नावाने शोधा")

_s("echo.file.find", "Find files named {query}", "{query} नाम की फाइल खोजो", "{query} नावाची फाइल शोध")
_s("echo.file.find_content", "Find files containing {query}", "{query} वाली फाइलें खोजो", "{query} असलेल्या फाइल्स शोध")
_s("echo.files.navigate", "Browse folder {location}", "{location} फोल्डर दिखाओ", "{location} फोल्डर दाखव")
_s("echo.learn.list_phrases", "List learned commands", "सीखे हुए कमांड दिखाओ", "शिकलेल्या आज्ञा दाखव")
_s("echo.whatsapp.compose", "Compose a WhatsApp message", "व्हाट्सऐप संदेश तैयार करो", "व्हॉट्सॲप संदेश तयार कर")
_s("q.wa_recipient", "Who is the WhatsApp message for?", "व्हाट्सऐप संदेश किसे भेजना है?", "व्हॉट्सॲप संदेश कोणाला पाठवायचा?")
_s("q.wa_body", "What should I say to {contact}?", "{contact} को क्या लिखूँ?", "{contact} ला काय लिहू?")
_s("q.wa_preview", "Send “{text}” to {contact} on WhatsApp?", "व्हाट्सऐप पर {contact} को “{text}” भेजूँ?", "व्हॉट्सॲपवर {contact} ला “{text}” पाठवू?")

from .strings import S
S.update({
    'echo.whatsapp.read': {'en':'Read messages from {contact}', 'hi':'{contact} के संदेश पढ़ें', 'mr':'{contact} चे संदेश वाचा'},
    'echo.desktop.inspect': {'en':'Inspect current window controls','hi':'विंडो के कंट्रोल देखें','mr':'विंडोचे कंट्रोल पाहा'},
    'echo.desktop.invoke': {'en':'Click control {label}', 'hi':'{label} पर क्लिक करें', 'mr':'{label} वर क्लिक करा'},
})

S['echo.whatsapp.compose_to'] = {'en':'Compose message to {contact}', 'hi':'{contact} को संदेश लिखें', 'mr':'{contact} ला संदेश लिहा'}

_s("m.command_hint", "Try naming the action and its target, such as “open Downloads”. Say “show commands” for examples.", "काम और उसका लक्ष्य बताइए, जैसे “डाउनलोड खोलो”।", "कृती आणि तिचे लक्ष्य सांगा, जसे “डाउनलोड उघड”.")
_s("echo.slide.next", "Advance the PowerPoint slideshow", "अगली स्लाइड दिखाओ", "पुढची स्लाइड दाखव")
_s("echo.slide.previous", "Go back one slide", "पिछली स्लाइड दिखाओ", "मागची स्लाइड दाखव")
_s("r.need_slideshow", "Open one PowerPoint slide show and try again.", "एक पावरपॉइंट स्लाइड शो खोलें।", "एक पॉवरपॉइंट स्लाइड शो उघडा.")
_s("echo.learn.start", "Teach a new phrase", "नया वाक्य सिखाना", "नवीन वाक्य शिकवणे")
_s("q.learn_phrase", "Which phrase would you like to teach?", "कौन सा वाक्य सिखाना है?", "कोणते वाक्य शिकवायचे आहे?")

_s("echo.whatsapp.draft", "Draft for {contact}: {text} (not sending)", "{contact} के लिए ड्राफ्ट: {text} (नहीं भेजना)", "{contact} साठी ड्राफ्ट: {text} (पाठवायचे नाही)")
_s("echo.whatsapp.draft_to", "Compose an unsent draft for {contact}", "{contact} के लिए बिना भेजे ड्राफ्ट लिखें", "{contact} साठी न पाठवता ड्राफ्ट लिहा")
_s("echo.whatsapp.draft_prompt", "Compose an unsent WhatsApp draft", "व्हाट्सऐप पर बिना भेजे ड्राफ्ट लिखें", "व्हॉट्सॲपवर न पाठवता ड्राफ्ट लिहा")
