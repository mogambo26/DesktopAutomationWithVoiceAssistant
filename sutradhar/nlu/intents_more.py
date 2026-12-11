"""Third batch: screen translation, closing many windows, WhatsApp, attached files."""
from .intents import intent

intent("translate.screen", "low", """
en: translate my screen to {lang} | translate the screen to {lang} | translate this screen into {lang} | translate screen to {lang} | translate everything on my screen to {lang} | show my screen in {lang} | translate my screen into {lang} | translate this page to {lang}
hi: मेरी स्क्रीन को {lang} में अनुवाद करो | स्क्रीन का {lang} में अनुवाद करो | स्क्रीन को {lang} में बदलो | स्क्रीन {lang} में दिखाओ | स्क्रीन का अनुवाद {lang} में करो | मेरी स्क्रीन {lang} में अनुवाद करो | इस पेज को {lang} में अनुवाद करो
mr: माझी स्क्रीन {lang} मध्ये भाषांतर कर | स्क्रीनचे {lang} मध्ये भाषांतर कर | स्क्रीन {lang} मध्ये दाखव | स्क्रीन {lang} मध्ये बदल | माझ्या स्क्रीनचे {lang} मध्ये भाषांतर कर | हे पान {lang} मध्ये भाषांतर कर
rom: screen ko {lang} mein translate karo | meri screen {lang} mein dikhao
""")
intent("translate.live", "low", """
en: translate my live screen | translate my live sccreen | translate my screen live | start live translation | translate my live screen to {lang} | start live translation in {lang} | translate my screen live in {lang} | live translate to {lang} | keep translating my screen to {lang} | start live translation to {lang} | live translation in {lang} | translate my screen live to {lang}
hi: लाइव अनुवाद {lang} में शुरू करो | स्क्रीन को लाइव {lang} में अनुवाद करो | लाइव अनुवाद {lang} में चालू करो | स्क्रीन लाइव {lang} में अनुवाद करो
mr: लाइव्ह भाषांतर {lang} मध्ये सुरू कर | स्क्रीन लाइव्ह {lang} मध्ये भाषांतर कर | लाइव्ह भाषांतर {lang} मध्ये चालू कर
rom: live translation {lang} mein shuru karo
""")
intent("translate.stop", "low", """
en: stop translating | stop translation | clear the translation | remove the translation | hide the translation | show the original | stop live translation
hi: अनुवाद बंद करो | अनुवाद हटाओ | असली भाषा दिखाओ | लाइव अनुवाद बंद करो | अनुवाद रोको
mr: भाषांतर बंद कर | भाषांतर काढ | मूळ भाषा दाखव | लाइव्ह भाषांतर बंद कर | भाषांतर थांबव
rom: translation band karo
""")
intent("translate.text", "low", """
en: translate {text} to {lang} | translate {text} into {lang} | how do you say {text} in {lang} | what is {text} in {lang}
hi: {text} को {lang} में अनुवाद करो | {text} का {lang} में अनुवाद करो | {text} को {lang} में बोलो
mr: {text} चे {lang} मध्ये भाषांतर कर | {text} चं {lang} मध्ये भाषांतर कर | {text} {lang} मध्ये सांग
""")
intent("window.close_all", "high", """
en: close all windows | close every window | close all open windows | close all the windows | close all apps | close everything | close all open apps | close all my windows
hi: सब विंडो बंद करो | सारी विंडो बंद करो | सभी विंडो बंद करो | सब कुछ बंद करो | सारे ऐप बंद करो | सभी ऐप बंद करो | सारी विंडोज़ बंद करो
mr: सर्व विंडो बंद कर | सगळ्या विंडो बंद कर | सर्व ॲप्स बंद कर | सगळे बंद कर | सर्व विंडोज बंद कर
rom: sab window band karo | sab kuch band karo
""")
intent("window.close_except", "high", """
en: close all windows except {app} | close everything except {app} | close all other windows except {app} | close all apps except {app} | close all but {app} | close all windows but {app} | close every window except {app}
hi: {app} को छोड़कर सब बंद करो | {app} के अलावा सब विंडो बंद करो | {app} छोड़कर सब बंद करो | {app} को छोड़कर सारी विंडो बंद करो
mr: {app} सोडून सर्व बंद कर | {app} शिवाय सर्व विंडो बंद कर | {app} वगळता सर्व बंद कर | {app} सोडून सगळ्या विंडो बंद कर
rom: {app} chhodkar sab band karo
""")
intent("whatsapp.send", "high", """
en: send a {wa} message to {contact} saying {text} | send {wa} message to {contact} saying {text} | send a {wa} message to {contact} {text} | message {contact} on {wa} saying {text} | message {contact} on {wa} {text} | tell {contact} on {wa} {text} | send {contact} a {wa} message saying {text} | text {contact} on {wa} saying {text} | send {contact} a {wa} message {text} | {wa} {contact} saying {text} | send a {wa} to {contact} saying {text}
hi: {contact} को {wa} पर मैसेज भेजो {text} | {contact} को {wa} पर {text} भेजो | {wa} पर {contact} को {text} भेजो | {contact} को {wa} मैसेज भेजो {text} | {contact} को {wa} पर मैसेज करो {text} | {wa} पर {contact} को मैसेज भेजो {text} | {contact} को {wa} पर मैसेज भेजो कि {text} | {contact} को {wa} पर संदेश भेजो {text}
mr: {contact} ला {wa} वर मेसेज पाठव {text} | {contact} ला {wa} वर {text} पाठव | {wa} वर {contact} ला {text} पाठव | {contact} ला {wa} मेसेज पाठव {text} | {wa} वर {contact} ला मेसेज पाठव {text} | {contact} ला {wa} वर मेसेज कर {text} | {contact} ला {wa} वर मेसेज पाठव की {text} | {contact} ला {wa} वर संदेश पाठव {text}
rom: {contact} ko {wa} par message bhejo {text} | {contact} ko {wa} pe {text} bhejo | {contact} la {wa} var message pathav {text}
""")
intent("whatsapp.open", "low", """
en: open {wa} chat with {contact} | open chat with {contact} on {wa} | open {contact} chat on {wa} | open my {wa} chat with {contact}
hi: {wa} पर {contact} की चैट खोलो | {contact} की {wa} चैट खोलो | {wa} पर {contact} से चैट खोलो
mr: {wa} वर {contact} ची चॅट उघड | {contact} ची {wa} चॅट उघड | {wa} वर {contact} शी चॅट उघड
""")
intent("contacts.add", "low", """
en: save contact {name} number {number} | add contact {name} with number {number} | save {name} number {number} | save {name}'s number {number} | add {name} to contacts number {number}
hi: {name} का नंबर {number} सेव करो | कॉन्टैक्ट {name} नंबर {number} सेव करो | {name} का नंबर {number} जोड़ो
mr: {name} चा नंबर {number} सेव्ह कर | कॉन्टॅक्ट {name} नंबर {number} सेव्ह कर | {name} चा नंबर {number} जोडा
""")
intent("file.attach", "low", """
en: attach a file | upload a file | choose a file | select a file | i want to upload a file | let me pick a file | attach file
hi: फाइल अटैच करो | फाइल अपलोड करो | फाइल चुनो | एक फाइल चुनो | फाइल सेलेक्ट करो
mr: फाइल अटॅच कर | फाइल अपलोड कर | फाइल निवड | एक फाइल निवडा | फाइल सिलेक्ट कर
""")
intent("file.current", "low", """
en: which file do i have | what file is attached | is a file uploaded | did the file upload | do you have my file | what file did i upload | is my file there | which file is selected
hi: कौन सी फाइल है | क्या फाइल अपलोड हुई | कौन सी फाइल अपलोड की है | क्या आपको फाइल मिली | कौन सी फाइल चुनी है
mr: कोणती फाइल आहे | फाइल अपलोड झाली का | कोणती फाइल अपलोड केली | तुला फाइल मिळाली का | कोणती फाइल निवडली आहे
""")
intent("file.clear", "low", """
en: clear the file | remove the attached file | forget the file | detach the file | clear attached file
hi: फाइल हटाओ | अटैच की हुई फाइल हटाओ | फाइल भूल जाओ
mr: फाइल काढ | अटॅच केलेली फाइल काढ | फाइल विसर
""")
intent("learn.teach", "low", """
en: when i say {phrase} do {actions} | when i say {phrase} then {actions} | teach you {phrase} means {actions} | learn that {phrase} means {actions} | remember that {phrase} means {actions}
hi: जब मैं {phrase} बोलूँ तो {actions} करो | जब मैं {phrase} कहूँ तो {actions} | {phrase} का मतलब है {actions}
mr: मी {phrase} म्हणालो तर {actions} कर | जेव्हा मी {phrase} म्हणेन तेव्हा {actions} | {phrase} म्हणजे {actions}
""")

