# Best FREE LLM Setup — Hinglish Guide

## Meri Recommendation: Groq Cloud FREE

**Kyun best hai?**
- 100% FREE (free tier, credit card nahi lagta)
- Bahut fast (GPT-OSS 20B model, seconds me answer)
- Arena preview me bhi chalega (cloud hai)
- Setup sirf 2 minute

### Step 1: Free Groq API Key lo (2 min)
1. https://console.groq.com par jao
2. Sign up / Login karo (Google se bhi ho jata hai)
3. Left menu me **API Keys** par click karo
4. **Create API Key** dabao, naam do (jaise `rag-app`)
5. Key copy karo — `gsk_...` se shuru hogi

### Step 2: Key app me dalo
Is folder me `.env` file banao:

```bash
cd rag_pdf_app
cp .env.example .env
```

Phir `.env` file kholo aur apni key dalo:

```
RAG_LLM_PROVIDER=openai
OPENAI_API_KEY=gsk_tumhari_asli_key
OPENAI_BASE_URL=https://api.groq.com/openai/v1
OPENAI_MODEL=openai/gpt-oss-20b
```

### Step 3: App restart karo
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Bas! Ab "LLM unavailable" wali line nahi aayegi, real AI answer milega.

---

## Dusra FREE Option: Ollama (Apne PC ke liye)

**Kab use karein?** Jab aap app apne computer par chalao (`localhost:8000`), internet ke bina, bilkul free aur private.

1. https://ollama.com se Ollama download karke install karo
2. Terminal me:
   ```bash
   ollama pull llama3.2
   ollama serve
   ```
3. Dusri terminal me app chalao:
   ```bash
   cd rag_pdf_app
   source .venv/bin/activate   # Windows: .venv\Scripts\activate
   uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

> Note: Ollama aapke PC par chalega, isliye Arena ke online preview se connect nahi hoga. Apne PC wale `localhost:8000` par chalega.

---

## Teesra FREE Option: Google Gemini (Free)

Agar Groq nahi chahiye to Gemini bhi free hai:
1. https://aistudio.google.com/apikey par jao
2. Free API key banao
3. `.env` me:
   ```
   RAG_LLM_PROVIDER=openai
   OPENAI_API_KEY=tumhari_gemini_key
   OPENAI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   OPENAI_MODEL=gemini-2.0-flash
   ```

---

## Comparison

| Option | Cost | Speed | Arena Preview | Offline | Setup |
|---|---|---|---|---|---|
| **Groq FREE** | ₹0 | Bahut fast | ✅ Chalega | ❌ | 2 min |
| Gemini FREE | ₹0 | Fast | ✅ Chalega | ❌ | 2 min |
| Ollama | ₹0 | Slow (PC par) | ❌ | ✅ | 10 min + 2GB download |
| Extractive | ₹0 | Instant | ✅ | ✅ | 0 min (par AI nahi hai) |

**Final: Groq FREE sabse best hai is app ke liye.**
