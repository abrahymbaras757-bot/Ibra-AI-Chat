import { showToast } from "./components/toast.js";
import { createSpeechToText } from "./services/speech-to-text.js";
import { createMessage } from "./components/message.js";
import { stopText } from "./services/text-to-speech.js";
import {
  sendChatMessage,
  getConversations,
  getMessages,
  renameConversation,
  deleteConversation,
  getMessageImage
} from "./services/api.js";

const form = document.querySelector("#chatForm");
const input = document.querySelector("#messageInput");
const sendBtn = document.querySelector("#sendBtn");
const modelChip = document.querySelector("#modelChip");
const aiProvider = document.querySelector("#aiProvider");
const fileInput = document.querySelector("#fileInput");
const attachBtn = document.querySelector("#attachBtn");
const voiceInputBtn = document.querySelector("#voiceInputBtn");
const speechLanguage = document.querySelector("#speechLanguage");
const speechStatus = document.querySelector("#speechStatus");
let speechRecognition = null;
let speechRecording = false;
let speechBaseText = "";
const attachmentPreview = document.querySelector("#attachmentPreview");
const attachmentNameEl = document.querySelector("#attachmentName");
const attachmentImagePreview = document.querySelector("#attachmentImagePreview");
let selectedPreviewUrl = null;
const removeAttachmentBtn = document.querySelector("#removeAttachmentBtn");
let selectedFile = null;
const messagesEl = document.querySelector("#messages");
const welcome = document.querySelector("#welcome");
const conversationList = document.querySelector("#conversationList");
let activeConversationId = null;
let sending = false;

if (aiProvider) {
  aiProvider.addEventListener("change", () => {
    const labels = { auto: "تلقائي · Gemini ثم Ollama", gemini: "المزود المحدد: Gemini", ollama: "المزود المحدد: Ollama", openai: "المزود المحدد: OpenAI" };
    if (modelChip) modelChip.textContent = labels[aiProvider.value] || labels.auto;
  });
}

function appendMessage(text, role, attachmentName = null, attachmentUrl = null) {
  const node = createMessage({
    text,
    role,
    attachmentName,
    attachmentUrl,
    onCopy: async (value, kind) => {
      try {
        await navigator.clipboard.writeText(value);
        showToast(kind === "code" ? "تم نسخ الكود." : "تم نسخ الإجابة.");
      } catch {
        showToast("تعذر النسخ من المتصفح.");
      }
    }
  });
  messagesEl.append(node);
  const scroll = document.querySelector("#chatScroll");
  scroll.scrollTop = scroll.scrollHeight;
  return node;
}

function renderConversationItem(item) {
  const row = document.createElement("div");
  row.className = `conversation-row${Number(item.id) === Number(activeConversationId) ? " active" : ""}`;

  const open = document.createElement("button");
  open.type = "button";
  open.className = "conversation-item";
  open.textContent = item.title;
  open.title = item.title;
  open.addEventListener("click", () => openConversation(item.id));

  const actions = document.createElement("div");
  actions.className = "conversation-actions";

  const rename = document.createElement("button");
  rename.type = "button";
  rename.className = "conversation-action";
  rename.textContent = "إعادة تسمية";
  rename.setAttribute("aria-label", `إعادة تسمية ${item.title}`);
  rename.addEventListener("click", async () => {
    const nextTitle = window.prompt("اكتب الاسم الجديد للمحادثة:", item.title);
    if (nextTitle === null) return;
    const title = nextTitle.trim();
    if (!title) return showToast("اكتب اسماً للمحادثة.");
    try {
      await renameConversation(item.id, title);
      await refreshConversations();
      showToast("تم تحديث اسم المحادثة.");
    } catch (error) {
      showToast(error.message || "تعذرت إعادة تسمية المحادثة.");
    }
  });

  const share = document.createElement("button");
  share.type = "button";
  share.className = "conversation-action";
  share.textContent = "نسخ الرابط";
  share.setAttribute("aria-label", `نسخ رابط ${item.title}`);
  share.addEventListener("click", async () => {
    const link = new URL(`/chat/${item.id}`, window.location.origin).toString();
    try {
      await navigator.clipboard.writeText(link);
      showToast("تم نسخ رابط المحادثة.");
    } catch {
      showToast("تعذر نسخ الرابط؛ تحقق من صلاحية الحافظة في المتصفح.");
    }
  });

  const remove = document.createElement("button");
  remove.type = "button";
  remove.className = "conversation-action danger";
  remove.textContent = "حذف";
  remove.setAttribute("aria-label", `حذف ${item.title}`);
  remove.addEventListener("click", async () => {
    if (!window.confirm(`هل تريد حذف المحادثة «${item.title}» وجميع رسائلها؟`)) return;
    try {
      await deleteConversation(item.id);
      if (Number(activeConversationId) === Number(item.id)) {
        activeConversationId = null;
        if (window.location.pathname !== "/") window.history.pushState({}, "", "/");
        messagesEl.replaceChildren();
        welcome.hidden = false;
      }
      await refreshConversations();
      showToast("تم حذف المحادثة.");
    } catch (error) {
      showToast(error.message || "تعذر حذف المحادثة.");
    }
  });

  actions.append(rename, share, remove);
  row.append(open, actions);
  return row;
}