intent("file.find", "low", """
en: search for a file called {query} in {location} | search for a file called {query} | find files named {query} in {location} | find files named {query} | search my files for {query} | find the file {query} | search files for {query} in {location}
hi: {query} नाम की फाइल खोजो | {location} में {query} नाम की फाइल खोजो
mr: {query} नावाची फाइल शोध | {location} मध्ये {query} नावाची फाइल शोध
""")
intent("file.find_content", "low", """
en: find files containing {query} in {location} | find files containing {query} | search file contents for {query}
hi: {query} वाली फाइलें खोजो
mr: {query} असलेल्या फाइल्स शोध
""")
intent("files.navigate", "low", """
en: go to folder {location} | navigate to folder {location} | browse folder {location}
hi: {location} फोल्डर दिखाओ
mr: {location} फोल्डर दाखव
""")
intent("learn.list_phrases", "low", """
en: what have you learned | show my learned commands | list learned phrases
hi: तुमने क्या सीखा | सीखे हुए कमांड दिखाओ
mr: तू काय शिकलास | शिकलेल्या आज्ञा दाखव
""")

intent("whatsapp.compose", "low", """
en: send a {wa} message | message someone on {wa}
hi: {wa} पर मैसेज भेजो
mr: {wa} वर संदेश पाठव
""")

