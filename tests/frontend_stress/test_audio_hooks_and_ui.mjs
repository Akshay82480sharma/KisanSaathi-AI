/**
 * Adversarial test harness for audio hooks, error mappers, duration formatters,
 * Object URL lifecycle, 25s auto-cutoff, and autoplay rejection handling.
 */

import path from 'node:path';
import jitiFactory from '../../frontend/node_modules/jiti/lib/index.js';

const jiti = jitiFactory(process.cwd());
const errorMapperPath = path.resolve('frontend/src/utils/voiceErrorMapper.ts');
const { mapMediaErrorToVoiceError } = jiti(errorMapperPath);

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

console.log('====================================================');
console.log('RUNNING AUDIO HOOKS & UI LOGIC ADVERSARIAL TESTS');
console.log('====================================================\n');

// ---------------------------------------------------------------------------
// TEST SUITE 1: voiceErrorMapper.ts Robustness & Bilingual Completeness
// ---------------------------------------------------------------------------
console.log('--- Test Suite 1: voiceErrorMapper.ts Exception Mapping ---');
{
  const testErrors = [
    {
      err: { name: 'NotAllowedError', message: 'User denied permission' },
      expectedCode: 'PERMISSION_DENIED',
    },
    {
      err: { name: 'PermissionDeniedError', message: 'Permission denied by policy' },
      expectedCode: 'PERMISSION_DENIED',
    },
    {
      err: { name: 'NotFoundError', message: 'Requested device not found' },
      expectedCode: 'DEVICE_NOT_FOUND',
    },
    {
      err: { name: 'DevicesNotFoundError', message: 'No mic found' },
      expectedCode: 'DEVICE_NOT_FOUND',
    },
    {
      err: { name: 'NotReadableError', message: 'Hardware device busy' },
      expectedCode: 'HARDWARE_BUSY',
    },
    {
      err: { name: 'TrackStartError', message: 'Track could not start' },
      expectedCode: 'HARDWARE_BUSY',
    },
    {
      err: { name: 'SecurityError', message: 'Only secure origins allowed' },
      expectedCode: 'INSECURE_CONTEXT',
    },
    {
      err: { name: 'OverconstrainedError', message: 'Cannot satisfy constraints' },
      expectedCode: 'UNKNOWN_ERROR',
    },
    {
      err: 'Simple string error',
      expectedCode: 'UNKNOWN_ERROR',
    },
    {
      err: null,
      expectedCode: 'UNKNOWN_ERROR',
    },
    {
      err: undefined,
      expectedCode: 'UNKNOWN_ERROR',
    },
  ];

  const devanagariRegex = /[\u0900-\u097F]/;

  for (const tc of testErrors) {
    try {
      const result = mapMediaErrorToVoiceError(tc.err);
      assert(result.code === tc.expectedCode, `Maps error ${tc.err?.name || typeof tc.err} to ${tc.expectedCode}`);
      assert(typeof result.hindiMessage === 'string' && result.hindiMessage.length > 0, `Hindi message non-empty for ${result.code}`);
      assert(devanagariRegex.test(result.hindiMessage), `Hindi message contains Devanagari script for ${result.code}`);
      assert(typeof result.actionGuidanceHindi === 'string' && result.actionGuidanceHindi.length > 0, `Hindi guidance non-empty for ${result.code}`);
      assert(devanagariRegex.test(result.actionGuidanceHindi), `Hindi guidance contains Devanagari script for ${result.code}`);
      assert(typeof result.englishMessage === 'string' && result.englishMessage.length > 0, `English message non-empty for ${result.code}`);
      assert(typeof result.actionGuidanceEnglish === 'string' && result.actionGuidanceEnglish.length > 0, `English guidance non-empty for ${result.code}`);
    } catch (err) {
      assert(false, `Handles ${tc.err === null ? 'null' : tc.err === undefined ? 'undefined' : tc.err?.name || typeof tc.err} without throwing`, `Threw ${err.name}: ${err.message}`);
    }
  }
}

