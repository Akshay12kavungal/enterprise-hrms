import React, { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Bot,
  Check,
  CheckCircle2,
  Copy,
  FileText,
  History,
  MessageSquare,
  Plus,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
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
  "What is the WFH policy?",
];

const HR_SUGGESTED_QUESTIONS = [
  "How many employees are currently active?",
  "Show pending approvals",
  "Show monthly attendance statistics",
];

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(text || "");
      setCopied(true);
      setTimeout(() => setCopied(false), 1600);
    } catch {
      // clipboard unavailable
    }
  };

  return (
    <button
      type="button"
      onClick={handleCopy}
      className="rounded-md p-1 text-slate-400 transition-colors hover:bg-slate-200/70 hover:text-slate-700 dark:hover:bg-slate-700 dark:hover:text-slate-200"
      title="Copy response"
      aria-label="Copy response"
    >
      {copied ? <Check className="h-3 w-3 text-emerald-500" /> : <Copy className="h-3 w-3" />}
    </button>
  );
}

export function ChatWorkspace({ fullScreen = false, isHR = false }) {
  const queryClient = useQueryClient();
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [convSearch, setConvSearch] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [showHistory, setShowHistory] = useState(fullScreen);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);
  const textareaRef = useRef(null);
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

  const filteredConversations = useMemo(() => {
    const q = convSearch.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter((c) => (c.title || "").toLowerCase().includes(q));
  }, [conversations, convSearch]);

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
    textareaRef.current?.focus();
  };

  const handleStopStreaming = () => {
    abortRef.current?.abort();
    setStreaming(false);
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
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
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
        <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200/80 bg-slate-50/70 dark:border-slate-800 dark:bg-slate-950/60">
          <div className="flex items-center justify-between border-b border-slate-200/80 px-3 py-3 dark:border-slate-800">
            <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-800 dark:text-slate-100">
              <MessageSquare className="h-3.5 w-3.5 text-indigo-500" />
              Conversations
            </span>
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-semibold text-white shadow-2xs transition-colors hover:bg-indigo-700"
            >
              <Plus className="h-3 w-3" /> New
            </button>
          </div>

          <div className="p-2">
            <div className="relative">
              <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3 w-3 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={convSearch}
                onChange={(e) => setConvSearch(e.target.value)}
                placeholder="Filter chats..."
                className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pr-2 pl-7 text-[11px] text-slate-700 placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200"
              />
            </div>
          </div>

          <div className="flex-1 space-y-1 overflow-y-auto px-2 pb-2">
            {filteredConversations.length === 0 ? (
              <p className="px-2 py-6 text-center text-[11px] text-slate-400">
                {convSearch ? "No matching chats." : "No conversations yet."}
              </p>
            ) : (
              filteredConversations.map((c) => (
                <div
                  key={c.id}
                  onClick={() => loadConversation(c.id)}
                  className={`group flex cursor-pointer items-center justify-between rounded-xl px-2.5 py-2 text-xs transition-all ${
                    activeConvId === c.id
                      ? "bg-indigo-50 font-semibold text-indigo-800 ring-1 ring-indigo-200/80 dark:bg-indigo-950/60 dark:text-indigo-200 dark:ring-indigo-800/60"
                      : "text-slate-600 hover:bg-slate-200/60 dark:text-slate-300 dark:hover:bg-slate-800"
                  }`}
                >
                  <span className="truncate pr-1.5">{c.title}</span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      deleteMutation.mutate(c.id);
                    }}
                    className="hidden shrink-0 rounded-md p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600 group-hover:block dark:hover:bg-rose-950"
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
        <div className="flex items-center justify-between border-b border-slate-200/80 bg-white/90 px-3.5 py-2.5 backdrop-blur-xs dark:border-slate-800 dark:bg-slate-900/90">
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setShowHistory((s) => !s)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition-colors ${
                showHistory
                  ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              <History className="h-3.5 w-3.5" /> History
            </button>
            <button
              type="button"
              onClick={handleNewChat}
              className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-medium text-slate-600 transition-colors hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <Plus className="h-3.5 w-3.5" /> New Chat
            </button>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-200/70 dark:bg-emerald-950/50 dark:text-emerald-300 dark:ring-emerald-800/60">
            <ShieldCheck className="h-3 w-3" /> RBAC Secured
          </span>
        </div>

        {/* Messages */}
        <div className="flex-1 space-y-4 overflow-y-auto bg-gradient-to-b from-slate-50/50 to-white px-4 py-5 dark:from-slate-950/40 dark:to-slate-900">
          {messages.length === 0 ? (
            <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center px-2 text-center">
              <div className="relative mb-4">
                <div className="absolute -inset-2 rounded-3xl bg-indigo-500/20 blur-xl" />
                <div className="relative flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-600 to-indigo-900 text-white shadow-lg shadow-indigo-900/25">
                  <Sparkles className="h-6 w-6" />
                </div>
              </div>
              <h3 className="text-base font-bold tracking-tight text-slate-900 dark:text-white">
                How can I help with HR today?
              </h3>
              <p className="mt-1.5 max-w-md text-xs leading-relaxed text-slate-500 dark:text-slate-400">
                Ask about your leave balance, attendance, payslips, assets, timesheets, goals, or company HR policies — tailored strictly to your role permissions.
              </p>

              <div className={`mt-6 grid w-full gap-2.5 ${fullScreen ? "sm:grid-cols-2" : "grid-cols-1"}`}>
                {suggestions.slice(0, 6).map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => handleSend(q)}
                    className="group flex items-center justify-between gap-2 rounded-xl border border-slate-200/90 bg-white px-3.5 py-2.5 text-left text-xs font-medium text-slate-700 shadow-2xs transition-all hover:-translate-y-0.5 hover:border-indigo-300 hover:bg-indigo-50/50 hover:text-indigo-800 hover:shadow-sm dark:border-slate-800 dark:bg-slate-800/70 dark:text-slate-200 dark:hover:border-indigo-600 dark:hover:bg-indigo-950/40"
                  >
                    <span className="truncate">{q}</span>
                    <ArrowUpRight className="h-3.5 w-3.5 shrink-0 text-slate-300 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-indigo-500" />
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`animate-page-in flex gap-2.5 ${msg.role === "USER" ? "justify-end" : "justify-start"}`}
              >
                {msg.role !== "USER" && (
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-indigo-800 text-white shadow-sm shadow-indigo-900/20">
                    <Bot className="h-4 w-4" />
                  </div>
                )}

                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 ${
                    msg.role === "USER"
                      ? "rounded-tr-sm bg-gradient-to-br from-indigo-600 to-indigo-700 text-xs text-white shadow-sm shadow-indigo-900/15"
                      : "rounded-tl-sm border border-slate-200/90 bg-white text-slate-800 shadow-[0_1px_2px_rgba(15,23,42,0.04)] dark:border-slate-700/80 dark:bg-slate-800/80 dark:text-slate-100"
                  }`}
                >
                  {msg.role === "USER" ? (
                    <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                  ) : (
                    <>
                      {msg._streaming && !msg.content ? (
                        <div className="flex items-center gap-2 py-0.5 text-xs text-slate-500">
                          <span className="flex gap-1">
                            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-500 [animation-delay:-0.3s]" />
                            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-500 [animation-delay:-0.15s]" />
                            <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-500" />
                          </span>
                          Thinking...
                        </div>
                      ) : (
                        <MarkdownContent content={msg.content} />
                      )}

                      {msg.chart_data && <ChatChart chartData={msg.chart_data} />}

                      {/* Pending Leave Request Confirmation Card */}
                      {msg.pending_action && (
                        <div className="mt-3 overflow-hidden rounded-xl border border-indigo-200 bg-indigo-50/40 dark:border-indigo-800 dark:bg-slate-900">
                          <div className="flex items-center justify-between border-b border-indigo-200/70 bg-indigo-100/60 px-3.5 py-2 dark:border-indigo-800 dark:bg-indigo-950/60">
                            <span className="text-xs font-semibold text-indigo-950 dark:text-indigo-100">
                              {msg.pending_action.title}
                            </span>
                            <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold text-indigo-700 dark:bg-slate-800 dark:text-indigo-300">
                              {msg.action_status}
                            </span>
                          </div>
                          <div className="p-3.5">
                            <p className="text-[11px] leading-relaxed text-slate-700 dark:text-slate-300">
                              {msg.pending_action.summary}
                            </p>
                            {msg.action_status === "PENDING" && (
                              <div className="mt-3 flex items-center gap-2">
                                <button
                                  type="button"
                                  onClick={() => handleConfirmAction(msg.id, "CONFIRM")}
                                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-[11px] font-semibold text-white shadow-2xs transition-colors hover:bg-indigo-700"
                                >
                                  <CheckCircle2 className="h-3.5 w-3.5" /> Confirm & Submit
                                </button>
                                <button
                                  type="button"
                                  onClick={() => handleConfirmAction(msg.id, "CANCEL")}
                                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-[11px] font-medium text-slate-700 transition-colors hover:bg-slate-100 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
                                >
                                  <XCircle className="h-3.5 w-3.5" /> Cancel
                                </button>
                              </div>
                            )}
                          </div>
                        </div>
                      )}

                      {/* Source Citations */}
                      {Array.isArray(msg.sources) && msg.sources.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-1.5 border-t border-slate-200/70 pt-2.5 dark:border-slate-700">
                          {msg.sources.map((src, si) => (
                            <span
                              key={si}
                              title={src.excerpt || ""}
                              className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-medium text-slate-600 dark:border-slate-600 dark:bg-slate-900 dark:text-slate-300"
                            >
                              <FileText className="h-2.5 w-2.5 text-indigo-500" />
                              {src.document_title}
                              {src.page_number ? ` p.${src.page_number}` : ""}
                              {src.section_title && !src.page_number ? ` · ${src.section_title.slice(0, 28)}` : ""}
                            </span>
                          ))}
                        </div>
                      )}

                      {/* Actions & Meta Row */}
                      {!msg._streaming && typeof msg.id === "string" && !msg.id.startsWith("a-") && (
                        <div className="mt-2.5 flex items-center justify-between gap-2 border-t border-slate-100 pt-1.5 dark:border-slate-700/60">
                          <div className="flex items-center gap-1">
                            <CopyButton text={msg.content} />
                            <button
                              type="button"
                              onClick={() => handleFeedback(msg.id, "UP")}
                              className={`rounded-md p-1 transition-colors ${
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
                              className={`rounded-md p-1 transition-colors ${
                                msg.user_feedback === "DOWN"
                                  ? "bg-rose-50 text-rose-600 dark:bg-rose-950"
                                  : "text-slate-400 hover:bg-slate-200/60 hover:text-slate-600 dark:hover:bg-slate-700"
                              }`}
                              title="Not helpful"
                            >
                              <ThumbsDown className="h-3 w-3" />
                            </button>
                          </div>
                          {msg.latency_ms > 0 && (
                            <span className="tabular-nums text-[10px] text-slate-400">
                              {msg.latency_ms}ms
                            </span>
                          )}
                        </div>
                      )}
                    </>
                  )}
                </div>

                {msg.role === "USER" && (
                  <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-200 text-slate-600 dark:bg-slate-700 dark:text-slate-200">
                    <User className="h-4 w-4" />
                  </div>
                )}
              </div>
            ))
          )}
          <div ref={bottomRef} />
        </div>

        {/* Error Banner */}
        {error && (
          <div className="mx-3.5 mb-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-[11px] font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/60 dark:text-rose-300">
            {error}
          </div>
        )}

        {/* Composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            handleSend();
          }}
          className="border-t border-slate-200/80 bg-white p-3.5 dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex items-end gap-2 rounded-2xl border border-slate-300/90 bg-slate-50/70 p-1.5 pl-3.5 transition-all focus-within:border-indigo-500 focus-within:bg-white focus-within:ring-2 focus-within:ring-indigo-500/15 dark:border-slate-700 dark:bg-slate-800/70 dark:focus-within:bg-slate-800">
            <textarea
              ref={textareaRef}
              rows={1}
              value={input}
              onChange={(e) => {
                setInput(e.target.value);
                e.target.style.height = "auto";
                e.target.style.height = `${Math.min(e.target.scrollHeight, 112)}px`;
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder="Ask about leave, attendance, payslips, assets, or HR policies..."
              className="max-h-28 flex-1 resize-none bg-transparent py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none dark:text-white"
            />
            {streaming ? (
              <button
                type="button"
                onClick={handleStopStreaming}
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-rose-600 text-white transition-colors hover:bg-rose-700"
                title="Stop generating"
                aria-label="Stop generating"
              >
                <Square className="h-3.5 w-3.5 fill-current" />
              </button>
            ) : (
              <button
                type="submit"
                disabled={!input.trim()}
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-2xs transition-all hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40"
                title="Send message"
                aria-label="Send message"
              >
                <Send className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
          <p className="mt-1.5 text-center text-[10px] text-slate-400">
            Press <kbd className="rounded border border-slate-200 px-1 py-0.5 font-mono text-[9px] dark:border-slate-700">Enter</kbd> to send ·{" "}
            <kbd className="rounded border border-slate-200 px-1 py-0.5 font-mono text-[9px] dark:border-slate-700">Shift+Enter</kbd> for new line
          </p>
        </form>
      </div>
    </div>
  );
}
