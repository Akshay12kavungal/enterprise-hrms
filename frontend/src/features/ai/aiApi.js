import { api } from "../../lib/api";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export const aiApi = {
  getCapabilities: async () => (await api.get("/ai/capabilities/")).data,

  listConversations: async () => (await api.get("/ai/conversations/")).data,
  createConversation: async (title = "New Conversation") =>
    (await api.post("/ai/conversations/", { title })).data,
  getConversation: async (id) => (await api.get(`/ai/conversations/${id}/`)).data,
  deleteConversation: async (id) => api.delete(`/ai/conversations/${id}/`),

  confirmAction: async (messageId, decision) =>
    (await api.post("/ai/actions/confirm/", { message_id: messageId, decision })).data,

  submitFeedback: async (messageId, rating, comment = "") =>
    (await api.post("/ai/feedback/", { message_id: messageId, rating, comment })).data,

  listDocuments: async (category = "") =>
    (await api.get(`/ai/documents/${category ? `?category=${encodeURIComponent(category)}` : ""}`)).data,

  uploadDocument: async (formData) =>
    (
      await api.post("/ai/documents/upload/", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      })
    ).data,

  deleteDocument: async (id) => api.delete(`/ai/documents/${id}/`),

  /**
   * Send a chat message using SSE streaming (fetch + ReadableStream).
   * Falls back seamlessly to parsed JSON if server returns application/json.
   */
  streamChat: async ({ message, conversationId, onMeta, onToken, onDone, signal }) => {
    const token = localStorage.getItem("hrms_access_token");
    const response = await fetch(`${API_BASE_URL}/ai/chat/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream, application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        message,
        conversation_id: conversationId || null,
        stream: true,
      }),
      signal,
    });

    if (!response.ok) {
      let detail = "Failed to send message.";
      try {
        const errData = await response.json();
        detail = errData?.detail || detail;
      } catch {
        // ignore parse error
      }
      throw new Error(detail);
    }

    const contentType = response.headers.get("content-type") || "";
    if (!contentType.includes("text/event-stream")) {
      const data = await response.json();
      onMeta?.({
        conversation_id: data.conversation_id,
        conversation_title: data.conversation_title,
        message_id: data.message?.id,
      });
      onDone?.({ message: data.message });
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const events = buffer.split("\n\n");
      buffer = events.pop() || "";

      for (const rawEvent of events) {
        const lines = rawEvent.split("\n");
        let eventName = "message";
        let dataStr = "";
        for (const line of lines) {
          if (line.startsWith("event:")) eventName = line.slice(6).trim();
          else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
        }
        if (!dataStr) continue;
        let payload;
        try {
          payload = JSON.parse(dataStr);
        } catch {
          continue;
        }
        if (eventName === "meta") onMeta?.(payload);
        else if (eventName === "token") onToken?.(payload.delta || "");
        else if (eventName === "done") onDone?.(payload);
      }
    }
  },
};
