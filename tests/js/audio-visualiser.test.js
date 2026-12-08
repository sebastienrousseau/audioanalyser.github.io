// SPDX-License-Identifier: Apache-2.0 OR MIT
// Run with: make test-js
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const V = require('../../dashboard/assets/js/audio-visualiser.js');

const RATE = 48000;
const BIN = RATE / 4096; // 11.71875 Hz per bin at the default size

function sine(hz, amplitude, seconds, rate = RATE) {
  const out = new Float32Array(Math.round(seconds * rate));
  for (let i = 0; i < out.length; i++) out[i] = amplitude * Math.sin((2 * Math.PI * hz * i) / rate);
  return out;
}

function add(a, b) {
  return a.map((x, i) => x + b[i]);
}

test('mixToMono averages the channels', () => {
  const mono = V.mixToMono([Float32Array.of(1, 0, -1), Float32Array.of(0, 0, 1)]);
  assert.deepEqual(Array.from(mono), [0.5, 0, 0]);
});

test('waveformColumns keeps each slice\'s lowest and highest sample', () => {
  const { min, max } = V.waveformColumns(Float32Array.of(0.1, -0.5, 0.9, 0.2, -0.3, 0.4), 2);
  assert.deepEqual(Array.from(min).map((x) => +x.toFixed(2)), [-0.5, -0.3]);
  assert.deepEqual(Array.from(max).map((x) => +x.toFixed(2)), [0.9, 0.4]);
});

test('waveformColumns gives every column a sample when columns outnumber samples', () => {
  const { max } = V.waveformColumns(Float32Array.of(0.5, 1), 4);
  assert.deepEqual(Array.from(max), [0.5, 0.5, 1, 1]);
});

test('fft of an impulse is flat', () => {
  const re = Float64Array.of(1, 0, 0, 0, 0, 0, 0, 0);
  const im = new Float64Array(8);
  V.fft(re, im);
  assert.ok(re.every((x) => Math.abs(x - 1) < 1e-12));
  assert.ok(im.every((x) => Math.abs(x) < 1e-12));
});

test('fft puts a cosine on its bin', () => {
  const n = 16;
  const re = Float64Array.from({ length: n }, (_, i) => Math.cos((2 * Math.PI * 3 * i) / n));
  const im = new Float64Array(n);
  V.fft(re, im);
  const mags = Array.from(re, (x, k) => Math.hypot(x, im[k]));
  assert.ok(Math.abs(mags[3] - n / 2) < 1e-9);
  assert.ok(Math.abs(mags[n - 3] - n / 2) < 1e-9);
  assert.ok(mags.filter((_, k) => k !== 3 && k !== n - 3).every((m) => m < 1e-9));
});

test('fft refuses a size that is not a power of two', () => {
  assert.throws(() => V.fft(new Float64Array(6), new Float64Array(6)), RangeError);
});

test('spectrum reads a half-scale sine at its frequency and level (-6.02 dB)', () => {
  const hz = 86 * BIN; // on a bin centre, so no scalloping loss
  const { freqs, db } = V.spectrum(sine(hz, 0.5, 1), RATE);
  let k = 0;
  for (let i = 1; i < db.length; i++) if (db[i] > db[k]) k = i;
  assert.equal(freqs[k], hz);
  assert.ok(Math.abs(db[k] - 20 * Math.log10(0.5)) < 0.05, `level ${db[k]}`);
});

test('spectrum handles a recording shorter than one frame', () => {
  const { db } = V.spectrum(sine(1000, 0.5, 0.01), RATE);
  assert.equal(db.length, 2049);
  assert.ok(db.every(Number.isFinite));
});

test('spectralPeaks finds two tones, strongest first', () => {
  const low = 38 * BIN; // about 445 Hz
  const high = 171 * BIN; // about 2004 Hz
  const { freqs, db } = V.spectrum(add(sine(low, 0.2, 1), sine(high, 0.6, 1)), RATE);
  const peaks = V.spectralPeaks(freqs, db, 2);
  assert.deepEqual(peaks.map((p) => p.hz), [high, low]);
});

