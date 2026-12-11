"""Second batch of commands: coding workspace, screen recording, games, document editing, conversion,
habits/routines, voice and app control.  Same format as intents.py."""
from .intents import intent

intent("workspace.pick", "low", """
en: choose project folder | set project folder | change project folder | change the folder | browse for project folder | select coding folder | pick a project folder
hi: प्रोजेक्ट फोल्डर चुनो | प्रोजेक्ट फोल्डर बदलो | कोडिंग फोल्डर चुनो | फोल्डर बदलो | प्रोजेक्ट फोल्डर सेट करो
mr: प्रोजेक्ट फोल्डर निवडा | प्रोजेक्ट फोल्डर बदल | कोडिंग फोल्डर निवड | फोल्डर बदल | प्रोजेक्ट फोल्डर सेट कर
rom: project folder chuno | project folder badlo | project folder niwad
""")
intent("workspace.set", "low", """
en: set project folder to {place} | use {place} for coding | use {place} as project folder | change folder to {place} | work in {place} | switch project folder to {place}
hi: प्रोजेक्ट फोल्डर {place} करो | कोडिंग के लिए {place} फोल्डर इस्तेमाल करो | फोल्डर {place} में बदलो | {place} फोल्डर में काम करो
mr: प्रोजेक्ट फोल्डर {place} कर | कोडिंगसाठी {place} फोल्डर वापर | फोल्डर {place} मध्ये बदल | {place} फोल्डरमध्ये काम कर
rom: project folder {place} karo | {place} folder mein code likho
""")
intent("workspace.show", "low", """
en: which folder am i coding in | show project folder | where are you saving code | current project folder | what is my project folder
hi: कौन सा प्रोजेक्ट फोल्डर है | प्रोजेक्ट फोल्डर दिखाओ | कोड कहाँ सेव हो रहा है
mr: कोणता प्रोजेक्ट फोल्डर आहे | प्रोजेक्ट फोल्डर दाखव | कोड कुठे सेव्ह होत आहे
rom: project folder kaun sa hai
""")
intent("code.new_file", "low", """
en: create a new file {name} | create file {name} | new file {name} | make a file called {name} | create a file named {name}
hi: नई फाइल {name} बनाओ | {name} फाइल बनाओ | नयी फाइल {name} बनाओ
mr: नवीन फाइल {name} तयार कर | {name} फाइल बनव | नवी फाइल {name} तयार कर
rom: nayi file {name} banao | {name} file banao
""")
intent("code.new_folder", "low", """
en: create a new folder {name} | make a folder called {name} | new folder {name} | create folder {name}
hi: नया फोल्डर {name} बनाओ | {name} फोल्डर बनाओ | नयी फोल्डर {name} बनाओ
mr: नवीन फोल्डर {name} तयार कर | {name} फोल्डर बनव | नवा फोल्डर {name} तयार कर
rom: naya folder {name} banao
""")
intent("code.open_vscode", "low", """
en: open vs code here | open project in vs code | open the project in vscode | open workspace in vs code | open my project in vs code
hi: प्रोजेक्ट वीएस कोड में खोलो | वीएस कोड में प्रोजेक्ट खोलो | प्रोजेक्ट वीएस कोड में दिखाओ
mr: प्रोजेक्ट वीएस कोड मध्ये उघड | वीएस कोड मध्ये प्रोजेक्ट उघड
rom: project vs code mein kholo
""")
intent("code.run_file", "medium", """
en: run the file | run this file | run my code | run the code | execute the file
hi: फाइल चलाओ | कोड चलाओ | यह फाइल चलाओ
mr: फाइल चालव | कोड चालव | ही फाइल चालव
rom: file chalao | code chalao
""")
intent("record.start", "low", """
en: record my screen | start screen recording | start recording my screen | start recording the screen | record the screen | screen record | record screen | record my screen for {duration} | record the screen for {duration} | start screen recording for {duration} | screen record for {duration} | start recording screen for {duration}
hi: स्क्रीन रिकॉर्ड करो | मेरी स्क्रीन रिकॉर्ड करो | स्क्रीन रिकॉर्डिंग शुरू करो | {duration} के लिए स्क्रीन रिकॉर्ड करो | {duration} तक स्क्रीन रिकॉर्ड करो | {duration} के लिए मेरी स्क्रीन रिकॉर्ड करो | स्क्रीन रिकॉर्डिंग चालू करो
mr: स्क्रीन रेकॉर्ड कर | माझी स्क्रीन रेकॉर्ड कर | स्क्रीन रेकॉर्डिंग सुरू कर | {duration} साठी स्क्रीन रेकॉर्ड कर | {duration} साठी माझी स्क्रीन रेकॉर्ड कर | {duration} पर्यंत स्क्रीन रेकॉर्ड कर | स्क्रीन रेकॉर्डिंग चालू कर
rom: screen record karo | {duration} ke liye screen record karo
""")
intent("record.stop", "low", """
en: stop screen recording | stop recording the screen | stop the screen recording | end screen recording | finish screen recording
hi: स्क्रीन रिकॉर्डिंग बंद करो | स्क्रीन रिकॉर्डिंग रोको | स्क्रीन रिकॉर्डिंग खत्म करो | स्क्रीन रिकॉर्ड बंद करो
mr: स्क्रीन रेकॉर्डिंग बंद कर | स्क्रीन रेकॉर्डिंग थांबव | स्क्रीन रेकॉर्डिंग संपव | स्क्रीन रेकॉर्ड बंद कर
rom: screen recording band karo
""")
intent("game.launch", "low", """
en: launch game {game} | start game {game} | play game {game} | launch the game {game} | open game {game} | play {game} game | launch {game} game | start {game} game
hi: गेम {game} चालू करो | {game} गेम चालू करो | गेम {game} खोलो | {game} गेम खोलो | गेम {game} खेलो | {game} गेम खेलो | गेम {game} शुरू करो
mr: गेम {game} सुरू कर | {game} गेम सुरू कर | गेम {game} उघड | {game} गेम उघड | गेम {game} खेळ | {game} गेम खेळ | {game} गेम चालू कर
rom: game {game} chalu karo | {game} game chalu karo | {game} game khelo
""")
intent("game.list", "low", """
en: list my games | show my games | what games do i have | which games are installed
hi: मेरे गेम दिखाओ | कौन से गेम हैं | मेरे गेम्स की सूची दिखाओ
mr: माझे गेम दाखव | कोणते गेम आहेत | माझ्या गेम्सची यादी दाखव
rom: mere games dikhao
""")
intent("doc.font_size", "medium", """
en: set font size to {size} => scope=all | make the font size {size} => scope=all | change font size to {size} => scope=all | font size {size} => scope=all | set text size to {size} => scope=all | set title font size to {size} => scope=title | change title size to {size} => scope=title | set body font size to {size} => scope=body | set font size to {size} on slide {slide} => scope=all | make slide {slide} font size {size} => scope=all | change the font size to {size} => scope=all | set the font size of titles to {size} => scope=title
hi: फॉन्ट साइज {size} करो => scope=all | फॉन्ट का साइज {size} करो => scope=all | टेक्स्ट साइज {size} करो => scope=all | टाइटल का फॉन्ट साइज {size} करो => scope=title | स्लाइड {slide} का फॉन्ट साइज {size} करो => scope=all | बॉडी का फॉन्ट साइज {size} करो => scope=body | फॉन्ट साइज {size} कर दो => scope=all
mr: फॉन्ट साइज {size} कर => scope=all | फॉन्टचा आकार {size} कर => scope=all | टेक्स्ट साइज {size} कर => scope=all | टायटलचा फॉन्ट साइज {size} कर => scope=title | स्लाइड {slide} चा फॉन्ट साइज {size} कर => scope=all | बॉडीचा फॉन्ट साइज {size} कर => scope=body | फॉन्ट साइज {size} करा => scope=all
rom: font size {size} karo => scope=all | title ka font size {size} karo => scope=title
""")
intent("doc.font_step", "medium", """
en: make the text bigger => delta=2 | increase font size => delta=2 | make the text smaller => delta=2, sign=-1 | decrease font size => delta=2, sign=-1 | increase font size by {delta} | decrease font size by {delta} => sign=-1 | make the font bigger => delta=2 | make the font smaller => delta=2, sign=-1
hi: फॉन्ट साइज बढ़ाओ => delta=2 | टेक्स्ट बड़ा करो => delta=2 | फॉन्ट साइज घटाओ => delta=2, sign=-1 | टेक्स्ट छोटा करो => delta=2, sign=-1 | फॉन्ट साइज {delta} से बढ़ाओ | फॉन्ट साइज {delta} से घटाओ => sign=-1
mr: फॉन्ट साइज वाढव => delta=2 | टेक्स्ट मोठा कर => delta=2 | फॉन्ट साइज कमी कर => delta=2, sign=-1 | टेक्स्ट लहान कर => delta=2, sign=-1 | फॉन्ट साइज {delta} ने वाढव | फॉन्ट साइज {delta} ने कमी कर => sign=-1
""")
intent("doc.font_name", "medium", """
en: change font to {font} | set font to {font} | use {font} font | make the font {font}
hi: फॉन्ट {font} करो | फॉन्ट बदलकर {font} करो | {font} फॉन्ट इस्तेमाल करो
mr: फॉन्ट {font} कर | फॉन्ट बदलून {font} कर | {font} फॉन्ट वापर
""")
intent("convert.file", "medium", """
en: convert this to {fmt} | convert it to {fmt} | make a {fmt} of this | make this a {fmt} | save this as {fmt} | convert this file to {fmt} | make a {fmt} file of this | export this as {fmt} | convert the selected file to {fmt} | convert the file to {fmt} | turn this into a {fmt} | convert this image to {fmt}
hi: इसे {fmt} में बदलो | इसको {fmt} में कन्वर्ट करो | इसका {fmt} बनाओ | इस फाइल को {fmt} में बदलो | {fmt} में कन्वर्ट करो | इसे {fmt} बनाओ | इस इमेज को {fmt} में बदलो
mr: हे {fmt} मध्ये बदल | याला {fmt} मध्ये कन्वर्ट कर | याचा {fmt} बनव | ही फाइल {fmt} मध्ये बदल | {fmt} मध्ये कन्वर्ट कर | याची {fmt} फाइल बनव | ही इमेज {fmt} मध्ये बदल
rom: isko {fmt} mein badlo | iska {fmt} banao | ye {fmt} mein convert karo
""")
intent("convert.screen_pdf", "low", """
en: make a pdf of my screen | make a pdf of the screen | make a pdf of what is on my screen | save my screen as pdf | screen to pdf | make a pdf of the current screen | turn my screen into a pdf | make a pdf of this topic | make a pdf of the present topic | make a pdf of this page | make a pdf of this image | convert my screen to pdf
hi: मेरी स्क्रीन का पीडीएफ बनाओ | स्क्रीन का पीडीएफ बनाओ | स्क्रीन को पीडीएफ में बदलो | इस टॉपिक का पीडीएफ बनाओ | इस पेज का पीडीएफ बनाओ | स्क्रीन पर जो है उसका पीडीएफ बनाओ | इस इमेज का पीडीएफ बनाओ
mr: माझ्या स्क्रीनची पीडीएफ बनव | स्क्रीनची पीडीएफ बनव | स्क्रीन पीडीएफ मध्ये बदल | या टॉपिकची पीडीएफ बनव | या पेजची पीडीएफ बनव | स्क्रीनवर जे आहे त्याची पीडीएफ बनव | या इमेजची पीडीएफ बनव
rom: screen ka pdf banao | is topic ka pdf banao
""")
intent("routine.run", "medium", """
en: run routine {name} | start routine {name} | run my {name} routine | run the {name} routine
hi: रूटीन {name} चलाओ | {name} रूटीन चलाओ
mr: रूटीन {name} चालव | {name} रूटीन चालव
""")
intent("routine.list", "low", """
en: list my routines | show my routines | what routines do i have
hi: मेरे रूटीन दिखाओ | रूटीन की सूची दिखाओ
mr: माझे रूटीन दाखव | रूटीनची यादी दाखव
""")
intent("learn.set", "low", """
en: start learning from my activity => state=on | turn on learning => state=on | learn from me => state=on | stop learning from my activity => state=off | turn off learning => state=off | stop learning => state=off | enable learning => state=on | disable learning => state=off
hi: मेरी गतिविधि से सीखना शुरू करो => state=on | लर्निंग चालू करो => state=on | सीखना बंद करो => state=off | लर्निंग बंद करो => state=off | मुझसे सीखो => state=on
mr: माझ्या कृतींमधून शिकायला सुरुवात कर => state=on | लर्निंग चालू कर => state=on | शिकणे बंद कर => state=off | लर्निंग बंद कर => state=off | माझ्याकडून शिक => state=on
""")
intent("learn.forget", "medium", """
en: forget what you learned | delete my learning data | forget everything you learned | erase what you learned about me
hi: जो सीखा वो भूल जाओ | सीखा हुआ डेटा हटाओ | मेरे बारे में सीखा हुआ मिटाओ
mr: जे शिकलास ते विसर | शिकलेला डेटा काढून टाक | माझ्याबद्दल शिकलेले पुसून टाक
""")
intent("learn.insights", "low", """
en: what have you learned about me | show my habits | show insights | show my usage
hi: तुमने मेरे बारे में क्या सीखा | मेरी आदतें दिखाओ | इनसाइट्स दिखाओ
mr: तू माझ्याबद्दल काय शिकलास | माझ्या सवयी दाखव | इनसाइट्स दाखव
""")
intent("assistant.quit", "medium", """
en: quit sutradhar | exit sutradhar | close sutradhar | shut down sutradhar | close the assistant | exit the assistant | quit the assistant
hi: सूत्रधार बंद करो | सूत्रधार से बाहर निकलो | असिस्टेंट बंद करो
mr: सूत्रधार बंद कर | सूत्रधार मधून बाहेर पड | असिस्टंट बंद कर
rom: sutradhar band karo
""")
intent("assistant.voice", "low", """
en: use {gender} voice | switch to {gender} voice | speak in a {gender} voice | change voice to {gender} | use a {gender} voice
hi: {gender} आवाज इस्तेमाल करो | {gender} आवाज में बोलो | आवाज {gender} बदलो | {gender} वॉइस इस्तेमाल करो
mr: {gender} आवाज वापर | {gender} आवाजात बोल | {gender} वॉइस वापर
rom: {gender} awaz mein bolo
""")

