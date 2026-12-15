"""Prewritten Pip help responses and optional translation via the configured model."""
from __future__ import annotations

import httpx

from .config import Settings
from .rag import LANGUAGES

# These texts are sent to the model for translation; user questions and tokens are not.
REPLIES = {
    'welcome': (
        'Hi, I’m Pip! I can help with PDF uploads, GitHub and Google Drive imports, and chat issues. What can I help you with?',
        'नमस्ते! मैं Pip हूँ। मैं PDF अपलोड, GitHub और Google Drive इम्पोर्ट और चैट की समस्याओं में मदद कर सकता हूँ। आपको किस चीज़ में मदद चाहिए?',
        'Hi, main Pip hoon! PDF upload, GitHub aur Google Drive import aur chat issues mein help kar sakta hoon. Aapko kis cheez mein help chahiye?'),
    'github': (
        'To import a PDF from GitHub:\n1. Create a read-only fine-grained token (Contents: Read).\n2. Enter owner/repository and an optional folder in the connector.\n3. Select Connect & browse, then choose a PDF.\n\nFor large files, download and upload the PDF manually.',
        'GitHub से PDF इम्पोर्ट करने के लिए:\n1. केवल पढ़ने की अनुमति वाला टोकन बनाएँ (Contents: Read)।\n2. कनेक्टर में owner/repository और चाहें तो फ़ोल्डर दर्ज करें।\n3. Connect & browse चुनें, फिर PDF चुनें।\n\nबड़ी फ़ाइल को डाउनलोड करके मैन्युअली अपलोड करें।',
        'GitHub se PDF import:\n1. Read-only fine-grained token banayein (Contents: Read).\n2. Connector mein owner/repository aur optional folder enter karein.\n3. Connect & browse par click karke PDF select karein.\n\nLarge files ke liye manual download/upload use karein.'),
    'drive': (
        'For Google Drive, use an OAuth access token with drive.readonly permission. Enter it in the connector, browse, and select a PDF. Tokens expire; one-click Google login is not configured.',
        'Google Drive के लिए drive.readonly अनुमति वाला OAuth एक्सेस टोकन इस्तेमाल करें। उसे कनेक्टर में दर्ज करें और PDF चुनें। टोकन एक्सपायर होते हैं; एक-क्लिक Google लॉगिन सेट नहीं है।',
        'Google Drive ke liye drive.readonly permission wala OAuth access token chahiye. Connector mein token enter karke PDF select karein. Token expire hota hai; one-click Google login configured nahi hai.'),
    'upload': (
        'Upload a text-based PDF (maximum 20 MB). After indexing, it appears in your library. Scanned PDFs need OCR first; password-protected PDFs are not supported.',
        'टेक्स्ट वाली PDF अपलोड करें (अधिकतम 20 MB)। इंडेक्स होने पर वह लाइब्रेरी में दिखेगी। स्कैन की हुई PDF पर पहले OCR करें; पासवर्ड वाली PDF समर्थित नहीं है।',
        'Text-based PDF upload karein (maximum 20 MB). Index hone ke baad library mein milegi. Scanned PDF ke liye pehle OCR chahiye; password-protected PDFs supported nahi hain.'),
    'error': (
        'Troubleshooting:\n• Upload a selectable-text PDF under 20 MB, without a password.\n• For connectors, check token expiry and permissions.\n• If the AI model is unavailable, local extractive answers may be shown.\n• For missing answers, check the library and ask a specific question.\n\nTell me the error, but never share a password or token.',
        'समस्या हल करने के लिए:\n• 20 MB से छोटी, टेक्स्ट वाली और बिना पासवर्ड की PDF अपलोड करें।\n• कनेक्टर का टोकन और उसकी अनुमति जाँचें।\n• AI मॉडल उपलब्ध न होने पर मूल दस्तावेज़ के अंश दिख सकते हैं।\n• लाइब्रेरी जाँचें और स्पष्ट सवाल पूछें।\n\nसमस्या बताएँ, पर पासवर्ड या टोकन साझा न करें।',
        'Quick troubleshooting:\n• 20 MB se chhoti, text-based, bina password wali PDF upload karein.\n• Connector token ki expiry aur permissions check karein.\n• AI model unavailable ho to original document ke passages dikh sakte hain.\n• Library check karke specific question poochein.\n\nError batayein, par password ya token share na karein.'),
    'chat': (
        'Ask document questions in Workspace chat. Answers include source passages and page numbers. Pip only provides app help.',
        'दस्तावेज़ से जुड़े सवाल Workspace चैट में पूछें। जवाब के साथ स्रोत और पेज नंबर दिखते हैं। Pip केवल ऐप इस्तेमाल करने में मदद करता है।',
        'Document ka sawal Workspace chat mein poochein. Answer ke saath source passages aur page numbers milte hain. Pip sirf app help deta hai.'),
    'support': (
        'I am an automated app guide, not a human agent. Live support and ticket creation are not configured. Ask me about uploads, connectors, or chat issues.',
        'मैं स्वचालित ऐप गाइड हूँ, इंसान नहीं। लाइव सपोर्ट और टिकट बनाने की सुविधा सेट नहीं है। अपलोड, कनेक्टर या चैट समस्या के बारे में पूछें।',
        'Main automated app guide hoon, human agent nahi. Live support aur ticket creation configured nahi hain. Upload, connectors ya chat issue ke baare mein poochein.'),
    'other': (
        'I can help with app usage, not general questions or document answers. Ask about uploads, Google Drive, GitHub, or chat errors. Use Workspace chat for document questions.',
        'मैं ऐप इस्तेमाल करने में मदद कर सकता हूँ, सामान्य या दस्तावेज़ के सवालों के जवाब नहीं देता। अपलोड, Google Drive, GitHub या चैट समस्या पूछें। दस्तावेज़ के सवाल Workspace चैट में पूछें।',
        'Main app usage mein help karta hoon, general ya document questions ke answers nahi deta. Upload, Google Drive, GitHub ya chat errors ke baare mein poochein. Document questions Workspace chat mein poochein.'),
    'secret': (
        'Please do not paste tokens or passwords here. If a real credential was shared, revoke or rotate it with the provider. Enter tokens only in the connector dialog.',
        'यहाँ टोकन या पासवर्ड पेस्ट न करें। यदि असली क्रेडेंशियल साझा हुआ है तो उसे प्रदाता पर रद्द या बदलें। टोकन केवल कनेक्टर डायलॉग में दर्ज करें।',
        'Tokens ya passwords yahan paste mat karein. Agar real credential share hua hai to provider par revoke ya rotate karein. Token sirf connector dialog mein enter karein.'),
}


