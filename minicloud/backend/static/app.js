'use strict';
const input = document.querySelector('#file');
const zone = document.querySelector('#dropzone');
if (input && zone) {
  for (const event of ['dragenter', 'dragover']) {
    zone.addEventListener(event, e => { e.preventDefault(); zone.classList.add('dragging'); });
  }
  for (const event of ['dragleave', 'drop']) {
    zone.addEventListener(event, e => { e.preventDefault(); zone.classList.remove('dragging'); });
  }
  zone.addEventListener('drop', e => {
    if (e.dataTransfer.files.length) {
      const dt = new DataTransfer();
      dt.items.add(e.dataTransfer.files[0]);
      input.files = dt.files;
    }
  });
  document.querySelector('#upload-form').addEventListener('submit', e => {
    if (input.files[0]?.size > 25 * 1024 * 1024) {
      e.preventDefault(); alert('Maximum 25 MB per file.');
    } else { const btn = e.currentTarget.querySelector('button'); btn.disabled = true; btn.textContent = 'Uploading …'; }
  });
}
document.querySelectorAll('.delete-form').forEach(form => form.addEventListener('submit', e => {
  if (!confirm('Delete this file from both MinIO and PostgreSQL?')) e.preventDefault();
}));
const search = document.querySelector('#search');
if (search) search.addEventListener('input', () => {
  const query = search.value.toLocaleLowerCase('en');
  const rows = [...document.querySelectorAll('[data-file]')];
  rows.forEach(row => row.hidden = !row.dataset.file.toLocaleLowerCase('en').includes(query));
  document.querySelector('#no-results').hidden = !rows.length || rows.some(row => !row.hidden);
});
const countdown = document.querySelector('#countdown');
if (countdown) {
  const end = Date.now() + Number(countdown.dataset.seconds) * 1000;
  const timer = setInterval(() => {
    const seconds = Math.max(0, Math.ceil((end - Date.now()) / 1000));
    countdown.textContent = seconds ? `${seconds} ${seconds === 1 ? 'second' : 'seconds'}` : 'Link expired';
    if (!seconds) clearInterval(timer);
  }, 250);
}
const copy = document.querySelector('#copy-link');
if (copy) copy.addEventListener('click', async () => {
  const field = document.querySelector('#share-link');
  const status = document.querySelector('#copy-status');
  try { await navigator.clipboard.writeText(field.value); status.textContent = 'Link copied.'; }
  catch { field.select(); status.textContent = 'Link selected. Press Ctrl+C or Cmd+C to copy.'; }
});