intent("stream.start", "high", """
en: start live stream | start livestream | start streaming | go live on obs | start obs stream
hi: लाइव स्ट्रीम शुरू करो | लाइव स्ट्रीम चालू करो
mr: लाइव्ह स्ट्रीम सुरू कर | लाइव्ह स्ट्रीम चालू कर
rom: live stream chalu karo
""")
intent("stream.stop", "low", """
en: stop live stream | stop livestream | stop streaming | end live stream | stop obs stream
hi: लाइव स्ट्रीम बंद करो | लाइव स्ट्रीम रोको
mr: लाइव्ह स्ट्रीम बंद कर | लाइव्ह स्ट्रीम थांबव
rom: live stream band karo
""")
intent("stream.status", "low", """
en: stream status | live stream status | am i streaming
hi: लाइव स्ट्रीम स्थिति
mr: लाइव्ह स्ट्रीम स्थिती
""")
intent("assistant.mic_test", "low", """
en: let me hear my voice | let me listen to my voice | listen to my voice | play back my voice | test my microphone | let me hear my own voice
hi: मेरी आवाज सुनाओ | माइक्रोफोन टेस्ट करो
mr: माझा आवाज ऐकव | मायक्रोफोन तपास
""")
intent("assistant.voice_test", "low", """
en: test your voice | let me hear your voice | speak to me | let me listen to your voice | let me listen you voice | let me listen your voice
hi: अपनी आवाज सुनाओ
mr: तुझा आवाज ऐकव
""")