async def help_reply(settings: Settings, topic: str, language: str) -> dict:
    texts = REPLIES[topic]
    if language in {'auto', 'en', 'hi', 'hinglish'}:
        index = {'auto': 0, 'en': 0, 'hi': 1, 'hinglish': 2}[language]
        return {'answer': texts[index], 'language': 'en' if language == 'auto' else language, 'translated': True}
    provider = settings.llm_provider
    if provider == 'auto':
        provider = 'openai' if settings.openai_api_key else 'ollama'
    if provider in {'ollama', 'openai'} and (provider != 'openai' or settings.openai_api_key):
        messages = [
            {'role': 'system', 'content': f'Translate this app help text into {LANGUAGES[language]}. Preserve meaning and instructions exactly; do not add anything. Return only the translation.'},
            {'role': 'user', 'content': texts[0]},
        ]
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                if provider == 'ollama':
                    response = await client.post(f'{settings.ollama_base_url}/api/chat', json={'model': settings.ollama_model, 'messages': messages, 'stream': False})
                else:
                    response = await client.post(f'{settings.openai_base_url}/chat/completions', headers={'Authorization': f'Bearer {settings.openai_api_key}'}, json={'model': settings.openai_model, 'messages': messages, 'temperature': 0})
                response.raise_for_status()
                data = response.json()
                answer = data['message']['content'] if provider == 'ollama' else data['choices'][0]['message']['content']
                if isinstance(answer, str) and answer.strip():
                    return {'answer': answer.strip(), 'language': language, 'translated': True}
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            pass
    return {'answer': texts[0], 'language': 'en', 'translated': False,
            'notice': 'Translation unavailable. Showing English; connect a multilingual AI model for this language.'}