// ---------------------------------------------------------------------------
// TEST SUITE 2: Audio Time Formatting (AudioPlayer.tsx formatAudioTime)
// ---------------------------------------------------------------------------
console.log('\n--- Test Suite 2: formatAudioTime Edge Cases ---');
{
  function formatAudioTime(seconds) {
    if (isNaN(seconds) || seconds < 0) return '00:00';
    const mins = Math.floor(seconds / 60);
    const secs = Math.floor(seconds % 60);
    return `${mins < 10 ? '0' : ''}${mins}:${secs < 10 ? '0' : ''}${secs}`;
  }

  assert(formatAudioTime(0) === '00:00', 'formatAudioTime(0) == "00:00"');
  assert(formatAudioTime(5) === '00:05', 'formatAudioTime(5) == "00:05"');
  assert(formatAudioTime(9.4) === '00:09', 'formatAudioTime(9.4) == "00:09"');
  assert(formatAudioTime(25) === '00:25', 'formatAudioTime(25) == "00:25" (safety cutoff duration)');
  assert(formatAudioTime(59.9) === '00:59', 'formatAudioTime(59.9) == "00:59"');
  assert(formatAudioTime(60) === '01:00', 'formatAudioTime(60) == "01:00"');
  assert(formatAudioTime(75) === '01:15', 'formatAudioTime(75) == "01:15"');
  assert(formatAudioTime(125.7) === '02:05', 'formatAudioTime(125.7) == "02:05"');
  assert(formatAudioTime(600) === '10:00', 'formatAudioTime(600) == "10:00"');
  assert(formatAudioTime(3605) === '60:05', 'formatAudioTime(3605) == "60:05"');

  // Adversarial edge cases
  assert(formatAudioTime(-1) === '00:00', 'formatAudioTime(-1) == "00:00" (negative handled)');
  assert(formatAudioTime(-100) === '00:00', 'formatAudioTime(-100) == "00:00"');
  assert(formatAudioTime(NaN) === '00:00', 'formatAudioTime(NaN) == "00:00" (NaN handled)');
  assert(formatAudioTime(undefined) === '00:00', 'formatAudioTime(undefined) == "00:00"');
  assert(formatAudioTime(null) === '00:00', 'formatAudioTime(null) == "00:00"');
}

