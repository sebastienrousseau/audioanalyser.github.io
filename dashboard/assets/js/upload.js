// SPDX-License-Identifier: Apache-2.0 OR MIT
/*
 * Drag-and-drop upload for the Tools page: recordings dropped on (or
 * chosen in) #uploadZone go one at a time to POST /upload_audio, which
 * keeps only WAV files with a plain name and never replaces one. The
 * checks here only save a round trip; the server decides.
 * Tested by tests/js/upload.test.js.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.AudioUpload = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  const MAX_BYTES = 100 * 1024 * 1024; // MAX_UPLOAD_BYTES in speech_text_server.py

  /** Why `file` cannot be uploaded, or null. */
  function uploadProblem(file, maxBytes = MAX_BYTES) {
    if (!/\.wav$/i.test(file.name)) return `${file.name}: only .wav recordings can be added`;
    if (file.size === 0) return `${file.name}: the file is empty`;
    if (file.size > maxBytes) return `${file.name}: larger than the ${maxBytes / 1048576} MB limit`;
    return null;
  }

  /** Upload one file; resolves to a line for the status list. */
  async function uploadFile(file, fetchImpl) {
    const problem = uploadProblem(file);
    if (problem) return problem;
    const body = new FormData();
    body.append('file', file, file.name);
    try {
      const response = await fetchImpl('/upload_audio', { method: 'POST', body });
      const reply = await response.json().catch(() => ({}));
      if (response.ok) return `${reply.name} added`;
      if (reply.error) return `${file.name}: ${reply.error}`;
      if (response.status === 413) return `${file.name}: larger than the ${MAX_BYTES / 1048576} MB limit`;
      return `${file.name}: HTTP ${response.status}`;
    } catch (error) {
      return `${file.name}: ${error.message}`;
    }
  }

  function attach(doc) {
    const zone = doc.getElementById('uploadZone');
    const input = doc.getElementById('uploadInput');
    const list = doc.getElementById('uploadStatus');
    if (!zone || !input || !list) return;

    async function uploadAll(files) {
      list.replaceChildren();
      for (const file of files) {
        const item = doc.createElement('li');
        item.textContent = `${file.name}: uploading…`;
        list.appendChild(item);
        item.textContent = await uploadFile(file, fetch);
      }
      input.value = '';
      if (typeof window.listAudioFiles === 'function') window.listAudioFiles();
      doc.getElementById('vizRefresh')?.click();
    }

    // A file dropped beside the zone would otherwise open in the tab.
    for (const type of ['dragover', 'drop']) doc.addEventListener(type, (event) => event.preventDefault());
    zone.addEventListener('dragover', () => zone.classList.add('is-dragover'));
    zone.addEventListener('dragleave', () => zone.classList.remove('is-dragover'));
    zone.addEventListener('drop', (event) => {
      zone.classList.remove('is-dragover');
      uploadAll(Array.from(event.dataTransfer.files));
    });
    input.addEventListener('change', () => uploadAll(Array.from(input.files)));
  }

  if (typeof document !== 'undefined') document.addEventListener('DOMContentLoaded', () => attach(document));

  return { uploadProblem, uploadFile, MAX_BYTES };
});