intent("memory.last", "low", """
en: what did i just do | what was my last task | last task | last command | what did you do last | what was the last command | what did we do
hi: मैंने अभी क्या किया | पिछला काम क्या था | आखिरी कमांड क्या था
mr: मी आत्ता काय केले | मागील काम काय होते | शेवटचा कमांड काय होता
rom: pichla kaam kya tha | last task kya tha
""")
intent("memory.show", "low", """
en: what do you remember | show memory | show my memory | what is in your memory | show context
hi: तुम्हें क्या याद है | मेमोरी दिखाओ | मेरी मेमोरी दिखाओ
mr: तुला काय लक्षात आहे | मेमरी दाखव | माझी मेमरी दाखव
rom: memory dikhao | kya yaad hai
""")
intent("memory.remember", "low", """
en: save to memory {fact} | remember fact {fact} | memorize {fact} | remember my {fact}
hi: मेमोरी में सेव करो {fact} | यह बात याद रखो {fact}
mr: मेमरीमध्ये सेव्ह कर {fact} | ही गोष्ट लक्षात ठेव {fact}
rom: memory mein save karo {fact}
""")
intent("memory.forget", "medium", """
en: clear memory | forget memory | reset memory | clear your memory
hi: मेमोरी साफ करो | मेमोरी मिटाओ
mr: मेमरी साफ कर | मेमरी पुसून टाक
rom: memory clear karo
""")
intent("window.list", "low", """
en: what apps are open | list open windows | show open windows | running apps | which apps are open
hi: कौन से ऐप खुले हैं | खुली विंडो दिखाओ | चल रहे ऐप दिखाओ
mr: कोणते ॲप्स उघडे आहेत | उघड्या विंडो दाखव | चालू असलेले ॲप्स दाखव
rom: kaun se apps khule hain | open windows dikhao
""")
intent("app.shortcut", "medium", """
en: save file => action=save | save this => action=save | save document => action=save | new tab => action=new_tab | open new tab => action=new_tab | close tab => action=close_tab | close this tab => action=close_tab | reopen tab => action=reopen_tab | refresh page => action=refresh | reload page => action=refresh | go back => action=back | go forward => action=forward | zoom in => action=zoom_in | zoom out => action=zoom_out | reset zoom => action=zoom_reset | new file shortcut => action=new_file | open terminal in vscode => action=vscode_terminal
hi: फाइल सेव करो => action=save | नया टैब खोलो => action=new_tab | टैब बंद करो => action=close_tab | पेज रीफ्रेश करो => action=refresh | वापस जाओ => action=back | ज़ूम इन => action=zoom_in | ज़ूम आउट => action=zoom_out
mr: फाइल सेव्ह कर => action=save | नवीन टॅब उघड => action=new_tab | टॅब बंद कर => action=close_tab | पेज रिफ्रेश कर => action=refresh | मागे जा => action=back | झूम इन => action=zoom_in | झूम आउट => action=zoom_out
rom: file save karo => action=save | new tab kholo => action=new_tab | tab band karo => action=close_tab
""")
intent("input.find", "medium", """
en: find on page {query} | search in page {query} | find in app {query} | ctrl f {query}
hi: पेज पर {query} खोजो | ऐप में {query} ढूंढो
mr: पेजवर {query} शोध | ॲपमध्ये {query} शोध
rom: page par {query} dhundo
""")
intent("system.network", "low", """
en: wifi status | network status | ip address | check internet | am i connected | check wifi
hi: वाईफाई स्टेटस | नेटवर्क स्टेटस | आईपी एड्रेस बताओ | इंटरनेट चेक करो
mr: वायफाय स्टेटस | नेटवर्क स्थिती | आयपी पत्ता सांग | इंटरनेट तपासा
rom: wifi status | internet check karo
""")
intent("system.recycle_empty", "high", """
en: empty recycle bin | clear recycle bin | empty the recycle bin
hi: रीसाइकल बिन खाली करो | रीसाइकल बिन साफ करो
mr: रिसायकल बिन रिकामा कर | रिसायकल बिन साफ कर
rom: recycle bin khali karo
""")