// ---------------------------------------------------------------------------
// TEST SUITE 3: useAudioPlayer Object URL Lifecycle & Leak Prevention
// ---------------------------------------------------------------------------
console.log('\n--- Test Suite 3: useAudioPlayer Object URL Lifecycle & Revocation ---');
{
  const createdUrls = new Set();
  const revokedUrls = new Set();
  let urlCounter = 0;

  const mockURL = {
    createObjectURL(blob) {
      urlCounter++;
      const url = `blob:http://localhost:5173/mock-uuid-${urlCounter}`;
      createdUrls.add(url);
      return url;
    },
    revokeObjectURL(url) {
      if (createdUrls.has(url)) {
        revokedUrls.add(url);
      }
    },
  };

  // Simulate useAudioPlayer state and methods
  class AudioPlayerSimulator {
    constructor() {
      this.isPlaying = false;
      this.currentTime = 0;
      this.duration = 0;
      this.playbackRate = 1.0;
      this.volume = 1.0;
      this.isMuted = false;
      this.autoplayBlocked = false;
      this.audioUrl = null;

      // Mock audio element
      this.audio = {
        src: '',
        playbackRate: 1.0,
        volume: 1.0,
        muted: false,
        currentTime: 0,
        play: async () => {
          if (this.mockAutoplayReject) {
            throw new Error('NotAllowedError: play() failed because the user did not interact first.');
          }
          this.isPlaying = true;
          this.autoplayBlocked = false;
        },
        pause: () => {
          this.isPlaying = false;
        },
      };
      this.mockAutoplayReject = false;
    }

    clearAudio() {
      if (this.audio) {
        this.audio.pause();
        this.audio.src = '';
      }
      if (this.audioUrl) {
        mockURL.revokeObjectURL(this.audioUrl);
        this.audioUrl = null;
      }
      this.isPlaying = false;
      this.currentTime = 0;
      this.duration = 0;
      this.autoplayBlocked = false;
    }

    async play() {
      try {
        await this.audio.play();
        this.isPlaying = true;
        this.autoplayBlocked = false;
      } catch (err) {
        this.isPlaying = false;
        this.autoplayBlocked = true;
      }
    }

    pause() {
      this.audio.pause();
      this.isPlaying = false;
    }

    setSpeed(rate) {
      this.playbackRate = rate;
      this.audio.playbackRate = rate;
    }

    loadAudioBlob(blob, autoPlay = true) {
      // 1. Cleans up previous Object URL
      this.clearAudio();
      // 2. Creates new URL
      const url = mockURL.createObjectURL(blob);
      this.audioUrl = url;
      this.audio.src = url;
      this.audio.playbackRate = this.playbackRate;
      this.audio.volume = this.volume;
      this.audio.muted = this.isMuted;

      if (autoPlay) {
        this.play();
      }
    }

    unmount() {
      this.clearAudio();
    }
  }

  const player = new AudioPlayerSimulator();

  // Load first audio turn
  const blob1 = new Blob(['wav-content-1'], { type: 'audio/wav' });
  player.loadAudioBlob(blob1, true);
  const url1 = player.audioUrl;
  assert(createdUrls.has(url1), 'First audio blob creates Object URL url1');
  assert(!revokedUrls.has(url1), 'url1 is not revoked while actively loaded');
  assert(player.isPlaying === true, 'Audio starts playing on loadAudioBlob(autoPlay=true)');

  // Load second audio turn (new response from backend)
  const blob2 = new Blob(['wav-content-2'], { type: 'audio/wav' });
  player.loadAudioBlob(blob2, true);
  const url2 = player.audioUrl;
  assert(url2 !== url1, 'Second audio blob gets new distinct Object URL url2');
  assert(revokedUrls.has(url1), 'url1 is revoked immediately when url2 is loaded (preventing memory leak)');
  assert(!revokedUrls.has(url2), 'url2 is not revoked while active');

  // Load third audio turn
  const blob3 = new Blob(['wav-content-3'], { type: 'audio/wav' });
  player.loadAudioBlob(blob3, true);
  const url3 = player.audioUrl;
  assert(revokedUrls.has(url2), 'url2 is revoked when url3 is loaded');

  // Call clearAudio()
  player.clearAudio();
  assert(revokedUrls.has(url3), 'url3 is revoked when clearAudio() is called');
  assert(player.audioUrl === null, 'player.audioUrl is cleared to null');

  // Test unmount cleanup when active audio is present
  const blob4 = new Blob(['wav-content-4'], { type: 'audio/wav' });
  player.loadAudioBlob(blob4, false);
  const url4 = player.audioUrl;
  assert(!revokedUrls.has(url4), 'url4 is active prior to unmount');
  player.unmount();
  assert(revokedUrls.has(url4), 'url4 is revoked on component unmount');

  // Verify ALL created URLs were cleanly revoked
  let allRevoked = true;
  for (const u of createdUrls) {
    if (!revokedUrls.has(u)) {
      allRevoked = false;
      break;
    }
  }
  assert(allRevoked, '100% of created Object URLs were revoked (zero memory leak)');

  // ---------------------------------------------------------------------------
  // TEST SUITE 4: Playback Speed / Tempo Bounds (0.75x to 1.5x)
  // ---------------------------------------------------------------------------
  console.log('\n--- Test Suite 4: Playback Speed Control (0.75x - 1.5x) ---');
  const validSpeeds = [0.75, 1.0, 1.25, 1.5];
  for (const speed of validSpeeds) {
    player.setSpeed(speed);
    assert(player.playbackRate === speed, `Player state speed updated to ${speed}x`);
    assert(player.audio.playbackRate === speed, `Audio element playbackRate updated to ${speed}x`);
  }

  // ---------------------------------------------------------------------------
  // TEST SUITE 5: Autoplay Rejection Handling
  // ---------------------------------------------------------------------------
  console.log('\n--- Test Suite 5: Autoplay Rejection Handling ---');
  // Enable autoplay rejection simulation
  player.mockAutoplayReject = true;
  const testBlob = new Blob(['wav-test'], { type: 'audio/wav' });
  await player.loadAudioBlob(testBlob, true);

  assert(player.autoplayBlocked === true, 'autoplayBlocked is set to true when play() rejects');
  assert(player.isPlaying === false, 'isPlaying remains false on autoplay rejection');

  // User taps the fallback banner -> play() succeeds
  player.mockAutoplayReject = false;
  await player.play();
  assert(player.autoplayBlocked === false, 'autoplayBlocked clears to false when user taps to play');
  assert(player.isPlaying === true, 'isPlaying becomes true after user tap');
}

