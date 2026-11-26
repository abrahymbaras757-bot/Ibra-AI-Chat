async function request(url, options = {}) {
  const isFormData = options.body instanceof FormData;
  const headers = { ...(options.headers || {}) };
  if (!isFormData && options.body !== undefined) headers["Content-Type"] = "application/json";

  const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
  if (csrf && options.method && !["GET", "HEAD", "OPTIONS"].includes(options.method.toUpperCase())) headers["X-CSRFToken"] = csrf;
  const response = await fetch(url, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error || "حدث خطأ في الاتصال بالخادم.");
    if (data.conversation_id) error.conversationId = data.conversation_id;
    throw error;
  }
  return data;
}

export function sendChatMessage(message, conversationId, file = null, provider = "auto") {
  if (file) {
    const form = new FormData();
    form.append("message", message || "");
    form.append("provider", provider);
    if (conversationId) form.append("conversation_id", conversationId);
    form.append("file", file);
    return request("/api/chat", { method: "POST", body: form });
  }
  return request("/api/chat", {
    method: "POST",
    body: JSON.stringify({ message, conversation_id: conversationId, provider })
  });
}

export function getConversations() { return request("/api/conversations"); }
export function getMessages(id) { return request(`/api/conversations/${id}/messages`); }
export async function getMessageImage(id) {
  const response = await fetch(`/api/messages/${id}/image`);
  if (!response.ok) throw new Error("تعذر تحميل الصورة المحفوظة.");
  return response.blob();
}
export function renameConversation(id, title) {
  return request(`/api/conversations/${id}`, { method: "PATCH", body: JSON.stringify({ title }) });
}
export function deleteConversation(id) {
  return request(`/api/conversations/${id}`, { method: "DELETE" });
}
