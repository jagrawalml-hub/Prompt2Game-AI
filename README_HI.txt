PROMPT2GAME AI — पहला चलने वाला MVP
==================================

यह एक शुरुआती, वास्तविक वेब-आधारित प्रोटोटाइप है:
- एक प्रोजेक्ट बनाएं।
- बार-बार नए prompts दें; AI मौजूदा scene को आगे बढ़ाता है।
- सभी prompts SQLite डेटाबेस में सेव होते हैं।
- Scene को 3D preview में देखें।
- AI scene को सीमित नियमों से validate करता है।
- JSON में scene export कर सकते हैं।

ईमानदार सीमाएँ:
- यह अभी GTA/PUBG स्तर का पूरा गेम इंजन नहीं है।
- 3D preview में अभी primitive shapes (box/sphere/cylinder/ground) हैं।
- Auto-fix अभी schema validation तक सीमित है; full gameplay bug-fixing नहीं।
- Android APK export अभी शामिल नहीं है।
- असली AI चलाने के लिए server पर API key और इंटरनेट चाहिए; API की कीमत provider के अनुसार लग सकती है।
- API key को कभी भी मोबाइल/browser के code में न डालें।

कंप्यूटर/सर्वर पर चलाने का तरीका:
1. Python 3.10+ install करें।
2. इस folder में terminal खोलें।
3. चलाएं: pip install -r requirements.txt
4. OPENAI_API_KEY environment variable सेट करें:
   Windows PowerShell:
     $env:OPENAI_API_KEY="आपकी_API_KEY"
   macOS/Linux:
     export OPENAI_API_KEY="आपकी_API_KEY"
5. चलाएं:
     uvicorn app:app --host 0.0.0.0 --port 8000
6. Browser में http://localhost:8000 खोलें।

मोबाइल पर:
- यह app मोबाइल browser के लिए responsive है।
- इसे मोबाइल से इस्तेमाल करने के लिए इसे किसी Python-capable hosting/server पर deploy करना होगा।
- सिर्फ ZIP डाउनलोड करने से server अपने-आप नहीं चलता।

सुरक्षा:
- API key केवल server environment में रखें।
- Public deployment से पहले login/authentication, rate limits, spending limits,
  isolated build workers और stronger code/security review जोड़ें।
