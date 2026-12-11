"""Canonical intents and the phrases that trigger them.

Format per language line:  ``lang: phrase | phrase | phrase``
  * ``{slot}`` captures words (validated by the slot processors in parser.py)
  * ``=> key=value`` fixes a slot (e.g. ``copy => key=ctrl+c``)
  * ``rom`` = Hindi/Marathi typed in Latin letters ("Hinglish"), which STT never produces
    but keyboards do.

The same format is used by plugins (see ``plugins/example_plugin.py``) so anybody can teach
Sutradhar a new command in all three languages.
"""
from __future__ import annotations

# intent -> (risk, text). risk: low | medium | high
CATALOG: dict[str, tuple[str, str]] = {}


def intent(name: str, risk: str, text: str):
    CATALOG[name] = (risk, text)


intent("app.open", "low", """
en: open {app} | launch {app} | start {app} | run {app} | open up {app} | open the {app} | bring up {app} | open the {app} app
hi: {app} खोलो | {app} खोलिए | {app} खोल दो | {app} खोल | {app} खोलें | {app} चालू करो | {app} चालू कर दो | {app} चलाओ | {app} शुरू करो | {app} ओपन करो | {app} स्टार्ट करो | {app} लॉन्च करो
mr: {app} उघड | {app} उघडा | {app} उघडून दे | {app} सुरू कर | {app} सुरू करा | {app} चालू कर | {app} चालू करा | {app} ओपन कर | {app} ओपन करा | {app} स्टार्ट कर | {app} लाँच कर
rom: kholo {app} | chalu karo {app} | {app} kholo | {app} khol do | {app} khol | {app} chalu karo | {app} open karo | {app} start karo | {app} ughad | {app} ughda | {app} suru kar | {app} chalu kar | {app} open kar
""")
intent("app.close", "medium", """
en: close {app} | quit {app} | exit {app} | terminate {app} | close the {app} | shut {app}
hi: {app} बंद करो | {app} बंद कर दो | {app} बंद कर | {app} बंद करें | {app} को बंद करो | {app} को बंद कर दो | {app} क्लोज करो | {app} बंद करिए
mr: {app} बंद कर | {app} बंद करा | {app} बंद करून टाक | {app} ला बंद कर | {app} क्लोज कर | {app} बंद करून टाका
rom: {app} band karo | {app} band kar | {app} band kar do | {app} close karo | {app} band kara
""")
intent("web.search", "low", """
en: search for {query} | search {query} | google {query} | search google for {query} | look up {query} | search the web for {query} | find {query} on google | search on google {query}
hi: {query} सर्च करो | {query} खोजो | {query} गूगल करो | {query} के बारे में खोजो | गूगल पर {query} सर्च करो | गूगल पर {query} खोजो | {query} ढूंढो | सर्च करो {query}
mr: {query} शोध | {query} शोधा | {query} सर्च कर | {query} सर्च करा | गूगलवर {query} शोध | गूगलवर {query} सर्च कर | {query} शोधून दे | {query} बद्दल शोध | सर्च कर {query}
rom: {query} search karo | {query} search kar | {query} google karo | {query} dhundo | {query} shodh | search karo {query}
""")
intent("web.youtube_search", "low", """
en: search {query} on youtube | search youtube for {query} | youtube search {query} | find {query} on youtube
hi: यूट्यूब पर {query} सर्च करो | यूट्यूब पर {query} खोजो | {query} यूट्यूब पर खोजो | {query} यूट्यूब पर सर्च करो
mr: यूट्यूबवर {query} शोध | यूट्यूबवर {query} सर्च कर | {query} यूट्यूबवर शोध | युट्युबवर {query} शोध
rom: youtube par {query} search karo | {query} youtube par dhundo
""")
intent("web.youtube_play", "low", """
en: play {query} on youtube | youtube play {query} | play {query} youtube | play {query} | play the song {query} | play song {query}
hi: यूट्यूब पर {query} बजाओ | यूट्यूब पर {query} चलाओ | {query} यूट्यूब पर चलाओ | {query} बजाओ | {query} गाना बजाओ | गाना {query} बजाओ | {query} लगाओ | {query} गाना लगाओ | गाना {query} लगाओ
mr: यूट्यूबवर {query} लाव | {query} यूट्यूबवर लाव | {query} वाजव | {query} लाव | {query} गाणे लाव | गाणे {query} लाव | {query} गाणं लाव | {query} लावा
rom: {query} bajao | {query} laga do | {query} lagao | {query} laav | play karo {query} | {query} play karo
""")
intent("web.open", "low", """
en: go to {site} | browse to {site} | open website {site} | visit {site} | open the website {site}
hi: {site} वेबसाइट खोलो | वेबसाइट {site} खोलो | {site} साइट खोलो
mr: {site} वेबसाइट उघड | वेबसाइट {site} उघड | {site} साइट उघड
rom: {site} website kholo | website {site} kholo
""")
intent("media.play_pause", "low", """
en: pause | resume | play | pause music | pause the music | resume music | play music | pause the video | pause the song | play pause | stop the music | stop music | continue
hi: गाना रोको | गाना पॉज करो | पॉज करो | पॉज | गाना चालू करो | गाना शुरू करो | गाना चला दो | प्ले करो | रिज्यूम करो | म्यूजिक रोको | म्यूजिक चालू करो | वीडियो रोको | वीडियो चलाओ
mr: गाणे थांबव | गाणं थांबव | गाणे बंद कर | पॉज कर | पॉज | गाणे सुरू कर | गाणं सुरू कर | गाणे चालू कर | प्ले कर | म्युझिक थांबव | व्हिडिओ थांबव | व्हिडिओ सुरू कर
rom: gana roko | gana band karo | pause karo | gana chalu karo | play karo | gaana roko
""")
intent("media.next", "low", """
en: next song | next track | skip | skip this song | next | skip song | play next
hi: अगला गाना | अगला गाना चलाओ | अगला | गाना बदलो | अगला गाना लगाओ | अगला गाना बजाओ
mr: पुढचे गाणे | पुढचं गाणं | पुढचे गाणे लाव | पुढचा | गाणे बदल | पुढचं गाणं लाव
rom: agla gana | next gana | agla gaana | agla gana lagao
""")
intent("media.prev", "low", """
en: previous song | previous track | go back a song | last song | previous
hi: पिछला गाना | पिछला | पहले वाला गाना | पिछला गाना लगाओ
mr: मागचे गाणे | मागचं गाणं | मागचा | आधीचे गाणे | मागचं गाणं लाव
rom: pichla gana | previous gana | pichla gaana
""")
intent("volume.up", "low", """
en: volume up | turn up the volume | increase volume | increase the volume | louder | raise the volume | turn it up | make it louder | sound up
hi: आवाज बढ़ाओ | आवाज बढ़ा दो | आवाज तेज करो | आवाज़ तेज़ करो | वॉल्यूम बढ़ाओ | आवाज ज्यादा करो | आवाज तेज कर दो | आवाज बढ़ाइए | वॉल्यूम तेज करो | वॉल्यूम बढ़ा दो
mr: आवाज वाढव | आवाज वाढवा | आवाज जास्त कर | आवाज मोठा कर | आवाज मोठी कर | व्हॉल्यूम वाढव | आवाज वाढवून दे | आवाज मोठा करा | व्हॉल्यूम वाढवा
rom: awaz badhao | volume badhao | awaz tez karo | awaz vadhav | volume badha | awaaz badhao | volume up karo
""")
intent("volume.down", "low", """
en: volume down | lower the volume | decrease volume | decrease the volume | reduce volume | quieter | turn down the volume | turn it down | make it quieter | sound down
hi: आवाज कम करो | आवाज कम कर दो | आवाज घटाओ | वॉल्यूम कम करो | आवाज धीमी करो | आवाज धीरे करो | वॉल्यूम घटाओ | आवाज कम करें | वॉल्यूम कम कर दो
mr: आवाज कमी कर | आवाज कमी करा | आवाज कमी करून टाक | आवाज हळू कर | आवाज हळू करा | व्हॉल्यूम कमी कर | व्हॉल्यूम कमी करा | आवाज कमी करून दे
rom: awaz kam karo | volume kam karo | awaz kam kar | awaz halu kar | awaaz kam karo | volume down karo
""")
intent("volume.set", "low", """
en: set volume to {level} | volume {level} | volume to {level} | set the volume to {level} | set volume {level} percent | set the volume to {level} percent | volume at {level}
hi: आवाज {level} करो | आवाज {level} कर दो | वॉल्यूम {level} करो | आवाज {level} प्रतिशत करो | वॉल्यूम {level} प्रतिशत करो | आवाज {level} पर सेट करो | आवाज {level} परसेंट करो
mr: आवाज {level} कर | आवाज {level} करा | व्हॉल्यूम {level} कर | आवाज {level} टक्के कर | व्हॉल्यूम {level} टक्के कर | आवाज {level} वर सेट कर
rom: awaz {level} karo | volume {level} karo | awaaz {level} karo | awaz {level} kar
""")
intent("volume.mute", "low", """
en: mute | mute the sound | mute volume | silence | mute it | mute the volume | mute audio
hi: म्यूट करो | म्यूट कर दो | आवाज बंद करो | आवाज बंद कर दो | आवाज म्यूट करो | म्यूट
mr: म्यूट कर | म्यूट करा | आवाज बंद कर | आवाज बंद करा | आवाज म्यूट कर | म्यूट
rom: mute karo | awaz band karo | mute kar | awaaz band karo
""")
intent("volume.unmute", "low", """
en: unmute | unmute the sound | unmute volume | unmute it | sound on | unmute audio
hi: अनम्यूट करो | आवाज चालू करो | आवाज चालू कर दो | आवाज वापस लाओ | अनम्यूट
mr: अनम्यूट कर | आवाज चालू कर | आवाज सुरू कर | आवाज परत आण | अनम्यूट
rom: unmute karo | awaz chalu karo | awaaz chalu karo
""")
intent("brightness.up", "low", """
en: brightness up | increase brightness | increase the brightness | brighter | raise brightness | make it brighter
hi: ब्राइटनेस बढ़ाओ | ब्राइटनेस बढ़ा दो | रोशनी बढ़ाओ | स्क्रीन तेज करो | ब्राइटनेस तेज करो
mr: ब्राइटनेस वाढव | ब्राइटनेस वाढवा | उजेड वाढव | स्क्रीन उजळ कर | ब्राइटनेस जास्त कर
rom: brightness badhao | brightness tez karo | brightness vadhav
""")
intent("brightness.down", "low", """
en: brightness down | decrease brightness | decrease the brightness | dimmer | lower brightness | reduce brightness | make it dimmer
hi: ब्राइटनेस कम करो | ब्राइटनेस घटाओ | रोशनी कम करो | स्क्रीन धीमी करो | ब्राइटनेस कम कर दो
mr: ब्राइटनेस कमी कर | ब्राइटनेस कमी करा | उजेड कमी कर | स्क्रीन मंद कर | ब्राइटनेस कमी करून टाक
rom: brightness kam karo | brightness ghatao | brightness kami kar
""")
intent("brightness.set", "low", """
en: set brightness to {level} | brightness {level} | brightness to {level} | set the brightness to {level} | set brightness {level} percent
hi: ब्राइटनेस {level} करो | ब्राइटनेस {level} कर दो | ब्राइटनेस {level} प्रतिशत करो | ब्राइटनेस {level} परसेंट करो
mr: ब्राइटनेस {level} कर | ब्राइटनेस {level} करा | ब्राइटनेस {level} टक्के कर
rom: brightness {level} karo | brightness {level} kar
""")
intent("window.minimize", "low", """
en: minimize | minimize window | minimize this window | minimise | minimise window
hi: विंडो छोटी करो | मिनिमाइज करो | मिनिमाइज कर दो | विंडो मिनिमाइज करो | विंडो छोटा करो
mr: विंडो लहान कर | मिनिमाइझ कर | मिनिमाइज कर | विंडो मिनिमाइझ कर
rom: minimize karo | window chhoti karo
""")
intent("window.maximize", "low", """
en: maximize | maximize window | maximize this window | maximise | make it bigger | full window
hi: विंडो बड़ी करो | मैक्सिमाइज करो | विंडो मैक्सिमाइज करो | विंडो बड़ा करो | विंडो बडी करो
mr: विंडो मोठी कर | मॅक्सिमाइझ कर | विंडो मॅक्सिमाइझ कर | विंडो मोठा कर | मैक्सिमाइज कर
rom: maximize karo | window badi karo
""")
intent("window.close", "medium", """
en: close window | close this window | close the window | close current window | close this
hi: विंडो बंद करो | यह विंडो बंद करो | इस विंडो को बंद करो | विंडो बंद कर दो | ये विंडो बंद करो
mr: विंडो बंद कर | ही विंडो बंद कर | ही विंडो बंद करा | विंडो बंद करा
rom: window band karo | yeh window band karo
""")
intent("window.show_desktop", "low", """
en: show desktop | minimize all | minimize all windows | show the desktop | go to desktop
hi: डेस्कटॉप दिखाओ | सब विंडो छोटी करो | सब मिनिमाइज करो | डेस्कटॉप पर जाओ
mr: डेस्कटॉप दाखव | सगळ्या विंडो लहान कर | सर्व मिनिमाइझ कर | डेस्कटॉप दाखवा | डेस्कटॉपवर जा
rom: desktop dikhao | sab minimize karo | desktop dakhav
""")
intent("window.switch", "low", """
en: switch window | next window | switch windows | alt tab | change window
hi: विंडो बदलो | दूसरी विंडो पर जाओ | अगली विंडो | विंडो स्विच करो
mr: विंडो बदल | दुसऱ्या विंडोवर जा | पुढची विंडो | विंडो स्विच कर
rom: window badlo | agli window
""")
intent("window.focus", "low", """
en: switch to {app} | go to the {app} window | focus {app} | show {app} | bring {app} to front
hi: {app} पर जाओ | {app} पर स्विच करो | {app} दिखाओ | {app} विंडो पर जाओ
mr: {app} वर जा | {app} वर स्विच कर | {app} दाखव | {app} विंडोवर जा
rom: {app} par jao | {app} par switch karo | {app} dikhao
""")
intent("window.snap_left", "low", """
en: snap left | snap window left | move window to the left | snap this window left | window left
hi: विंडो बाईं तरफ करो | विंडो बाएं करो | विंडो बाईं ओर करो | विंडो लेफ्ट करो
mr: विंडो डावीकडे कर | विंडो डाव्या बाजूला कर | विंडो लेफ्ट कर
rom: window left karo | window baayen karo
""")
intent("window.snap_right", "low", """
en: snap right | snap window right | move window to the right | snap this window right | window right
hi: विंडो दाईं तरफ करो | विंडो दाएं करो | विंडो दाईं ओर करो | विंडो राइट करो
mr: विंडो उजवीकडे कर | विंडो उजव्या बाजूला कर | विंडो राइट कर
rom: window right karo | window daayen karo
""")
intent("screen.screenshot", "low", """
en: take a screenshot | screenshot | capture screen | capture the screen | take screenshot | screen shot | take a screen shot | grab the screen
hi: स्क्रीनशॉट लो | स्क्रीनशॉट ले लो | स्क्रीन कैप्चर करो | स्क्रीनशॉट निकालो | स्क्रीनशॉट | स्क्रीन शॉट लो | स्क्रीनशॉट खींचो
mr: स्क्रीनशॉट घे | स्क्रीनशॉट काढ | स्क्रीनशॉट घ्या | स्क्रीनशॉट | स्क्रीन शॉट घे | स्क्रीनशॉट काढा
rom: screenshot lo | screenshot le | screenshot kadh | screenshot nikalo
""")
intent("screen.read", "low", """
en: read the screen | read screen | what is on my screen | what's on the screen | extract text from screen | read what's on screen
hi: स्क्रीन पढ़ो | स्क्रीन पर क्या है | स्क्रीन का टेक्स्ट निकालो | स्क्रीन पढ़कर सुनाओ | स्क्रीन पर क्या लिखा है
mr: स्क्रीन वाच | स्क्रीनवर काय आहे | स्क्रीनवरील मजकूर काढ | स्क्रीन वाचून दाखव | स्क्रीनवर काय लिहिले आहे
rom: screen padho | screen par kya hai | screen vach
""")
intent("input.press", "medium", """
en: copy => key=ctrl+c | paste => key=ctrl+v | cut => key=ctrl+x | undo => key=ctrl+z | redo => key=ctrl+y | select all => key=ctrl+a | copy this => key=ctrl+c | paste it => key=ctrl+v | press {key} | hit {key} | press the {key} key | hit the {key} key | {key} key | press {key} key
hi: {key} दबाओ | {key} प्रेस करो | {key} की दबाओ | {key} करो | {key} कर दो
mr: {key} दाबा | {key} दाब | {key} प्रेस कर | {key} की दाबा | {key} कर | {key} करा
rom: {key} dabao | {key} press karo | {key} karo
""")
intent("screen.click_text", "medium", """
en: click on {text} | click the {text} button | click {text} | tap {text} | press the {text} button | hit the {text} button
hi: {text} पर क्लिक करो | {text} क्लिक करो | {text} बटन दबाओ | {text} पर क्लिक कर दो | {text} बटन पर क्लिक करो | {text} दबाओ
mr: {text} वर क्लिक कर | {text} क्लिक कर | {text} बटण दाब | {text} दाबा | {text} वर क्लिक करा | {text} बटण दाबा
rom: {text} par click karo | {text} click karo | {text} var click kar
""")
intent("input.click", "medium", """
en: click | left click | double click => button=double | right click => button=right | mouse click
hi: क्लिक करो | डबल क्लिक करो => button=double | राइट क्लिक करो => button=right | माउस क्लिक करो
mr: क्लिक कर | डबल क्लिक कर => button=double | राइट क्लिक कर => button=right | माउस क्लिक कर
rom: click karo | double click karo => button=double | right click karo => button=right
""")
intent("input.type", "medium", """
en: type {text} | write {text} | type out {text} | dictate {text} | type in {text}
hi: {text} टाइप करो | लिखो {text} | टाइप करो {text} | {text} लिखो | {text} टाइप कर दो
mr: {text} टाइप कर | लिही {text} | {text} लिही | टाइप कर {text} | {text} टाइप करा
rom: {text} type karo | type karo {text} | likho {text} | {text} likho
""")
intent("input.scroll", "low", """
en: scroll down => dir=down | scroll up => dir=up | page down => dir=down | page up => dir=up | scroll down a bit => dir=down
hi: नीचे स्क्रोल करो => dir=down | ऊपर स्क्रोल करो => dir=up | नीचे जाओ => dir=down | ऊपर जाओ => dir=up
mr: खाली स्क्रोल कर => dir=down | वर स्क्रोल कर => dir=up | खाली जा => dir=down | वर जा => dir=up
rom: neeche scroll karo => dir=down | upar scroll karo => dir=up
""")
intent("clipboard.read", "low", """
en: read clipboard | what's in my clipboard | what is in my clipboard | read my clipboard | show clipboard
hi: क्लिपबोर्ड पढ़ो | क्लिपबोर्ड में क्या है | क्लिपबोर्ड दिखाओ
mr: क्लिपबोर्ड वाच | क्लिपबोर्डमध्ये काय आहे | क्लिपबोर्ड दाखव
rom: clipboard padho | clipboard dikhao
""")
intent("system.lock", "low", """
en: lock the computer | lock computer | lock screen | lock my pc | lock pc | lock | lock the screen | lock my computer | lock the pc
hi: कंप्यूटर लॉक करो | पीसी लॉक करो | स्क्रीन लॉक करो | लॉक करो | लैपटॉप लॉक करो | कंप्यूटर लॉक कर दो
mr: कॉम्प्युटर लॉक कर | पीसी लॉक कर | स्क्रीन लॉक कर | लॉक कर | लॅपटॉप लॉक कर | कॉम्प्युटर लॉक करा
rom: lock karo | pc lock karo | computer lock karo | lock kar
""")
intent("system.sleep", "medium", """
en: sleep | put the computer to sleep | sleep mode | go to sleep | put my pc to sleep | put the pc to sleep
hi: कंप्यूटर स्लीप करो | स्लीप मोड चालू करो | स्लीप करो | पीसी स्लीप करो | कंप्यूटर को सुला दो
mr: कॉम्प्युटर स्लीप कर | स्लीप मोड | स्लीप कर | पीसी स्लीप कर | स्लीप मोड चालू कर
rom: sleep karo | computer sleep karo | pc sleep karo
""")
intent("system.shutdown", "high", """
en: shut down | shutdown | shut down the computer | turn off the computer | turn off pc | shut down my pc | power off | turn off my computer | shut down the pc | shutdown the computer
hi: कंप्यूटर बंद करो | पीसी बंद करो | शटडाउन करो | लैपटॉप बंद करो | कंप्यूटर शट डाउन करो | कंप्यूटर बंद कर दो | शटडाउन
mr: कॉम्प्युटर बंद कर | पीसी बंद कर | शटडाउन कर | लॅपटॉप बंद कर | कॉम्प्युटर बंद करा | शटडाउन
rom: shutdown karo | computer band karo | pc band karo | laptop band karo
""")
intent("system.restart", "high", """
en: restart | reboot | restart the computer | restart my pc | restart the pc | reboot the computer | restart computer
hi: कंप्यूटर रीस्टार्ट करो | रीस्टार्ट करो | पीसी रीस्टार्ट करो | कंप्यूटर दोबारा चालू करो | रीबूट करो | रीस्टार्ट
mr: कॉम्प्युटर रीस्टार्ट कर | रीस्टार्ट कर | पीसी रीस्टार्ट कर | रीबूट कर | रीस्टार्ट
rom: restart karo | computer restart karo | pc restart karo
""")
intent("system.cancel_shutdown", "low", """
en: cancel shutdown | abort shutdown | cancel restart | cancel the shutdown | stop shutdown
hi: शटडाउन रद्द करो | शटडाउन कैंसल करो | रीस्टार्ट रद्द करो | शटडाउन रोको
mr: शटडाउन रद्द कर | शटडाउन कॅन्सल कर | रीस्टार्ट रद्द कर | शटडाउन थांबव
rom: shutdown cancel karo | shutdown roko
""")
intent("system.battery", "low", """
en: battery | battery status | how much battery | how much battery is left | battery level | check battery | how is my battery
hi: बैटरी कितनी है | बैटरी कितनी बची है | बैटरी स्टेटस | बैटरी | बैटरी कितने परसेंट है | बैटरी चेक करो
mr: बॅटरी किती आहे | बॅटरी किती राहिली आहे | बॅटरी स्टेटस | बॅटरी | बॅटरी किती टक्के आहे | बॅटरी चेक कर
rom: battery kitni hai | battery kitni bachi hai | battery status | battery kiti aahe
""")
intent("system.stats", "low", """
en: cpu usage | system status | how is my computer | ram usage | memory usage | system info | how is my pc doing | system stats
hi: सीपीयू कितना है | सिस्टम स्टेटस | कंप्यूटर की स्थिति बताओ | रैम कितनी इस्तेमाल हो रही है | सिस्टम इन्फो | सीपीयू यूसेज
mr: सीपीयू किती आहे | सिस्टम स्टेटस | कॉम्प्युटरची स्थिती सांग | रॅम किती वापरली आहे | सिस्टम इन्फो | सीपीयू यूसेज
rom: cpu kitna hai | system status batao | ram kitni use ho rahi hai
""")
intent("files.open_folder", "low", """
en: open {folder} folder | open my {folder} | show my {folder} | open the {folder} folder | open my {folder} folder | show {folder} folder
hi: {folder} फोल्डर खोलो | मेरे {folder} खोलो | {folder} फोल्डर दिखाओ | मेरा {folder} फोल्डर खोलो
mr: {folder} फोल्डर उघड | माझे {folder} उघड | {folder} फोल्डर दाखव | माझा {folder} फोल्डर उघड
rom: {folder} folder kholo | mere {folder} kholo | {folder} folder dikhao
""")
intent("files.search", "low", """
en: find file {query} | search files for {query} | find {query} file | find my file {query} | search for file {query} | where is my file {query}
hi: {query} फाइल ढूंढो | फाइल {query} खोजो | {query} फाइल खोजो | मेरी फाइल {query} ढूंढो
mr: {query} फाइल शोध | फाइल {query} शोध | {query} फाइल शोधा | माझी फाइल {query} शोध
rom: {query} file dhundo | file {query} dhundo
""")
intent("notes.add", "low", """
en: note {text} | take a note {text} | make a note {text} | remember {text} | note down {text} | add note {text} | remember that {text} | take a note that {text} | add a note {text}
hi: नोट करो {text} | {text} नोट करो | नोट लिखो {text} | याद रखो {text} | {text} याद रखो | नोट बनाओ {text}
mr: नोंद कर {text} | {text} नोंद कर | {text} लक्षात ठेव | लक्षात ठेव {text} | नोट कर {text} | {text} नोट कर | नोंद करा {text}
rom: note karo {text} | {text} note karo | yaad rakho {text} | {text} lakshat thev
""")
intent("notes.list", "low", """
en: show my notes | read my notes | what are my notes | list notes | read notes | show notes | my notes
hi: मेरे नोट्स दिखाओ | नोट्स पढ़ो | नोट्स दिखाओ | मेरे नोट्स पढ़ो | मेरे नोट्स
mr: माझ्या नोट्स दाखव | नोट्स वाच | नोट्स दाखव | माझे नोट्स वाच | माझे नोट्स
rom: notes dikhao | notes padho | mere notes
""")
intent("notes.clear", "medium", """
en: clear my notes | delete all notes | clear all notes | delete my notes | erase notes
hi: सारे नोट्स मिटाओ | सब नोट्स हटाओ | नोट्स मिटाओ | सारे नोट्स हटाओ
mr: सर्व नोट्स पुसून टाक | सगळे नोट्स डिलीट कर | नोट्स डिलीट कर | सर्व नोट्स डिलीट कर
rom: sab notes hatao | notes delete karo
""")
intent("timer.set", "low", """
en: set a timer for {duration} | set timer for {duration} | timer for {duration} | set a {duration} timer | start a timer for {duration} | start a {duration} timer | timer {duration} | remind me in {duration}
hi: {duration} का टाइमर लगाओ | {duration} का टाइमर सेट करो | टाइमर {duration} का लगाओ | {duration} बाद याद दिलाओ | {duration} में याद दिलाना | {duration} का टाइमर चालू करो | {duration} का टाइमर लगा दो
mr: {duration} चा टायमर लाव | {duration} चा टायमर सेट कर | टायमर {duration} चा लाव | {duration} नंतर आठवण करून दे | {duration} नंतर आठवण कर | {duration} टायमर लाव | {duration} चा टायमर लावा
rom: {duration} ka timer lagao | {duration} baad yaad dilao | {duration} cha timer lav | timer {duration} ka lagao
""")
intent("reminder.set", "low", """
en: remind me to {text} in {duration} | remind me in {duration} to {text} | set a reminder to {text} in {duration}
hi: {duration} बाद {text} याद दिलाना | {duration} बाद मुझे {text} याद दिलाना | {duration} बाद {text} याद दिलाओ | {duration} में {text} याद दिलाना
mr: {duration} नंतर {text} आठवण करून दे | {duration} नंतर मला {text} आठवण करून दे | {duration} नंतर {text} ची आठवण करून दे
rom: {duration} baad {text} yaad dilao | {duration} baad mujhe {text} yaad dilana
""")
intent("timer.cancel", "low", """
en: cancel timer | cancel the timer | stop the timer | cancel all timers | delete timer
hi: टाइमर रद्द करो | टाइमर बंद करो | टाइमर हटाओ | सारे टाइमर रद्द करो
mr: टायमर रद्द कर | टायमर बंद कर | टायमर काढून टाक | सर्व टायमर रद्द कर
rom: timer cancel karo | timer band karo
""")
intent("info.time", "low", """
en: what time is it | what's the time | tell me the time | time | current time | what is the time | whats the time
hi: कितने बजे हैं | समय क्या हुआ है | टाइम क्या हुआ | अभी कितने बजे हैं | समय बताओ | टाइम बताओ | क्या समय हुआ है | कितना बजा है
mr: किती वाजले | किती वाजले आहेत | वेळ काय झाली | वेळ सांग | टाइम सांग | आत्ता किती वाजले | किती वाजलेत
rom: kitne baje hain | time kya hua | kiti vajle | time batao
""")
intent("info.date", "low", """
en: what's the date | what day is it | today's date | what is today's date | what is the date today | what is the date | date | what's today's date
hi: आज की तारीख क्या है | आज कौन सा दिन है | तारीख बताओ | आज कौन सी तारीख है | आज क्या वार है | आज क्या तारीख है | आज कौन सा वार है
mr: आजची तारीख काय आहे | आज कोणता वार आहे | आज कोणता दिवस आहे | तारीख सांग | आज कोणती तारीख आहे | आजची तारीख सांग
rom: aaj ki tarikh kya hai | aaj kaun sa din hai | aajchi tarikh kai aahe | tarikh batao
""")
intent("info.weather", "low", """
en: what's the weather | weather in {city} | how's the weather in {city} | weather | what is the weather like in {city} | what's the weather in {city} | how is the weather | what is the weather | weather today | weather forecast
hi: मौसम कैसा है | {city} का मौसम | {city} में मौसम कैसा है | मौसम बताओ | आज का मौसम | आज मौसम कैसा है
mr: हवामान कसे आहे | {city} चे हवामान | {city} मध्ये हवामान कसे आहे | हवामान सांग | आजचे हवामान | आज हवामान कसं आहे | हवामान कसं आहे
rom: mausam kaisa hai | {city} ka mausam | havaman kase aahe | aaj ka mausam
""")
intent("info.calc", "low", """
en: calculate {expr} | what is {expr} | what's {expr} | compute {expr} | whats {expr} | how much is {expr}
hi: {expr} कितना होता है | {expr} कितने होते हैं | हिसाब लगाओ {expr} | गणना करो {expr} | {expr} कितना होगा | कैलकुलेट करो {expr}
mr: {expr} किती होतात | {expr} किती होते | गणना कर {expr} | {expr} किती होईल | हिशोब कर {expr} | कॅल्क्युलेट कर {expr}
rom: {expr} kitna hota hai | {expr} kiti hote | calculate karo {expr}
""")
intent("macro.run", "high", """
en: run macro {name} | run {name} macro | play macro {name} | execute {name} macro | replay macro {name} | run the {name} macro
hi: {name} मैक्रो चलाओ | मैक्रो {name} चलाओ | {name} मैक्रो चालू करो | मैक्रो {name} चालू करो
mr: {name} मॅक्रो चालव | मॅक्रो {name} चालव | {name} मॅक्रो सुरू कर | मॅक्रो {name} सुरू कर
rom: {name} macro chalao | macro {name} chalao | {name} macro chalva
""")
intent("macro.record", "low", """
en: start recording macro {name} | record a macro called {name} | record macro {name} | teach mode {name} | learn macro {name}
hi: मैक्रो {name} रिकॉर्ड करो | {name} मैक्रो रिकॉर्ड करो | मैक्रो {name} सीखो | {name} मैक्रो सीखो
mr: मॅक्रो {name} रेकॉर्ड कर | {name} मॅक्रो रेकॉर्ड कर | मॅक्रो {name} शिक | {name} मॅक्रो शिक
rom: macro {name} record karo | {name} macro record karo
""")
intent("macro.stop", "low", """
en: stop recording | save macro | finish recording | end recording | stop teaching
hi: रिकॉर्डिंग बंद करो | रिकॉर्डिंग रोको | मैक्रो सेव करो | रिकॉर्डिंग खत्म करो
mr: रेकॉर्डिंग बंद कर | रेकॉर्डिंग थांबव | मॅक्रो सेव्ह कर | रेकॉर्डिंग संपव
rom: recording band karo | macro save karo
""")
intent("macro.list", "low", """
en: list macros | show my macros | what macros do i have | show macros
hi: मेरे मैक्रो दिखाओ | मैक्रो दिखाओ | मैक्रो की सूची दिखाओ
mr: माझे मॅक्रो दाखव | मॅक्रो दाखव | मॅक्रोची यादी दाखव
rom: macros dikhao | mere macros dikhao
""")
intent("code.generate", "low", """
en: write code for {prompt} in vs code | write code for {prompt} in vscode | write a {language} program to {prompt} in vs code | write {language} code for {prompt} in vs code | open vs code and write {language} code for {prompt} | write code for {prompt} | generate {language} code for {prompt} | write a {language} program to {prompt} | write a program to {prompt} | write {language} code to {prompt} | code for {prompt}
hi: वीएस कोड में {prompt} का कोड लिखो | वीएस कोड में {language} में {prompt} का कोड लिखो | {prompt} का कोड लिखो | {language} में {prompt} का कोड लिखो | {language} में {prompt} का प्रोग्राम लिखो | {prompt} का प्रोग्राम लिखो
mr: वीएस कोड मध्ये {prompt} चा कोड लिही | वीएस कोड मध्ये {language} मध्ये {prompt} चा कोड लिही | {prompt} चा कोड लिही | {language} मध्ये {prompt} चा कोड लिही | {language} मध्ये {prompt} चा प्रोग्राम लिही | {prompt} चा प्रोग्राम लिही
rom: {prompt} ka code likho | {language} mein {prompt} ka code likho
""")
intent("llm.ask", "low", """
en: ask ai {question} | ask the ai {question} | tell me about {question} | explain {question} | who is {question} | ask {question}
hi: {question} के बारे में बताओ | {question} समझाओ | एआई से पूछो {question} | {question} क्या है | {question} कौन है
mr: {question} बद्दल सांग | {question} समजावून सांग | एआय ला विचार {question} | {question} काय आहे | {question} कोण आहे
rom: {question} ke baare mein batao | {question} samjhao
""")
intent("assistant.help", "low", """
en: help | what are your capabilities | tell me your capabilities | list your capabilities | what can you help me with | what can you do | show commands | show me commands | what can i say | commands
hi: मदद | तुम क्या कर सकते हो | क्या कर सकते हो | कमांड दिखाओ | मदद करो | मैं क्या बोल सकता हूं
mr: मदत | तू काय करू शकतोस | तुम्ही काय करू शकता | कमांड दाखव | मदत कर | मी काय बोलू शकतो
rom: help karo | kya kar sakte ho | commands dikhao
""")
intent("assistant.language", "low", """
en: speak {lang} | speak in {lang} | switch to {lang} | change language to {lang} | {lang} mode | talk in {lang} | use {lang}
hi: {lang} बोलो | भाषा {lang} करो | {lang} भाषा चालू करो | भाषा बदलकर {lang} करो | {lang} में बात करो
mr: {lang} बोल | {lang} बोला | भाषा {lang} कर | भाषा {lang} करा | भाषा बदलून {lang} कर | {lang} बोलत जा
rom: {lang} bolo | bhasha {lang} karo | {lang} mein bolo
""")
intent("assistant.repeat", "low", """
en: repeat that | again | do it again | repeat | one more time | once more
hi: दोबारा करो | फिर से करो | फिर से | दोबारा | एक बार और
mr: पुन्हा कर | परत कर | पुन्हा | आणखी एकदा | परत एकदा
rom: phir se karo | dobara karo | punha kar
""")
intent("assistant.stop", "low", """
en: stop | cancel | abort | never mind | stop it | stop that | nevermind | halt | cancel that
hi: रुको | रुक जाओ | रोको | रद्द करो | छोड़ो | रुक | कैंसल करो | रहने दो
mr: थांब | थांबा | रद्द कर | राहू दे | सोड | नको | थांबव | कॅन्सल कर
rom: ruko | stop karo | thamb | rehne do | cancel karo
""")
intent("assistant.greet", "low", """
en: hello | hi | hey | good morning | good evening | good afternoon | good night | hello sutra | hey sutra | hi sutra
hi: नमस्ते | नमस्कार | सुप्रभात | शुभ रात्रि | हैलो | हेलो
mr: नमस्कार | नमस्ते | शुभ प्रभात | शुभ रात्री | राम राम | हॅलो
rom: namaste | namaskar | ram ram
""")
intent("assistant.thanks", "low", """
en: thanks | thank you | thank you so much | thanks a lot | great job | well done
hi: धन्यवाद | शुक्रिया | थैंक यू | बहुत धन्यवाद | बहुत बढ़िया
mr: धन्यवाद | आभारी आहे | थँक यू | खूप धन्यवाद | छान
rom: dhanyavad | shukriya | dhanyawad
""")
intent("assistant.about", "low", """
en: who are you | what are you | what is your name | introduce yourself
hi: तुम कौन हो | आप कौन हो | तुम्हारा नाम क्या है | अपना परिचय दो | तुम क्या हो
mr: तू कोण आहेस | तुम्ही कोण आहात | तुझे नाव काय आहे | तुझी ओळख करून दे | तू काय आहेस
rom: tum kaun ho | tumhara naam kya hai | tu kon aahes
""")
intent("shell.run", "high", """
en: run command {cmd} | execute command {cmd} | run shell command {cmd}
hi: कमांड {cmd} चलाओ | शेल कमांड {cmd} चलाओ
mr: कमांड {cmd} चालव | शेल कमांड {cmd} चालव
rom: command {cmd} chalao
""")


