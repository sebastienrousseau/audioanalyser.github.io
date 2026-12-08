// SPDX-License-Identifier: Apache-2.0 OR MIT
// Run with: make test-js
'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const U = require('../../dashboard/assets/js/upload.js');

const wav = (name, size = 44) => new File([new Uint8Array(size)], name, { type: 'audio/wav' });

function fakeFetch(status, reply) {
  const calls = [];
  const fetch = async (url, options) => {
    calls.push({ url, options });
    return {
      ok: status >= 200 && status < 300,
      status,
      json: async () => {
        if (reply === undefined) throw new SyntaxError('not JSON');
        return reply;
      },
    };
  };
  return { fetch, calls };
}

test('uploadProblem accepts a .wav file of any case', () => {
  assert.equal(U.uploadProblem(wav('call.wav')), null);
  assert.equal(U.uploadProblem(wav('CALL.WAV')), null);
});

test('uploadProblem refuses other types, empty files and files over the limit', () => {
  assert.match(U.uploadProblem(wav('call.mp3')), /only \.wav/);
  assert.match(U.uploadProblem(wav('call.wav', 0)), /empty/);
  assert.match(U.uploadProblem(wav('call.wav', 11), 10), /larger than/);
});

test('uploadFile posts the file as multipart field "file"', async () => {
  const { fetch, calls } = fakeFetch(201, { result: 'Uploaded', name: 'call.wav' });

  const message = await U.uploadFile(wav('call.wav'), fetch);

  assert.equal(message, 'call.wav added');
  assert.equal(calls[0].url, '/upload_audio');
  assert.equal(calls[0].options.method, 'POST');
  assert.equal(calls[0].options.body.get('file').name, 'call.wav');
});

test('uploadFile does not send a file the check refuses', async () => {
  const { fetch, calls } = fakeFetch(201, {});

  const message = await U.uploadFile(wav('call.mp3'), fetch);

  assert.match(message, /only \.wav/);
  assert.equal(calls.length, 0);
});

test('uploadFile reports the server error, or the status when it is not JSON', async () => {
  const conflict = fakeFetch(409, { error: 'call.wav already exists' });
  assert.equal(await U.uploadFile(wav('call.wav'), conflict.fetch), 'call.wav: call.wav already exists');

  const tooLarge = fakeFetch(413);
  assert.match(await U.uploadFile(wav('call.wav'), tooLarge.fetch), /^call\.wav: larger than the 100 MB limit/);

  const broken = fakeFetch(500);
  assert.equal(await U.uploadFile(wav('call.wav'), broken.fetch), 'call.wav: HTTP 500');
});

test('uploadFile reports a network failure', async () => {
  const message = await U.uploadFile(wav('call.wav'), async () => {
    throw new TypeError('Failed to fetch');
  });

  assert.equal(message, 'call.wav: Failed to fetch');
});
