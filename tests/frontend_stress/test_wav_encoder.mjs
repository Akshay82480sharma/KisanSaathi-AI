/**
 * Adversarial stress test for wavEncoder.ts
 * Tests diverse Float32 inputs, boundary clipping, NaN/Inf handling,
 * header chunk sizes, endianness, and downsampling ratios.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// Import wavEncoder directly
const wavEncoderPath = path.resolve('frontend/src/utils/wavEncoder.ts');
const { downsampleBuffer, encodeWAV } = await import(`file://${wavEncoderPath}`);

const outputDir = path.resolve('tests/frontend_stress/wav_output');
if (!fs.existsSync(outputDir)) {
  fs.mkdirSync(outputDir, { recursive: true });
}

let passCount = 0;
let failCount = 0;

function assert(condition, testName, details = '') {
  if (condition) {
    console.log(`  [PASS] ${testName}`);
    passCount++;
  } else {
    console.error(`  [FAIL] ${testName} - ${details}`);
    failCount++;
  }
}

async function blobToBuffer(blob) {
  const arrayBuffer = await blob.arrayBuffer();
  return Buffer.from(arrayBuffer);
}

console.log('====================================================');
console.log('RUNNING wavEncoder.ts ADVERSARIAL STRESS TEST SUITE');
console.log('====================================================\n');

// ---------------------------------------------------------------------------
// TEST 1: Header verification with standard 16kHz audio
// ---------------------------------------------------------------------------
console.log('--- Test 1: RIFF/WAVE Header Structure & Byte Calculations ---');
{
  const samples = new Float32Array([0.0, 0.5, -0.5, 1.0, -1.0]);
  const sampleRate = 16000;
  const blob = encodeWAV(samples, sampleRate);
  const buf = await blobToBuffer(blob);

  assert(buf.length === 44 + samples.length * 2, 'File length matches 44 + dataSize', `Expected ${44 + samples.length * 2}, got ${buf.length}`);
  assert(buf.toString('ascii', 0, 4) === 'RIFF', 'RIFF chunk identifier present');
  const chunkSize = buf.readUInt32LE(4);
  assert(chunkSize === 36 + samples.length * 2, 'ChunkSize == 36 + SubChunk2Size', `Expected ${36 + samples.length * 2}, got ${chunkSize}`);
  assert(buf.toString('ascii', 8, 12) === 'WAVE', 'WAVE format identifier present');

  assert(buf.toString('ascii', 12, 16) === 'fmt ', 'fmt sub-chunk identifier present');
  const subchunk1Size = buf.readUInt32LE(16);
  assert(subchunk1Size === 16, 'Subchunk1Size == 16 (Linear PCM)', `Got ${subchunk1Size}`);
  const audioFormat = buf.readUInt16LE(20);
  assert(audioFormat === 1, 'AudioFormat == 1 (Linear PCM)', `Got ${audioFormat}`);
  const numChannels = buf.readUInt16LE(22);
  assert(numChannels === 1, 'NumChannels == 1 (Mono)', `Got ${numChannels}`);
  const readSampleRate = buf.readUInt32LE(24);
  assert(readSampleRate === 16000, 'SampleRate == 16000', `Got ${readSampleRate}`);
  const byteRate = buf.readUInt32LE(28);
  assert(byteRate === 32000, 'ByteRate == SampleRate * NumChannels * BitsPerSample/8 (32000)', `Got ${byteRate}`);
  const blockAlign = buf.readUInt16LE(32);
  assert(blockAlign === 2, 'BlockAlign == NumChannels * BitsPerSample/8 (2)', `Got ${blockAlign}`);
  const bitsPerSample = buf.readUInt16LE(34);
  assert(bitsPerSample === 16, 'BitsPerSample == 16', `Got ${bitsPerSample}`);

  assert(buf.toString('ascii', 36, 40) === 'data', 'data sub-chunk identifier present');
  const dataSize = buf.readUInt32LE(40);
  assert(dataSize === samples.length * 2, 'dataSize == samples.length * 2', `Expected ${samples.length * 2}, got ${dataSize}`);
}

// ---------------------------------------------------------------------------
// TEST 2: Sample Quantization, Clamping & 16-bit Endianness
// ---------------------------------------------------------------------------
console.log('\n--- Test 2: Sample Quantization, Boundary Clamping & Endianness ---');
{
  const samples = new Float32Array([
    0.0,    // silence -> 0
    1.0,    // max positive -> +32767 (0x7FFF)
    -1.0,   // max negative -> -32768 (0x8000)
    1.5,    // clipping positive -> +32767
    -2.5,   // clipping negative -> -32768
    100.0,  // extreme positive -> +32767
    -500.0, // extreme negative -> -32768
    0.5,    // half positive -> floor(0.5 * 32767) = 16383
    -0.5,   // half negative -> floor(-0.5 * 32768) = -16384
  ]);

  const blob = encodeWAV(samples, 16000);
  const buf = await blobToBuffer(blob);

  // Check 0.0 -> 0
  assert(buf.readInt16LE(44) === 0, '0.0 quantizes to 0');
  // Check 1.0 -> 32767
  assert(buf.readInt16LE(46) === 32767, '1.0 quantizes to 32767 (0x7FFF)');
  // Check Little Endian representation of 32767 (0x7FFF -> bytes 0xFF, 0x7F)
  assert(buf[46] === 0xff && buf[47] === 0x7f, '32767 little-endian byte ordering (FF 7F)');
  // Check -1.0 -> -32768 (0x8000 -> bytes 0x00, 0x80)
  assert(buf.readInt16LE(48) === -32768, '-1.0 quantizes to -32768 (0x8000)');
  assert(buf[48] === 0x00 && buf[49] === 0x80, '-32768 little-endian byte ordering (00 80)');
  // Check +1.5 -> clamped to 32767
  assert(buf.readInt16LE(50) === 32767, '+1.5 clamped to 32767');
  // Check -2.5 -> clamped to -32768
  assert(buf.readInt16LE(52) === -32768, '-2.5 clamped to -32768');
  // Check +100.0 -> clamped to 32767
  assert(buf.readInt16LE(54) === 32767, '+100.0 clamped to 32767');
  // Check -500.0 -> clamped to -32768
  assert(buf.readInt16LE(56) === -32768, '-500.0 clamped to -32768');
  // Check 0.5 -> 16383
  assert(buf.readInt16LE(58) === 16383, '0.5 quantizes to 16383');
  // Check -0.5 -> -16384
  assert(buf.readInt16LE(60) === -16384, '-0.5 quantizes to -16384');
}

// ---------------------------------------------------------------------------
// TEST 3: NaN, +Infinity, -Infinity Resilience
// ---------------------------------------------------------------------------
console.log('\n--- Test 3: NaN and Infinity Robustness ---');
{
  const samples = new Float32Array([
    NaN,
    Infinity,
    -Infinity,
    0.25,
    NaN,
  ]);

  const blob = encodeWAV(samples, 16000);
  const buf = await blobToBuffer(blob);

  // NaN coerced to 0 by DataView.setInt16
  const valNaN1 = buf.readInt16LE(44);
  assert(valNaN1 === 0, 'NaN sample coerces safely to 0 (silence)');

  // +Infinity clamped by Math.min(1, Inf) -> 1 -> 32767
  const valInfPos = buf.readInt16LE(46);
  assert(valInfPos === 32767, '+Infinity clamps safely to 32767');

  // -Infinity clamped by Math.max(-1, -Inf) -> -1 -> -32768
  const valInfNeg = buf.readInt16LE(48);
  assert(valInfNeg === -32768, '-Infinity clamps safely to -32768');

  // Valid sample after Inf/NaN is unaffected
  const valValid = buf.readInt16LE(50);
  assert(valValid === Math.floor(0.25 * 32767), 'Valid sample after Infinity/NaN is accurately encoded');

  const valNaN2 = buf.readInt16LE(52);
  assert(valNaN2 === 0, 'Subsequent NaN sample coerces safely to 0');
}

// ---------------------------------------------------------------------------
// TEST 4: Empty Arrays and Boundary Buffer Sizes
// ---------------------------------------------------------------------------
console.log('\n--- Test 4: Empty Array and Zero-Length Buffers ---');
{
  const emptySamples = new Float32Array(0);
  const blob = encodeWAV(emptySamples, 16000);
  const buf = await blobToBuffer(blob);

  assert(buf.length === 44, 'Empty Float32Array produces valid 44-byte WAV header');
  assert(buf.readUInt32LE(4) === 36, 'Empty WAV has ChunkSize == 36');
  assert(buf.readUInt32LE(40) === 0, 'Empty WAV has Subchunk2Size (dataSize) == 0');
  fs.writeFileSync(path.join(outputDir, 'empty_test.wav'), buf);
}

// ---------------------------------------------------------------------------
// TEST 5: Large and Realistic Audio Buffers (25s, 30s, 60s)
// ---------------------------------------------------------------------------
console.log('\n--- Test 5: Realistic Audio Durations (1s, 25s, 30s, 60s) ---');
{
  // 1 second sine wave (440Hz A4 note)
  const sampleRate = 16000;
  const numSamples1s = sampleRate * 1;
  const sine1s = new Float32Array(numSamples1s);
  for (let i = 0; i < numSamples1s; i++) {
    sine1s[i] = 0.5 * Math.sin((2 * Math.PI * 440 * i) / sampleRate);
  }
  const blob1s = encodeWAV(sine1s, sampleRate);
  const buf1s = await blobToBuffer(blob1s);
  assert(buf1s.length === 44 + numSamples1s * 2, '1-second audio buffer matches 32044 bytes');
  fs.writeFileSync(path.join(outputDir, 'sine_1s_16k.wav'), buf1s);

  // 25 second buffer (the UI safety auto-cutoff duration)
  const numSamples25s = sampleRate * 25; // 400,000 samples = 800,000 bytes
  const buf25sSamples = new Float32Array(numSamples25s);
  for (let i = 0; i < numSamples25s; i++) {
    buf25sSamples[i] = 0.2 * Math.sin((2 * Math.PI * 220 * i) / sampleRate);
  }
  const blob25s = encodeWAV(buf25sSamples, sampleRate);
  const buf25s = await blobToBuffer(blob25s);
  assert(buf25s.length === 44 + 800000, '25-second buffer (cutoff duration) is 800,044 bytes', `Got ${buf25s.length}`);
  assert(buf25s.readUInt32LE(40) === 800000, '25-second data chunk is exactly 800000 bytes');
  fs.writeFileSync(path.join(outputDir, 'test_25s_16k.wav'), buf25s);

  // 30 second buffer (the backend ceiling)
  const numSamples30s = sampleRate * 30; // 480,000 samples = 960,000 bytes
  const buf30sSamples = new Float32Array(numSamples30s);
  const blob30s = encodeWAV(buf30sSamples, sampleRate);
  const buf30s = await blobToBuffer(blob30s);
  assert(buf30s.length === 44 + 960000, '30-second buffer is 960,044 bytes');
  fs.writeFileSync(path.join(outputDir, 'test_30s_16k.wav'), buf30s);

  // 60 second buffer (oversized)
  const numSamples60s = sampleRate * 60; // 960,000 samples = 1,920,000 bytes
  const buf60sSamples = new Float32Array(numSamples60s);
  const blob60s = encodeWAV(buf60sSamples, sampleRate);
  const buf60s = await blobToBuffer(blob60s);
  assert(buf60s.length === 44 + 1920000, '60-second oversized buffer is 1,920,044 bytes');
  fs.writeFileSync(path.join(outputDir, 'test_60s_16k.wav'), buf60s);
}

// ---------------------------------------------------------------------------
// TEST 6: Downsampling Buffer (48kHz, 44.1kHz, 96kHz, 8kHz -> 16kHz)
// ---------------------------------------------------------------------------
console.log('\n--- Test 6: Downsampling Ratios and Sample Rate Conversion ---');
{
  // 1. 48000 Hz -> 16000 Hz (exact 3:1 integer decimation)
  const rate48k = 48000;
  const input48k = new Float32Array(48000); // 1.0 second
  for (let i = 0; i < input48k.length; i++) {
    input48k[i] = Math.sin((2 * Math.PI * 440 * i) / rate48k);
  }
  const downsampled48k = downsampleBuffer(input48k, rate48k, 16000);
  assert(downsampled48k.length === 16000, '48kHz (1.0s) downsamples to exactly 16,000 samples', `Got ${downsampled48k.length}`);
  const wav48k = encodeWAV(downsampled48k, 16000);
  fs.writeFileSync(path.join(outputDir, 'downsampled_from_48k.wav'), await blobToBuffer(wav48k));

  // 2. 44100 Hz -> 16000 Hz (fractional ratio 2.75625)
  const rate44k = 44100;
  const input44k = new Float32Array(44100); // 1.0 second
  for (let i = 0; i < input44k.length; i++) {
    input44k[i] = Math.sin((2 * Math.PI * 440 * i) / rate44k);
  }
  const downsampled44k = downsampleBuffer(input44k, rate44k, 16000);
  // Math.round(44100 / (44100 / 16000)) = 16000
  assert(downsampled44k.length === 16000, '44.1kHz (1.0s) downsamples to exactly 16,000 samples', `Got ${downsampled44k.length}`);
  const wav44k = encodeWAV(downsampled44k, 16000);
  fs.writeFileSync(path.join(outputDir, 'downsampled_from_44k.wav'), await blobToBuffer(wav44k));

  // 3. 96000 Hz -> 16000 Hz (exact 6:1 decimation)
  const rate96k = 96000;
  const input96k = new Float32Array(96000);
  const downsampled96k = downsampleBuffer(input96k, rate96k, 16000);
  assert(downsampled96k.length === 16000, '96kHz (1.0s) downsamples to exactly 16,000 samples', `Got ${downsampled96k.length}`);

  // 4. 8000 Hz -> 16000 Hz (target >= input, should return original buffer without upsampling crash)
  const rate8k = 8000;
  const input8k = new Float32Array(8000);
  const downsampled8k = downsampleBuffer(input8k, rate8k, 16000);
  assert(downsampled8k.length === 8000, '8kHz input with target 16kHz returns original buffer without throwing', `Got ${downsampled8k.length}`);

  // 5. 16000 Hz -> 16000 Hz (target == input)
  const input16k = new Float32Array(16000);
  const downsampled16k = downsampleBuffer(input16k, 16000, 16000);
  assert(downsampled16k === input16k, '16kHz input with target 16kHz returns same buffer instance');

  // 6. Empty buffer downsampling
  const emptyDown = downsampleBuffer(new Float32Array(0), 48000, 16000);
  assert(emptyDown.length === 0, 'Empty buffer downsamples to empty buffer (0 length)');
}

// ---------------------------------------------------------------------------
// TEST 7: Custom / Non-standard output sample rates for encodeWAV
// ---------------------------------------------------------------------------
console.log('\n--- Test 7: Non-standard sample rates in encodeWAV ---');
{
  const testRates = [8000, 11025, 22050, 24000, 44100, 48000, 96000];
  for (const sr of testRates) {
    const s = new Float32Array(100);
    const blob = encodeWAV(s, sr);
    const buf = await blobToBuffer(blob);
    const readSR = buf.readUInt32LE(24);
    const readBR = buf.readUInt32LE(28);
    assert(readSR === sr, `encodeWAV correctly records SampleRate ${sr}`);
    assert(readBR === sr * 2, `encodeWAV correctly records ByteRate ${sr * 2} for SampleRate ${sr}`);
  }
}

console.log(`\n====================================================`);
console.log(`wavEncoder.ts Test Suite Complete: ${passCount} PASSED, ${failCount} FAILED`);
console.log(`====================================================\n`);

if (failCount > 0) {
  process.exit(1);
}