from . import intents_pro  # noqa: E402,F401  (registers the second batch)
from . import intents_more  # noqa: E402,F401  (third batch)

intent("web.wikipedia", "low", """
en: wikipedia {query} | look up {query} on wikipedia
hi: विकिपीडिया पर {query} खोजो
mr: विकिपीडियावर {query} शोध
rom: wikipedia par {query} khojo
""")
intent("desktop.visual_click", "low", """
en: visually click {label} | find and click {label} on screen
hi: स्क्रीन देखकर {label} पर क्लिक करो
mr: स्क्रीन पाहून {label} वर क्लिक कर
rom: screen dekhkar {label} par click karo
""")
intent("workflow.codewords", "low", """
en: codewords workflow {workflow} | run codewords workflow {workflow}
hi: कोडवर्ड्स वर्कफ़्लो {workflow} चलाओ
mr: कोडवर्ड्स वर्कफ्लो {workflow} चालव
""")

intent("desktop.focus_window", "medium", """
en: switch window to {title} | focus window {title}
hi: {title} विंडो पर जाओ
mr: {title} विंडोवर जा
""")
intent("browser.links", "low", """
en: list browser links | read visible browser links
hi: ब्राउज़र के लिंक दिखाओ
mr: ब्राउझरच्या लिंक दाखव
""")
intent("desktop.describe", "low", """
en: describe active window | describe this window
hi: सक्रिय विंडो का वर्णन करो
mr: सक्रिय विंडोचे वर्णन कर
""")
intent("llm.gemini", "low", """
en: ask gemini {prompt}
hi: जेमिनी से पूछो {prompt}
mr: जेमिनीला विचार {prompt}
""")