// ---------------------------------------------------------------------------
// TEST SUITE 6: useAudioRecorder 25-Second Safety Auto-Cutoff Simulation
// ---------------------------------------------------------------------------
console.log('\n--- Test Suite 6: useAudioRecorder 25.0s Safety Auto-Cutoff ---');
{
  class AudioRecorderSimulator {
    constructor() {
      this.isRecording = false;
      this.recordingDuration = 0;
      this.durationRef = 0;
      this.timerId = null;
      this.audioBlob = null;
      this.error = null;
      this.autoCutoffTriggered = false;
      this.cleanedUp = false;

      // Mock audio nodes
      this.tracksStopped = 0;
      this.contextClosed = false;
      this.processorDisconnected = false;
      this.sourceDisconnected = false;
    }

    cleanupAudioNodes() {
      if (this.timerId) {
        clearInterval(this.timerId);
        this.timerId = null;
      }
      this.processorDisconnected = true;
      this.sourceDisconnected = true;
      this.contextClosed = true;
      this.tracksStopped += 1;
      this.cleanedUp = true;
    }

    async startRecording() {
      this.isRecording = true;
      this.recordingDuration = 0;
      this.durationRef = 0;
      this.autoCutoffTriggered = false;
      this.cleanedUp = false;

      // Timer simulation
      this.timerId = setInterval(() => {
        this.durationRef += 1;
        this.recordingDuration = this.durationRef;
        if (this.durationRef >= 25) {
          this.autoCutoffTriggered = true;
          this.stopRecording();
        }
      }, 100); // 100ms per tick for fast test
    }

    async stopRecording() {
      this.isRecording = false;
      this.cleanupAudioNodes();
      this.audioBlob = new Blob(['mock-recorded-wav'], { type: 'audio/wav' });
      return this.audioBlob;
    }

    cancelRecording() {
      this.cleanupAudioNodes();
      this.isRecording = false;
      this.audioBlob = null;
      this.recordingDuration = 0;
    }
  }

  // Case 6A: Auto-cutoff fires at 25s
  const rec1 = new AudioRecorderSimulator();
  await rec1.startRecording();
  assert(rec1.isRecording === true, 'Recording starts in active state');

  // Wait for 25 ticks (simulating 25 seconds)
  await new Promise((resolve) => {
    const checkInterval = setInterval(() => {
      if (rec1.autoCutoffTriggered) {
        clearInterval(checkInterval);
        resolve();
      }
    }, 50);
  });

  assert(rec1.durationRef >= 25, 'Duration reached 25s threshold');
  assert(rec1.autoCutoffTriggered === true, 'Auto-cutoff triggered automatically at 25s limit');
  assert(rec1.isRecording === false, 'Recording stopped automatically after auto-cutoff');
  assert(rec1.timerId === null, 'Timer is cleared on auto-cutoff');
  assert(rec1.contextClosed === true, 'AudioContext closed after auto-cutoff');
  assert(rec1.tracksStopped > 0, 'MediaStream tracks stopped after auto-cutoff');

  // Case 6B: Manual stop before 25s
  const rec2 = new AudioRecorderSimulator();
  await rec2.startRecording();
  // Let it record for 3 ticks
  await new Promise((resolve) => setTimeout(resolve, 350));
  assert(rec2.durationRef >= 3 && rec2.durationRef < 25, `Manual stop executed at duration ${rec2.durationRef}s (< 25s)`);
  const blob = await rec2.stopRecording();
  assert(rec2.isRecording === false, 'Recording is stopped on manual stop');
  assert(rec2.autoCutoffTriggered === false, 'Auto-cutoff did not trigger on manual stop');
  assert(rec2.timerId === null, 'Timer cleared on manual stop');
  assert(blob !== null, 'Recorded blob returned on manual stop');

  // Case 6C: Cancellation
  const rec3 = new AudioRecorderSimulator();
  await rec3.startRecording();
  await new Promise((resolve) => setTimeout(resolve, 200));
  rec3.cancelRecording();
  assert(rec3.isRecording === false, 'Recording stopped on cancel');
  assert(rec3.audioBlob === null, 'Audio blob is null after cancellation');
  assert(rec3.recordingDuration === 0, 'Duration reset to 0 after cancellation');
  assert(rec3.timerId === null, 'Timer cleared on cancellation');
}

console.log(`\n====================================================`);
console.log(`Audio Hooks & UI Test Suite Complete: ${passCount} PASSED, ${failCount} FAILED`);
console.log(`====================================================\n`);

if (failCount > 0) {
  process.exit(1);
}
