let speechParts = [];
let partIndex = 0;
let activeAudio = null;
let activeAudioUrl = null;
let activeCallbacks = null;
let currentRate = 1;
let playbackToken = 0;
let requestController = null;
let isPaused = false;

function notify(state) {
  activeCallbacks?.onState?.(state);
}

export function isTextToSpeechSupported() {
  return typeof window !== "undefined" && typeof window.Audio === "function" && typeof window.fetch === "function";
}

// Keep punctuation and whitespace attached to the surrounding language.
export function splitTextByLanguage(value) {
  const text = String(value ?? "").trim();
  if (!text) return [];

  const parts = [];
  let current = "";
  let currentLanguage = null;

  for (const character of text) {
    let language = null;
    if (/[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]/u.test(character)) {
      language = "ar";
    } else if (/[A-Za-z\u00C0-\u024F\u1E00-\u1EFF]/u.test(character)) {
      language = "en";
    }

    if (language && currentLanguage && language !== currentLanguage) {
      if (current.trim()) parts.push({ text: current.trim(), language: currentLanguage });
      current = "";
    }
    if (language) currentLanguage = language;
    current += character;
  }

  if (current.trim()) parts.push({ text: current.trim(), language: currentLanguage || "ar" });
  return parts;
}

function releaseAudio() {
  if (activeAudio) {
    activeAudio.onended = null;
    activeAudio.onerror = null;
    activeAudio.pause();
    activeAudio = null;
  }
  if (activeAudioUrl) {
    URL.revokeObjectURL(activeAudioUrl);
    activeAudioUrl = null;
  }
}

async function playNext(token) {
  if (token !== playbackToken || isPaused) return;
  if (partIndex >= speechParts.length) {
    releaseAudio();
    notify("stopped");
    activeCallbacks = null;
    speechParts = [];
    return;
  }

  const part = speechParts[partIndex++];
  requestController = new AbortController();
  try {
    const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
    const response = await fetch("/api/speech", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(csrf ? { "X-CSRFToken": csrf } : {})
      },
      body: JSON.stringify({ text: part.text, language: part.language }),
      signal: requestController.signal
    });

    if (token !== playbackToken) return;
    if (!response.ok) {
      let message = "تعذر إنشاء الصوت. تحقق من اتصال الإنترنت.";
      try {
        const data = await response.json();
        if (data.error) message = data.error;
      } catch { /* response may not be JSON */ }
      throw new Error(message);
    }

    const blob = await response.blob();
    if (token !== playbackToken) return;
    activeAudioUrl = URL.createObjectURL(blob);
    activeAudio = new Audio(activeAudioUrl);
    activeAudio.playbackRate = currentRate;
    activeAudio.onended = () => {
      if (token !== playbackToken) return;
      releaseAudio();
      playNext(token);
    };
    activeAudio.onerror = () => {
      if (token !== playbackToken) return;
      fail("تعذر تشغيل المقطع الصوتي.");
    };
    await activeAudio.play();
    if (token === playbackToken) notify("playing");
  } catch (error) {
    if (token !== playbackToken || error.name === "AbortError") return;
    fail(error.message || "تعذر تشغيل القراءة الصوتية.");
  }
}

function fail(message) {
  releaseAudio();
  requestController?.abort();
  requestController = null;
  notify("stopped");
  activeCallbacks?.onError?.(message);
  activeCallbacks = null;
  speechParts = [];
  partIndex = 0;
}

export function speakText(text, rate = 1, callbacks = {}) {
  if (!isTextToSpeechSupported()) {
    callbacks.onError?.("متصفحك لا يدعم تشغيل الصوت.");
    return false;
  }
  const content = String(text ?? "").trim();
  if (!content) {
    callbacks.onError?.("لا يوجد نص لقراءته.");
    return false;
  }

  stopText();
  playbackToken += 1;
  const token = playbackToken;
  activeCallbacks = callbacks;
  speechParts = splitTextByLanguage(content);
  partIndex = 0;
  currentRate = Math.min(1.5, Math.max(0.8, Number(rate) || 1));
  isPaused = false;
  playNext(token);
  return true;
}

export function pauseText() {
  if (activeAudio && !activeAudio.paused) {
    activeAudio.pause();
    isPaused = true;
    notify("paused");
  }
}

export function resumeText() {
  if (activeAudio && isPaused) {
    isPaused = false;
    activeAudio.play().then(() => notify("playing")).catch(() => fail("تعذر استئناف الصوت."));
  } else if (isPaused) {
    isPaused = false;
    playNext(playbackToken);
  }
}

export function stopText() {
  playbackToken += 1;
  requestController?.abort();
  requestController = null;
  releaseAudio();
  speechParts = [];
  partIndex = 0;
  isPaused = false;
  notify("stopped");
  activeCallbacks = null;
}
