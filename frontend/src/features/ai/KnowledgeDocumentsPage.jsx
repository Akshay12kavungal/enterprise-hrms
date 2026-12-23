import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileText, Loader2, Trash2, Upload } from "lucide-react";
import { aiApi } from "./aiApi";

const CATEGORIES = [
  { value: "HR_POLICY", label: "HR Policy" },
  { value: "HANDBOOK", label: "Employee Handbook" },
  { value: "LEAVE_POLICY", label: "Leave Policy" },
  { value: "ATTENDANCE_POLICY", label: "Attendance Policy" },
  { value: "PAYROLL_POLICY", label: "Payroll Policy" },
  { value: "CODE_OF_CONDUCT", label: "Code of Conduct" },
  { value: "CONTRACT", label: "Contract Template" },
  { value: "OTHER", label: "Other" },
];

export function KnowledgeDocumentsPage() {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("HR_POLICY");
  const [version, setVersion] = useState("1.0");
  const [description, setDescription] = useState("");
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");

  const { data: documents = [], isLoading } = useQuery({
    queryKey: ["ai-documents"],
    queryFn: () => aiApi.listDocuments(),
  });

  const uploadMutation = useMutation({
    mutationFn: aiApi.uploadDocument,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["ai-documents"] });
      setTitle("");
      setDescription("");
      setFile(null);
      setVersion("1.0");
      setError("");
    },
    onError: (err) => {
      setError(err.response?.data?.detail || "Upload failed. Check file type (PDF/DOCX/TXT).");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: aiApi.deleteDocument,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["ai-documents"] }),
  });

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!title.trim() || !file) {
      setError("Title and document file are required.");
      return;
    }
    const fd = new FormData();
    fd.append("title", title.trim());
    fd.append("category", category);
    fd.append("version", version.trim() || "1.0");
    fd.append("description", description.trim());
    fd.append("file", file);
    uploadMutation.mutate(fd);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900 dark:text-white">
          AI Knowledge Base Documents
        </h1>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Upload company-approved HR policies, handbooks, and guidelines (PDF, DOCX, TXT) for RAG retrieval.
        </p>
      </div>

      {/* Upload Card */}
      <form
        onSubmit={handleSubmit}
        className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900"
      >
        <h2 className="mb-3 text-sm font-semibold text-slate-900 dark:text-white">
          Upload Policy Document
        </h2>
        <div className="grid gap-4 md:grid-cols-4">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
              Document Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Employee Handbook 2026"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
              Category
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            >
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
              Version
            </label>
            <input
              type="text"
              value={version}
              onChange={(e) => setVersion(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
              Description (Optional)
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Brief summary of policy scope"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-300">
              File (PDF, DOCX, TXT)
            </label>
            <input
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="block w-full text-xs text-slate-500 file:mr-2 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-indigo-700 hover:file:bg-indigo-100"
            />
          </div>
        </div>

        {error && <p className="mt-3 text-xs text-red-600 dark:text-red-400">{error}</p>}

        <div className="mt-4 flex justify-end">
          <button
            type="submit"
            disabled={uploadMutation.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {uploadMutation.isPending ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Upload className="h-3.5 w-3.5" />
            )}
            Upload & Index
          </button>
        </div>
      </form>

      {/* Documents Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs dark:border-slate-800 dark:bg-slate-900">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs dark:divide-slate-800">
            <thead className="bg-slate-50 dark:bg-slate-800/50">
              <tr>
                <th className="px-4 py-3 text-left font-semibold text-slate-600 dark:text-slate-300">Document</th>
                <th className="px-4 py-3 text-left font-semibold text-slate-600 dark:text-slate-300">Category</th>
                <th className="px-4 py-3 text-left font-semibold text-slate-600 dark:text-slate-300">Type</th>
                <th className="px-4 py-3 text-left font-semibold text-slate-600 dark:text-slate-300">Status</th>
                <th className="px-4 py-3 text-right font-semibold text-slate-600 dark:text-slate-300">Chunks</th>
                <th className="px-4 py-3 text-right font-semibold text-slate-600 dark:text-slate-300">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {isLoading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                    Loading documents...
                  </td>
                </tr>
              ) : documents.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                    No knowledge documents uploaded yet.
                  </td>
                </tr>
              ) : (
                documents.map((doc) => (
                  <tr key={doc.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <FileText className="h-4 w-4 text-indigo-500" />
                        <div>
                          <div className="font-medium text-slate-900 dark:text-white">
                            {doc.title} <span className="text-slate-400">v{doc.version}</span>
                          </div>
                          <div className="text-[11px] text-slate-400">{doc.file_name}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-300">{doc.category}</td>
                    <td className="px-4 py-3 text-slate-600 dark:text-slate-300">{doc.file_type}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-medium ${
                          doc.status === "READY"
                            ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                            : doc.status === "FAILED"
                            ? "bg-red-50 text-red-700 dark:bg-red-950/60 dark:text-red-300"
                            : "bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300"
                        }`}
                      >
                        {doc.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-slate-600 dark:text-slate-300">
                      {doc.chunk_count}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => deleteMutation.mutate(doc.id)}
                        className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-950"
                        title="Delete document"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
