import { useEffect, useState } from "react";
import {
  ExternalLink,
  FileText,
  Layers,
  Loader2,
  X,
} from "lucide-react";
import { api } from "../lib/api";

export default function SourceInspector({
  open,
  onClose,
  sources,
  activeSource,
  onSelectSource,
  previewDoc,
  previewPage,
  onOpenPdfAtPage,
}) {
  const [tab, setTab] = useState("sources");
  const [pdfBlobUrl, setPdfBlobUrl] = useState("");
  const [loadingPdf, setLoadingPdf] = useState(false);
  const [pdfError, setPdfError] = useState("");

  useEffect(() => {
    if (previewDoc) {
      setTab("pdf");
    }
  }, [previewDoc, previewPage]);

  useEffect(() => {
    let active = true;
    let createdUrl = "";

    if (!previewDoc?.id) {
      setPdfBlobUrl("");
      return undefined;
    }

    setLoadingPdf(true);
    setPdfError("");
    api
      .fetchDocumentBlobUrl(previewDoc.id)
      .then((url) => {
        if (!active) {
          URL.revokeObjectURL(url);
          return;
        }
        createdUrl = url;
        setPdfBlobUrl(url);
      })
      .catch((err) => {
        if (active) setPdfError(err.message || "Failed to load PDF");
      })
      .finally(() => {
        if (active) setLoadingPdf(false);
      });

    return () => {
      active = false;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [previewDoc?.id]);

  if (!open) return null;

  return (
    <aside className="w-96 shrink-0 h-full bg-slate-900/70 border-l border-slate-800/80 flex flex-col">
      {/* Header + Tabs */}
      <div className="px-4 py-3 border-b border-slate-800/80 flex items-center justify-between gap-2">
        <div className="flex rounded-lg bg-slate-950 p-0.5 border border-slate-800">
          <button
            type="button"
            onClick={() => setTab("sources")}
            className={`px-3 py-1 rounded-md text-xs font-medium transition cursor-pointer flex items-center gap-1.5 ${
              tab === "sources"
                ? "bg-indigo-600 text-white"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            Sources ({sources.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("pdf")}
            className={`px-3 py-1 rounded-md text-xs font-medium transition cursor-pointer flex items-center gap-1.5 ${
              tab === "pdf"
                ? "bg-indigo-600 text-white"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <FileText className="w-3.5 h-3.5" />
            PDF View
          </button>
        </div>

        <button
          type="button"
          onClick={onClose}
          title="Close inspector"
          className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Body */}
      {tab === "sources" ? (
        <div className="flex-1 overflow-y-auto p-3 space-y-3">
          {sources.length === 0 ? (
            <div className="text-center py-12 px-4 space-y-2">
              <Layers className="w-7 h-7 text-slate-600 mx-auto" />
              <p className="text-xs text-slate-400">
                Retrieved document excerpts and cosine similarity scores will
                appear here when you ask a question.
              </p>
            </div>
          ) : (
            sources.map((src, idx) => {
              const selected =
                activeSource &&
                activeSource.doc_id === src.doc_id &&
                activeSource.chunk_index === src.chunk_index;
              return (
                <div
                  key={`${src.doc_id}-${src.chunk_index}-${idx}`}
                  onClick={() => onSelectSource(src)}
                  className={`rounded-xl p-3.5 border transition cursor-pointer space-y-2.5 ${
                    selected
                      ? "bg-indigo-500/10 border-indigo-500/50"
                      : "bg-slate-950/60 border-slate-800 hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <FileText className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
                      <span className="text-xs font-semibold text-slate-200 truncate">
                        {src.filename}
                      </span>
                    </div>
                    <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 shrink-0">
                      {(src.score * 100).toFixed(1)}%
                    </span>
                  </div>

                  <p className="text-xs text-slate-300 leading-relaxed whitespace-pre-wrap">
                    {src.excerpt}
                  </p>

                  <div className="flex items-center justify-between pt-1">
                    <span className="text-[11px] text-slate-500">
                      Page {src.page_number} · Chunk #{src.chunk_index + 1}
                    </span>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onOpenPdfAtPage(src.doc_id, src.filename, src.page_number);
                      }}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-indigo-400 hover:text-indigo-300 cursor-pointer"
                    >
                      Open Page {src.page_number}
                      <ExternalLink className="w-3 h-3" />
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      ) : (
        <div className="flex-1 flex flex-col min-h-0">
          {previewDoc ? (
            <>
              <div className="px-3.5 py-2 border-b border-slate-800/80 flex items-center justify-between text-xs bg-slate-950/40">
                <span className="truncate font-medium text-slate-300">
                  {previewDoc.filename}
                </span>
                <span className="text-indigo-300 shrink-0 ml-2">
                  Page {previewPage}
                </span>
              </div>
              {loadingPdf ? (
                <div className="flex-1 flex items-center justify-center gap-2 text-xs text-slate-400">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Loading PDF...
                </div>
              ) : pdfError ? (
                <div className="p-4 text-xs text-rose-400">{pdfError}</div>
              ) : pdfBlobUrl ? (
                <iframe
                  key={`${previewDoc.id}-${previewPage}`}
                  src={`${pdfBlobUrl}#page=${previewPage}`}
                  title={previewDoc.filename}
                  className="w-full flex-1 bg-slate-950 border-0"
                />
              ) : null}
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center p-6 text-center text-xs text-slate-400">
              Select a document from the sidebar or click "Open Page" on any
              source citation to preview the original PDF.
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