async function refreshConversations() {
  try {
    const items = await getConversations();
    conversationList.replaceChildren();
    if (!items.length) {
      const p = document.createElement("p");
      p.className = "muted small";
      p.textContent = "ستظهر محادثاتك هنا";
      conversationList.append(p);
      return;
    }
    items.forEach(item => conversationList.append(renderConversationItem(item)));
  } catch {
    showToast("تعذر تحميل قائمة المحادثات.");
  }
}

async function openConversation(id, options = {}) {
  stopText();
  try {
    const items = await getMessages(id);
    activeConversationId = Number(id);
    if (!options.skipHistory) {
      const target = `/chat/${activeConversationId}`;
      if (window.location.pathname !== target) window.history.pushState({ conversationId: activeConversationId }, "", target);
    }
    messagesEl.replaceChildren();
    welcome.hidden = true;
    for (const message of items) {
      let imageUrl = null;
      if (message.has_image) {
        try {
          const imageBlob = await getMessageImage(message.id);
          imageUrl = URL.createObjectURL(imageBlob);
        } catch {
          showToast("تعذر تحميل صورة مرفقة في هذه المحادثة.");
        }
      }
      appendMessage(message.content, message.role, message.attachment_name, imageUrl);
    }
    await refreshConversations();
    document.querySelector("#sidebar").classList.remove("open");
  } catch {
    showToast("تعذر فتح المحادثة.");
  }
}

async function handleSend(event) {
  event?.preventDefault();
  if (speechRecording) {
    speechRecognition?.stop();
    showToast("أوقف التسجيل أولاً، ثم أرسل النص بعد مراجعته.");
    return;
  }
  const message = input.value.trim();
  if ((!message && !selectedFile) || sending) return;
  const fileToSend = selectedFile;
  const fileExtension = fileToSend?.name.split(".").pop().toLowerCase();
  const isImageFile = ["jpg", "jpeg", "png", "webp"].includes(fileExtension);
  const visibleMessage = message || (isImageFile
    ? "حلّل الصورة المرفقة واشرح محتواها."
    : "حلّل الملف المرفق وقدّم ملخصاً لأهم محتوياته.");

  sending = true;
  sendBtn.disabled = true;
  welcome.hidden = true;
  const messageImageUrl = isImageFile && fileToSend ? URL.createObjectURL(fileToSend) : null;
  appendMessage(visibleMessage, "user", fileToSend?.name || null, messageImageUrl);
  input.value = "";
  clearSelectedFile();
  const loading = appendMessage("جاري التفكير...", "assistant");

  try {
    const result = await sendChatMessage(message, activeConversationId, fileToSend, aiProvider?.value || "auto");
    loading.remove();
    appendMessage(result.answer, "assistant");
    if (modelChip && result.model) modelChip.textContent = `النموذج المستخدم: ${result.model}`;
    activeConversationId = Number(result.conversation_id);
    const target = `/chat/${activeConversationId}`;
    if (window.location.pathname !== target) window.history.pushState({ conversationId: activeConversationId }, "", target);
    await refreshConversations();
  } catch (error) {
    loading.remove();
    appendMessage(error.message || "تعذر إرسال الرسالة.", "assistant");
    if (error.conversationId) {
      activeConversationId = Number(error.conversationId);
      const target = `/chat/${activeConversationId}`;
      if (window.location.pathname !== target) window.history.pushState({ conversationId: activeConversationId }, "", target);
    }
    showToast("لم تكتمل العملية.");
    await refreshConversations();
  } finally {
    sending = false;
    sendBtn.disabled = false;
    input.focus();
  }
}

function clearSelectedFile() {
  selectedFile = null;
  fileInput.value = "";
  attachmentPreview.hidden = true;
  attachmentNameEl.textContent = "";
  attachmentImagePreview.hidden = true;
  attachmentImagePreview.removeAttribute("src");
  if (selectedPreviewUrl) {
    URL.revokeObjectURL(selectedPreviewUrl);
    selectedPreviewUrl = null;
  }
}

function setSpeechRecording(active) {
  speechRecording = active;
  voiceInputBtn.classList.toggle("recording", active);
  voiceInputBtn.textContent = active ? "⏹ إيقاف" : "🎙️ تحدث";
  voiceInputBtn.setAttribute("aria-label", active ? "إيقاف الإملاء الصوتي" : "بدء الإملاء الصوتي");
  speechLanguage.disabled = active;
  if (!active && speechStatus.textContent === "جارٍ الاستماع...") {
    speechStatus.textContent = "انتهى التسجيل";
  }
}