intent("whatsapp.read", "low", """
en: read messages from {contact} on {wa} | read {wa} messages from {contact} | show messages from {contact} on {wa}
hi: {wa} पर {contact} के मैसेज पढ़ो
mr: {wa} वर {contact} चे मेसेज वाच
""")
intent("desktop.inspect", "low", """
en: list screen controls | what can i click | inspect active window | show available controls
hi: स्क्रीन के कंट्रोल दिखाओ | विंडो के बटन दिखाओ
mr: स्क्रीनचे कंट्रोल दाखव | विंडोचे बटण दाखव
""")
intent("desktop.invoke", "high", """
en: click control {label} | activate control {label} | press button {label}
hi: {label} बटन पर क्लिक करो
mr: {label} बटणावर क्लिक कर
""")

intent("whatsapp.compose_to", "low", """
en: send a message to {contact} on {wa} | message {contact} on {wa}
hi: {wa} पर {contact} को मैसेज भेजो
mr: {wa} वर {contact} ला मेसेज पाठव
""")

intent("slide.next", "low", """
en: next slide | go to the next slide
hi: अगली स्लाइड दिखाओ
mr: पुढची स्लाइड दाखव
""")
intent("slide.previous", "low", """
en: previous slide | go back one slide
hi: पिछली स्लाइड दिखाओ
mr: मागची स्लाइड दाखव
""")

intent("learn.start", "low", """
en: teach a phrase | teach a new phrase
hi: नया वाक्य सिखाना है
mr: नवीन वाक्य शिकवायचे आहे
""")

intent("whatsapp.draft", "low", """
en: compose a message to {contact} on {wa} saying {text} | draft a {wa} message to {contact} saying {text}
hi: {wa} पर {contact} के लिए ड्राफ्ट लिखो {text}
mr: {wa} वर {contact} साठी ड्राफ्ट लिहा {text}
""")
intent("whatsapp.draft_to", "low", """
en: compose a message to {contact} on {wa} | draft a {wa} message to {contact}
hi: {wa} पर {contact} के लिए ड्राफ्ट लिखो
mr: {wa} वर {contact} साठी ड्राफ्ट लिहा
""")
intent("whatsapp.draft_prompt", "low", """
en: compose msg on {wa} | compose a {wa} message | draft a {wa} message
hi: {wa} पर ड्राफ्ट लिखो
mr: {wa} वर ड्राफ्ट लिहा
""")

