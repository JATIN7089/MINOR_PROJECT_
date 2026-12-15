(() => {
  const $pip = id => document.getElementById(id);
  const launcher = $pip('petLauncher'), panel = $pip('petPanel');
  const input = $pip('petInput'), messages = $pip('petMessages');
  const selector = $pip('petLanguage');
  // Keep the same choices as the document chat without duplicating the list.
  selector.innerHTML = $pip('answerLanguage').innerHTML;
  try {
    const saved = localStorage.getItem('paperlyPipLanguage');
    if (saved && [...selector.options].some(option => option.value === saved)) selector.value = saved;
  } catch (_) {}
  selector.addEventListener('change', () => {
    try { localStorage.setItem('paperlyPipLanguage', selector.value); } catch (_) {}
  });

  let welcomed = false;
  function add(text, user = false) {
    const el = document.createElement('div');
    el.className = 'pet-message' + (user ? ' user' : '');
    el.textContent = text;
    messages.append(el);
    messages.scrollTop = messages.scrollHeight;
    return el;
  }
  function action(label, fn) {
    const button = document.createElement('button');
    button.type = 'button'; button.className = 'pet-route'; button.textContent = label;
    button.onclick = fn; messages.append(button); messages.scrollTop = messages.scrollHeight;
  }
  function detectLanguage(text) {
    if (/[\u0900-\u097f]/u.test(text)) return 'hi';
    if (/[\u0980-\u09ff]/u.test(text)) return 'bn';
    if (/[\u0b80-\u0bff]/u.test(text)) return 'ta';
    if (/[\u0c00-\u0c7f]/u.test(text)) return 'te';
    if (/[\u3040-\u30ff]/u.test(text)) return 'ja';
    if (/[\u4e00-\u9fff]/u.test(text)) return 'zh';
    if (/[\u0600-\u06ff]/u.test(text)) return /[پچژگںے]/u.test(text) ? 'ur' : 'ar';
    if (/\b(kya|kaise|kaisa|karna|karo|karein|karun|nahi|nhi|mein|mujhe|mera|meri|wala|hai|hain|batao|samjhao)\b/i.test(text)) return 'hinglish';
    if (/\b(cómo|como|ayuda|archivo|subir|error|documento)\b/i.test(text)) return 'es';
    if (/\b(comment|aide|fichier|télécharger|document)\b/i.test(text)) return 'fr';
    return 'en';
  }
  async function answer(topic, question = '') {
    const selected = selector.value;
    const language = selected === 'auto' ? detectLanguage(question) : selected;
    const bubble = add('…');
    try {
      const response = await fetch('/api/help/reply', {
        method: 'POST', headers: {'Content-Type': 'application/json'},
        // Only a pre-set topic and language are sent; the question remains in the browser.
        body: JSON.stringify({topic, language})
      });
      if (!response.ok) throw new Error('Unable to load help. Please try again.');
      const data = await response.json();
      bubble.textContent = data.answer + (data.notice ? '\n\n' + data.notice : '');
    } catch (error) {
      bubble.textContent = error.message || 'Unable to load help. Please try again.';
    }
    messages.scrollTop = messages.scrollHeight;
  }
  function toggle(open) {
    panel.hidden = !open;
    launcher.setAttribute('aria-expanded', String(open));
    if (open) {
      if (!welcomed) { welcomed = true; answer('welcome'); }
      input.focus();
    } else launcher.focus();
  }
  launcher.onclick = () => toggle(panel.hidden);
  $pip('petClose').onclick = () => toggle(false);
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !panel.hidden) toggle(false); });
  setTimeout(() => { $pip('petTooltip').style.opacity = '0'; }, 12000);

  function reply(question) {
    if (!question.trim()) return;
    input.value = '';
    const lower = question.toLowerCase();
    // Never display or send recognizable credentials, even to the translation service.
    if (/(gsk_|ghp_|github_pat_|ya29\.)/i.test(question)) {
      add('[Possible credential hidden]', true);
      answer('secret', question);
      return;
    }
    add(question, true);
    let topic = 'other';
    if (/github|repo|git hub/.test(lower)) topic = 'github';
    else if (/drive|google/.test(lower)) topic = 'drive';
    else if (/upload|pdf|file|document|scan|ocr|अपलोड|फ़ाइल|फाइल|दस्तावेज|subir|archivo|fichier/.test(lower)) topic = 'upload';
    else if (/error|issue|problem|nahi|nhi|fail|unavailable|help|समस्या|मदद|ayuda|aide/.test(lower)) topic = 'error';
    else if (/chat|question|answer|sawal|summary|summar|hindi|सवाल|जवाब|सारांश/.test(lower)) topic = 'chat';
    else if (/human|agent|contact|support|ticket|इंसान|सपोर्ट/.test(lower)) topic = 'support';
    answer(topic, question);
    if (topic === 'github' || topic === 'drive') action('Open ' + (topic === 'github' ? 'GitHub' : 'Google Drive') + ' connector ↗', () => openConnector(topic));
    if (topic === 'upload') {
      action('Choose a PDF ↥', () => $pip('fileInput').click());
      action('View library ↗', () => { location.hash = 'library'; toggle(false); });
    }
    if (topic === 'chat' || topic === 'other') action('Open workspace ↗', () => { location.hash = 'workspace'; toggle(false); });
  }
  $pip('petForm').onsubmit = e => { e.preventDefault(); reply(input.value); };
  document.querySelectorAll('[data-help]').forEach(button => button.onclick = () => reply(button.dataset.help));
})();