test('spectralPeaks keeps peaks at least the separation apart', () => {
  // Local maxima at 100, 120 and 300 Hz; 120 is within 50 Hz of 100.
  const freqs = Float32Array.of(0, 100, 110, 120, 200, 300, 400);
  const db = Float32Array.of(-90, -10, -40, -12, -60, -20, -90);
  const peaks = V.spectralPeaks(freqs, db, 3, 50, 20);
  assert.deepEqual(peaks.map((p) => p.hz), [100, 300]);
});

test('samplePeak reports level and time of the loudest sample', () => {
  const samples = new Float32Array(48000);
  samples[24000] = -0.5;
  const peak = V.samplePeak(samples, RATE);
  assert.equal(peak.amplitude, 0.5);
  assert.equal(peak.seconds, 0.5);
  assert.ok(Math.abs(peak.dbfs + 6.0206) < 1e-3);
});

test('samplePeak of silence is -Infinity dBFS', () => {
  assert.equal(V.samplePeak(new Float32Array(10), RATE).dbfs, -Infinity);
});

test('logX maps the axis ends and clamps outside them', () => {
  assert.equal(V.logX(20, 1000, 20, 20000), 0);
  assert.equal(V.logX(20000, 1000, 20, 20000), 1000);
  assert.ok(Math.abs(V.logX(632.4555, 1000, 20, 20000) - 500) < 1e-3);
  assert.equal(V.logX(5, 1000, 20, 20000), 0);
});

function wavHeader(rate, { extraChunk = false } = {}) {
  const chunks = [];
  const str = (s) => Buffer.from(s, 'ascii');
  const u32 = (n) => { const b = Buffer.alloc(4); b.writeUInt32LE(n); return b; };
  const u16 = (n) => { const b = Buffer.alloc(2); b.writeUInt16LE(n); return b; };
  chunks.push(str('RIFF'), u32(0), str('WAVE'));
  if (extraChunk) chunks.push(str('LIST'), u32(4), str('INFO'));
  chunks.push(str('fmt '), u32(16), u16(1), u16(2), u32(rate), u32(rate * 4), u16(4), u16(16));
  chunks.push(str('data'), u32(0));
  const buf = Buffer.concat(chunks);
  return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length);
}

test('wavSampleRate reads the rate from the fmt chunk', () => {
  assert.equal(V.wavSampleRate(wavHeader(48000)), 48000);
  assert.equal(V.wavSampleRate(wavHeader(22050, { extraChunk: true })), 22050);
});

test('wavSampleRate returns null for a file that is not WAV', () => {
  assert.equal(V.wavSampleRate(new TextEncoder().encode('ID3 not a wave file').buffer), null);
  assert.equal(V.wavSampleRate(new ArrayBuffer(4)), null);
});

test('spectralPeaks drops peaks more than rangeDb below the strongest', () => {
  const freqs = Float32Array.of(0, 100, 200, 300, 400, 500, 600);
  const db = Float32Array.of(-99, -10, -99, -45, -99, -60, -99);
  const peaks = V.spectralPeaks(freqs, db, 5, 50, 20, 40);
  assert.deepEqual(peaks.map((p) => p.hz), [100, 300]);
});

test('rmsLevel of a full-scale sine is 1/sqrt(2), -3.01 dBFS', () => {
  const level = V.rmsLevel(sine(1000, 1, 1));
  assert.ok(Math.abs(level.rms - Math.SQRT1_2) < 1e-4);
  assert.ok(Math.abs(level.dbfs - -3.01) < 0.01);
});

test('rmsLevel of a constant is its magnitude', () => {
  assert.ok(Math.abs(V.rmsLevel(new Float32Array(8).fill(-0.5)).rms - 0.5) < 1e-9);
});

test('rmsLevel of silence or no samples is -Infinity dBFS', () => {
  assert.equal(V.rmsLevel(new Float32Array(10)).dbfs, -Infinity);
  assert.equal(V.rmsLevel(new Float32Array(0)).rms, 0);
});

test('clippedSamples counts full-scale samples in every channel', () => {
  // 16-bit full scale decodes to 32767/32768 and -1.
  const top = 32767 / 32768;
  const left = Float32Array.of(0, top, 0.5, -1, -0.9999);
  const right = Float32Array.of(1, 0, 0, 0, 0);
  assert.equal(V.clippedSamples([left, right]), 3);
});

test('clippedSamples finds none below full scale', () => {
  assert.equal(V.clippedSamples([sine(440, 0.99, 0.1)]), 0);
});
