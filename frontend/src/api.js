export async function api(path, options = {}) {
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : `Request failed (${response.status})`);
  return data;
}
export const post = (path, body) => api(path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)});
export function uploadPDF(file, progress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/documents');
    xhr.upload.onprogress = e => { if (e.lengthComputable) progress(Math.round(100 * e.loaded / e.total), false); };
    xhr.upload.onload = () => progress(100, true);
    xhr.onerror = () => reject(new Error('Upload failed. Please check your connection.'));
    xhr.onload = () => { let data = {}; try { data = JSON.parse(xhr.responseText); } catch {} if (xhr.status >= 200 && xhr.status < 300) resolve(data); else reject(new Error(data.detail || 'Upload failed.')); };
    const form = new FormData(); form.append('file', file); xhr.send(form);
  });
}
export const languages = [['auto','Auto-detect'],['en','English'],['hi','हिन्दी · Hindi'],['hinglish','Hinglish'],['bn','বাংলা · Bengali'],['mr','मराठी · Marathi'],['ta','தமிழ் · Tamil'],['te','తెలుగు · Telugu'],['ur','اردو · Urdu'],['es','Español · Spanish'],['fr','Français · French'],['de','Deutsch · German'],['pt','Português · Portuguese'],['ar','العربية · Arabic'],['zh','中文 · Chinese'],['ja','日本語 · Japanese']];
export const formatDate = value => value ? new Date(value).toLocaleDateString(undefined, {month:'short', day:'numeric', year:'numeric'}) : '—';
export const formatSize = value => value == null ? '—' : value < 1024*1024 ? `${Math.max(1,Math.round(value/1024))} KB` : `${(value/(1024*1024)).toFixed(1)} MB`;