intent("mail.compose", "low", """
en: compose a mail to {contact} about {topic} | draft an email to {contact} about {topic}
hi: {contact} को {topic} पर ईमेल लिखो
mr: {contact} ला {topic} बद्दल ईमेल लिहा
""")
intent("mail.write_ai", "low", """
en: write an email to {contact} about {topic} | write a mail to {contact} about {topic} | help me write an email to {contact} about {topic} | write an email to {contact} about | write an email to {contact} | write an email about {topic} | write an email to | write an email
hi: {contact} को {topic} के बारे में ईमेल लिखो | {contact} को {topic} पर मेल लिखो | {contact} को {topic} के लिए ईमेल लिखने में मदद करो
mr: {contact} ला {topic} बद्दल ईमेल लिहा | {contact} ला {topic} वर मेल लिहा | {contact} ला {topic} साठी ईमेल लिहायला मदत करा
rom: {contact} ko {topic} ke baare mein email likho | {contact} ko {topic} par mail likho
""")
intent("mail.setup", "low", """
en: set up email | configure email | email settings | connect my email
hi: ईमेल सेट करो | ईमेल सेटअप करो | मेरा ईमेल जोड़ो
mr: ईमेल सेट करा | ईमेल सेटअप करा | माझा ईमेल जोडा
rom: email setup karo | email configure karo
""")

