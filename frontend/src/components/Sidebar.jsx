import { useRef, useState } from "react";
import {
  BookOpen,
  CheckSquare,
  Eye,
  FileText,
  Loader2,
  LogOut,
  MessageSquare,
  Plus,
  Square,
  Trash2,
  UploadCloud,
} from "lucide-react";

function formatBytes(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export default function Sidebar({
  user,
  onLogout,
  documents,
  selectedDocIds,
  onToggleDoc,
  onUploadPdf,
  uploading,
  onDeleteDoc,
  onPreviewDoc,
  sessions,
  activeSessionId,
  onSelectSession,
  onNewChat,
  onDeleteSession,
}) {
  const fileInputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (files) => {
    const file = files?.[0];
    if (file) {
      onUploadPdf(file);
    }
  };

  return (
    <aside className="w-76 shrink-0 h-full bg-slate-900/70 border-r border-slate-800/80 flex flex-col">
      {/* Header */}
      <div className="px-4 py-3.5 border-b border-slate-800/80 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
            <BookOpen className="w-4 h-4" />
          </div>
          <div>
            <h1 className="text-sm font-bold text-white leading-tight">
              DocuMind AI
            </h1>
            <p className="text-[11px] text-slate-400">RAG Research Studio</p>
          </div>
        </div>
        <button
          type="button"
          onClick={onNewChat}
          title="New Chat"
          className="p-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white transition cursor-pointer"
        >
          <Plus className="w-4 h-4" />
        </button>
      </div>

      {/* Upload Zone */}
      <div className="p-3 border-b border-slate-800/80">
        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,application/pdf"
          className="hidden"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
        <div
          onClick={() => !uploading && fileInputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            if (!uploading) handleFiles(e.dataTransfer.files);
          }}
          className={`rounded-xl border border-dashed p-3 text-center transition cursor-pointer ${
            dragging
              ? "border-indigo-400 bg-indigo-500/10"
              : "border-slate-700 hover:border-indigo-500/60 bg-slate-950/50"
          }`}
        >
          {uploading ? (
            <div className="flex items-center justify-center gap-2 text-xs text-indigo-300 py-1">
              <Loader2 className="w-4 h-4 animate-spin" />
              Indexing PDF into FAISS...
            </div>
          ) : (
            <div className="flex flex-col items-center gap-1">
              <UploadCloud className="w-5 h-5 text-indigo-400" />
              <p className="text-xs font-medium text-slate-200">
                Upload PDF Document
              </p>
              <p className="text-[11px] text-slate-500">
                Click or drop PDF (max 25 MB)
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Scrollable Documents + Sessions */}
      <div className="flex-1 overflow-y-auto px-3 py-3 space-y-5">
        {/* Documents */}
        <div>
          <div className="flex items-center justify-between px-1 mb-2">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Documents ({documents.length})
            </span>
            {selectedDocIds.length > 0 && (
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-indigo-500/15 text-indigo-300">
                {selectedDocIds.length} scoped
              </span>
            )}
          </div>

          {documents.length === 0 ? (
            <p className="text-xs text-slate-500 px-1">
              No PDFs uploaded yet. Upload notes, papers, or manuals above.
            </p>
          ) : (
            <div className="space-y-1.5">
              {documents.map((doc) => {
                const isSelected = selectedDocIds.includes(doc.id);
                return (
                  <div
                    key={doc.id}
                    className={`group rounded-xl p-2.5 border transition ${
                      isSelected
                        ? "bg-indigo-500/10 border-indigo-500/40"
                        : "bg-slate-950/40 border-slate-800/70 hover:border-slate-700"
                    }`}
                  >
                    <div className="flex items-start gap-2">
                      <button
                        type="button"
                        onClick={() => onToggleDoc(doc.id)}
                        title={
                          isSelected
                            ? "Remove from search scope"
                            : "Scope search to this PDF"
                        }
                        className="mt-0.5 text-slate-400 hover:text-indigo-400 cursor-pointer shrink-0"
                      >
                        {isSelected ? (
                          <CheckSquare className="w-4 h-4 text-indigo-400" />
                        ) : (
                          <Square className="w-4 h-4" />
                        )}
                      </button>

                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-1.5">
                          <FileText className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
                          <p
                            className="text-xs font-medium text-slate-200 truncate"
                            title={doc.filename}
                          >
                            {doc.filename}
                          </p>
                        </div>
                        <p className="text-[11px] text-slate-500 mt-0.5">
                          {doc.page_count}p · {doc.chunk_count} chunks ·{" "}
                          {formatBytes(doc.file_size_bytes)}
                        </p>
                      </div>

                      <div className="flex items-center gap-1 opacity-75 group-hover:opacity-100">
                        <button
                          type="button"
                          onClick={() => onPreviewDoc(doc)}
                          title="Preview PDF"
                          className="p-1 rounded hover:bg-slate-800 text-slate-400 hover:text-slate-200 cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onDeleteDoc(doc.id)}
                          title="Delete document"
                          className="p-1 rounded hover:bg-rose-500/15 text-slate-400 hover:text-rose-400 cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Chat Sessions */}
        <div>
          <div className="px-1 mb-2">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Chat History ({sessions.length})
            </span>
          </div>

          {sessions.length === 0 ? (
            <p className="text-xs text-slate-500 px-1">
              Ask a question to start your first research thread.
            </p>
          ) : (
            <div className="space-y-1">
              {sessions.map((s) => {
                const active = s.id === activeSessionId;
                return (
                  <div
                    key={s.id}
                    className={`group flex items-center gap-2 rounded-lg px-2.5 py-2 text-xs transition cursor-pointer ${
                      active
                        ? "bg-slate-800 text-white"
                        : "text-slate-400 hover:bg-slate-800/50 hover:text-slate-200"
                    }`}
                    onClick={() => onSelectSession(s.id)}
                  >
                    <MessageSquare className="w-3.5 h-3.5 shrink-0 text-slate-500" />
                    <span className="truncate flex-1" title={s.title}>
                      {s.title}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onDeleteSession(s.id);
                      }}
                      title="Delete conversation"
                      className="opacity-0 group-hover:opacity-100 p-0.5 text-slate-500 hover:text-rose-400 cursor-pointer"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* User Footer */}
      <div className="px-3 py-3 border-t border-slate-800/80 flex items-center justify-between gap-2 bg-slate-950/40">
        <div className="min-w-0">
          <p className="text-xs font-medium text-slate-200 truncate">
            {user?.name}
          </p>
          <p className="text-[11px] text-slate-500 truncate">{user?.email}</p>
        </div>
        <button
          type="button"
          onClick={onLogout}
          title="Sign out"
          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-slate-800 transition cursor-pointer"
        >
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </aside>
  );
}
