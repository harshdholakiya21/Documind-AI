import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
import { useAuth } from "./context/AuthContext";
import { api, getByokKey, setByokKey } from "./lib/api";
import AuthScreen from "./components/AuthScreen";
import Sidebar from "./components/Sidebar";
import ChatWorkspace from "./components/ChatWorkspace";
import SourceInspector from "./components/SourceInspector";

function Workspace() {
  const { user, logout, serverState } = useAuth();
  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [activeSessionId, setActiveSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [asking, setAsking] = useState(false);
  const [bannerError, setBannerError] = useState("");
  const [geminiConfigured, setGeminiConfigured] = useState(false);
  const [byokKeyState, setByokKeyState] = useState(() => getByokKey());
  const [quotaLimit, setQuotaLimit] = useState(user?.gemini_quota_limit ?? 10);
  const [quotaRemaining, setQuotaRemaining] = useState(
    user ? Math.max((user.gemini_quota_limit ?? 10) - (user.gemini_quota_used ?? 0), 0) : null
  );

  const [inspectorOpen, setInspectorOpen] = useState(true);
  const [activeMessageId, setActiveMessageId] = useState(null);
  const [inspectorSources, setInspectorSources] = useState([]);
  const [activeSource, setActiveSource] = useState(null);
  const [previewDoc, setPreviewDoc] = useState(null);
  const [previewPage, setPreviewPage] = useState(1);

  const loadWorkspaceData = useCallback(async () => {
    try {
      const [docsRes, sessionsRes, healthRes] = await Promise.all([
        api.listDocuments(),
        api.listSessions(),
        api.health(),
      ]);
      setDocuments(docsRes.documents || []);
      setSessions(sessionsRes || []);
      setGeminiConfigured(Boolean(healthRes?.gemini_configured));
      if (typeof healthRes?.daily_gemini_quota === "number") {
        setQuotaLimit(healthRes.daily_gemini_quota);
      }
    } catch (err) {
      setBannerError(err.message || "Failed to load workspace data.");
    }
  }, []);

  useEffect(() => {
    loadWorkspaceData();
  }, [loadWorkspaceData]);

  const handleToggleDoc = (docId) => {
    setSelectedDocIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  };

  const handleUploadPdf = async (file) => {
    setBannerError("");
    setUploading(true);
    try {
      const created = await api.uploadDocument(file);
      setDocuments((prev) => [created, ...prev]);
    } catch (err) {
      setBannerError(err.message || "PDF upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteDoc = async (docId) => {
    setBannerError("");
    try {
      await api.deleteDocument(docId);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
      setSelectedDocIds((prev) => prev.filter((id) => id !== docId));
      if (previewDoc?.id === docId) {
        setPreviewDoc(null);
      }
    } catch (err) {
      setBannerError(err.message || "Failed to delete document.");
    }
  };

  const handleSelectSession = async (sessionId) => {
    setBannerError("");
    try {
      const detail = await api.getSession(sessionId);
      setActiveSessionId(detail.id);
      setMessages(detail.messages || []);
      const lastAssistant = [...(detail.messages || [])]
        .reverse()
        .find((m) => m.role === "assistant" && m.sources?.length > 0);
      if (lastAssistant) {
        setActiveMessageId(lastAssistant.id);
        setInspectorSources(lastAssistant.sources);
        setActiveSource(lastAssistant.sources[0]);
      } else {
        setActiveMessageId(null);
        setInspectorSources([]);
        setActiveSource(null);
      }
    } catch (err) {
      setBannerError(err.message || "Could not load conversation.");
    }
  };

  const handleNewChat = () => {
    setActiveSessionId(null);
    setMessages([]);
    setActiveMessageId(null);
    setInspectorSources([]);
    setActiveSource(null);
  };

  const handleDeleteSession = async (sessionId) => {
    try {
      await api.deleteSession(sessionId);
      setSessions((prev) => prev.filter((s) => s.id !== sessionId));
      if (activeSessionId === sessionId) {
        handleNewChat();
      }
    } catch (err) {
      setBannerError(err.message || "Failed to delete conversation.");
    }
  };

  const handleAsk = async (question) => {
    setBannerError("");
    const tempUserId = `temp-user-${Date.now()}`;
    setMessages((prev) => [
      ...prev,
      { id: tempUserId, role: "user", content: question, sources: [] },
    ]);
    setAsking(true);

    try {
      const res = await api.askQuestion({
        question,
        session_id: activeSessionId,
        doc_ids: selectedDocIds.length > 0 ? selectedDocIds : null,
      });

      const assistantMsg = {
        id: res.message_id,
        role: "assistant",
        content: res.answer,
        sources: res.sources || [],
        mode: res.mode,
      };

      setMessages((prev) => [...prev, assistantMsg]);
      setActiveSessionId(res.session_id);
      if (typeof res.quota_remaining === "number") {
        setQuotaRemaining(res.quota_remaining);
      }
      setActiveMessageId(res.message_id);
      setInspectorSources(res.sources || []);
      setActiveSource(res.sources?.[0] || null);
      if (res.sources?.length > 0) setInspectorOpen(true);

      const sessionsList = await api.listSessions();
      setSessions(sessionsList || []);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== tempUserId));
      setBannerError(err.message || "Failed to generate answer.");
    } finally {
      setAsking(false);
    }
  };

  const handleSaveByokKey = (nextKey) => {
    setByokKey(nextKey);
    setByokKeyState(getByokKey());
  };

  const handleSelectCitation = (msg, src) => {
    setActiveMessageId(msg.id);
    setInspectorSources(msg.sources || []);
    setActiveSource(src);
    setInspectorOpen(true);
  };

  const handleOpenPdfAtPage = (docId, filename, pageNumber) => {
    setPreviewDoc({ id: docId, filename });
    setPreviewPage(pageNumber || 1);
    setInspectorOpen(true);
  };

  return (
    <div className="h-screen w-screen overflow-hidden flex flex-col bg-slate-950 text-slate-100">
      {serverState === "waking" && (
        <div className="px-4 py-1.5 bg-amber-500/15 border-b border-amber-500/30 text-amber-200 text-xs flex items-center justify-center gap-2">
          <Loader2 className="w-3.5 h-3.5 animate-spin" />
          Waking up backend server on Render (free-tier cold start)...
        </div>
      )}

      {bannerError && (
        <div className="px-4 py-2 bg-rose-500/15 border-b border-rose-500/30 text-rose-200 text-xs flex items-center justify-between">
          <span>{bannerError}</span>
          <button
            type="button"
            onClick={() => setBannerError("")}
            className="underline cursor-pointer"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="flex-1 flex min-h-0">
        <Sidebar
          user={user}
          onLogout={logout}
          documents={documents}
          selectedDocIds={selectedDocIds}
          onToggleDoc={handleToggleDoc}
          onUploadPdf={handleUploadPdf}
          uploading={uploading}
          onDeleteDoc={handleDeleteDoc}
          onPreviewDoc={(doc) => handleOpenPdfAtPage(doc.id, doc.filename, 1)}
          sessions={sessions}
          activeSessionId={activeSessionId}
          onSelectSession={handleSelectSession}
          onNewChat={handleNewChat}
          onDeleteSession={handleDeleteSession}
        />

        <ChatWorkspace
          messages={messages}
          asking={asking}
          onAsk={handleAsk}
          documentsCount={documents.length}
          selectedDocIds={selectedDocIds}
          geminiConfigured={geminiConfigured}
          byokKey={byokKeyState}
          onSaveByokKey={handleSaveByokKey}
          quotaRemaining={quotaRemaining}
          quotaLimit={quotaLimit}
          activeMessageId={activeMessageId}
          onSelectCitation={handleSelectCitation}
          inspectorOpen={inspectorOpen}
          onToggleInspector={() => setInspectorOpen(true)}
        />

        <SourceInspector
          open={inspectorOpen}
          onClose={() => setInspectorOpen(false)}
          sources={inspectorSources}
          activeSource={activeSource}
          onSelectSource={setActiveSource}
          previewDoc={previewDoc}
          previewPage={previewPage}
          onOpenPdfAtPage={handleOpenPdfAtPage}
        />
      </div>
    </div>
  );
}

export default function App() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="h-screen bg-slate-950 text-slate-300 flex items-center justify-center gap-2 text-sm">
        <Loader2 className="w-4 h-4 animate-spin text-indigo-400" />
        Loading DocuMind AI...
      </div>
    );
  }

  return user ? <Workspace /> : <AuthScreen />;
}