# ==================== Browser Automation ====================

intent("browser.control", "low", """
en: next tab => action=next_tab | previous tab => action=prev_tab | switch tab => action=next_tab | scroll the page up => action=scroll_up | scroll the page down => action=scroll_down | find {query} on page => action=find | search on page {query} => action=find | browser history => action=history | show downloads => action=downloads | bookmark this page => action=bookmark | show bookmarks => action=bookmarks | new browser window => action=new_window | open {query} in {browser} => action=open | use {browser} as my browser => action=default
hi: अगला टैब => action=next_tab | पिछला टैब => action=prev_tab | पेज ऊपर स्क्रॉल करो => action=scroll_up | पेज नीचे स्क्रॉल करो => action=scroll_down | पेज पर {query} खोजो => action=find | ब्राउज़र हिस्ट्री => action=history | डाउनलोड दिखाओ => action=downloads | यह पेज बुकमार्क करो => action=bookmark | {query} को {browser} में खोलो => action=open | {browser} को मेरा ब्राउज़र बनाओ => action=default
mr: पुढचा टॅब => action=next_tab | मागचा टॅब => action=prev_tab | पेज वर स्क्रोल कर => action=scroll_up | पेज खाली स्क्रोल कर => action=scroll_down | पेजवर {query} शोध => action=find | ब्राउझर इतिहास => action=history | डाउनलोड दाखव => action=downloads | हे पेज बुकमार्क कर => action=bookmark | {query} {browser} मध्ये उघड => action=open | {browser} माझा ब्राउझर कर => action=default
rom: agla tab => action=next_tab | pichla tab => action=prev_tab | page refresh karo => action=refresh | {query} ko {browser} mein kholo => action=open
""")