intent("bluetooth.status", "low", """
en: bluetooth status | check bluetooth | is bluetooth on
hi: ब्लूटूथ स्टेटस | ब्लूटूथ चालू है क्या
mr: ब्लूटूथ स्थिती | ब्लूटूथ चालू आहे का
rom: bluetooth status | bluetooth check karo
""")
intent("bluetooth.on", "medium", """
en: turn on bluetooth | enable bluetooth | start bluetooth
hi: ब्लूटूथ चालू करो | ब्लूटूथ ऑन करो
mr: ब्लूटूथ चालू कर | ब्लूटूथ ऑन कर
rom: bluetooth chalu karo | bluetooth on karo
""")
intent("bluetooth.off", "medium", """
en: turn off bluetooth | disable bluetooth | stop bluetooth
hi: ब्लूटूथ बंद करो | ब्लूटूथ ऑफ करो
mr: ब्लूटूथ बंद कर | ब्लूटूथ ऑफ कर
rom: bluetooth band karo | bluetooth off karo
""")
intent("wifi.status", "low", """
en: wifi status | check wifi | is wifi on | wifi connected
hi: वाईफाई स्टेटस | वाईफाई चालू है क्या | वाईफाई कनेक्टेड है
mr: वायफाय स्थिती | वायफाय चालू आहे का | वायफाय कनेक्टेड आहे
rom: wifi status | wifi check karo
""")
intent("wifi.on", "medium", """
en: turn on wifi | enable wifi | start wifi
hi: वाईफाई चालू करो | वाईफाई ऑन करो
mr: वायफाय चालू कर | वायफाय ऑन कर
rom: wifi chalu karo | wifi on karo
""")
intent("wifi.off", "medium", """
en: turn off wifi | disable wifi | stop wifi
hi: वाईफाई बंद करो | वाईफाई ऑफ करो
mr: वायफाय बंद कर | वायफाय ऑफ कर
rom: wifi band karo | wifi off karo
""")
intent("airplane_mode.status", "low", """
en: airplane mode status | flight mode status | is airplane mode on
hi: एयरप्लेन मोड स्टेटस | फ्लाइट मोड चालू है क्या
mr: एअरप्लेन मोड स्थिती | फ्लाइट मोड चालू आहे का
rom: airplane mode status | flight mode check karo
""")
intent("airplane_mode.on", "medium", """
en: turn on airplane mode | enable flight mode | airplane mode on
hi: एयरप्लेन मोड चालू करो | फ्लाइट मोड ऑन करो
mr: एअरप्लेन मोड चालू कर | फ्लाइट मोड ऑन कर
rom: airplane mode chalu karo | flight mode on karo
""")
intent("airplane_mode.off", "medium", """
en: turn off airplane mode | disable flight mode | airplane mode off
hi: एयरप्लेन मोड बंद करो | फ्लाइट मोड ऑफ करो
mr: एअरप्लेन मोड बंद कर | फ्लाइट मोड ऑफ कर
rom: airplane mode band karo | flight mode off karo
""")

intent("whatsapp.voice_send", "high", """
en: send a {wa} voice message to {contact} | send {wa} message to {contact} by voice | message {contact} on {wa} using voice | voice message {contact} on {wa} | send voice message to {contact} on {wa}
hi: {contact} को {wa} पर आवाज से संदेश भेजो | {wa} पर {contact} को आवाज से मैसेज भेजो | {contact} को {wa} पर बोलकर मैसेज भेजो
mr: {contact} ला {wa} वर आवाजाने मेसेज पाठव | {wa} वर {contact} ला आवाजाने मेसेज पाठव | {contact} ला {wa} वर बोलून मेसेज पाठव
rom: {contact} ko {wa} par awaz se message bhejo | voice message {contact} on {wa}
""")

intent("whatsapp.voice_compose", "high", """
en: compose a voice message on {wa} | send a voice message on {wa} | voice message on {wa} | message someone on {wa} by voice | voice compose {wa} message
hi: {wa} पर आवाज से संदेश लिखो | {wa} पर आवाज से मैसेज करो | आवाज से {wa} मेसेज लिखो
mr: {wa} वर आवाजाने मेसेज लिहा | {wa} वर आवाजाने मेसेज कर | आवाजाने {wa} मेसेज लिहा
rom: {wa} par awaz se message likho | voice compose on {wa}
""")
