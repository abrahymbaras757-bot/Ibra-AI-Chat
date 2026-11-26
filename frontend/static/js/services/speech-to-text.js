/**
 * Browser speech recognition adapter. Uses the Web Speech API when available.
 * No audio is uploaded to this Flask application by this module.
 */
export function createSpeechToText({ onStart, onResult, onEnd, onError } = {}) {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) return null;

  const recognition = new SpeechRecognition();
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.maxAlternatives = 1;

  recognition.onstart = () => onStart?.();
  recognition.onresult = event => {
    let finalText = "";
    let interimText = "";
    for (let index = 0; index < event.results.length; index += 1) {
      const result = event.results[index];
      const transcript = result?.[0]?.transcript || "";
      if (result.isFinal) finalText += `${transcript} `;
      else interimText += `${transcript} `;
    }
    onResult?.({ finalText: finalText.trim(), interimText: interimText.trim() });
  };
  recognition.onerror = event => onError?.(event.error || "unknown");
  recognition.onend = () => onEnd?.();

  return {
    start(language) {
      recognition.lang = language || "ar-SA";
      recognition.start();
    },
    stop() { recognition.stop(); },
    abort() { recognition.abort(); }
  };
}