function speechErrorMessage(code) {
  const messages = {
    "not-allowed": "اسمح للمتصفح باستخدام الميكروفون من إعدادات الموقع.",
    "service-not-allowed": "خدمة التعرف على الكلام غير متاحة في هذا المتصفح.",
    "audio-capture": "لم يتم العثور على ميكروفون متصل.",
    "no-speech": "لم نسمع كلاماً واضحاً؛ حاول مرة أخرى.",
    "network": "تعذر الاتصال بخدمة التعرف على الكلام؛ تحقق من الإنترنت.",
    "language-not-supported": "لغة التعرف المحددة غير مدعومة."
  };
  return messages[code] || "حدث خطأ أثناء التعرف على الصوت.";
}

speechRecognition = createSpeechToText({
  onStart: () => {
    setSpeechRecording(true);
    speechStatus.textContent = "جارٍ الاستماع... تحدث الآن";
  },
  onResult: ({ finalText, interimText }) => {
    const recognized = [speechBaseText, finalText, interimText].filter(Boolean).join(" ");
    input.value = recognized;
    input.dispatchEvent(new Event("input", { bubbles: true }));
  },
  onEnd: () => setSpeechRecording(false),
  onError: code => {
    setSpeechRecording(false);
    speechStatus.textContent = "تعذر التعرف على الصوت";
    showToast(speechErrorMessage(code));
  }
});

if (!speechRecognition) {
  voiceInputBtn.disabled = true;
  voiceInputBtn.title = "التعرف على الصوت غير مدعوم في هذا المتصفح؛ استخدم Chrome أو Edge.";
  speechStatus.textContent = "يتطلب Chrome أو Edge";
} else {
  voiceInputBtn.addEventListener("click", () => {
    if (speechRecording) {
      speechRecognition.stop();
      return;
    }
    try {
      speechBaseText = input.value.trim();
      speechStatus.textContent = "جارٍ بدء الميكروفون...";
      speechRecognition.start(speechLanguage.value);
    } catch (error) {
      speechStatus.textContent = "تعذر بدء التسجيل";
      showToast(error.name === "InvalidStateError" ? "التسجيل يعمل بالفعل." : "تعذر تشغيل الميكروفون؛ تحقق من أذونات المتصفح.");
    }
  });
}

attachBtn.addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => {
  const file = fileInput.files?.[0];
  if (!file) return;
  const extension = file.name.split(".").pop().toLowerCase();
  const isImage = ["jpg", "jpeg", "png", "webp"].includes(extension);
  if (!["pdf", "docx", "jpg", "jpeg", "png", "webp"].includes(extension)) {
    showToast("اختر PDF أو DOCX أو صورة JPG أو PNG أو WEBP.");
    clearSelectedFile();
    return;
  }
  const maxBytes = isImage ? 8 * 1024 * 1024 : 10 * 1024 * 1024;
  if (file.size > maxBytes) {
    showToast(isImage ? "حجم الصورة يجب ألا يتجاوز 8 ميجابايت." : "حجم الملف يجب ألا يتجاوز 10 ميجابايت.");
    clearSelectedFile();
    return;
  }
  clearSelectedFile();
  selectedFile = file;
  attachmentNameEl.textContent = file.name;
  attachmentPreview.hidden = false;
  if (isImage) {
    selectedPreviewUrl = URL.createObjectURL(file);
    attachmentImagePreview.src = selectedPreviewUrl;
    attachmentImagePreview.hidden = false;
  } else {
    attachmentImagePreview.hidden = true;
  }
});
removeAttachmentBtn.addEventListener("click", clearSelectedFile);

form.addEventListener("submit", handleSend);
input.addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    handleSend(event);
  }
});

document.querySelector("#newChatBtn").addEventListener("click", () => {
  stopText();
  activeConversationId = null;
  if (window.location.pathname !== "/") window.history.pushState({}, "", "/");
  clearSelectedFile();
  messagesEl.replaceChildren();
  welcome.hidden = false;
  refreshConversations();
  input.focus();
  document.querySelector("#sidebar").classList.remove("open");
});

document.querySelectorAll(".suggestion").forEach(button => {
  button.addEventListener("click", () => {
    input.value = button.dataset.prompt || "";
    input.focus();
  });
});

document.querySelector("#themeToggle").addEventListener("click", () => {
  const html = document.documentElement;
  const next = html.dataset.theme === "dark" ? "light" : "dark";
  html.dataset.theme = next;
  localStorage.setItem("ibra-theme", next);
});

document.querySelector("#menuBtn").addEventListener("click", () => {
  document.querySelector("#sidebar").classList.toggle("open");
});

const savedTheme = localStorage.getItem("ibra-theme");
if (savedTheme === "light" || savedTheme === "dark") {
  document.documentElement.dataset.theme = savedTheme;
}
async function restoreRouteConversation() {
  const match = window.location.pathname.match(/^\/chat\/(\d+)\/?$/);
  if (match) await openConversation(Number(match[1]), { skipHistory: true });
}

window.addEventListener("popstate", async () => {
  const match = window.location.pathname.match(/^\/chat\/(\d+)\/?$/);
  if (match) {
    await openConversation(Number(match[1]), { skipHistory: true });
  } else {
    activeConversationId = null;
    messagesEl.replaceChildren();
    welcome.hidden = false;
    await refreshConversations();
  }
});

await refreshConversations();
await restoreRouteConversation();
