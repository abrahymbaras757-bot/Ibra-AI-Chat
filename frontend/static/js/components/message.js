import { renderMarkdown } from "./markdown.js";
import { speakText, pauseText, resumeText, stopText, isTextToSpeechSupported } from "../services/text-to-speech.js";

export function createMessage({ text, role = "assistant", onCopy, attachmentName = null, attachmentUrl = null } = {}) {
  const rawText = String(text ?? "");
  const wrapper = document.createElement("article");
  wrapper.className = `message ${role === "user" ? "user" : "assistant"}`;

  const avatar = document.createElement("div");
  avatar.className = "message-avatar";
  avatar.textContent = role === "user" ? "أنت" : "IA";

  const body = document.createElement("div");
  body.className = "message-content";

  if (role === "user") {
    body.textContent = rawText;
    if (attachmentUrl) {
      const image = document.createElement("img");
      image.className = "message-image-attachment";
      image.src = attachmentUrl;
      image.alt = attachmentName || "الصورة المرفقة";
      image.loading = "lazy";
      const releaseUrl = () => URL.revokeObjectURL(attachmentUrl);
      image.addEventListener("load", releaseUrl, { once: true });
      image.addEventListener("error", releaseUrl, { once: true });
      body.append(image);
    }
    if (attachmentName) {
      const attachment = document.createElement("div");
      attachment.className = "message-attachment";
      attachment.textContent = `📎 ${attachmentName}`;
      body.append(document.createElement("br"), attachment);
    }
  } else {
    body.classList.add("markdown-body");
    body.append(renderMarkdown(rawText, onCopy));

    const actions = document.createElement("div");
    actions.className = "message-actions";
    const copy = document.createElement("button");
    copy.className = "copy-btn";
    copy.type = "button";
    copy.textContent = "نسخ الإجابة";
    copy.addEventListener("click", () => onCopy?.(rawText, "answer"));
    actions.append(copy);

    if (isTextToSpeechSupported()) {
      const speak = document.createElement("button");
      speak.className = "speak-btn";
      speak.type = "button";
      speak.textContent = "🔊 استمع";
      speak.setAttribute("aria-label", "قراءة الإجابة صوتياً");

      const pause = document.createElement("button");
      pause.className = "speak-btn";
      pause.type = "button";
      pause.textContent = "⏸ إيقاف مؤقت";
      pause.hidden = true;

      const stop = document.createElement("button");
      stop.className = "speak-btn";
      stop.type = "button";
      stop.textContent = "⏹ إيقاف";
      stop.hidden = true;

      const speed = document.createElement("select");
      speed.className = "speech-rate";
      speed.setAttribute("aria-label", "سرعة القراءة الصوتية");
      [["0.8", "0.8×"], ["1", "1×"], ["1.2", "1.2×"], ["1.5", "1.5×"]].forEach(([value, label]) => {
        const option = document.createElement("option");
        option.value = value;
        option.textContent = label;
        speed.append(option);
      });

      const setState = state => {
        speak.textContent = state === "paused" ? "▶ متابعة" : "🔊 استمع";
        pause.hidden = state !== "playing";
        stop.hidden = state === "stopped";
      };
      speak.addEventListener("click", () => {
        if (speak.textContent.includes("متابعة")) {
          resumeText();
          return;
        }
        const speechContent = body.cloneNode(true);
        speechContent.querySelector(".message-actions")?.remove();
        const spokenText = speechContent.textContent.trim();
        speakText(spokenText, Number(speed.value), {
          onState: setState,
          onError: message => { setState("stopped"); if (message) window.alert(message); }
        });
      });
      pause.addEventListener("click", pauseText);
      stop.addEventListener("click", () => { stopText(); setState("stopped"); });
      actions.append(speak, pause, stop, speed);
    }

    body.append(actions);
  }

  wrapper.append(avatar, body);
  return wrapper;
}
