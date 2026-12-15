import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  Bot,
  FileText,
  KeyRound,
  Loader2,
  PanelRightOpen,
  Send,
  Sparkles,
  User,
  X,
} from "lucide-react";

const STARTER_PROMPTS = [
  "Explain supervised learning in simple language.",
  "What is gradient descent?",
  "Summarize Chapter 3.",
  "What are the limitations mentioned in this document?",
];

const MARKDOWN_COMPONENTS = {
  p: ({ children }) => <p className="mb-2.5 last:mb-0 leading-relaxed">{children}</p>,
  ul: ({ children }) => <ul className="list-disc pl-5 mb-2.5 space-y-1">{children}</ul>,
  ol: ({ children }) => <ol className="list-decimal pl-5 mb-2.5 space-y-1">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed">{children}</li>,
  strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
  code: ({ children }) => (
    <code className="px-1.5 py-0.5 rounded bg-slate-800 text-indigo-300 text-xs">
      {children}
    </code>
  ),
};

export default function ChatWorkspace({
  messages,
  asking,
  onAsk,
  documentsCount,
  selectedDocIds,
  geminiConfigured,
  byokKey,
  onSaveByokKey,
  quotaRemaining,
  quotaLimit,
  activeMessageId,
  onSelectCitation,
  inspectorOpen,
  onToggleInspector,
}) {
  const [input, setInput] = useState("");
  const [keyModalOpen, setKeyModalOpen] = useState(false);
  const [keyDraft, setKeyDraft] = useState(byokKey || "");
  const endRef = useRef(null);

  useEffect(() => {
    setKeyDraft(byokKey || "");
  }, [byokKey]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, asking]);

  const handleSubmit = (e) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || asking) return;
    onAsk(trimmed);
    setInput("");
  };

  const handleSaveKey = (e) => {
    e.preventDefault();
    onSaveByokKey(keyDraft);
    setKeyModalOpen(false);
  };

  const scopeLabel =
    documentsCount === 0
      ? "No documents uploaded"
      : selectedDocIds.length > 0
        ? `Scoped to ${selectedDocIds.length} selected PDF${selectedDocIds.length > 1 ? "s" : ""}`
        : `Searching across all ${documentsCount} PDF${documentsCount > 1 ? "s" : ""}`;

  const hasByok = Boolean(byokKey && byokKey.trim());
  const statusBadge = hasByok
    ? {
        cls: "bg-indigo-500/15 border-indigo-500/40 text-indigo-300",
        label: "BYOK Gemini Active (Unlimited)",
      }
    : geminiConfigured
      ? {
          cls: "bg-emerald-500/10 border-emerald-500/30 text-emerald-300",
          label:
            quotaLimit > 0 && quotaRemaining !== null
              ? `Gemini · ${quotaRemaining}/${quotaLimit} left today`
              : "Gemini Connected",
        }
      : {
          cls: "bg-amber-500/10 border-amber-500/30 text-amber-300",
          label: "Extractive Fallback Mode",
        };

  return (
    <main className="flex-1 flex flex-col h-full min-w-0 bg-slate-950 relative">
      {/* Top Bar */}
      <header className="px-5 py-3 border-b border-slate-800/80 flex items-center justify-between gap-3 bg-slate-950/90 backdrop-blur">
        <div className="flex items-center gap-2.5 min-w-0 flex-wrap">
          <span className="text-xs font-medium px-2.5 py-1 rounded-full bg-slate-900 border border-slate-800 text-slate-300 truncate">
            {scopeLabel}
          </span>
          <span
            className={`text-[11px] font-medium px-2.5 py-1 rounded-full border flex items-center gap-1.5 ${statusBadge.cls}`}
          >
            <Sparkles className="w-3 h-3" />
            {statusBadge.label}
          </span>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={() => setKeyModalOpen(true)}
            className={`flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium border transition cursor-pointer ${
              hasByok
                ? "bg-indigo-500/15 border-indigo-500/40 text-indigo-300 hover:bg-indigo-500/25"
                : "bg-slate-900 border-slate-800 text-slate-300 hover:text-white"
            }`}
          >
            <KeyRound className="w-3.5 h-3.5" />
            {hasByok ? "BYOK Key Set" : "Use Own API Key"}
          </button>

          {!inspectorOpen && (
            <button
              type="button"
              onClick={onToggleInspector}
              className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-slate-900 border border-slate-800 text-slate-300 hover:text-white cursor-pointer"
            >
              <PanelRightOpen className="w-3.5 h-3.5" />
              Sources
            </button>
          )}
        </div>
      </header>

      {/* BYOK Modal */}
      {keyModalOpen && (
        <div className="absolute inset-0 z-30 bg-slate-950/75 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-800 p-5 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-indigo-400" />
                <h3 className="text-sm font-semibold text-white">
                  Bring Your Own Gemini API Key
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setKeyModalOpen(false)}
                className="p-1 rounded-lg text-slate-400 hover:text-white cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <p className="text-xs text-slate-400 leading-relaxed">
              Your key is stored only in your browser&apos;s{" "}
              <code className="px-1 py-0.5 rounded bg-slate-800 text-slate-200">
                localStorage
              </code>{" "}
              and sent per-request via{" "}
              <code className="px-1 py-0.5 rounded bg-slate-800 text-slate-200">
                X-Gemini-Api-Key
              </code>{" "}
              — it is never saved in MongoDB. Get a free key at{" "}
              <a
                href="https://aistudio.google.com/apikey"
                target="_blank"
                rel="noreferrer"
                className="text-indigo-400 underline"
              >
                Google AI Studio
              </a>
              .
            </p>

            <form onSubmit={handleSaveKey} className="space-y-3">
              <input
                type="password"
                value={keyDraft}
                onChange={(e) => setKeyDraft(e.target.value)}
                placeholder="AIza..."
                className="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-800 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:border-indigo-500"
              />
              <div className="flex items-center justify-between gap-2">
                {hasByok ? (
                  <button
                    type="button"
                    onClick={() => {
                      onSaveByokKey("");
                      setKeyDraft("");
                      setKeyModalOpen(false);
                    }}
                    className="px-3 py-2 rounded-xl text-xs font-medium text-rose-300 hover:bg-rose-500/10 border border-rose-500/30 cursor-pointer"
                  >
                    Clear Key
                  </button>
                ) : (
                  <span />
                )}
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setKeyModalOpen(false)}
                    className="px-3.5 py-2 rounded-xl text-xs font-medium text-slate-300 hover:bg-slate-800 cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 rounded-xl text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white cursor-pointer"
                  >
                    Save Key
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Messages Area */}
      <div className="flex-1 overflow-y-auto px-4 sm:px-8 py-6">
        {messages.length === 0 ? (
          <div className="max-w-2xl mx-auto mt-10 text-center space-y-6">
            <div className="w-12 h-12 rounded-2xl bg-indigo-600/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400 mx-auto">
              <Sparkles className="w-6 h-6" />
            </div>
            <div className="space-y-2">
              <h2 className="text-xl font-semibold text-white">
                Ask anything about your uploaded documents
              </h2>
              <p className="text-sm text-slate-400">
                DocuMind retrieves the most relevant chunks from FAISS using
                cosine similarity and grounds every answer with page citations.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-left pt-2">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => onAsk(prompt)}
                  disabled={asking}
                  className="p-3.5 rounded-xl bg-slate-900/70 hover:bg-slate-900 border border-slate-800 hover:border-indigo-500/50 text-xs text-slate-300 transition text-left cursor-pointer"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto space-y-6">
            {messages.map((msg) => {
              const isUser = msg.role === "user";
              const isActive = msg.id === activeMessageId;
              return (
                <div
                  key={msg.id}
                  className={`flex gap-3.5 ${isUser ? "justify-end" : "justify-start"}`}
                >
                  {!isUser && (
                    <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center text-indigo-400 shrink-0 mt-0.5">
                      <Bot className="w-4 h-4" />
                    </div>
                  )}

                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
                      isUser
                        ? "bg-indigo-600 text-white"
                        : `bg-slate-900/80 border text-slate-200 ${
                            isActive ? "border-indigo-500/50" : "border-slate-800"
                          }`
                    }`}
                  >
                    {isUser ? (
                      <p className="whitespace-pre-wrap leading-relaxed">
                        {msg.content}
                      </p>
                    ) : (
                      <div className="space-y-3">
                        <div className="text-sm text-slate-200">
                          <ReactMarkdown components={MARKDOWN_COMPONENTS}>
                            {msg.content}
                          </ReactMarkdown>
                        </div>

                        {msg.sources && msg.sources.length > 0 && (
                          <div className="pt-2 border-t border-slate-800/80 flex flex-wrap items-center gap-1.5">
                            <span className="text-[11px] text-slate-500 mr-1">
                              Sources:
                            </span>
                            {msg.sources.map((src, idx) => (
                              <button
                                key={`${src.doc_id}-${src.chunk_index}-${idx}`}
                                type="button"
                                onClick={() => onSelectCitation(msg, src)}
                                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-950 hover:bg-indigo-500/15 border border-slate-800 hover:border-indigo-500/40 text-[11px] text-indigo-300 transition cursor-pointer"
                              >
                                <FileText className="w-3 h-3" />
                                <span className="max-w-[130px] truncate">
                                  {src.filename}
                                </span>
                                <span className="text-slate-400">
                                  p.{src.page_number}
                                </span>
                                <span className="text-emerald-400 font-mono">
                                  {Math.round(src.score * 100)}%
                                </span>
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {isUser && (
                    <div className="w-8 h-8 rounded-lg bg-slate-800 border border-slate-700 flex items-center justify-center text-slate-300 shrink-0 mt-0.5">
                      <User className="w-4 h-4" />
                    </div>
                  )}
                </div>
              );
            })}

            {asking && (
              <div className="flex gap-3.5">
                <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/30 flex items-center justify-center text-indigo-400 shrink-0">
                  <Loader2 className="w-4 h-4 animate-spin" />
                </div>
                <div className="rounded-2xl px-4 py-3 bg-slate-900/80 border border-slate-800 text-xs text-slate-400 flex items-center gap-2">
                  Searching FAISS index & synthesizing grounded answer...
                </div>
              </div>
            )}

            <div ref={endRef} />
          </div>
        )}
      </div>

      {/* Composer */}
      <form
        onSubmit={handleSubmit}
        className="px-4 sm:px-8 py-4 border-t border-slate-800/80 bg-slate-950"
      >
        <div className="max-w-3xl mx-auto flex items-end gap-2.5 bg-slate-900/90 border border-slate-800 focus-within:border-indigo-500/60 rounded-2xl p-2 pl-4">
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                handleSubmit(e);
              }
            }}
            placeholder={
              documentsCount === 0
                ? "Upload a PDF in the sidebar, then ask a question..."
                : "Ask a question about your documents..."
            }
            className="flex-1 bg-transparent text-sm text-white placeholder:text-slate-500 resize-none focus:outline-none py-1.5 max-h-36"
          />
          <button
            type="submit"
            disabled={!input.trim() || asking}
            className="p-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-40 text-white transition cursor-pointer shrink-0"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </form>
    </main>
  );
}