# ==================== File & Folder Automation ====================

intent("folder.create", "low", """
en: create folder {path} | make folder {path} | create a folder {path} | new folder {path}
hi: फोल्डर {path} बनाओ | {path} फोल्डर बनाओ | नया फोल्डर {path} बनाओ | {path} फोल्डर बना दो
mr: फोल्डर {path} तयार कर | {path} फोल्डर बनव | नवीन फोल्डर {path} तयार कर | {path} फोल्डर करा
rom: folder {path} banao | {path} folder banao | naya folder {path} banao
""")
intent("file.create", "low", """
en: create file {path} | make file {path} | create a file {path} | new file {path} | create file {path} with content {content} | write to file {path} {content}
hi: फाइल {path} बनाओ | {path} फाइल बनाओ | नई फाइल {path} बनाओ | {path} फाइल बनाओ {content} के साथ | {path} में {content} लिखो
mr: फाइल {path} तयार कर | {path} फाइल बनव | नवी फाइल {path} तयार कर | {path} फाइल {content} सह बनव | {path} मध्ये {content} लिही
rom: file {path} banao | {path} file banao | nayi file {path} banao | file {path} {content} ke saath banao
""")
intent("file.rename", "medium", """
en: rename {path} to {new_name} | rename file {path} to {new_name} | change name of {path} to {new_name} | rename folder {path} to {new_name}
hi: {path} का नाम {new_name} करो | {path} का नाम बदलकर {new_name} करो | फाइल {path} का नाम {new_name} करो | {path} को {new_name} नाम दो
mr: {path} चे नाव {new_name} कर | {path} चे नाव बदलून {new_name} कर | फाइल {path} चे नाव {new_name} कर | {path} ला {new_name} नाव द्या
rom: {path} ka naam {new_name} karo | {path} rename karo {new_name} | file {path} ka naam {new_name} karo
""")
intent("file.copy", "medium", """
en: copy {src} to {dst} | copy file {src} to {dst} | copy folder {src} to {dst} | duplicate {src} to {dst}
hi: {src} को {dst} में कॉपी करो | फाइल {src} को {dst} में कॉपी करो | {src} की कॉपी {dst} में बनाओ | फोल्डर {src} को {dst} में कॉपी करो
mr: {src} ला {dst} मध्ये कॉपी कर | फाइल {src} ला {dst} मध्ये कॉपी कर | {src} ची कॉपी {dst} मध्ये बनव | फोल्डर {src} ला {dst} मध्ये कॉपी कर
rom: {src} ko {dst} mein copy karo | file {src} ko {dst} mein copy karo | {src} ki copy {dst} mein banao
""")
intent("file.move", "medium", """
en: move {src} to {dst} | move file {src} to {dst} | move folder {src} to {dst} | transfer {src} to {dst}
hi: {src} को {dst} में ले जाओ | फाइल {src} को {dst} में ले जाओ | {src} को {dst} में शिफ्ट करो | फोल्डर {src} को {dst} में ले जाओ
mr: {src} ला {dst} मध्ये ने | फाइल {src} ला {dst} मध्ये ने | {src} ला {dst} मध्ये शिफ्ट कर | फोल्डर {src} ला {dst} मध्ये ने
rom: {src} ko {dst} mein le jao | file {src} ko {dst} mein le jao | {src} ko {dst} mein shift karo
""")
intent("file.delete", "high", """
en: delete {path} | delete file {path} | delete folder {path} | remove {path} | erase {path}
hi: {path} डिलीट करो | फाइल {path} डिलीट करो | फोल्डर {path} डिलीट करो | {path} हटाओ | {path} मिटाओ
mr: {path} डिलीट कर | फाइल {path} डिलीट कर | फोल्डर {path} डिलीट कर | {path} काढून टाक | {path} पुसून टाक
rom: {path} delete karo | file {path} delete karo | folder {path} delete karo | {path} hatao
""")
intent("file.find_pdfs", "low", """
en: find pdfs in {folder} | find pdf files in {folder} | search pdfs in {folder} | list pdfs in {folder}
hi: {folder} में pdf ढूंढो | {folder} में pdf फाइल खोजो | {folder} में pdf सर्च करो | {folder} के pdf दिखाओ
mr: {folder} मध्ये pdf शोध | {folder} मध्ये pdf फाइल शोध | {folder} मध्ये pdf सर्च कर | {folder} चे pdf दाखव
rom: {folder} mein pdf dhundo | {folder} mein pdf file dhundo | {folder} mein pdf search karo
""")
intent("files.organize_by_type", "medium", """
en: organize files in {folder} | organize by type in {folder} | sort files by type in {folder} | organize folder {folder}
hi: {folder} में फाइल्स व्यवस्थित करो | {folder} में टाइप के अनुसार फाइल्स सॉर्ट करो | {folder} फोल्डर व्यवस्थित करो
mr: {folder} मध्ये फाइल्स प्रकारनुसार व्यवस्थित कर | {folder} मध्ये प्रकारानुसार सॉर्ट कर | {folder} फोल्डर व्यवस्थित कर
rom: {folder} mein files organize karo | {folder} mein type ke hisaab se files sort karo | {folder} folder organize karo
""")
intent("file.open_last", "low", """
en: open last file in {folder} | open most recent file in {folder} | open latest file in {folder} | open recent file {extension} in {folder}
hi: {folder} में आखिरी फाइल खोलो | {folder} में सबसे नई फाइल खोलो | {folder} में लेटेस्ट फाइल खोलो | {folder} में {extension} की हाल की फाइल खोलो
mr: {folder} मध्ये शेवटची फाइल उघड | {folder} मध्ये सर्वात नवी फाइल उघड | {folder} मध्ये लॅटेस्ट फाइल उघड | {folder} मध्ये {extension} ची हालची फाइल उघड
rom: {folder} mein last file kholo | {folder} mein sabse nayi file kholo | {folder} mein latest file kholo
""")
intent("files.rename_multiple", "medium", """
en: rename multiple files in {folder} pattern {pattern} to {replacement} | batch rename files in {folder} pattern {pattern} replace {replacement} | rename files in {folder} matching {pattern} to {replacement}
hi: {folder} में कई फाइल्स का नाम बदलो पैटर्न {pattern} से {replacement} | {folder} में बल्क रिनेम करो पैटर्न {pattern} को {replacement} में
mr: {folder} मध्ये अनेक फाइल्सचे नाव बदल पैटर्न {pattern} ते {replacement} | {folder} मध्ये बल्क रिनेम कर पैटर्न {pattern} ला {replacement} मध्ये
rom: {folder} mein multiple files rename karo pattern {pattern} se {replacement} | {folder} mein bulk rename karo pattern {pattern} ko {replacement} mein
""")
intent("files.convert_images_to_pdf", "medium", """
en: convert images to pdf in {folder} | make pdf from images in {folder} | combine images to pdf in {folder} | images to pdf {folder} output {output}
hi: {folder} में इमेजेस को pdf में बदलो | {folder} से इमेजेस का pdf बनाओ | {folder} की इमेजेस को pdf में कन्वर्ट करो आउटपुट {output}
mr: {folder} मध्ये इमेजेस pdf मध्ये बदल | {folder} पासून इमेजेस चे pdf बनव | {folder} ची इमेजेस pdf मध्ये कन्वर्ट कर आउटपुट {output}
rom: {folder} mein images ko pdf mein badlo | {folder} se images ka pdf banao | {folder} ki images ko pdf mein convert karo output {output}
""")
intent("files.resize_images", "medium", """
en: resize images in {folder} to {width}x{height} | resize images in {folder} width {width} height {height} | scale images in {folder} to {width}x{height}
hi: {folder} में इमेजेस का आकार {width}x{height} करो | {folder} की इमेजेस रिसाइज़ करो {width} गुणा {height} | {folder} में इमेजेस स्केल करो {width}x{height}
mr: {folder} मध्ये इमेजेसचे आकार {width}x{height} कर | {folder} ची इमेजेस रिसाइज़ कर {width} गुणे {height} | {folder} मध्ये इमेजेस स्केल कर {width}x{height}
rom: {folder} mein images ka size {width}x{height} karo | {folder} ki images resize karo {width} into {height} | {folder} mein images scale karo {width}x{height}
""")
intent("files.undo", "medium", """
en: undo the last file operation | undo last file operation | undo the last file action | revert the last file change
hi: पिछला फाइल ऑपरेशन अनडू करो | आखिरी फाइल ऑपरेशन वापस करो | पिछला फाइल काम पूर्ववत करो
mr: शेवटचे फाइल ऑपरेशन अनडू करा | शेवटचे फाइल काम परत करा | मागील फाइल बदल रद्द करा
rom: last file operation undo karo | pichla file operation wapas karo | last file change revert karo
""")
intent("file.properties", "low", """
en: properties of {path} | show properties of {path} | file properties {path} | details of {path}
hi: {path} की जानकारी दो | {path} की प्रॉपर्टी दिखाओ | {path} की डिटेल्स बताओ
mr: {path} ची माहिती दे | {path} ची प्रॉपर्टी दाखव | {path} चे तपशील सांग
rom: {path} ki properties dikhao | {path} ki detail batao | {path} ki jankari do
""")
intent("files.recent", "low", """
en: recent files | recently used files | show recent files | what files did i use recently
hi: हाल की फाइलें | हाल में इस्तेमाल हुई फाइलें दिखाओ | हाल की फाइलें दिखाओ
mr: नुकत्याच वापरलेल्या फाइल्स | नुकतीच वापरलेली फाइल्स दाखव | अलीकडच्या फाइल्स
rom: recent files dikhao | halki files dikhao | abhi use ki hui files
""")
