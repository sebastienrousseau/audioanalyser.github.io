// SPDX-License-Identifier: Apache-2.0 OR MIT
/*
 * Audio visualisation for the dashboard: the numbers behind the waveform,
 * spectrum and peak readouts. No DOM here, so Node's test runner checks it
 * (tests/js/audio-visualiser.test.js); audio-visualiser-ui.js draws it.
 *
 * Data: one mono Float32Array of samples in [-1, 1] at a known sample rate
 * (a recording's channels averaged). Everything below is derived from it
 * and held only while a recording is shown.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.AudioVisualiser = api;
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';

  /** Average the channels of an AudioBuffer-like object into one array. */
  function mixToMono(channels) {
    const length = channels[0].length;
    const out = new Float32Array(length);
    for (const channel of channels) {
      for (let i = 0; i < length; i++) out[i] += channel[i] / channels.length;
    }
    return out;
  }

  /** Lowest and highest sample in each of `columns` equal slices. */
  function waveformColumns(samples, columns) {
    const min = new Float32Array(columns);
    const max = new Float32Array(columns);
    const step = samples.length / columns;
    for (let c = 0; c < columns; c++) {
      const start = Math.floor(c * step);
      const end = Math.max(start + 1, Math.floor((c + 1) * step));
      let lo = 0;
      let hi = 0;
      for (let i = start; i < end && i < samples.length; i++) {
        if (samples[i] < lo) lo = samples[i];
        if (samples[i] > hi) hi = samples[i];
      }
      min[c] = lo;
      max[c] = hi;
    }
    return { min, max };
  }

  /** In-place radix-2 FFT; `re.length` must be a power of two. */
  function fft(re, im) {
    const n = re.length;
    if (n & (n - 1)) throw new RangeError('FFT size must be a power of two');
    for (let i = 1, j = 0; i < n; i++) {
      let bit = n >> 1;
      for (; j & bit; bit >>= 1) j ^= bit;
      j ^= bit;
      if (i < j) {
        [re[i], re[j]] = [re[j], re[i]];
        [im[i], im[j]] = [im[j], im[i]];
      }
    }
    for (let len = 2; len <= n; len <<= 1) {
      const angle = (-2 * Math.PI) / len;
      for (let i = 0; i < n; i += len) {
        for (let k = 0; k < len / 2; k++) {
          const wr = Math.cos(angle * k);
          const wi = Math.sin(angle * k);
          const a = i + k;
          const b = a + len / 2;
          const tr = re[b] * wr - im[b] * wi;
          const ti = re[b] * wi + im[b] * wr;
          re[b] = re[a] - tr;
          im[b] = im[a] - ti;
          re[a] += tr;
          im[a] += ti;
        }
      }
    }
  }

  function hann(size) {
    const w = new Float32Array(size);
    for (let i = 0; i < size; i++) w[i] = 0.5 - 0.5 * Math.cos((2 * Math.PI * i) / (size - 1));
    return w;
  }

  /*
   * Average power spectrum (Welch): Hann-windowed frames of `size`
   * samples, at most `maxFrames` of them spread over the recording, so a
   * long file costs the same as a short one. Returns dB relative to a
   * full-scale sine, one value per bin from 0 Hz to Nyquist.
   */
  function spectrum(samples, sampleRate, size = 4096, maxFrames = 256) {
    const window = hann(size);
    const windowSum = window.reduce((a, b) => a + b, 0);
    const bins = size / 2 + 1;
    const power = new Float64Array(bins);
    const available = Math.max(1, Math.floor((samples.length - size) / (size / 2)) + 1);
    const frames = Math.min(available, maxFrames);
    const stride = samples.length > size ? (samples.length - size) / Math.max(1, frames - 1) : 0;
    const re = new Float64Array(size);
    const im = new Float64Array(size);
    for (let f = 0; f < frames; f++) {
      const start = Math.floor(f * stride);
      for (let i = 0; i < size; i++) {
        re[i] = (samples[start + i] || 0) * window[i];
        im[i] = 0;
      }
      fft(re, im);
      for (let k = 0; k < bins; k++) power[k] += re[k] * re[k] + im[k] * im[k];
    }
    const freqs = new Float32Array(bins);
    const db = new Float32Array(bins);
    for (let k = 0; k < bins; k++) {
      freqs[k] = (k * sampleRate) / size;
      const amplitude = (2 * Math.sqrt(power[k] / frames)) / windowSum;
      db[k] = 20 * Math.log10(Math.max(amplitude, 1e-12));
    }
    return { freqs, db };
  }

  /*
   * The `count` strongest local maxima of a spectrum above `minHz`, no two
   * closer than `separationHz` and none more than `rangeDb` below the
   * strongest (window sidelobes and the noise floor are not peaks),
   * strongest first.
   */
  function spectralPeaks(freqs, db, count = 5, separationHz = 50, minHz = 20, rangeDb = 40) {
    const candidates = [];
    for (let k = 1; k < db.length - 1; k++) {
      if (freqs[k] >= minHz && db[k] > db[k - 1] && db[k] >= db[k + 1]) {
        candidates.push({ hz: freqs[k], db: db[k] });
      }
    }
    candidates.sort((a, b) => b.db - a.db);
    const peaks = [];
    for (const c of candidates) {
      if (c.db < candidates[0].db - rangeDb) break;
      if (peaks.every((p) => Math.abs(p.hz - c.hz) >= separationHz)) peaks.push(c);
      if (peaks.length === count) break;
    }
    return peaks;
  }

  /*
   * The sample rate in a WAV file's fmt chunk, or null when the bytes are
   * not RIFF/WAVE. Decoding at this rate keeps the samples as recorded:
   * decodeAudioData resamples to its context's rate, which moves and
   * smooths a one-sample peak.
   */
  function wavSampleRate(arrayBuffer) {
    const view = new DataView(arrayBuffer);
    const tag = (at) => (at + 4 <= view.byteLength ? String.fromCharCode(...new Uint8Array(arrayBuffer, at, 4)) : '');
    if (tag(0) !== 'RIFF' || tag(8) !== 'WAVE') return null;
    let at = 12;
    while (at + 8 <= view.byteLength) {
      const size = view.getUint32(at + 4, true);
      if (tag(at) === 'fmt ') return at + 16 <= view.byteLength ? view.getUint32(at + 12, true) : null;
      at += 8 + size + (size % 2); // chunks are padded to an even length
    }
    return null;
  }

  /** The largest absolute sample, its level in dBFS and when it occurs. */
  function samplePeak(samples, sampleRate) {
    let index = 0;
    let amplitude = 0;
    for (let i = 0; i < samples.length; i++) {
      const a = Math.abs(samples[i]);
      if (a > amplitude) {
        amplitude = a;
        index = i;
      }
    }
    const dbfs = amplitude > 0 ? 20 * Math.log10(amplitude) : -Infinity;
    return { amplitude, dbfs, seconds: index / sampleRate };
  }

  /*
   * Root-mean-square level, the loudness meter's reading: dBFS here is
   * 20 log10(rms), so a full-scale sine reads -3.01 dBFS.
   */
  function rmsLevel(samples) {
    let sum = 0;
    for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i];
    const rms = samples.length ? Math.sqrt(sum / samples.length) : 0;
    return { rms, dbfs: rms > 0 ? 20 * Math.log10(rms) : -Infinity };
  }

  /*
   * Samples at full scale in any channel, counted before the channels are
   * mixed (mixing halves a one-channel clip). 16-bit full scale decodes to
   * 32767/32768 and -1, so that is the threshold.
   */
  function clippedSamples(channels, threshold = 32767 / 32768) {
    let count = 0;
    for (const channel of channels) {
      for (let i = 0; i < channel.length; i++) if (Math.abs(channel[i]) >= threshold) count++;
    }
    return count;
  }

  /** x position of a frequency on a log axis from `lowHz` to `highHz`. */
  function logX(hz, width, lowHz, highHz) {
    const clamped = Math.min(Math.max(hz, lowHz), highHz);
    return (Math.log(clamped / lowHz) / Math.log(highHz / lowHz)) * width;
  }

  return { mixToMono, waveformColumns, fft, spectrum, spectralPeaks, samplePeak, rmsLevel, clippedSamples, wavSampleRate, logX };
});
