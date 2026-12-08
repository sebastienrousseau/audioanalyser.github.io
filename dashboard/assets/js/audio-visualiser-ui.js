// SPDX-License-Identifier: Apache-2.0 OR MIT
/*
 * The Tools page's Audio Visualisation card: loads a recording from
 * /serve_audio, draws its waveform and averaged spectrum, lists its peaks,
 * and draws a live spectrum while it plays. The numbers come from
 * audio-visualiser.js; this file only draws them. File names reach the
 * page through textContent and encodeURIComponent, never as markup.
 */
(function () {
  'use strict';
  const V = window.AudioVisualiser;
  const LOW_HZ = 20;
  const INK = '#1f1f1f';
  const GRID = '#d8d8d8';
  const WAVE = '#06c';
  const PEAK = '#b00020';
  const FONT = '14px system-ui, sans-serif';

  const el = (id) => document.getElementById(id);
  let live = null; // { context, analyser } once playback starts

  function status(text) {
    el('vizStatus').textContent = text;
  }

  function clear(canvas) {
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#ffffff';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.font = FONT;
    return ctx;
  }

  function drawWaveform(canvas, samples, sampleRate, peak) {
    const ctx = clear(canvas);
    const { width, height } = canvas;
    const mid = height / 2;
    const { min, max } = V.waveformColumns(samples, width);
    ctx.fillStyle = WAVE;
    for (let x = 0; x < width; x++) {
      const top = mid - max[x] * mid;
      ctx.fillRect(x, top, 1, Math.max(1, (max[x] - min[x]) * mid));
    }
    const px = (peak.seconds * sampleRate * width) / samples.length;
    ctx.fillStyle = PEAK;
    ctx.fillRect(Math.round(px), 0, 2, height);
    ctx.fillStyle = INK;
    ctx.fillText(`${(samples.length / sampleRate).toFixed(2)} s`, width - 70, height - 8);
  }

  function drawFrequencyGrid(ctx, width, height, highHz) {
    ctx.strokeStyle = GRID;
    ctx.fillStyle = INK;
    for (const hz of [50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]) {
      if (hz > highHz) break;
      const x = V.logX(hz, width, LOW_HZ, highHz);
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, height - 20);
      ctx.stroke();
      ctx.fillText(hz >= 1000 ? `${hz / 1000} kHz` : `${hz} Hz`, x + 3, height - 5);
    }
  }

  /* One dB curve on a log-frequency axis; dB maps floorDb..0 to the height. */
  function plotDb(ctx, freqs, db, plot, colour) {
    const { width, height, highHz, floorDb } = plot;
    ctx.strokeStyle = colour;
    ctx.beginPath();
    let started = false;
    for (let k = 1; k < db.length; k++) {
      if (freqs[k] < LOW_HZ || freqs[k] > highHz) continue;
      const x = V.logX(freqs[k], width, LOW_HZ, highHz);
      const y = (Math.min(0, Math.max(floorDb, db[k])) / floorDb) * (height - 20);
      if (started) ctx.lineTo(x, y);
      else ctx.moveTo(x, y);
      started = true;
    }
    ctx.stroke();
  }

  function drawSpectrum(canvas, spectrum, peaks, sampleRate) {
    const ctx = clear(canvas);
    const plot = { width: canvas.width, height: canvas.height, highHz: Math.min(20000, sampleRate / 2), floorDb: -120 };
    drawFrequencyGrid(ctx, plot.width, plot.height, plot.highHz);
    plotDb(ctx, spectrum.freqs, spectrum.db, plot, WAVE);
    ctx.fillStyle = PEAK;
    for (const p of peaks) {
      const x = V.logX(p.hz, plot.width, LOW_HZ, plot.highHz);
      const y = (Math.max(plot.floorDb, p.db) / plot.floorDb) * (plot.height - 20);
      ctx.fillRect(x - 3, y - 3, 6, 6);
    }
  }

  function showPeaks(peak, peaks, level) {
    const list = el('vizPeaks');
    list.replaceChildren();
    const add = (text) => {
      const item = document.createElement('li');
      item.textContent = text;
      list.appendChild(item);
    };
    add(`Sample peak: ${peak.dbfs.toFixed(1)} dBFS at ${peak.seconds.toFixed(2)} s (red line)`);
    add(`RMS level: ${level.rms.dbfs.toFixed(1)} dBFS`);
    add(`Clipped samples: ${level.clipped}${level.clipped ? ' (at full scale: the recording distorts)' : ''}`);
    for (const p of peaks) add(`Spectral peak: ${Math.round(p.hz)} Hz at ${p.db.toFixed(1)} dB`);
  }

  async function analyse() {
    const name = el('vizFile').value;
    if (!name) return status('Choose a recording first.');
    status(`Loading ${name}…`);
    try {
      const response = await fetch(`/serve_audio?filename=${encodeURIComponent(name)}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const bytes = await response.arrayBuffer();
      const context = new OfflineAudioContext(1, 1, V.wavSampleRate(bytes) || 44100);
      const buffer = await context.decodeAudioData(bytes);
      const channels = Array.from({ length: buffer.numberOfChannels }, (_, c) => buffer.getChannelData(c));
      const samples = V.mixToMono(channels);
      const peak = V.samplePeak(samples, buffer.sampleRate);
      const level = { rms: V.rmsLevel(samples), clipped: V.clippedSamples(channels) };
      const spectrum = V.spectrum(samples, buffer.sampleRate);
      const peaks = V.spectralPeaks(spectrum.freqs, spectrum.db, 5);
      drawWaveform(el('vizWaveform'), samples, buffer.sampleRate, peak);
      drawSpectrum(el('vizSpectrum'), spectrum, peaks, buffer.sampleRate);
      showPeaks(peak, peaks, level);
      const audio = el('vizAudio');
      audio.src = `/serve_audio?filename=${encodeURIComponent(name)}`;
      audio.hidden = false;
      el('vizResults').hidden = false;
      status(`${name}: ${buffer.numberOfChannels} channel(s), ${buffer.sampleRate} Hz. Play it to see the live spectrum.`);
    } catch (error) {
      status(`Could not analyse ${name}: ${error.message}`);
    }
  }

  function startLive() {
    if (!live) {
      const context = new AudioContext();
      const analyser = context.createAnalyser();
      analyser.fftSize = 4096;
      context.createMediaElementSource(el('vizAudio')).connect(analyser);
      analyser.connect(context.destination);
      live = { context, analyser };
    }
    live.context.resume();
    requestAnimationFrame(drawLive);
  }

  function drawLive() {
    const audio = el('vizAudio');
    if (audio.paused || audio.ended) return; // keep the last full frame
    const { analyser, context } = live;
    const db = new Float32Array(analyser.frequencyBinCount);
    analyser.getFloatFrequencyData(db);
    const freqs = Float32Array.from(db, (_, k) => (k * context.sampleRate) / analyser.fftSize);
    const canvas = el('vizLive');
    const ctx = clear(canvas);
    const plot = { width: canvas.width, height: canvas.height, highHz: Math.min(20000, context.sampleRate / 2), floorDb: -120 };
    drawFrequencyGrid(ctx, plot.width, plot.height, plot.highHz);
    plotDb(ctx, freqs, db, plot, WAVE);
    drawTrace(ctx, analyser, plot.width, plot.height);
    ctx.fillStyle = INK;
    ctx.fillText(`${audio.currentTime.toFixed(2)} s`, plot.width - 70, plot.height - 30);
    requestAnimationFrame(drawLive);
  }

  /* The current block of samples as a trace across the top quarter. */
  function drawTrace(ctx, analyser, width, height) {
    const samples = new Float32Array(analyser.fftSize);
    analyser.getFloatTimeDomainData(samples);
    const mid = height / 8;
    ctx.strokeStyle = PEAK;
    ctx.beginPath();
    for (let x = 0; x < width; x++) {
      const y = mid - samples[Math.floor((x * samples.length) / width)] * mid;
      if (x === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }

  function exportPng(canvasId) {
    const name = (el('vizFile').value || 'recording').replace(/\.wav$/i, '');
    el(canvasId).toBlob((blob) => {
      const link = document.createElement('a');
      link.href = URL.createObjectURL(blob);
      link.download = `${name}-${canvasId.replace('viz', '').toLowerCase()}.png`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    }, 'image/png');
  }

  async function listRecordings() {
    const select = el('vizFile');
    try {
      const response = await fetch('/list_audio_files');
      const files = await response.json();
      select.replaceChildren();
      for (const file of files) select.appendChild(new Option(file.name, file.name));
      status(files.length ? '' : 'No recordings yet: record one above, then refresh this list.');
    } catch (error) {
      status(`Could not list recordings: ${error.message}`);
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!el('vizFile')) return;
    el('vizRefresh').addEventListener('click', listRecordings);
    el('vizLoad').addEventListener('click', analyse);
    el('vizAudio').addEventListener('play', startLive);
    for (const button of document.querySelectorAll('[data-viz-export]')) {
      button.addEventListener('click', () => exportPng(button.dataset.vizExport));
    }
    listRecordings();
  });
})();
