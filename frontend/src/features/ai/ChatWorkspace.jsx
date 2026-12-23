import React, { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  CheckCircle2,
  FileText,
  History,
  Loader2,
  Plus,
  Send,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  User,
  XCircle,
} from "lucide-react";
import { aiApi } from "./aiApi";
import { ChatChart } from "./ChatChart";
import { MarkdownContent } from "./MarkdownContent";

const SUGGESTED_QUESTIONS = [
  "Check my leave balance",
  "Summarize my attendance this month",
  "Explain my latest payslip",
  "Show my upcoming holidays",
  "What is my reporting manager?",
  "Search HR policies",
];

const HR_SUGGESTED_QUESTIONS = [
  "How many employees are currently active?",
  "Show department-wise leave usage",
  "Show monthly attendance statistics",
];

export function ChatWorkspace({ fullScreen = false, isHR = false }) {
  const queryClient = useQueryClient();
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [showHistory, setShowHistory] = useState(fullScreen);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);
  const abortRef = useRef(null);

  const { data: conversations = [] } = useQuery({
    queryKey: ["ai-conversations"],
    queryFn: aiApi.listConversations,
  });

  const { data: capabilities } = useQuery({
    queryKey: ["ai-capabilities"],
    queryFn: aiApi.getCapabilities,
    staleTime: 5 * 60 * 1000,
  });

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streaming]);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const loadConversation = async (convId) => {
    setError("");
    try {
      const detail = await aiApi.getConversation(convId);
      setActiveConvId(convId);
      setMessages(detail.messages || []);
      if (!fullScreen) setShowHistory(false);
    } catch {
      setError("Could not load conversation.");
    }
  };

  const handleNewChat = () => {
    abortRef.current?.abort();
    setStreaming(false);
    setActiveConvId(null);
    setMessages([]);
    setError("");
    if (!fullScreen) setShowHistory(false);
  };

  const deleteMutation = useMutation({
    mutationFn: aiApi.deleteConversation,
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
      if (activeConvId === id) {
        handleNewChat();
      }
    },
  });

  const handleSend = async (promptText) => {
    const text = (promptText ?? input).trim();
    if (!text || streaming) return;

    setInput("");
    setError("");
    const tempUserId = `u-${Date.now()}`;
    const tempAssistantId = `a-${Date.now()}`;

    setMessages((prev) => [
      ...prev,
      { id: tempUserId, role: "USER", content: text, created_at: new Date().toISOString() },
      { id: tempAssistantId, role: "ASSISTANT", content: "", _streaming: true },
    ]);
    setStreaming(true);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await aiApi.streamChat({
        message: text,
        conversationId: activeConvId,
        signal: controller.signal,
        onMeta: (meta) => {
          if (meta.conversation_id) {
            setActiveConvId(meta.conversation_id);
          }
        },
        onToken: (delta) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === tempAssistantId ? { ...m, content: (m.content || "") + delta } : m
            )
          );
        },
        onDone: ({ message: finalMsg }) => {
          if (finalMsg) {
            setMessages((prev) =>
              prev.map((m) => (m.id === tempAssistantId ? finalMsg : m))
            );
          }
          queryClient.invalidateQueries({ queryKey: ["ai-conversations"] });
        },
      });
    } catch (err) {
      if (err.name !== "AbortError") {
        setError(err.message || "Something went wrong.");
        setMessages((prev) => prev.filter((m) => m.id !== tempAssistantId));
      }
    } finally {
      setStreaming(false);
    }
  };

  const handleConfirmAction = async (msgId, decision) => {
    setError("");
    try {
      const res = await aiApi.confirmAction(msgId, decision);
      setMessages((prev) => {
        const updated = prev.map((m) =>
          m.id === msgId
            ? { ...m, action_status: decision === "CONFIRM" ? "CONFIRMED" : "CANCELLED" }
            : m
        );
        return res.message ? [...updated, res.message] : updated;
      });
    } catch (err) {
      setError(err.response?.data?.detail || "Could not process confirmation.");
    }
  };

  const handleFeedback = async (msgId, rating) => {
    try {
      await aiApi.submitFeedback(msgId, rating);
      setMessages((prev) =>
        prev.map((m) => (m.id === msgId ? { ...m, user_feedback: rating } : m))
      );
    } catch {
      // silent non-blocking feedback error
    }
  };

  const suggestions =
    capabilities?.suggested_questions?.length
      ? capabilities.suggested_questions
      : isHR
      ? [...SUGGESTED_QUESTIONS.slice(0, 3), ...HR_SUGGESTED_QUESTIONS]
      : SUGGESTED_QUESTIONS;

  return (
    <div className="flex h-full min-h-0 overflow-hidden bg-white dark:bg-slate-900">
      {/* Conversation History Sidebar */}
      {showHistory && (
        <aside className="flex w-60 shrink-0 flex-col border-r border-slate-200 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-950/60">
          <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2.5 dark:border-slate-800">
            <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">
              Conversations
            </span>
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2 py-1 text-[11px] font-medium text-white hover:bg-indigo-700"
            >
              <Plus className="h-3 w-3" /> New
            </button>
          </div>
          <div className="flex-1 overflow-y-auto p-2 space-y-1">
            {conversations.length === 0 ? (
              <p className="px-2 py-4 text-center text-[11px] text-slate-400">
                No conversations yet.
              </p>
            ) : (
              conversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => loadConversation(c.id)}
                  className={`group flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-xs transition-colors ${
                    activeConvId === c.id
                      ? "bg-indigo-50 font-medium text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                      : "text-slate-600 hover:bg-slate-200/60 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  <span className="truncate pr-1">{c.title}</span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteMutation.mutate(c.id);
                    }}
                    className="hidden rounded p-0.5 text-slate-400 hover:bg-red-50 hover:text-red-600 group-hover:block dark:hover:bg-red-950"
                    title="Delete conversation"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              ))
            )}
          </div>
        </aside>
      )}

      {/* Main Chat Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Toolbar */}
        <div className="flex items-center justify-between border-b border-slate-200/80 px-3 py-2 dark:border-slate-800">
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShowHistory((s) => !s)}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <History className="h-3.5 w-3.5" /> History
            </button>
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Plus className="h-3.5 w-3.5" /> New Chat
            </button>
          </div>
          <span className="text-[10px] font-medium text-slate-400">
            Authorized RBAC-secured assistant
          </span>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-3 py-4 space-y-4">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center px-4">
              <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400">
                <Sparkles className="h-5 w-5" />
              </div>
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                How can I help with HR today?
              </h3>
              <p className="mt-1 max-w-sm text-xs text-slate-500 dark:text-slate-400">
                Ask about your leave balance, attendance, payslips, upcoming holidays, or company HR policies.
              </p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {suggestions.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => handleSend(q)}
                    className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-700 transition-colors hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:border-indigo-600 dark:hover:bg-indigo-950/50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex gap-2.5 ${msg.role === "USER" ? "justify-end" : "justify-start"}`}
              >
                {msg.role !== "USER" && (
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white">
                    <Bot className="h-3.5 w-3.5" />
                  </div>
                )}

                <div
                  className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 ${
                    msg.role === "USER"
                      ? "bg-indigo-600 text-xs text-white"
                      : "border border-slate-200/80 bg-slate-50 text-slate-800 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-100"
                  }`}
                >
                  {msg.role === "USER" ? (
                    <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                  ) : (
                    <>
                      {msg._streaming && !msg.content ? (
                        <div className="flex items-center gap-1.5 text-xs text-slate-500">
                          <Loader2 className="h-3.5 w-3.5 animate-spin" /> Thinking...
                        </div>
                      ) : (
                        <MarkdownContent content={msg.content} />
                      )}

                      {msg.chart_data && <ChatChart chartData={msg.chart_data} />}

                      {/* Pending Leave Request Confirmation Card */}
                      {msg.pending_action && (
                        <div className="mt-3 rounded-xl border border-indigo-200 bg-white p-3 dark:border-indigo-800 dark:bg-slate-900">
                          <div className="text-xs font-semibold text-slate-900 dark:text-white">
                            {msg.pending_action.title}
                          </div>
                          <p className="mt-1 text-[11px] text-slate-600 dark:text-slate-300">
                            {msg.pending_action.summary}
                          </p>
                          {msg.action_status === "PENDING" ? (
                            <div className="mt-2.5 flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() => handleConfirmAction(msg.id, "CONFIRM")}
                                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-medium text-white hover:bg-indigo-700"
                              >
                                <CheckCircle2 className="h-3.5 w-3.5" /> Confirm & Submit
                              </button>
                              <button
                                type="button"
                                onClick={() => handleConfirmAction(msg.id, "CANCEL")}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-[11px] font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-slate-800"
                              >
                                <XCircle className="h-3.5 w-3.5" /> Cancel
                              </button>
                            </div>
                          ) : (
                            <div className="mt-2 inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                              Status: {msg.action_status}
                            </div>
                          )}
                        </div>
                      )}

                      {/* Source Citations */}
                      {Array.isArray(msg.sources) && msg.sources.length > 0 && (
                        <div className="mt-2.5 flex flex-wrap gap-1.5 border-t border-slate-200/70 pt-2 dark:border-slate-700">
                          {msg.sources.map((src, si) => (
                            <span
                              key={si}
                              title={src.excerpt || ""}
                              className="inline-flex items-center gap-1 rounded-md bg-white px-2 py-0.5 text-[10px] font-medium text-slate-600 border border-slate-200 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-300"
                            >
                              <FileText className="h-2.5 w-2.5 text-indigo-500" />
                              {src.document_title}
                              {src.page_number ? ` p.${src.page_number}` : ""}
                              {src.section_title && !src.page_number ? ` · ${src.section_title.slice(0, 28)}` : ""}
                            </span>
                          ))}
                        </div>
                      )}

                      {/* Feedback Row */}
                      {!msg._streaming && typeof msg.id === "string" && !msg.id.startsWith("a-") && (
                        <div className="mt-2 flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => handleFeedback(msg.id, "UP")}
                            className={`rounded p-1 transition-colors ${
                              msg.user_feedback === "UP"
                                ? "bg-emerald-50 text-emerald-600 dark:bg-emerald-950"
                                : "text-slate-400 hover:bg-slate-200/60 hover:text-slate-600 dark:hover:bg-slate-700"
                            }`}
                            title="Helpful"
                          >
                            <ThumbsUp className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleFeedback(msg.id, "DOWN")}
                            className={`rounded p-1 transition-colors ${
                              msg.user_feedback === "DOWN"
                                ? "bg-red-50 text-red-600 dark:bg-red-950"
                                : "text-slate-400 hover:bg-slate-200/60 hover:text-slate-600 dark:hover:bg-slate-700"
                            }`}
                            title="Not helpful"
                          >
                            <ThumbsDown className="h-3 w-3" />
                          </button>
                        </div>
                      )}
                    </>
                  )}
                </div>

                {msg.role === "USER" && (
                  <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-200">
                    <User className="h-3.5 w-3.5" />
                  </div>
                )}
              </div>
            ))
          )}
          <div ref={bottomRef} />
        </div>

        {/* Error Banner */}
        {error && (
          <div className="mx-3 mb-2 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-[11px] text-red-700 dark:border-red-900 dark:bg-red-950/60 dark:text-red-300">
            {error}
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="border-t border-slate-200 p-3 dark:border-slate-800"
        >
          <div className="flex items-end gap-2">
            <textarea
              rows={1}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder="Ask about leave, attendance, payslips, or HR policies..."
              className="max-h-28 flex-1 resize-none rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
            <button
              type="submit"
              disabled={!input.trim() || streaming}
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              title="Send message"
            >
              {streaming ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
