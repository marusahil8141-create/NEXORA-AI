"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  apiFetch,
  getAccessToken,
  getCurrentUser,
  clearAuth,
  type AuthUser,
} from "@/lib/auth";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const API = "http://127.0.0.1:8000";

type SearchSource = {
  title: string;
  url: string;
  content: string;
};

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
  sources?: SearchSource[];
};

type Chat = {
  id: number;
  title: string;
  created_at: string;
};

type SketchTool = "pen" | "eraser";

type BillingStatus = {
  success?: boolean;
  free_images_total: number;
  free_image_used: boolean;
  free_image_available: boolean;
  paid_credits: number;
  image_price: number;
  currency: string;
  pending_payments: number;
  can_generate: boolean;
};

type BillingPayment = {
  id: number;
  user_id?: number;
  user_email?: string;
  utr: string;
  amount: number;
  status: string;
  created_at?: string;
};

type GmailEmail = {
  id: string;
  threadId?: string;
  from: string;
  to?: string;
  subject: string;
  date: string;
  snippet: string;
};

function getMarkdownText(value: any): string {
  if (typeof value === "string" || typeof value === "number") return String(value);
  if (Array.isArray(value)) return value.map(getMarkdownText).join("");
  if (value && typeof value === "object" && "props" in value) return getMarkdownText(value.props?.children);
  return "";
}

function documentationSlug(value: string): string {
  return value.toLowerCase().trim().replace(/[^a-z0-9\s-]/g, "").replace(/\s+/g, "-");
}

const markdownComponents = {
  h1: ({ children }: any) => (
    <h1 id={documentationSlug(getMarkdownText(children))} className="mb-4 mt-6 scroll-mt-6 text-2xl font-bold text-[var(--foreground)]">
      {children}
    </h1>
  ),
  h2: ({ children }: any) => (
    <h2 id={documentationSlug(getMarkdownText(children))} className="mb-3 mt-5 scroll-mt-6 border-b border-[var(--border)] pb-2 text-xl font-bold text-blue-300">
      {children}
    </h2>
  ),
  h3: ({ children }: any) => (
    <h3 id={documentationSlug(getMarkdownText(children))} className="mb-2 mt-4 scroll-mt-6 text-lg font-semibold text-blue-200">
      {children}
    </h3>
  ),
  p: ({ children }: any) => (
    <p className="mb-3 leading-7 text-[var(--foreground)]">{children}</p>
  ),
  ul: ({ children }: any) => (
    <ul className="mb-4 ml-6 list-disc space-y-2 text-[var(--foreground)]">
      {children}
    </ul>
  ),
  ol: ({ children }: any) => (
    <ol className="mb-4 ml-6 list-decimal space-y-2 text-[var(--foreground)]">
      {children}
    </ol>
  ),
  li: ({ children }: any) => (
    <li className="pl-1 leading-7">{children}</li>
  ),
  strong: ({ children }: any) => (
    <strong className="font-bold text-[var(--foreground)]">{children}</strong>
  ),
  blockquote: ({ children }: any) => (
    <blockquote className="my-4 border-l-4 border-blue-500 bg-blue-500/10 py-2 pl-4 text-[var(--foreground)]">
      {children}
    </blockquote>
  ),
  pre: ({ children }: any) => (
    <pre className="my-4 overflow-x-auto rounded-xl border border-[var(--border)] bg-[var(--background)] p-4 text-sm leading-6 text-green-300">
      {children}
    </pre>
  ),
  code: ({ children }: any) => (
    <code className="rounded bg-[var(--surface-secondary)] px-1.5 py-0.5 text-blue-300">
      {children}
    </code>
  ),
  table: ({ children }: any) => (
    <table className="my-4 w-full border-collapse text-left text-sm">
      {children}
    </table>
  ),
  th: ({ children }: any) => (
    <th className="border border-[var(--border)] bg-blue-500/20 px-3 py-2 font-semibold text-blue-200">
      {children}
    </th>
  ),
  td: ({ children }: any) => (
    <td className="border border-[var(--border)] px-3 py-2 text-[var(--foreground)]">
      {children}
    </td>
  ),
  hr: () => <hr className="my-5 border-[var(--border)]" />,
};

export default function Home() {
  const router = useRouter();
  const [authLoading, setAuthLoading] = useState(true);
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [chats, setChats] = useState<Chat[]>([]);
  const [activeChatId, setActiveChatId] = useState<number | null>(null);

  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [error, setError] = useState("");

  const [isListening, setIsListening] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [activeSpeechId, setActiveSpeechId] = useState<string | null>(null);
  const [voiceLanguage, setVoiceLanguage] = useState("gu-IN");

  const [webSearchMode, setWebSearchMode] = useState(false);
  const [deepResearchMode, setDeepResearchMode] = useState(false);
  const [thinkMode, setThinkMode] = useState(false);

  // PDF STATES
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [pdfQuestion, setPdfQuestion] = useState(
    "Summarize this PDF and explain important points."
  );
  const [pdfLoading, setPdfLoading] = useState(false);
  const [pdfAnswer, setPdfAnswer] = useState("");
  const [pdfFileName, setPdfFileName] = useState("");
  const [pdfPages, setPdfPages] = useState(0);
  const [pdfError, setPdfError] = useState("");

  // IMAGE ANALYSIS STATES
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imageQuestion, setImageQuestion] = useState(
    "Describe this image in detail."
  );
  const [imageLoading, setImageLoading] = useState(false);
  const [imageAnswer, setImageAnswer] = useState("");
  const [imageFileName, setImageFileName] = useState("");
  const [imageError, setImageError] = useState("");

  // AI IMAGE GENERATION STATES
  const [imageGenMode, setImageGenMode] = useState(false);
  const [generatedImage, setGeneratedImage] = useState("");
  const [generatedImageType, setGeneratedImageType] = useState("image/jpeg");
  const [imageGenLoading, setImageGenLoading] = useState(false);
  const [imageGenError, setImageGenError] = useState("");
  const [generatedPrompt, setGeneratedPrompt] = useState("");
  const [referenceImages, setReferenceImages] = useState<File[]>([]);
  const [referenceImagePreviews, setReferenceImagePreviews] = useState<string[]>([]);

  // IMAGE BILLING / UPI PAYMENT
  const [billingStatus, setBillingStatus] = useState<BillingStatus | null>(null);
  const [billingLoading, setBillingLoading] = useState(false);
  const [showBilling, setShowBilling] = useState(false);
  const [paymentUtr, setPaymentUtr] = useState("");
  const [paymentSubmitting, setPaymentSubmitting] = useState(false);
  const [paymentMessage, setPaymentMessage] = useState("");
  const [paymentError, setPaymentError] = useState("");
  const [paymentHistory, setPaymentHistory] = useState<BillingPayment[]>([]);
  const [adminPayments, setAdminPayments] = useState<BillingPayment[]>([]);
  const [adminLoading, setAdminLoading] = useState(false);
  const [adminActionId, setAdminActionId] = useState<number | null>(null);
  const isBillingAdmin = authUser?.email?.toLowerCase() === "marusahil8141@gmail.com";
  const referenceImageInputRef = useRef<HTMLInputElement>(null);
  const referencePreviewUrlsRef = useRef<string[]>([]);

  const [showAttachMenu, setShowAttachMenu] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  // =====================================
  // SKETCH STATES
  // =====================================

  const [showSketch, setShowSketch] = useState(false);
  const [sketchTool, setSketchTool] = useState<SketchTool>("pen");
  const [sketchColor, setSketchColor] = useState("#111827");
  const [sketchSize, setSketchSize] = useState(5);
  const [canUndoSketch, setCanUndoSketch] = useState(false);

  const sketchCanvasRef = useRef<HTMLCanvasElement>(null);
  const sketchDrawingRef = useRef(false);
  const sketchLastPointRef = useRef<{ x: number; y: number } | null>(null);
  const sketchHistoryRef = useRef<string[]>([]);

  const sketchColors = [
    "#111827",
    "#EF4444",
    "#F97316",
    "#EAB308",
    "#22C55E",
    "#06B6D4",
    "#3B82F6",
    "#8B5CF6",
    "#EC4899",
    "#FFFFFF",
  ];

  // =====================================
  // LIBRARY STATES
  // =====================================

  type LibraryFile = {
    id: number;
    filename: string;
    mime_type: string;
    file_size: number;
    created_at: string;
  };

  const [showLibrary, setShowLibrary] = useState(false);
  const [libraryFiles, setLibraryFiles] = useState<LibraryFile[]>([]);
  const [libraryLoading, setLibraryLoading] = useState(false);
  const [libraryError, setLibraryError] = useState("");
  const [librarySearch, setLibrarySearch] = useState("");

  // =====================================
  // GMAIL INTEGRATION STATES
  // =====================================

  const [gmailConnected, setGmailConnected] = useState(false);
  const [showGmail, setShowGmail] = useState(false);
  const [gmailEmails, setGmailEmails] = useState<GmailEmail[]>([]);
  const [gmailLoading, setGmailLoading] = useState(false);
  const [gmailError, setGmailError] = useState("");
  const [gmailSearch, setGmailSearch] = useState("");

  // GITHUB INTEGRATION STATES
  type GithubRepository = {
    id: number;
    name: string;
    full_name: string;
    html_url: string;
    description?: string | null;
    private: boolean;
    default_branch?: string;
  };

  const [githubConnected, setGithubConnected] = useState(false);
  const [showGithub, setShowGithub] = useState(false);
  const [githubRepositories, setGithubRepositories] = useState<GithubRepository[]>([]);
  const [githubLoading, setGithubLoading] = useState(false);
  const [githubError, setGithubError] = useState("");

  // =====================================
  // DOCUMENTATION GENERATOR STATES
  // =====================================

  const [showDocumentation, setShowDocumentation] = useState(false);
  const [documentationMode, setDocumentationMode] = useState<"general" | "project">("general");
  const [documentationTopic, setDocumentationTopic] = useState("");
  const [documentationType, setDocumentationType] = useState("technical");
  const [documentationFile, setDocumentationFile] = useState<File | null>(null);
  const [documentationTitle, setDocumentationTitle] = useState("NEXORA AI Documentation");
  const [documentationContent, setDocumentationContent] = useState("");
  const [documentationView, setDocumentationView] = useState<"edit" | "preview">("edit");
  const [showDocumentationToc, setShowDocumentationToc] = useState(true);
  const [documentationLoading, setDocumentationLoading] = useState(false);
  const [documentationError, setDocumentationError] = useState("");
  const [qualityLoading, setQualityLoading] = useState(false);
  const [qualityReport, setQualityReport] = useState("");
  const [qualityError, setQualityError] = useState("");
  const [qualityDisclaimer, setQualityDisclaimer] = useState("");
  const documentationInputRef = useRef<HTMLInputElement>(null);


  // VOICE REFS
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const discardRecordingRef = useRef(false);

  // Server-generated speech audio (Gemini TTS)
  const speechAudioRef = useRef<HTMLAudioElement | null>(null);
  const speechAudioUrlRef = useRef<string | null>(null);
  const speechRequestRef = useRef<AbortController | null>(null);

  const bottomRef = useRef<HTMLDivElement>(null);
  const pdfInputRef = useRef<HTMLInputElement>(null);
  const imageInputRef = useRef<HTMLInputElement>(null);
  const attachInputRef = useRef<HTMLInputElement>(null);

  const busy =
    loading ||
    pdfLoading ||
    imageLoading ||
    imageGenLoading ||
    historyLoading;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading, pdfAnswer, imageAnswer, generatedImage]);

  useEffect(() => {
    return () => {
      discardRecordingRef.current = true;

      if (mediaRecorderRef.current?.state === "recording") {
        mediaRecorderRef.current.stop();
      }

      mediaStreamRef.current?.getTracks().forEach((track) => track.stop());

      speechRequestRef.current?.abort();
      speechAudioRef.current?.pause();
      speechAudioRef.current = null;

      if (speechAudioUrlRef.current) {
        URL.revokeObjectURL(speechAudioUrlRef.current);
        speechAudioUrlRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    return () => {
      referencePreviewUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
      referencePreviewUrlsRef.current = [];
    };
  }, []);

  // =====================================
  // SKETCH FUNCTIONS
  // =====================================

  function saveSketchSnapshot() {
    const canvas = sketchCanvasRef.current;
    if (!canvas) return;

    try {
      const snapshot = canvas.toDataURL("image/png");

      const history = sketchHistoryRef.current;
      history.push(snapshot);

      // Keep the latest 30 undo steps.
      if (history.length > 30) {
        history.shift();
      }

      setCanUndoSketch(history.length > 1);
    } catch (err) {
      console.error("SKETCH SNAPSHOT ERROR:", err);
    }
  }

  function initializeSketch() {
    const canvas = sketchCanvasRef.current;
    if (!canvas) return;

    const context = canvas.getContext("2d");
    if (!context) return;

    canvas.width = 1200;
    canvas.height = 700;

    context.fillStyle = "#FFFFFF";
    context.fillRect(0, 0, canvas.width, canvas.height);

    context.lineCap = "round";
    context.lineJoin = "round";

    sketchHistoryRef.current = [
      canvas.toDataURL("image/png"),
    ];

    setCanUndoSketch(false);
    setSketchTool("pen");
    setSketchColor("#111827");
    setSketchSize(5);
  }

  useEffect(() => {
    if (showSketch) {
      // Wait until the modal and canvas are mounted.
      const timer = window.setTimeout(() => {
        initializeSketch();
      }, 50);

      return () => window.clearTimeout(timer);
    }
  }, [showSketch]);

  function getSketchCoordinates(
    event: React.PointerEvent<HTMLCanvasElement>
  ) {
    const canvas = sketchCanvasRef.current;
    if (!canvas) return null;

    const rect = canvas.getBoundingClientRect();

    return {
      x: ((event.clientX - rect.left) / rect.width) * canvas.width,
      y: ((event.clientY - rect.top) / rect.height) * canvas.height,
    };
  }

  function startSketchDrawing(
    event: React.PointerEvent<HTMLCanvasElement>
  ) {
    if (event.button !== 0 && event.pointerType === "mouse") return;

    const canvas = sketchCanvasRef.current;
    const context = canvas?.getContext("2d");

    if (!canvas || !context) return;

    const point = getSketchCoordinates(event);
    if (!point) return;

    saveSketchSnapshot();

    sketchDrawingRef.current = true;
    sketchLastPointRef.current = point;

    try {
      canvas.setPointerCapture(event.pointerId);
    } catch {
      // Pointer capture is optional.
    }

    context.beginPath();
    context.moveTo(point.x, point.y);

    context.lineCap = "round";
    context.lineJoin = "round";
    context.lineWidth = sketchSize;
    context.strokeStyle =
      sketchTool === "eraser" ? "#FFFFFF" : sketchColor;

    // Draw a dot for a simple click/tap.
    context.lineTo(point.x + 0.01, point.y + 0.01);
    context.stroke();

    event.preventDefault();
  }

  function continueSketchDrawing(
    event: React.PointerEvent<HTMLCanvasElement>
  ) {
    if (!sketchDrawingRef.current) return;

    const canvas = sketchCanvasRef.current;
    const context = canvas?.getContext("2d");

    if (!canvas || !context) return;

    const point = getSketchCoordinates(event);
    const lastPoint = sketchLastPointRef.current;

    if (!point || !lastPoint) return;

    context.beginPath();
    context.moveTo(lastPoint.x, lastPoint.y);
    context.lineTo(point.x, point.y);

    context.lineCap = "round";
    context.lineJoin = "round";
    context.lineWidth = sketchSize;
    context.strokeStyle =
      sketchTool === "eraser" ? "#FFFFFF" : sketchColor;

    context.stroke();

    sketchLastPointRef.current = point;

    event.preventDefault();
  }

  function stopSketchDrawing(
    event?: React.PointerEvent<HTMLCanvasElement>
  ) {
    sketchDrawingRef.current = false;
    sketchLastPointRef.current = null;

    if (event) {
      try {
        const canvas = sketchCanvasRef.current;

        if (canvas?.hasPointerCapture(event.pointerId)) {
          canvas.releasePointerCapture(event.pointerId);
        }
      } catch {
        // Ignore pointer release errors.
      }
    }
  }

  function undoSketch() {
    const history = sketchHistoryRef.current;

    if (history.length <= 1) return;

    history.pop();

    const previousSnapshot = history[history.length - 1];
    const canvas = sketchCanvasRef.current;
    const context = canvas?.getContext("2d");

    if (!canvas || !context || !previousSnapshot) return;

    const image = new Image();

    image.onload = () => {
      context.clearRect(0, 0, canvas.width, canvas.height);
      context.fillStyle = "#FFFFFF";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);

      setCanUndoSketch(sketchHistoryRef.current.length > 1);
    };

    image.src = previousSnapshot;
  }

  function clearSketch() {
    const canvas = sketchCanvasRef.current;
    const context = canvas?.getContext("2d");

    if (!canvas || !context) return;

    saveSketchSnapshot();

    context.fillStyle = "#FFFFFF";
    context.fillRect(0, 0, canvas.width, canvas.height);
  }

  function closeSketch() {
    sketchDrawingRef.current = false;
    sketchLastPointRef.current = null;
    setShowSketch(false);
  }

  async function attachSketch() {
    const canvas = sketchCanvasRef.current;

    if (!canvas) {
      setError("Sketch canvas is not available.");
      return;
    }

    try {
      canvas.toBlob(
        async (blob) => {
          if (!blob) {
            setError("Unable to export your sketch.");
            return;
          }

          const file = new File(
            [blob],
            `nexora-sketch-${Date.now()}.png`,
            { type: "image/png" }
          );

          handleImageSelect(file);

          // Save the sketch in the user's library too.
          void saveToLibrary(file);

          setShowSketch(false);
        },
        "image/png"
      );
    } catch (err) {
      console.error("SKETCH EXPORT ERROR:", err);
      setError("Unable to attach sketch. Please try again.");
    }
  }

  // =====================================
  // LIBRARY FUNCTIONS
  // =====================================

  async function loadLibrary() {
    setLibraryLoading(true);
    setLibraryError("");

    try {
      const response = await apiFetch(`${API}/library/`);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to load library.");
      }

      setLibraryFiles(data.files || []);
    } catch (err) {
      setLibraryError(
        err instanceof Error ? err.message : "Library loading failed."
      );
    } finally {
      setLibraryLoading(false);
    }
  }

  async function openLibrary() {
    setShowAttachMenu(false);
    setShowLibrary(true);
    setLibrarySearch("");
    await loadLibrary();
  }

  async function saveToLibrary(file: File) {
    const extension = file.name.toLowerCase().split(".").pop();
    const allowed = ["pdf", "jpg", "jpeg", "png", "webp", "gif"];

    if (!extension || !allowed.includes(extension)) return;

    try {
      const formData = new FormData();
      formData.append("file", file);

      const response = await apiFetch(`${API}/library/upload`, {
        method: "POST",
        body: formData,
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Library upload failed.");
      }

      if (showLibrary) await loadLibrary();
    } catch (err) {
      console.error("LIBRARY SAVE ERROR:", err);
      setError(
        err instanceof Error ? err.message : "Could not save file to library."
      );
    }
  }

  async function selectLibraryFile(item: LibraryFile) {
    try {
      setLibraryError("");
      const response = await apiFetch(`${API}/library/${item.id}/download`);

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Unable to download selected file.");
      }

      const blob = await response.blob();
      const file = new File([blob], item.filename, {
        type: item.mime_type || blob.type,
      });

      if (
        item.mime_type === "application/pdf" ||
        item.filename.toLowerCase().endsWith(".pdf")
      ) {
        handlePDFSelect(file);
      } else {
        handleImageSelect(file);
      }

      setShowLibrary(false);
    } catch (err) {
      setLibraryError(
        err instanceof Error ? err.message : "File selection failed."
      );
    }
  }

  async function removeLibraryFile(id: number) {
    if (!window.confirm("Delete this file from your library?")) return;

    try {
      const response = await apiFetch(`${API}/library/${id}`, {
        method: "DELETE",
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to delete file.");
      }

      setLibraryFiles((previous) => previous.filter((file) => file.id !== id));
    } catch (err) {
      setLibraryError(
        err instanceof Error ? err.message : "Delete failed."
      );
    }
  }

  // =====================================
  // GMAIL FUNCTIONS
  // =====================================

  async function loadGmailStatus() {
    try {
      const response = await apiFetch(`${API}/gmail/status`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to check Gmail status.");
      setGmailConnected(Boolean(data.connected));
    } catch (err) {
      console.error("GMAIL STATUS ERROR:", err);
      setGmailConnected(false);
    }
  }

  async function loadGmailInbox(query = "") {
    setGmailLoading(true);
    setGmailError("");

    try {
      const endpoint = query.trim()
        ? `${API}/gmail/search?q=${encodeURIComponent(query.trim())}&max_results=30`
        : `${API}/gmail/inbox?max_results=30`;
      const response = await apiFetch(endpoint);
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Unable to load Gmail inbox.");
      }

      setGmailEmails(Array.isArray(data.emails) ? data.emails : []);
      setGmailConnected(true);
    } catch (err) {
      setGmailError(err instanceof Error ? err.message : "Gmail inbox loading failed.");
    } finally {
      setGmailLoading(false);
    }
  }

  async function openGmail() {
    setShowGmail(true);
    setGmailSearch("");
    await loadGmailStatus();
    await loadGmailInbox();
  }

  async function connectGmail() {
    setGmailError("");

    // Open the popup before awaiting fetch so the browser does not block it.
    const authWindow = window.open("about:blank", "_blank");

    if (!authWindow) {
      setGmailError("Please allow popups for localhost and try again.");
      return;
    }

    try {
      const response = await apiFetch(`${API}/gmail/connect`);
      const data = await response.json();

      if (!response.ok || !data.authorization_url) {
        throw new Error(data.detail || "Unable to start Gmail connection.");
      }

      authWindow.location.href = data.authorization_url;
      setGmailError("Complete Google authorization in the new tab. NEXORA will detect the connection automatically.");

      // The backend callback saves the token. Poll status until it is available.
      for (let attempt = 0; attempt < 90; attempt++) {
        await new Promise((resolve) => window.setTimeout(resolve, 2000));

        const statusResponse = await apiFetch(`${API}/gmail/status`);
        const statusData = await statusResponse.json();

        if (statusResponse.ok && statusData.connected) {
          setGmailConnected(true);
          setGmailError("");
          setGmailSearch("");
          await loadGmailInbox();
          setShowGmail(true);
          return;
        }
      }

      setGmailError("Gmail authorization was not detected. Complete Google sign-in, then click Refresh.");
    } catch (err) {
      if (!authWindow.closed) authWindow.close();
      setGmailError(err instanceof Error ? err.message : "Gmail connection failed.");
    }
  }

  async function disconnectGmail() {
    if (!window.confirm("Disconnect Gmail from NEXORA AI?")) return;
    setGmailLoading(true);
    setGmailError("");
    try {
      const response = await apiFetch(`${API}/gmail/disconnect`, { method: "DELETE" });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to disconnect Gmail.");
      setGmailConnected(false);
      setGmailEmails([]);
    } catch (err) {
      setGmailError(err instanceof Error ? err.message : "Gmail disconnect failed.");
    } finally {
      setGmailLoading(false);
    }
  }

  // =====================================
  // GITHUB FUNCTIONS
  // =====================================

  async function loadGithubStatus() {
    try {
      const response = await apiFetch(`${API}/github/status`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to check GitHub status.");
      setGithubConnected(Boolean(data.connected));
    } catch (err) {
      console.error("GITHUB STATUS ERROR:", err);
      setGithubConnected(false);
    }
  }

  async function loadGithubRepositories() {
    setGithubLoading(true);
    setGithubError("");
    try {
      const response = await apiFetch(`${API}/github/repositories`);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to load GitHub repositories.");
      const repos = Array.isArray(data) ? data : (data.repositories || data.repos || []);
      setGithubRepositories(repos);
      setGithubConnected(true);
    } catch (err) {
      setGithubError(err instanceof Error ? err.message : "GitHub repositories loading failed.");
    } finally {
      setGithubLoading(false);
    }
  }

  async function openGithub() {
    setShowAttachMenu(false);
    setShowGithub(true);
    await loadGithubStatus();
    if (githubConnected) await loadGithubRepositories();
    else {
      // Re-check after status resolves in case the connection is already saved.
      const response = await apiFetch(`${API}/github/status`);
      const data = await response.json().catch(() => ({}));
      if (response.ok && data.connected) {
        setGithubConnected(true);
        await loadGithubRepositories();
      }
    }
  }

  async function connectGithub() {
    setGithubError("");
    const authWindow = window.open("about:blank", "_blank");
    if (!authWindow) {
      setGithubError("Please allow popups for localhost and try again.");
      return;
    }

    try {
      const response = await apiFetch(`${API}/github/connect`);
      const data = await response.json();
      if (!response.ok || !data.authorization_url) {
        throw new Error(data.detail || "Unable to start GitHub connection.");
      }

      authWindow.location.href = data.authorization_url;
      setGithubError("Complete GitHub authorization in the new tab. Waiting for connection...");

      for (let attempt = 0; attempt < 90; attempt++) {
        await new Promise((resolve) => window.setTimeout(resolve, 2000));
        const statusResponse = await apiFetch(`${API}/github/status`);
        const statusData = await statusResponse.json().catch(() => ({}));
        if (statusResponse.ok && statusData.connected) {
          setGithubConnected(true);
          setGithubError("");
          await loadGithubRepositories();
          setShowGithub(true);
          return;
        }
      }
      setGithubError("GitHub authorization was not detected. Complete sign-in, then click Refresh.");
    } catch (err) {
      if (!authWindow.closed) authWindow.close();
      setGithubError(err instanceof Error ? err.message : "GitHub connection failed.");
    }
  }

  async function disconnectGithub() {
    if (!window.confirm("Disconnect GitHub from NEXORA AI?")) return;
    setGithubLoading(true);
    setGithubError("");
    try {
      const response = await apiFetch(`${API}/github/disconnect`, { method: "DELETE" });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Unable to disconnect GitHub.");
      setGithubConnected(false);
      setGithubRepositories([]);
    } catch (err) {
      setGithubError(err instanceof Error ? err.message : "GitHub disconnect failed.");
    } finally {
      setGithubLoading(false);
    }
  }

  // =====================================
  // IMAGE BILLING / PAYMENT FUNCTIONS
  // =====================================

  async function loadBillingStatus() {
    setBillingLoading(true);
    try {
      const response = await apiFetch(`${API}/billing/status`);
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Unable to load image credits.");
      setBillingStatus(data as BillingStatus);
    } catch (err) {
      console.error("BILLING STATUS ERROR:", err);
    } finally {
      setBillingLoading(false);
    }
  }

  async function loadPaymentHistory() {
    try {
      const response = await apiFetch(`${API}/billing/payments`);
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Unable to load payment history.");
      setPaymentHistory(Array.isArray(data) ? data : (data.payments || []));
    } catch (err) {
      setPaymentError(err instanceof Error ? err.message : "Unable to load payment history.");
    }
  }

  async function openBilling() {
    setShowBilling(true);
    setPaymentError("");
    setPaymentMessage("");
    await Promise.all([loadBillingStatus(), loadPaymentHistory()]);
    if (isBillingAdmin) void loadAdminPayments();
  }

  async function submitImagePayment(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const utr = paymentUtr.trim().toUpperCase();
    if (!utr) { setPaymentError("Please enter your UTR / transaction reference."); return; }
    setPaymentSubmitting(true);
    setPaymentError("");
    setPaymentMessage("");
    try {
      const response = await apiFetch(`${API}/billing/payments`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ utr }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Payment submission failed.");
      setPaymentUtr("");
      setPaymentMessage(data.message || "Payment reference submitted. Credit will be added after admin verification.");
      await Promise.all([loadBillingStatus(), loadPaymentHistory()]);
      if (isBillingAdmin) void loadAdminPayments();
    } catch (err) {
      setPaymentError(err instanceof Error ? err.message : "Payment submission failed.");
    } finally {
      setPaymentSubmitting(false);
    }
  }

  async function loadAdminPayments() {
    setAdminLoading(true);
    try {
      const response = await apiFetch(`${API}/billing/admin/payments`);
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Unable to load pending payments.");
      setAdminPayments(Array.isArray(data) ? data : (data.payments || []));
    } catch (err) {
      setPaymentError(err instanceof Error ? err.message : "Admin payment list failed.");
    } finally {
      setAdminLoading(false);
    }
  }

  async function reviewPayment(paymentId: number, action: "approve" | "reject") {
    const note = action === "reject" ? window.prompt("Reason for rejecting this payment (optional):") : null;
    if (action === "reject" && note === null) return;
    setAdminActionId(paymentId);
    setPaymentError("");
    try {
      const response = await apiFetch(`${API}/billing/admin/payments/${paymentId}/${action}`, {
        method: "POST",
        ...(action === "reject" ? { headers: { "Content-Type": "application/json" }, body: JSON.stringify({ note }) } : {}),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || `Payment ${action} failed.`);
      setPaymentMessage(data.message || `Payment ${action}d successfully.`);
      await Promise.all([loadAdminPayments(), loadBillingStatus(), loadPaymentHistory()]);
    } catch (err) {
      setPaymentError(err instanceof Error ? err.message : `Payment ${action} failed.`);
    } finally {
      setAdminActionId(null);
    }
  }

  // =====================================
  // LOAD CHAT HISTORY
  // =====================================

  async function loadChats() {
    try {
      const response = await apiFetch(`${API}/chats/`);

      if (!response.ok) {
        throw new Error("Unable to load chats");
      }

      const data = await response.json();
      setChats(data.chats || []);
    } catch (err) {
      console.error("CHAT HISTORY ERROR:", err);
    }
  }

  // Verify the saved session before loading any private user data.
  useEffect(() => {
    let cancelled = false;

    async function initializeUserSession() {
      try {
        if (!getAccessToken()) {
          router.replace("/login");
          return;
        }

        const user = await getCurrentUser();

        if (!user) {
          throw new Error("Your session has expired. Please sign in again.");
        }

        if (cancelled) return;

        setAuthUser(user);

        await Promise.all([
          loadChats(),
          loadGmailStatus(),
          loadGithubStatus(),
          loadBillingStatus(),
        ]);
      } catch (sessionError) {
        console.error("AUTH SESSION ERROR:", sessionError);
        clearAuth();
        if (!cancelled) router.replace("/login");
      } finally {
        if (!cancelled) setAuthLoading(false);
      }
    }

    void initializeUserSession();

    return () => {
      cancelled = true;
    };
  }, [router]);

  function logout() {
    clearAuth();
    setAuthUser(null);
    setChats([]);
    setMessages([]);
    setActiveChatId(null);
    router.replace("/login");
  }

  // =====================================
  // CLEAR PDF
  // =====================================

  function clearPDF() {
    setPdfAnswer("");
    setPdfFileName("");
    setPdfPages(0);
    setPdfError("");
  }

  function handlePDFSelect(file: File | null) {
    setPdfError("");
    clearPDF();

    if (!file) {
      setPdfFile(null);
      return;
    }

    if (
      file.type !== "application/pdf" &&
      !file.name.toLowerCase().endsWith(".pdf")
    ) {
      setPdfError("Please select a valid PDF file.");
      setPdfFile(null);
      return;
    }

    if (file.size > 15 * 1024 * 1024) {
      setPdfError("PDF size must be less than 15 MB.");
      setPdfFile(null);
      return;
    }

    setImageFile(null);
    clearImage();
    setPdfFile(file);
  }

  // =====================================
  // PDF ANALYSIS
  // =====================================

  async function analyzePDF() {
    if (!pdfFile || pdfLoading) return;

    setPdfLoading(true);
    setPdfError("");
    setPdfAnswer("");

    try {
      const formData = new FormData();

      formData.append("file", pdfFile);
      formData.append("question", pdfQuestion);

      const response = await apiFetch(`${API}/pdf/analyze`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "PDF analysis failed.");
      }

      setPdfAnswer(data.answer || "No answer generated.");
      setPdfFileName(data.filename || pdfFile.name);
      setPdfPages(data.pages || 0);
    } catch (err) {
      console.error("PDF ANALYSIS ERROR:", err);

      setPdfError(
        err instanceof Error ? err.message : "Unable to analyze PDF."
      );
    } finally {
      setPdfLoading(false);
    }
  }

  // =====================================
  // CLEAR IMAGE ANALYSIS
  // =====================================

  function clearImage() {
    setImageAnswer("");
    setImageFileName("");
    setImageError("");
  }

  function handleImageSelect(file: File | null) {
    setImageError("");
    clearImage();

    if (!file) {
      setImageFile(null);
      return;
    }

    const allowedTypes = [
      "image/jpeg",
      "image/png",
      "image/webp",
    ];

    if (!allowedTypes.includes(file.type)) {
      setImageError("Only JPG, PNG and WEBP images are allowed.");
      setImageFile(null);
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setImageError("Image size must be less than 10 MB.");
      setImageFile(null);
      return;
    }

    setPdfFile(null);
    clearPDF();
    setImageFile(file);
  }

  // =====================================
  // IMAGE ANALYSIS
  // =====================================

  async function analyzeImage() {
    if (!imageFile || imageLoading) return;

    if (!imageQuestion.trim()) {
      setImageError("Please enter a question about the image.");
      return;
    }

    setImageLoading(true);
    setImageError("");
    setImageAnswer("");

    try {
      const formData = new FormData();

      formData.append("file", imageFile);
      formData.append("question", imageQuestion);

      const response = await apiFetch(`${API}/image/analyze`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Image analysis failed.");
      }

      setImageAnswer(data.answer || "No answer generated.");
      setImageFileName(data.filename || imageFile.name);
    } catch (err) {
      console.error("IMAGE ANALYSIS ERROR:", err);

      setImageError(
        err instanceof Error ? err.message : "Unable to analyze image."
      );
    } finally {
      setImageLoading(false);
    }
  }

  // =====================================
  // AI IMAGE GENERATION
  // =====================================

  async function generateImage() {
    const prompt = message.trim();

    if (!prompt || imageGenLoading) return;

    setImageGenLoading(true);
    setImageGenError("");
    setGeneratedImage("");
    setGeneratedPrompt(prompt);
    setError("");

    try {
      const formData = new FormData();
      formData.append("prompt", prompt);

      referenceImages.forEach((file) => {
        formData.append("reference_images", file);
      });

      const response = await apiFetch(`${API}/image/generate`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Image generation failed.");
      }

      if (!data.image) {
        throw new Error("No image received from AI.");
      }

      setGeneratedImage(data.image);
      setGeneratedImageType(data.mime_type || "image/png");
      setMessage("");
      void loadBillingStatus();

      // Clear reference images after successful generation only.
      referencePreviewUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
      referencePreviewUrlsRef.current = [];
      setReferenceImages([]);
      setReferenceImagePreviews([]);

      if (referenceImageInputRef.current) {
        referenceImageInputRef.current.value = "";
      }
    } catch (err) {
      console.error("IMAGE GENERATION ERROR:", err);

      const message = err instanceof Error ? err.message : "Unable to generate image.";
      setImageGenError(message);
      if (/402|credit|payment|free image/i.test(message)) {
        void openBilling();
      }
    } finally {
      setImageGenLoading(false);
    }
  }

  function clearReferenceImages() {
    referencePreviewUrlsRef.current.forEach((url) => URL.revokeObjectURL(url));
    referencePreviewUrlsRef.current = [];
    setReferenceImages([]);
    setReferenceImagePreviews([]);

    if (referenceImageInputRef.current) {
      referenceImageInputRef.current.value = "";
    }
  }

  function handleReferenceImagesSelect(files: FileList | null) {
    if (!files?.length) return;

    const allowedTypes = ["image/jpeg", "image/png", "image/webp"];
    const selected = Array.from(files);
    const valid: File[] = [];

    for (const file of selected) {
      if (!allowedTypes.includes(file.type)) {
        setImageGenError(`${file.name}: only JPG, PNG and WEBP images are allowed.`);
        continue;
      }

      if (file.size > 10 * 1024 * 1024) {
        setImageGenError(`${file.name}: image size must be less than 10 MB.`);
        continue;
      }

      valid.push(file);
    }

    const remaining = Math.max(0, 4 - referenceImages.length);
    const accepted = valid.slice(0, remaining);

    if (valid.length > remaining) {
      setImageGenError("You can add a maximum of 4 reference images.");
    } else if (accepted.length > 0) {
      setImageGenError("");
    }

    if (accepted.length > 0) {
      const previews = accepted.map((file) => URL.createObjectURL(file));
      referencePreviewUrlsRef.current.push(...previews);
      setReferenceImages((previous) => [...previous, ...accepted]);
      setReferenceImagePreviews((previous) => [...previous, ...previews]);
    }

    if (referenceImageInputRef.current) {
      referenceImageInputRef.current.value = "";
    }
  }

  function removeReferenceImage(index: number) {
    const preview = referenceImagePreviews[index];

    if (preview) {
      URL.revokeObjectURL(preview);
      referencePreviewUrlsRef.current = referencePreviewUrlsRef.current.filter(
        (url) => url !== preview
      );
    }

    setReferenceImages((previous) => previous.filter((_, i) => i !== index));
    setReferenceImagePreviews((previous) => previous.filter((_, i) => i !== index));
  }

  // =====================================
  // =====================================
  // DOCUMENTATION GENERATOR
  // =====================================

  function openDocumentation() {
    setShowAttachMenu(false);
    setShowDocumentation(true);
    setDocumentationError("");
  }

  async function generateDocumentation() {
    if (documentationLoading) return;
    if (documentationMode === "general" && !documentationTopic.trim()) {
      setDocumentationError("Please enter a topic for your documentation.");
      return;
    }
    if (documentationMode === "project" && !documentationFile) {
      setDocumentationError("Please select your project ZIP file.");
      return;
    }

    setDocumentationLoading(true);
    setDocumentationError("");
    try {
      const formData = new FormData();
      formData.append("mode", documentationMode);
      formData.append("topic", documentationTopic.trim());
      formData.append("document_type", documentationType);
      if (documentationFile) formData.append("file", documentationFile);

      const response = await apiFetch(`${API}/documentation/generate`, {
        method: "POST",
        body: formData,
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || "Documentation generation failed.");
      if (!data.content) throw new Error("The documentation service returned an empty document.");
      setDocumentationTitle(data.title || "NEXORA AI Documentation");
      setDocumentationContent(data.content);
    } catch (err) {
      setDocumentationError(err instanceof Error ? err.message : "Unable to generate documentation.");
    } finally {
      setDocumentationLoading(false);
    }
  }

  async function checkDocumentationQuality() {
    if (qualityLoading) return;
    if (!documentationContent.trim()) {
      setQualityError("Generate or enter a document before running the quality check.");
      return;
    }

    setQualityLoading(true);
    setQualityError("");
    setQualityReport("");
    setQualityDisclaimer("");

    try {
      const response = await apiFetch(`${API}/documentation/quality-check`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: documentationTitle,
          content: documentationContent,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.detail || "Document quality check failed.");
      }
      if (!data.report) {
        throw new Error("The quality checker returned an empty report.");
      }
      setQualityReport(data.report);
      setQualityDisclaimer(data.disclaimer || "");
    } catch (err) {
      setQualityError(err instanceof Error ? err.message : "Unable to check document quality.");
    } finally {
      setQualityLoading(false);
    }
  }

  async function exportDocumentation(format: "markdown" | "docx" | "pdf") {
    if (!documentationContent.trim()) return;
    setDocumentationError("");
    try {
      const response = await apiFetch(`${API}/documentation/export/${format}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: documentationTitle, content: documentationContent }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || `Unable to export ${format.toUpperCase()}.`);
      }
      const blob = await response.blob();
      const extension = format === "markdown" ? "md" : format;
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${(documentationTitle || "nexora-documentation").replace(/[^a-z0-9-_]+/gi, "-").replace(/^-|-$/g, "")}.${extension}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setDocumentationError(err instanceof Error ? err.message : "Documentation export failed.");
    }
  }

  async function copyDocumentation() {
    try {
      await navigator.clipboard.writeText(documentationContent);
    } catch {
      setDocumentationError("Unable to copy. Please select and copy the document manually.");
    }
  }

  // VOICE RECORDING
  // =====================================

  function stopListening(discard = false) {
    if (discard) {
      discardRecordingRef.current = true;
    }

    const recorder = mediaRecorderRef.current;

    if (recorder && recorder.state === "recording") {
      recorder.stop();
    } else {
      mediaStreamRef.current?.getTracks().forEach((track) => track.stop());

      mediaStreamRef.current = null;
      mediaRecorderRef.current = null;

      setIsListening(false);
    }
  }

  async function startListening() {
    if (busy || isListening) return;

    setError("");
    stopSpeaking();

    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Microphone is not supported. Please use HTTPS or localhost.");
      return;
    }

    try {
      discardRecordingRef.current = false;
      audioChunksRef.current = [];

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });

      mediaStreamRef.current = stream;

      if (typeof MediaRecorder === "undefined") {
        stream.getTracks().forEach((track) => track.stop());

        mediaStreamRef.current = null;

        setError("Audio recording is not supported in this browser.");
        return;
      }

      let mimeType = "";

      const supportedTypes = [
        "audio/webm;codecs=opus",
        "audio/webm",
        "audio/mp4",
      ];

      for (const type of supportedTypes) {
        if (MediaRecorder.isTypeSupported(type)) {
          mimeType = type;
          break;
        }
      }

      const recorder = mimeType
        ? new MediaRecorder(stream, { mimeType })
        : new MediaRecorder(stream);

      mediaRecorderRef.current = recorder;

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onstop = async () => {
        const chunks = audioChunksRef.current;
        const shouldDiscard = discardRecordingRef.current;

        audioChunksRef.current = [];

        stream.getTracks().forEach((track) => track.stop());

        mediaStreamRef.current = null;
        mediaRecorderRef.current = null;

        setIsListening(false);

        if (shouldDiscard) return;

        const audioBlob = new Blob(chunks, {
          type: recorder.mimeType || "audio/webm",
        });

        if (!audioBlob.size) {
          setError("No audio recorded. Please try again.");
          return;
        }

        await transcribeAudio(audioBlob);
      };

      recorder.onerror = () => {
        setError("Audio recording failed. Please try again.");
        setIsListening(false);

        stream.getTracks().forEach((track) => track.stop());

        mediaStreamRef.current = null;
        mediaRecorderRef.current = null;
      };

      recorder.start();
      setIsListening(true);
    } catch (err) {
      console.error("MICROPHONE ERROR:", err);

      setIsListening(false);

      setError(
        "Microphone permission denied or microphone unavailable. Please check browser permissions."
      );

      mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
  }

  // =====================================
  // AUDIO TRANSCRIPTION
  // =====================================

  async function transcribeAudio(audioBlob: Blob) {
    try {
      setError("");

      const formData = new FormData();

      let extension = "webm";

      if (audioBlob.type.includes("mp4")) {
        extension = "mp4";
      } else if (audioBlob.type.includes("wav")) {
        extension = "wav";
      } else if (audioBlob.type.includes("ogg")) {
        extension = "ogg";
      }

      formData.append("audio", audioBlob, `recording.${extension}`);
      formData.append("language", voiceLanguage);

      const response = await apiFetch(`${API}/voice/transcribe`, {
        method: "POST",
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Audio transcription failed");
      }

      if (!data.text?.trim()) {
        throw new Error("No speech recognized. Please try again.");
      }

      setMessage((previous) =>
        previous.trim()
          ? `${previous} ${data.text}`
          : data.text
      );
    } catch (err) {
      console.error("TRANSCRIPTION ERROR:", err);

      setError(
        err instanceof Error ? err.message : "Voice transcription failed."
      );
    }
  }

  // =====================================
  // NEW CHAT
  // =====================================

  function newChat() {
    if (busy) return;

    stopListening(true);
    stopSpeaking();

    setMessages([]);
    setActiveChatId(null);
    setMessage("");
    setError("");

    setThinkMode(false);
    setWebSearchMode(false);
    setDeepResearchMode(false);
    setImageGenMode(false);

    setPdfFile(null);
    setImageFile(null);

    clearPDF();
    clearImage();

    setGeneratedImage("");
    setGeneratedPrompt("");
    setImageGenError("");

    setImageGenLoading(false);
  }

  // =====================================
  // OPEN CHAT
  // =====================================

  async function openChat(chatId: number) {
    if (busy) return;

    stopListening(true);
    stopSpeaking();

    setHistoryLoading(true);
    setError("");

    clearPDF();
    clearImage();

    setPdfFile(null);
    setImageFile(null);

    setGeneratedImage("");
    setGeneratedPrompt("");
    setImageGenMode(false);

    try {
      const response = await apiFetch(`${API}/chats/${chatId}`);

      if (!response.ok) {
        throw new Error("Unable to open chat");
      }

      const data = await response.json();

      setActiveChatId(chatId);

      setMessages(
        (data.messages || []).map((item: ChatMessage) => ({
          role: item.role,
          content: item.content,
          sources: Array.isArray(item.sources) ? item.sources : [],
        }))
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Chat loading failed"
      );
    } finally {
      setHistoryLoading(false);
    }
  }

  // =====================================
  // DELETE CHAT
  // =====================================

  async function deleteChat(
    chatId: number,
    e: React.MouseEvent
  ) {
    e.stopPropagation();

    if (busy) return;

    if (!window.confirm("Delete this conversation?")) return;

    try {
      const response = await apiFetch(`${API}/chats/${chatId}`, {
        method: "DELETE",
      });

      if (!response.ok) {
        throw new Error("Unable to delete chat");
      }

      setChats((prev) =>
        prev.filter((chat) => chat.id !== chatId)
      );

      if (activeChatId === chatId) {
        newChat();
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Delete failed"
      );
    }
  }

  // =====================================
  // TEXT TO SPEECH (SERVER-SIDE GEMINI TTS)
  // =====================================

  // Detect the language of this individual AI response.
  // Native Gujarati/Hindi scripts are detected directly; common
  // romanized Gujarati/Hindi words are used as a fallback.
  function detectSpeechLanguage(text: string): string {
    const scripts: Array<{ language: string; pattern: RegExp }> = [
      { language: "Gujarati", pattern: /[\u0A80-\u0AFF]/g },
      { language: "Hindi", pattern: /[\u0900-\u097F]/g },
      { language: "Bengali", pattern: /[\u0980-\u09FF]/g },
      { language: "Punjabi", pattern: /[\u0A00-\u0A7F]/g },
      { language: "Tamil", pattern: /[\u0B80-\u0BFF]/g },
      { language: "Telugu", pattern: /[\u0C00-\u0C7F]/g },
      { language: "Kannada", pattern: /[\u0C80-\u0CFF]/g },
      { language: "Malayalam", pattern: /[\u0D00-\u0D7F]/g },
      { language: "Odia", pattern: /[\u0B00-\u0B7F]/g },
      { language: "Urdu", pattern: /[\u0600-\u06FF]/g },
      { language: "Russian", pattern: /[\u0400-\u04FF]/g },
      { language: "Japanese", pattern: /[\u3040-\u30FF]/g },
      { language: "Korean", pattern: /[\uAC00-\uD7AF]/g },
      { language: "Chinese", pattern: /[\u4E00-\u9FFF]/g },
    ];

    let bestLanguage = "";
    let bestCount = 0;

    for (const item of scripts) {
      const count = (text.match(item.pattern) || []).length;
      if (count > bestCount) {
        bestCount = count;
        bestLanguage = item.language;
      }
    }

    if (bestLanguage) return bestLanguage;

    const normalized = ` ${text.toLowerCase().replace(/[^a-z\s]/g, " ").replace(/\s+/g, " ")} `;
    const gujaratiWords = /\b(chhe|che|shu|su|kem|karvu|kar|tame|tamne|mane|mare|nathi|thay|thase|aavu|avse|karo|ma|mate|saru|saras|hu|ame|ane|pan|have|haju|joiye)\b/g;
    const hindiWords = /\b(hai|hain|aur|kya|kaise|kyun|mujhe|aap|tum|mera|meri|mein|nahi|nahin|karna|karo|chahiye|bahut|accha|acha|samjhao|iska|uska|ke|liye)\b/g;

    const guCount = (normalized.match(gujaratiWords) || []).length;
    const hiCount = (normalized.match(hindiWords) || []).length;

    if (guCount > hiCount && guCount > 0) return "Gujarati";
    if (hiCount > 0) return "Hindi";
    return "English";
  }

  function stopSpeaking() {
    speechRequestRef.current?.abort();
    speechRequestRef.current = null;

    if (speechAudioRef.current) {
      speechAudioRef.current.pause();
      speechAudioRef.current.currentTime = 0;
      speechAudioRef.current = null;
    }

    if (speechAudioUrlRef.current) {
      URL.revokeObjectURL(speechAudioUrlRef.current);
      speechAudioUrlRef.current = null;
    }

    setSpeaking(false);
    setActiveSpeechId(null);
  }

  async function speakMessage(text: string, speechId: string) {
    const cleanText = text.trim();
    if (!cleanText) return;

    // Clicking the currently playing response toggles playback off.
    if (activeSpeechId === speechId && speaking) {
      stopSpeaking();
      return;
    }

    // Only one response can play at a time. Cancel any previous request/audio.
    stopSpeaking();

    const controller = new AbortController();
    speechRequestRef.current = controller;
    setActiveSpeechId(speechId);
    setSpeaking(true);
    setError("");

    try {
      const language = detectSpeechLanguage(cleanText);

      const response = await apiFetch(`${API}/voice/speak`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          text: cleanText,
          language,
        }),
        signal: controller.signal,
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Speech generation failed.");
      }

      const audioBlob = await response.blob();

      if (!audioBlob.size) {
        throw new Error("The speech service returned an empty audio file.");
      }

      // Ignore a response if the user has already started another request.
      if (controller.signal.aborted || speechRequestRef.current !== controller) {
        return;
      }

      const audioUrl = URL.createObjectURL(audioBlob);
      speechAudioUrlRef.current = audioUrl;

      const audio = new Audio(audioUrl);
      speechAudioRef.current = audio;
      audio.preload = "auto";

      audio.onended = () => {
        if (speechAudioRef.current !== audio) return;
        speechAudioRef.current = null;
        setSpeaking(false);
        setActiveSpeechId(null);

        if (speechAudioUrlRef.current === audioUrl) {
          URL.revokeObjectURL(audioUrl);
          speechAudioUrlRef.current = null;
        }
      };

      audio.onerror = () => {
        if (speechAudioRef.current !== audio) return;
        speechAudioRef.current = null;
        setSpeaking(false);
        setActiveSpeechId(null);

        if (speechAudioUrlRef.current === audioUrl) {
          URL.revokeObjectURL(audioUrl);
          speechAudioUrlRef.current = null;
        }

        setError("Unable to play generated speech audio.");
      };

      await audio.play();
    } catch (err) {
      if (controller.signal.aborted) return;

      console.error("TEXT TO SPEECH ERROR:", err);
      setSpeaking(false);
      setActiveSpeechId(null);

      if (speechRequestRef.current === controller) {
        speechRequestRef.current = null;
      }

      setError(
        err instanceof Error ? err.message : "Speech generation failed."
      );
    } finally {
      if (speechRequestRef.current === controller) {
        speechRequestRef.current = null;
      }
    }
  }

  // =====================================
  // SEND MESSAGE
  // =====================================

  async function sendMessage(text = message) {
    const userMessage = text.trim();

    if (!userMessage || busy) return;

    if (imageGenMode) {
      await generateImage();
      return;
    }

    stopListening(true);
    stopSpeaking();

    const finalMessage = thinkMode
      ? `Think carefully and provide a detailed, well-structured answer to this question: ${userMessage}`
      : userMessage;

    setMessages((prev) => [
      ...prev,
      { role: "user", content: userMessage },
      { role: "assistant", content: "" },
    ]);

    setMessage("");
    setLoading(true);
    setError("");

    try {
      // DEEP RESEARCH MODE
      if (deepResearchMode) {
        const response = await apiFetch(`${API}/deep-research/`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            question: userMessage,
            depth: "advanced",
            chat_id: activeChatId,
          }),
        });

        const data = await response.json().catch(() => ({}));

        if (!response.ok) {
          throw new Error(data.detail || "Deep Research failed.");
        }

        if (data.chat_id) {
          setActiveChatId(data.chat_id);
        }

        setMessages((prev) => {
          const updated = [...prev];
          updated[updated.length - 1] = {
            role: "assistant",
            content: data.answer || "No research report generated.",
            sources: Array.isArray(data.sources) ? data.sources : [],
          };
          return updated;
        });

        setLoading(false);

        void loadChats().catch((historyError) => {
          console.error("CHAT HISTORY REFRESH ERROR:", historyError);
        });

        return;
      }

      // WEB SEARCH MODE
      if (webSearchMode) {
        const response = await apiFetch(`${API}/web-search/`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            question: userMessage,
            chat_id: activeChatId,
          }),
        });

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.detail || "Web Search failed.");
        }

        if (data.chat_id) {
          setActiveChatId(data.chat_id);
        }

        setMessages((prev) => {
          const updated = [...prev];

          updated[updated.length - 1] = {
            role: "assistant",
            content: data.answer || "No answer found.",
            sources: data.sources || [],
          };

          return updated;
        });

        await loadChats();
        return;
      }

      // NORMAL GEMINI CHAT
      const response = await apiFetch(`${API}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: finalMessage,
          chat_id: activeChatId,
        }),
      });

      if (!response.ok) {
        const data = await response.json().catch(() => ({}));

        throw new Error(data.detail || "AI request failed");
      }

      if (!response.body) {
        throw new Error("Streaming is unavailable");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      let buffer = "";
      let streamFinished = false;

      async function processEvent(event: string) {
        const dataLine = event
          .split("\n")
          .find((line) => line.startsWith("data:"));

        if (!dataLine) return;

        const data = dataLine.slice(5).trim();

        if (data === "[DONE]") {
          streamFinished = true;
          return;
        }

        const parsed = JSON.parse(data);

        if (parsed.chat_id) {
          setActiveChatId(parsed.chat_id);
        }

        if (parsed.text) {
          setMessages((prev) => {
            const updated = [...prev];
            const lastIndex = updated.length - 1;

            updated[lastIndex] = {
              ...updated[lastIndex],
              content:
                updated[lastIndex].content + parsed.text,
            };

            return updated;
          });
        }

        if (parsed.error) {
          throw new Error(parsed.error);
        }
      }

      while (!streamFinished) {
        const { value, done } = await reader.read();

        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        const events = buffer.split("\n\n");

        buffer = events.pop() || "";

        for (const event of events) {
          await processEvent(event);

          if (streamFinished) break;
        }
      }

      if (!streamFinished && buffer.trim()) {
        await processEvent(buffer);
      }

      if (!streamFinished) {
        throw new Error("AI stream ended unexpectedly");
      }

      await loadChats();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not connect to NEXORA AI"
      );

      setMessages((prev) => {
        const updated = [...prev];

        if (
          updated.length &&
          updated[updated.length - 1].content === ""
        ) {
          updated.pop();
        }

        return updated;
      });
    } finally {
      setLoading(false);
    }
  }

  // =====================================
  // LAST RESPONSE
  // =====================================

  function getLastResponse() {
    return [...messages].reverse().find(
      (item) =>
        item.role === "assistant" && item.content.trim()
    );
  }

  // =====================================
  // DOWNLOAD GENERATED IMAGE
  // =====================================

  function downloadGeneratedImage() {
    if (!generatedImage) return;

    const link = document.createElement("a");

    link.href = `data:${generatedImageType};base64,${generatedImage}`;
    link.download = "nexora-ai-generated-image";

    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  }

  // =====================================
  // UI
  // =====================================

  if (authLoading) {
    return (
      <main className="flex h-dvh items-center justify-center bg-[var(--background)] text-[var(--foreground)]">
        <div className="text-center">
          <div className="mx-auto mb-4 h-10 w-10 animate-spin rounded-full border-2 border-blue-500/30 border-t-blue-400" />
          <p className="text-sm text-[var(--muted)]">Loading your NEXORA workspace...</p>
        </div>
      </main>
    );
  }

  if (!authUser) return null;

  return (
    <main className="flex h-dvh overflow-hidden bg-[var(--background)] text-[var(--foreground)]">

      {/* SIDEBAR */}
      <aside
        className={`hidden shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface)] p-3 transition-[width] duration-300 ease-in-out md:flex ${sidebarCollapsed ? "w-[76px]" : "w-72 p-5"}`}
      >
        <div className={`flex items-center ${sidebarCollapsed ? "justify-center" : "justify-between"}`}>
          {!sidebarCollapsed && (
            <div className="min-w-0">
              <h1 className="text-2xl font-bold tracking-widest">NEXORA<span className="text-blue-500">.</span></h1>
              <p className="mt-1 text-xs text-[var(--muted)]">Your Intelligent AI Assistant</p>
            </div>
          )}
          <button
            type="button"
            onClick={() => setSidebarCollapsed((value) => !value)}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--border)] text-lg text-[var(--muted)] transition hover:bg-[var(--surface-secondary)] hover:text-[var(--foreground)]"
          >
            {sidebarCollapsed ? "☰" : "◧"}
          </button>
        </div>

        <button onClick={newChat} disabled={busy} title="New Chat" className={`mt-8 flex items-center rounded-xl border border-[var(--border)] bg-[var(--surface-secondary)] transition hover:bg-[var(--surface-secondary)] disabled:opacity-40 ${sidebarCollapsed ? "h-11 justify-center px-0 text-xl" : "gap-3 p-4 text-left"}`}>
          <span>＋</span>{!sidebarCollapsed && <span>New Chat</span>}
        </button>

        <button type="button" onClick={() => void openGmail()} title="Gmail Inbox" className={`mt-3 flex w-full items-center rounded-xl border border-red-500/20 bg-red-500/10 transition hover:bg-red-500/15 ${sidebarCollapsed ? "h-11 justify-center px-0" : "justify-between p-4 text-sm"}`}>
          <span className={sidebarCollapsed ? "text-xl" : ""}>{sidebarCollapsed ? "✉" : "📧 Gmail Inbox"}</span>
          <span className={`h-2.5 w-2.5 rounded-full ${gmailConnected ? "bg-green-400" : "bg-gray-500"} ${sidebarCollapsed ? "hidden" : ""}`} />
        </button>

        {isBillingAdmin && (
          <button type="button" onClick={() => void openBilling()} title="Admin Payment Verification" className={`mt-3 flex w-full items-center rounded-xl border border-purple-500/30 bg-purple-500/10 text-purple-200 transition hover:bg-purple-500/20 ${sidebarCollapsed ? "h-11 justify-center px-0 text-xl" : "justify-between p-4 text-left text-sm"}`}>
            <span>{sidebarCollapsed ? "🛡️" : "🛡️ Admin Payment Verification"}</span>
            {!sidebarCollapsed && <span className="h-2.5 w-2.5 rounded-full bg-purple-400" />}
          </button>
        )}

        <div className={`mt-8 flex items-center ${sidebarCollapsed ? "justify-center" : "justify-between"}`}>
          {!sidebarCollapsed && <p className="text-xs font-semibold uppercase tracking-widest text-[var(--muted)]">Recent Chats</p>}
          <button onClick={() => void loadChats()} title="Refresh chats" aria-label="Refresh chats" className="text-[var(--muted)] hover:text-[var(--foreground)]">↻</button>
        </div>

        <div className="mt-4 flex-1 space-y-2 overflow-y-auto">
          {chats.map((chat) => (
            <div key={chat.id} onClick={() => openChat(chat.id)} title={chat.title} className={`group flex cursor-pointer items-center justify-between gap-2 rounded-xl px-3 py-3 text-sm ${activeChatId === chat.id ? "bg-blue-600/20 text-blue-400" : "text-[var(--muted)] hover:bg-[var(--surface-secondary)]"}`}>
              <span className="min-w-0 flex-1 truncate">{sidebarCollapsed ? "💬" : `💬 ${chat.title}`}</span>
              {!sidebarCollapsed && <button onClick={(e) => deleteChat(chat.id, e)} title="Delete chat" className="text-[var(--muted)] opacity-0 hover:text-red-400 group-hover:opacity-100">🗑</button>}
            </div>
          ))}
        </div>

        <div className="border-t border-[var(--border)] pt-5">
          {!sidebarCollapsed && (
            <div className="mb-3 min-w-0">
              <p className="text-xs font-semibold text-[var(--foreground)]">Signed in</p>
              <p className="mt-1 truncate text-sm text-blue-300">{authUser.name || authUser.email}</p>
              <p className="truncate text-xs text-[var(--muted)]">{authUser.email}</p>
            </div>
          )}
          <button type="button" onClick={logout} title="Log out" className={`flex w-full items-center justify-center gap-2 rounded-xl border border-red-500/25 py-3 text-sm font-medium text-red-400 transition hover:bg-red-500/10 ${sidebarCollapsed ? "px-0" : "px-4"}`}>
            <span>↪</span>{!sidebarCollapsed && <span>Log out</span>}
          </button>
          {!sidebarCollapsed && <p className="mt-3 text-xs text-[var(--muted)]">NEXORA AI v2.5.0</p>}
        </div>
      </aside>

      {/* MAIN SECTION */}

      <section className="flex min-w-0 flex-1 flex-col">

        {/* HEADER */}

        <header className="flex min-h-16 shrink-0 flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface)]/80 px-4 py-3 backdrop-blur-xl sm:px-5">

          <span className="text-sm text-[var(--muted)]">
            NEXORA AI / Assistant
          </span>

          <div className="flex items-center gap-2">
            <span className={`rounded-full border px-3 py-2 text-xs ${gmailConnected ? "border-green-500/20 text-green-400" : "border-[var(--border)] text-[var(--muted)]"}`}>
              ● Gmail {gmailConnected ? "Connected" : "Not connected"}
            </span>
            <span className={`rounded-full border px-3 py-2 text-xs ${githubConnected ? "border-green-500/20 text-green-400" : "border-[var(--border)] text-[var(--muted)]"}`}>
              ● GitHub {githubConnected ? "Connected" : "Not connected"}
            </span>
            <span className="hidden max-w-40 truncate rounded-full border border-[var(--border)] px-3 py-2 text-xs text-[var(--foreground)] sm:inline">
              {authUser.name || authUser.email}
            </span>
            <span className="hidden rounded-full border border-[var(--border)] px-4 py-2 text-xs text-blue-400 sm:inline-flex">
              ● AI Online
            </span>
            <button
              type="button"
              onClick={() => void openBilling()}
              className="rounded-full border border-purple-500/30 bg-purple-500/10 px-3 py-2 text-xs font-semibold text-purple-300 transition hover:bg-purple-500/20"
            >
              ✦ {billingLoading ? "Credits..." : `${billingStatus?.free_image_available ? "1 Free" : `${billingStatus?.paid_credits ?? 0} Credits`} · ₹2/image`}
            </button>
          </div>

        </header>

        {/* MESSAGES */}

        <div className="flex-1 overflow-y-auto bg-[var(--background)] px-4 py-8">

          {historyLoading ? (

            <div className="flex h-full items-center justify-center text-blue-400">
              Loading conversation...
            </div>

          ) : messages.length === 0 &&
            !pdfAnswer &&
            !imageAnswer &&
            !generatedImage ? (

            <div className="flex min-h-full flex-col items-center justify-center">

              <div className="mb-8 flex h-20 w-20 items-center justify-center rounded-3xl border border-blue-500/30 bg-blue-500/10 text-4xl">
                ✦
              </div>

              <h2 className="text-center text-4xl font-semibold">
                Hello, I'm{" "}
                <span className="text-blue-400">NEXORA</span>
              </h2>

              <p className="mt-4 text-center text-[var(--muted)]">
                Your intelligent AI companion. What can I help you with today?
              </p>

              <div className="mt-12 grid w-full max-w-2xl grid-cols-1 gap-3 sm:grid-cols-2">

                {[
                  "Explain complex topics",
                  "Research something new",
                  "Help me write code",
                  "Generate creative ideas",
                ].map((item) => (
                  <button
                    key={item}
                    onClick={() => sendMessage(item)}
                    className="rounded-2xl border border-[var(--border)] bg-[var(--surface-secondary)] p-5 text-left text-sm text-[var(--foreground)] hover:border-blue-500/50"
                  >
                    ✦ {item}
                  </button>
                ))}

              </div>

            </div>

          ) : (

            <div className="mx-auto max-w-3xl space-y-6">

              {/* CHAT MESSAGES */}

              {messages.map((msg, index) => (

                <div
                  key={index}
                  className={`flex ${
                    msg.role === "user"
                      ? "justify-end"
                      : "justify-start"
                  }`}
                >

                  <div
                    className={`max-w-[95%] rounded-2xl px-5 py-4 text-sm leading-7 ${
                      msg.role === "user"
                        ? "bg-blue-600 text-[var(--foreground)]"
                        : "border border-[var(--border)] bg-[var(--surface)] text-[var(--foreground)]"
                    }`}
                  >

                    {msg.role === "user" ? (

                      <div className="whitespace-pre-wrap break-words">
                        {msg.content}
                      </div>

                    ) : (

                      <div className="overflow-x-auto break-words">

                        {msg.content ? (

                          <ReactMarkdown
                            remarkPlugins={[remarkGfm]}
                            components={markdownComponents}
                          >
                            {msg.content}
                          </ReactMarkdown>

                        ) : (

                          loading && (
                            <span>
                              {webSearchMode
                                ? "🌐 Searching the internet..."
                                : deepResearchMode
                                  ? "⌕ NEXORA is researching..."
                                  : "✦ NEXORA is thinking..."}
                            </span>
                          )

                        )}

                      </div>

                    )}

                    {/* WEB SEARCH SOURCES */}

                    {msg.role === "assistant" &&
                      msg.sources &&
                      msg.sources.length > 0 && (

                        <div className="mt-5 border-t border-[var(--border)] pt-4">

                          <h3 className="mb-3 text-sm font-semibold text-blue-400">
                            🌐 Web Sources
                          </h3>

                          <div className="space-y-3">

                            {msg.sources.map((source, sourceIndex) => (

                              <a
                                key={sourceIndex}
                                href={source.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="block rounded-xl border border-[var(--border)] bg-[var(--surface-secondary)] p-3 transition hover:border-blue-500/50 hover:bg-blue-500/5"
                              >

                                <p className="font-semibold text-blue-300">
                                  {sourceIndex + 1}. {source.title}
                                </p>

                                <p className="mt-1 break-all text-xs text-green-400">
                                  {source.url}
                                </p>

                                {source.content && (
                                  <p className="mt-2 line-clamp-3 text-xs leading-5 text-[var(--muted)]">
                                    {source.content}
                                  </p>
                                )}

                              </a>

                            ))}

                          </div>

                        </div>

                      )}

                    {/* LISTEN BUTTON */}

                    {msg.role === "assistant" && msg.content && (

                      <div className="mt-3 flex gap-2 border-t border-[var(--border)] pt-3">

                        {activeSpeechId === `message-${index}` && speaking ? (
                          <button onClick={stopSpeaking} className="rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-400">
                            ⏹ Stop
                          </button>
                        ) : (
                          <button onClick={() => speakMessage(msg.content, `message-${index}`)} className="rounded-lg bg-blue-500/10 px-3 py-2 text-xs text-blue-400">
                            🔊 Listen
                          </button>
                        )}

                      </div>

                    )}

                  </div>

                </div>

              ))}

              {/* GENERATED IMAGE */}

              {generatedImage && (

                <div className="rounded-2xl border border-purple-500/30 bg-[var(--surface)] p-5">

                  <div className="mb-4 flex flex-wrap items-center justify-between gap-3">

                    <div>
                      <h3 className="text-lg font-semibold text-purple-400">
                        🎨 NEXORA AI Image Generator
                      </h3>

                      <p className="mt-1 text-xs text-[var(--muted)]">
                        Generated with Cloudflare AI
                      </p>
                    </div>

                    <button
                      onClick={() => {
                        setGeneratedImage("");
                        setGeneratedPrompt("");
                      }}
                      className="rounded-lg bg-[var(--surface-secondary)] px-3 py-2 text-xs text-[var(--foreground)] hover:bg-[var(--surface-secondary)]"
                    >
                      ✕ Clear
                    </button>

                  </div>

                  <p className="mb-4 text-sm text-[var(--muted)]">
                    {generatedPrompt}
                  </p>

                  <img
                    src={`data:${generatedImageType};base64,${generatedImage}`}
                    alt="NEXORA AI Generated Image"
                    className="mx-auto max-h-[550px] w-full rounded-xl border border-[var(--border)] object-contain"
                  />

                  <button
                    onClick={downloadGeneratedImage}
                    className="mt-4 w-full rounded-xl bg-purple-600 px-4 py-3 text-sm font-semibold text-[var(--foreground)] transition hover:bg-purple-500"
                  >
                    ⬇ Download Image
                  </button>

                </div>

              )}

              {/* PDF RESULT */}

              {pdfAnswer && (

                <div className="rounded-2xl border border-blue-500/30 bg-[var(--surface)] p-5">

                  <div className="mb-4 flex flex-wrap items-center justify-between gap-3">

                    <div>
                      <h3 className="text-lg font-semibold text-blue-400">
                        📄 PDF Analysis Result
                      </h3>

                      <p className="mt-1 text-xs text-[var(--muted)]">
                        {pdfFileName} • {pdfPages} Pages
                      </p>
                    </div>

                    <button
                      onClick={() => {
                        clearPDF();
                        setPdfFile(null);
                      }}
                      className="rounded-lg bg-[var(--surface-secondary)] px-3 py-2 text-xs text-[var(--foreground)] hover:bg-[var(--surface-secondary)]"
                    >
                      ✕ Clear
                    </button>

                  </div>

                  <div className="overflow-x-auto">

                    <ReactMarkdown
                      remarkPlugins={[remarkGfm]}
                      components={markdownComponents}
                    >
                      {pdfAnswer}
                    </ReactMarkdown>

                  </div>

                  <button
                    onClick={() => speakMessage(pdfAnswer, "pdf-analysis")}
                    className="mt-4 rounded-lg bg-blue-500/10 px-3 py-2 text-xs text-blue-400"
                  >
                    🔊 Listen to Analysis
                  </button>

                </div>

              )}

              {/* IMAGE ANALYSIS RESULT */}

              {imageAnswer && (

                <div className="rounded-2xl border border-purple-500/30 bg-[var(--surface)] p-5">

                  <div className="mb-4 flex flex-wrap items-center justify-between gap-3">

                    <div>
                      <h3 className="text-lg font-semibold text-purple-400">
                        🖼️ Image Analysis Result
                      </h3>

                      <p className="mt-1 text-xs text-[var(--muted)]">
                        {imageFileName}
                      </p>
                    </div>

                    <button
                      onClick={() => {
                        clearImage();
                        setImageFile(null);
                      }}
                      className="rounded-lg bg-[var(--surface-secondary)] px-3 py-2 text-xs text-[var(--foreground)] hover:bg-[var(--surface-secondary)]"
                    >
                      ✕ Clear
                    </button>

                  </div>

                  <div className="overflow-x-auto">

                    <ReactMarkdown
                      remarkPlugins={[remarkGfm]}
                      components={markdownComponents}
                    >
                      {imageAnswer}
                    </ReactMarkdown>

                  </div>

                  <button
                    onClick={() => speakMessage(imageAnswer, "image-analysis")}
                    className="mt-4 rounded-lg bg-purple-500/10 px-3 py-2 text-xs text-purple-400"
                  >
                    🔊 Listen to Analysis
                  </button>

                </div>

              )}

              <div ref={bottomRef} />

            </div>

          )}

        </div>

        {/* INPUT AREA */}

        <div className="mx-auto mb-5 w-full max-w-4xl px-4">

          {/* IMAGE GENERATION LOADING */}

          {imageGenLoading && (

            <div className="mb-3 rounded-xl border border-purple-500/20 bg-purple-500/10 p-4 text-center text-sm text-purple-300">

              <div className="mb-2 text-2xl animate-pulse">
                🎨
              </div>

              NEXORA is creating your image... Please wait.

            </div>

          )}

          {/* IMAGE GENERATION ERROR */}

          {imageGenError && (

            <p className="mb-3 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-center text-xs text-red-400">
              {imageGenError}
            </p>

          )}

          {/* SELECTED PDF */}

          {pdfFile && (

            <div className="mb-3 flex items-center justify-between rounded-xl border border-blue-500/20 bg-blue-500/10 p-3">

              <span className="min-w-0 truncate text-xs text-blue-300">
                📄 {pdfFile.name}
              </span>

              <button
                onClick={() => {
                  setPdfFile(null);
                  clearPDF();

                  if (pdfInputRef.current) {
                    pdfInputRef.current.value = "";
                  }
                }}
                disabled={pdfLoading}
                className="ml-3 text-red-400"
              >
                ✕
              </button>

            </div>

          )}

          {/* SELECTED IMAGE */}

          {imageFile && (

            <div className="mb-3 flex items-center gap-3 rounded-xl border border-purple-500/20 bg-purple-500/10 p-3">

              <img
                src={URL.createObjectURL(imageFile)}
                alt="Selected image preview"
                className="h-16 w-16 rounded-lg border border-[var(--border)] object-cover"
              />

              <div className="min-w-0 flex-1">

                <p className="truncate text-xs font-semibold text-purple-300">
                  {imageFile.name}
                </p>

                <p className="mt-1 text-xs text-[var(--muted)]">
                  {(imageFile.size / (1024 * 1024)).toFixed(2)} MB
                </p>

              </div>

              <button
                onClick={() => {
                  setImageFile(null);
                  clearImage();

                  if (imageInputRef.current) {
                    imageInputRef.current.value = "";
                  }
                }}
                disabled={imageLoading}
                className="ml-2 text-red-400"
              >
                ✕
              </button>

            </div>

          )}

          {/* HIDDEN FILE INPUTS */}

          <input
            ref={referenceImageInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            multiple
            className="hidden"
            onChange={(e) => handleReferenceImagesSelect(e.target.files)}
          />

          <input
            ref={attachInputRef}
            type="file"
            accept=".pdf,application/pdf,image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0] || null;
              if (!file) return;

              if (file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf")) {
                handlePDFSelect(file);
                if (file.size <= 15 * 1024 * 1024) void saveToLibrary(file);
              } else {
                handleImageSelect(file);
                if (file.size <= 10 * 1024 * 1024) void saveToLibrary(file);
              }

              e.currentTarget.value = "";
            }}
          />

          <input
            ref={pdfInputRef}
            type="file"
            accept=".pdf,application/pdf"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0] || null;
              handlePDFSelect(file);
              if (file && file.size <= 15 * 1024 * 1024) void saveToLibrary(file);
              e.currentTarget.value = "";
            }}
          />

          <input
            ref={imageInputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0] || null;
              handleImageSelect(file);
              if (file && file.size <= 10 * 1024 * 1024) void saveToLibrary(file);
              e.currentTarget.value = "";
            }}
          />

          {/* PDF ASSISTANT */}

          {pdfFile && (

            <div className="mb-3 rounded-2xl border border-blue-500/20 bg-[var(--surface)] p-3">

              <p className="mb-2 text-xs font-semibold text-blue-400">
                PDF ASSISTANT
              </p>

              <input
                value={pdfQuestion}
                onChange={(e) => setPdfQuestion(e.target.value)}
                placeholder="Ask something about your PDF..."
                disabled={pdfLoading}
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-4 py-3 text-sm outline-none focus:border-blue-500"
              />

              <button
                onClick={analyzePDF}
                disabled={pdfLoading || !pdfQuestion.trim()}
                className="mt-3 w-full rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold hover:bg-blue-500 disabled:opacity-40"
              >
                {pdfLoading ? "✦ Analyzing PDF..." : "✦ Analyze PDF"}
              </button>

            </div>

          )}

          {/* IMAGE ASSISTANT */}

          {imageFile && (

            <div className="mb-3 rounded-2xl border border-purple-500/20 bg-[var(--surface)] p-3">

              <p className="mb-2 text-xs font-semibold text-purple-400">
                IMAGE ASSISTANT
              </p>

              <input
                value={imageQuestion}
                onChange={(e) => setImageQuestion(e.target.value)}
                placeholder="Ask something about your image..."
                disabled={imageLoading}
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-4 py-3 text-sm outline-none focus:border-purple-500"
              />

              <button
                onClick={analyzeImage}
                disabled={imageLoading || !imageQuestion.trim()}
                className="mt-3 w-full rounded-xl bg-purple-600 px-4 py-3 text-sm font-semibold hover:bg-purple-500 disabled:opacity-40"
              >
                {imageLoading ? "✦ Analyzing Image..." : "✦ Analyze Image"}
              </button>

            </div>

          )}

          {/* PDF ERROR */}

          {pdfError && (

            <p className="mb-3 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-center text-xs text-red-400">
              {pdfError}
            </p>

          )}

          {/* IMAGE ANALYSIS ERROR */}

          {imageError && (

            <p className="mb-3 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-center text-xs text-red-400">
              {imageError}
            </p>

          )}

          {/* CHAT COMPOSER */}

          <div className="relative rounded-[28px] border border-[var(--border)] bg-[var(--surface)] p-3 shadow-2xl transition focus-within:border-[var(--border)]">

            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  if (imageGenMode) {
                    generateImage();
                  } else {
                    sendMessage();
                  }
                }
              }}
              placeholder={
                imageGenMode
                  ? "🎨 Describe the image you want to create..."
                  : isListening
                    ? "Listening... Speak now"
                    : webSearchMode
                      ? "Search the internet with NEXORA..."
                      : "Message NEXORA AI..."
              }
              rows={1}
              disabled={busy}
              className="max-h-40 min-h-[45px] w-full resize-y bg-transparent px-2 py-2 text-base text-[var(--foreground)] outline-none placeholder:text-[var(--muted)]"
            />

            {/* IMAGE GENERATOR MODE + REFERENCE IMAGES */}

            {imageGenMode && (
              <div className="mb-3 rounded-2xl border border-purple-500/20 bg-purple-500/10 p-3">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="text-xs font-bold text-purple-300">
                      🎨 IMAGE GENERATION MODE
                    </p>
                    <p className="mt-1 text-xs text-[var(--muted)]">
                      Describe an image or add up to 4 reference images.
                    </p>
                    <p className="mt-1 text-[11px] text-purple-200">
                      {billingStatus?.free_image_available ? "Your first image is free." : `₹${billingStatus?.image_price ?? 2} per image · ${billingStatus?.paid_credits ?? 0} paid credits available.`}
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      setImageGenMode(false);
                      clearReferenceImages();
                    }}
                    className="shrink-0 text-xs text-[var(--muted)] hover:text-red-400"
                  >
                    Turn Off ✕
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => referenceImageInputRef.current?.click()}
                  disabled={imageGenLoading || referenceImages.length >= 4}
                  className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-dashed border-purple-400/40 bg-purple-500/10 px-4 py-3 text-sm font-medium text-purple-300 transition hover:bg-purple-500/20 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  📎 Add Reference Images
                  <span className="text-xs text-[var(--muted)]">
                    ({referenceImages.length}/4)
                  </span>
                </button>

                {referenceImages.length > 0 && (
                  <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                    {referenceImages.map((file, index) => (
                      <div key={`${file.name}-${file.size}-${index}`} className="relative min-w-0">
                        <img
                          src={referenceImagePreviews[index]}
                          alt={`Reference image ${index + 1}`}
                          className="h-24 w-full rounded-xl border border-purple-500/30 object-cover"
                        />
                        <button
                          type="button"
                          onClick={() => removeReferenceImage(index)}
                          disabled={imageGenLoading}
                          aria-label={`Remove ${file.name}`}
                          className="absolute -right-2 -top-2 flex h-6 w-6 items-center justify-center rounded-full bg-red-600 text-xs text-white shadow-lg disabled:opacity-40"
                        >
                          ✕
                        </button>
                        <p className="mt-1 truncate text-center text-[10px] text-[var(--muted)]">
                          {file.name}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* INPUT BUTTONS */}

            <div className="mt-2 flex flex-wrap items-center justify-between gap-2">

              <div className="flex flex-wrap items-center gap-2">

                {/* ATTACH BUTTON */}

                <button
                  type="button"
                  onClick={() => setShowAttachMenu(!showAttachMenu)}
                  className="flex h-10 w-10 items-center justify-center rounded-full border border-[var(--border)] text-2xl text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)]"
                >
                  +
                </button>

                {/* THINK MODE */}

                <button
                  type="button"
                  onClick={() => {
                    setThinkMode(!thinkMode);
                    setWebSearchMode(false);
                    setImageGenMode(false);
                    setShowAttachMenu(false);
                  }}
                  className={`flex items-center gap-2 rounded-full border px-4 py-2 text-sm transition ${
                    thinkMode
                      ? "border-blue-500 bg-blue-500/20 text-blue-400"
                      : "border-[var(--border)] text-[var(--muted)] hover:bg-[var(--surface-secondary)]"
                  }`}
                >
                  ✧ Think
                  {thinkMode && <span>✓</span>}
                </button>

              </div>

              {/* VOICE AND SEND */}

              <div className="flex items-center gap-2">

                <select
                  value={voiceLanguage}
                  onChange={(e) => setVoiceLanguage(e.target.value)}
                  disabled={isListening}
                  className="hidden rounded-full border border-[var(--border)] bg-[var(--surface)] px-2 py-2 text-xs text-[var(--muted)] outline-none sm:block"
                >
                  <option value="gu-IN">Gujarati</option>
                  <option value="en-IN">English</option>
                  <option value="hi-IN">Hindi</option>
                </select>

                {/* MICROPHONE */}

                <button
                  type="button"
                  onClick={
                    isListening
                      ? () => stopListening()
                      : startListening
                  }
                  disabled={busy}
                  className={`flex h-10 w-10 items-center justify-center rounded-full transition ${
                    isListening
                      ? "animate-pulse bg-red-600 text-[var(--foreground)]"
                      : "text-[var(--foreground)] hover:bg-[var(--surface-secondary)]"
                  }`}
                >
                  🎙️
                </button>

                {/* SEND / GENERATE BUTTON */}

                <button
                  type="button"
                  onClick={() => {
                    if (imageGenMode && message.trim()) {
                      generateImage();
                      return;
                    }

                    if (message.trim()) {
                      sendMessage();
                      return;
                    }

                    const lastResponse = getLastResponse();

                    if (lastResponse) {
                      speakMessage(lastResponse.content, "last-response");
                    } else {
                      setError("Ask NEXORA AI something first.");
                    }
                  }}
                  disabled={
                    busy ||
                    (!message.trim() && !getLastResponse())
                  }
                  className={`flex h-11 w-11 items-center justify-center rounded-full text-xl text-[var(--foreground)] shadow-lg transition disabled:opacity-40 ${
                    imageGenMode
                      ? "bg-purple-600 hover:bg-purple-500"
                      : "bg-blue-600 hover:bg-blue-500"
                  }`}
                >
                  {imageGenLoading
                    ? "..."
                    : imageGenMode
                      ? "🎨"
                      : message.trim()
                        ? "↑"
                        : "〽"}
                </button>

              </div>

            </div>

            {/* CHATGPT-STYLE ATTACH MENU */}

            {showAttachMenu && (
              <>
                <button
                  type="button"
                  aria-label="Close attachment menu"
                  className="fixed inset-0 z-40 cursor-default"
                  onClick={() => setShowAttachMenu(false)}
                />

                <div
                  className="absolute bottom-16 left-3 z-50 max-h-[min(470px,80vh)] w-[min(480px,calc(100vw-56px))] overflow-y-auto rounded-[24px] border border-white/10 bg-[#18181b] p-2 shadow-2xl shadow-black/70"
                  style={{
                    backgroundColor: "#18181b",
                    opacity: 1,
                    backdropFilter: "none",
                    WebkitBackdropFilter: "none",
                  }}
                >

                  <button
                    type="button"
                    onClick={() => {
                      attachInputRef.current?.click();
                      setShowAttachMenu(false);
                    }}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-[var(--foreground)]">📎</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Add photos &amp; files</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">Upload from computer</span>
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={openLibrary}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-[var(--foreground)]">📁</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Add from library</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">Browse and search your files</span>
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setImageGenMode(true);
                      setWebSearchMode(false);
                      setDeepResearchMode(false);
                      setThinkMode(false);
                      setImageGenError("");
                      setShowAttachMenu(false);
                    }}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-sky-300">▧</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Create image</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">Visualize anything</span>
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setWebSearchMode(true);
                      setDeepResearchMode(false);
                      setThinkMode(false);
                      setImageGenMode(false);
                      setShowAttachMenu(false);
                    }}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-cyan-400">◎</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Web search</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">Find real-time news and info</span>
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setDeepResearchMode(true);
                      setWebSearchMode(false);
                      setThinkMode(false);
                      setImageGenMode(false);
                      setShowAttachMenu(false);
                    }}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-[var(--foreground)]">⌕</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Deep research</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">Get a detailed report</span>
                    </span>
                  </button>

                  {/* SKETCH OPTION */}

                  <button
                    type="button"
                    onClick={() => {
                      setShowAttachMenu(false);
                      setShowSketch(true);
                    }}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-teal-400">〰</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Sketch</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">Draw and attach an image</span>
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setThinkMode(true);
                      setWebSearchMode(false);
                      setDeepResearchMode(false);
                      setImageGenMode(false);
                      setShowAttachMenu(false);
                    }}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-[var(--foreground)]">◉</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Thinking</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">For detailed answers</span>
                    </span>
                  </button>

                  <div className="my-1 border-t border-[var(--border)]" />

                  <button
                    type="button"
                    onClick={openDocumentation}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-violet-300">▤</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Documentation Generator</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">Create project docs, guides and reports</span>
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setShowAttachMenu(false)}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-[var(--foreground)]">▣</span>
                    <span className="min-w-0 flex-1 text-sm font-medium text-[var(--foreground)]">OpenAI Platform</span>
                    <span className="text-xs text-[var(--muted)]">↗</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setShowAttachMenu(false);
                      if (gmailConnected) {
                        void openGmail();
                      } else {
                        void connectGmail();
                      }
                    }}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-red-300">✉</span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-medium text-[var(--foreground)]">Gmail</span>
                      <span className="mt-0.5 block text-xs text-[var(--muted)]">
                        {gmailConnected ? "Open your Gmail inbox" : "Connect your Google account"}
                      </span>
                    </span>
                    <span className={`text-xs ${gmailConnected ? "text-green-400" : "text-[var(--muted)]"}`}>
                      {gmailConnected ? "Connected" : "Connect"}
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      if (githubConnected) void openGithub();
                      else {
                        setShowAttachMenu(false);
                        void connectGithub();
                      }
                    }}
                    className="flex w-full items-center gap-4 rounded-xl px-3 py-3 text-left transition hover:bg-[var(--surface-secondary)]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center text-xl text-[var(--foreground)]">◉</span>
                    <span className="min-w-0 flex-1 text-sm font-medium text-[var(--foreground)]">GitHub</span>
                    <span className={`text-xs ${githubConnected ? "text-green-400" : "text-[var(--muted)]"}`}>
                      {githubConnected ? "Connected" : "Connect"}
                    </span>
                  </button>

                </div>
              </>
            )}

          </div>

          {/* FOOTER */}

          <p className="mt-3 text-center text-[11px] text-[var(--muted)]">

            {isListening
              ? "🎙️ NEXORA is listening..."
              : imageGenMode
                ? "🎨 AI Image Generation Mode Enabled"
                : deepResearchMode
                  ? "⌕ Deep Research Mode Enabled"
                  : webSearchMode
                    ? "🌐 Live Web Search Enabled"
                    : thinkMode
                      ? "✧ Deep Thinking Mode Enabled"
                      : "NEXORA AI can make mistakes. Verify important information."}

          </p>

          {error && (

            <p className="mt-3 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-center text-xs text-red-400">
              {error}
            </p>

          )}

        </div>

      </section>

      {/* =====================================
          SKETCH MODAL
      ===================================== */}

      {showSketch && (

        <div className="fixed inset-0 z-[120] flex items-center justify-center bg-black/80 p-3 backdrop-blur-sm sm:p-6">

          <div className="flex max-h-[95vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)] shadow-2xl">

            {/* SKETCH HEADER */}

            <div className="flex items-center justify-between border-b border-[var(--border)] px-5 py-4">

              <div>
                <h2 className="text-lg font-bold text-[var(--foreground)]">
                  ✏️ NEXORA Sketch
                </h2>

                <p className="mt-1 text-xs text-[var(--muted)]">
                  Draw anything and attach it to NEXORA AI
                </p>
              </div>

              <button
                onClick={closeSketch}
                className="rounded-lg px-3 py-2 text-[var(--muted)] transition hover:bg-[var(--surface-secondary)] hover:text-[var(--foreground)]"
                aria-label="Close sketch"
              >
                ✕
              </button>

            </div>

            {/* SKETCH TOOLBAR */}

            <div className="flex flex-wrap items-center gap-3 border-b border-[var(--border)] bg-[var(--surface-secondary)] px-4 py-3">

              {/* PEN */}

              <button
                type="button"
                onClick={() => setSketchTool("pen")}
                className={`flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition ${
                  sketchTool === "pen"
                    ? "bg-blue-600 text-[var(--foreground)]"
                    : "bg-[var(--surface-secondary)] text-[var(--foreground)] hover:bg-[var(--surface-secondary)]"
                }`}
              >
                ✏️ Pen
              </button>

              {/* ERASER */}

              <button
                type="button"
                onClick={() => setSketchTool("eraser")}
                className={`flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium transition ${
                  sketchTool === "eraser"
                    ? "bg-blue-600 text-[var(--foreground)]"
                    : "bg-[var(--surface-secondary)] text-[var(--foreground)] hover:bg-[var(--surface-secondary)]"
                }`}
              >
                ▱ Eraser
              </button>

              <div className="hidden h-8 border-l border-[var(--border)] sm:block" />

              {/* COLORS */}

              <div className="flex items-center gap-2">

                <span className="text-xs text-[var(--muted)]">
                  Color
                </span>

                <div className="flex items-center gap-1.5">

                  {sketchColors.map((color) => (

                    <button
                      key={color}
                      type="button"
                      onClick={() => {
                        setSketchColor(color);
                        setSketchTool("pen");
                      }}
                      title={color}
                      className={`h-7 w-7 rounded-full border-2 transition ${
                        sketchColor === color && sketchTool === "pen"
                          ? "scale-110 border-blue-400"
                          : "border-[var(--border)] hover:scale-110"
                      }`}
                      style={{ backgroundColor: color }}
                    />

                  ))}

                </div>

              </div>

              <div className="hidden h-8 border-l border-[var(--border)] sm:block" />

              {/* BRUSH SIZE */}

              <div className="flex min-w-[150px] flex-1 items-center gap-3">

                <span className="whitespace-nowrap text-xs text-[var(--muted)]">
                  Size: {sketchSize}px
                </span>

                <input
                  type="range"
                  min="1"
                  max="40"
                  value={sketchSize}
                  onChange={(e) => setSketchSize(Number(e.target.value))}
                  className="w-full cursor-pointer accent-blue-500"
                />

              </div>

            </div>

            {/* CANVAS AREA */}

            <div className="flex-1 overflow-auto bg-[var(--background)] p-3 sm:p-5">

              <div className="mx-auto w-full overflow-hidden rounded-xl border border-[var(--border)] bg-white shadow-lg">

                <canvas
                  ref={sketchCanvasRef}
                  onPointerDown={startSketchDrawing}
                  onPointerMove={continueSketchDrawing}
                  onPointerUp={stopSketchDrawing}
                  onPointerCancel={stopSketchDrawing}
                  onPointerLeave={(event) => {
                    if (!event.currentTarget.hasPointerCapture(event.pointerId)) {
                      stopSketchDrawing();
                    }
                  }}
                  className="block h-auto w-full touch-none cursor-crosshair"
                  style={{
                    aspectRatio: "1200 / 700",
                    touchAction: "none",
                  }}
                />

              </div>

              <p className="mt-3 text-center text-xs text-[var(--muted)]">
                Draw using your mouse, touch screen or stylus.
              </p>

            </div>

            {/* SKETCH FOOTER */}

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] bg-[var(--surface-secondary)] px-4 py-4">

              <div className="flex items-center gap-2">

                {/* UNDO */}

                <button
                  type="button"
                  onClick={undoSketch}
                  disabled={!canUndoSketch}
                  className="rounded-xl border border-[var(--border)] px-4 py-2.5 text-sm text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)] disabled:cursor-not-allowed disabled:opacity-30"
                >
                  ↶ Undo
                </button>

                {/* CLEAR */}

                <button
                  type="button"
                  onClick={clearSketch}
                  className="rounded-xl border border-red-500/20 px-4 py-2.5 text-sm text-red-400 transition hover:bg-red-500/10"
                >
                  🗑 Clear
                </button>

              </div>

              <div className="flex items-center gap-2">

                <button
                  type="button"
                  onClick={closeSketch}
                  className="rounded-xl border border-[var(--border)] px-5 py-2.5 text-sm text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)]"
                >
                  Cancel
                </button>

                <button
                  type="button"
                  onClick={attachSketch}
                  className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-[var(--foreground)] shadow-lg shadow-blue-600/20 transition hover:bg-blue-500"
                >
                  📎 Attach Sketch
                </button>

              </div>

            </div>

          </div>

        </div>

      )}

      {/* =====================================
          LIBRARY MODAL
      ===================================== */}

      {showLibrary && (

        <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/70 p-4">

          <div className="flex max-h-[85vh] w-full max-w-xl flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)] shadow-2xl">

            <div className="flex items-center justify-between border-b border-[var(--border)] p-5">

              <div>
                <h2 className="text-lg font-bold text-[var(--foreground)]">
                  📁 My Library
                </h2>

                <p className="mt-1 text-xs text-[var(--muted)]">
                  Select a previously uploaded file
                </p>
              </div>

              <button
                onClick={() => setShowLibrary(false)}
                className="rounded-lg px-3 py-2 text-[var(--muted)] hover:bg-[var(--surface-secondary)] hover:text-[var(--foreground)]"
                aria-label="Close library"
              >
                ✕
              </button>

            </div>

            <div className="p-4">

              <input
                value={librarySearch}
                onChange={(e) => setLibrarySearch(e.target.value)}
                placeholder="Search your files..."
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-4 py-3 text-sm text-[var(--foreground)] outline-none focus:border-blue-500"
              />

            </div>

            <div className="min-h-[200px] flex-1 overflow-y-auto px-4 pb-4">

              {libraryLoading && (
                <p className="py-10 text-center text-sm text-[var(--muted)]">
                  Loading your library...
                </p>
              )}

              {libraryError && (
                <p className="mb-3 rounded-lg bg-red-500/10 p-3 text-center text-sm text-red-400">
                  {libraryError}
                </p>
              )}

              {!libraryLoading &&
                !libraryError &&
                libraryFiles.filter((file) =>
                  file.filename.toLowerCase().includes(librarySearch.toLowerCase())
                ).length === 0 && (

                  <p className="py-10 text-center text-sm text-[var(--muted)]">
                    No files found in your library.
                  </p>

                )}

              {!libraryLoading &&
                libraryFiles
                  .filter((file) =>
                    file.filename.toLowerCase().includes(librarySearch.toLowerCase())
                  )
                  .map((file) => (

                    <div
                      key={file.id}
                      className="mb-2 flex items-center gap-3 rounded-xl border border-[var(--border)] bg-[var(--surface-secondary)] p-3 transition hover:bg-[var(--surface-secondary)]"
                    >

                      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-blue-500/10 text-xl">
                        {file.mime_type === "application/pdf" ||
                        file.filename.toLowerCase().endsWith(".pdf")
                          ? "📄"
                          : "🖼️"}
                      </div>

                      <div className="min-w-0 flex-1">

                        <p className="truncate text-sm font-medium text-[var(--foreground)]">
                          {file.filename}
                        </p>

                        <p className="mt-1 text-xs text-[var(--muted)]">
                          {(file.file_size / (1024 * 1024)).toFixed(2)} MB
                          {file.created_at
                            ? ` · ${new Date(file.created_at).toLocaleDateString()}`
                            : ""}
                        </p>

                      </div>

                      <button
                        onClick={() => void selectLibraryFile(file)}
                        className="rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-[var(--foreground)] hover:bg-blue-500"
                      >
                        Select
                      </button>

                      <button
                        onClick={() => void removeLibraryFile(file.id)}
                        className="rounded-lg px-2 py-2 text-red-400 hover:bg-red-500/10"
                        title="Delete file"
                        aria-label={`Delete ${file.filename}`}
                      >
                        🗑️
                      </button>

                    </div>

                  ))}

            </div>

            <div className="border-t border-[var(--border)] p-4">

              <button
                onClick={() => setShowLibrary(false)}
                className="w-full rounded-xl border border-[var(--border)] py-3 text-sm text-[var(--foreground)] hover:bg-[var(--surface-secondary)]"
              >
                Close
              </button>

            </div>

          </div>

        </div>

      )}


      {/* =====================================
          GMAIL INBOX MODAL
      ===================================== */}

      {showGmail && (
        <div className="fixed inset-0 z-[120] flex items-center justify-center bg-black/75 p-3 sm:p-6">
          <div className="flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)] shadow-2xl">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] p-5">
              <div>
                <h2 className="text-xl font-bold text-[var(--foreground)]">📧 Gmail Inbox</h2>
                <p className="mt-1 text-xs text-[var(--muted)]">Your Gmail messages inside NEXORA AI</p>
              </div>
              <div className="flex items-center gap-2">
                <span className={`rounded-full px-3 py-1.5 text-xs ${gmailConnected ? "bg-green-500/10 text-green-400" : "bg-gray-500/10 text-[var(--muted)]"}`}>
                  {gmailConnected ? "● Connected" : "● Not connected"}
                </span>
                <button type="button" onClick={() => setShowGmail(false)} className="rounded-lg px-3 py-2 text-[var(--muted)] hover:bg-[var(--surface-secondary)] hover:text-[var(--foreground)]" aria-label="Close Gmail">✕</button>
              </div>
            </div>

            <div className="flex flex-wrap gap-2 border-b border-[var(--border)] p-4">
              <form
                className="flex min-w-[220px] flex-1 gap-2"
                onSubmit={(event) => { event.preventDefault(); void loadGmailInbox(gmailSearch); }}
              >
                <input
                  value={gmailSearch}
                  onChange={(event) => setGmailSearch(event.target.value)}
                  placeholder="Search Gmail (sender, subject, keywords)..."
                  className="min-w-0 flex-1 rounded-xl border border-[var(--border)] bg-[var(--background)] px-4 py-2.5 text-sm text-[var(--foreground)] outline-none focus:border-blue-500"
                />
                <button type="submit" disabled={!gmailConnected || gmailLoading || !gmailSearch.trim()} className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-[var(--foreground)] hover:bg-blue-500 disabled:opacity-40">Search</button>
              </form>
              <button type="button" onClick={() => void loadGmailInbox()} disabled={!gmailConnected || gmailLoading} className="rounded-xl border border-[var(--border)] px-4 py-2.5 text-sm text-[var(--foreground)] hover:bg-[var(--surface-secondary)] disabled:opacity-40">↻ Refresh</button>
              {!gmailConnected ? (
                <button type="button" onClick={() => void connectGmail()} className="rounded-xl bg-green-600 px-4 py-2.5 text-sm font-semibold text-[var(--foreground)] hover:bg-green-500">Connect Gmail</button>
              ) : (
                <button type="button" onClick={() => void disconnectGmail()} disabled={gmailLoading} className="rounded-xl border border-red-500/20 px-4 py-2.5 text-sm text-red-400 hover:bg-red-500/10 disabled:opacity-40">Disconnect</button>
              )}
            </div>

            {gmailError && (
              <div className="mx-4 mt-3 rounded-xl border border-amber-500/20 bg-amber-500/10 p-3 text-xs leading-5 text-amber-300">{gmailError}</div>
            )}

            <div className="min-h-[220px] flex-1 overflow-y-auto p-4">
              {gmailLoading ? (
                <p className="py-12 text-center text-sm text-blue-300">Loading Gmail messages...</p>
              ) : !gmailConnected ? (
                <div className="py-12 text-center">
                  <p className="text-4xl">📬</p>
                  <p className="mt-3 text-sm text-[var(--foreground)]">Connect your Google account to view your inbox.</p>
                </div>
              ) : gmailEmails.length === 0 ? (
                <p className="py-12 text-center text-sm text-[var(--muted)]">No emails found.</p>
              ) : (
                <div className="space-y-2">
                  {gmailEmails.map((email) => (
                    <article key={email.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface-secondary)] p-4 transition hover:border-blue-500/30 hover:bg-[var(--surface-secondary)]">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <p className="min-w-0 flex-1 truncate text-sm font-semibold text-blue-200">{email.from || "Unknown sender"}</p>
                        <time className="shrink-0 text-xs text-[var(--muted)]">{email.date ? new Date(email.date).toLocaleString() : ""}</time>
                      </div>
                      <p className="mt-2 text-sm font-medium text-[var(--foreground)]">{email.subject || "(No subject)"}</p>
                      <p className="mt-1 line-clamp-2 text-xs leading-5 text-[var(--muted)]">{email.snippet}</p>
                    </article>
                  ))}
                </div>
              )}
            </div>
            <div className="flex items-center justify-between border-t border-[var(--border)] p-4">
              <p className="text-xs text-[var(--muted)]">Showing up to 30 messages · Gmail access is read-only</p>
              <button type="button" onClick={() => setShowGmail(false)} className="rounded-xl border border-[var(--border)] px-4 py-2 text-sm text-[var(--foreground)] hover:bg-[var(--surface-secondary)]">Close</button>
            </div>
          </div>
        </div>
      )}

      {/* DOCUMENTATION STUDIO — ADVANCED WORKSPACE */}
      {showDocumentation && (
        <div className="fixed inset-0 z-[145] flex items-center justify-center bg-slate-950/85 p-2 backdrop-blur-md sm:p-5">
          <div className="flex max-h-[97vh] w-full max-w-[1500px] flex-col overflow-hidden rounded-[26px] border border-violet-500/20 bg-[var(--surface)] shadow-[0_30px_120px_rgba(0,0,0,0.55)]">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-gradient-to-r from-violet-600/10 via-fuchsia-500/5 to-cyan-500/10 px-5 py-4 sm:px-6">
              <div className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-600 to-fuchsia-600 text-xl text-white shadow-lg shadow-violet-900/30">✦</div>
                <div>
                  <p className="text-[10px] font-bold uppercase tracking-[0.22em] text-violet-400">NEXORA AI · WORKSPACE</p>
                  <h2 className="text-lg font-bold text-[var(--foreground)] sm:text-xl">Documentation Studio</h2>
                  <p className="text-xs text-[var(--muted)]">Create · Edit · Preview · Review · Export</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="hidden rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1.5 text-[11px] font-medium text-emerald-300 sm:inline-flex">● Workspace ready</span>
                <button type="button" onClick={() => setShowDocumentation(false)} className="rounded-xl border border-[var(--border)] px-3 py-2 text-sm text-[var(--muted)] transition hover:bg-[var(--surface-secondary)]" aria-label="Close documentation studio">✕</button>
              </div>
            </div>

            <div className="grid min-h-0 flex-1 lg:grid-cols-[310px_minmax(0,1fr)]">
              {/* GENERATION SETTINGS */}
              <aside className="space-y-5 border-b border-[var(--border)] bg-[var(--surface-secondary)]/60 p-4 sm:p-5 lg:overflow-y-auto lg:border-b-0 lg:border-r">
                <div>
                  <p className="text-xs font-bold uppercase tracking-wider text-[var(--muted)]">01 / Create document</p>
                  <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl border border-[var(--border)] bg-[var(--background)] p-1">
                    <button type="button" onClick={() => { setDocumentationMode("general"); setDocumentationError(""); }} className={`rounded-lg px-3 py-2.5 text-xs font-semibold transition ${documentationMode === "general" ? "bg-violet-600 text-white shadow" : "text-[var(--muted)] hover:text-[var(--foreground)]"}`}>General Docs</button>
                    <button type="button" onClick={() => { setDocumentationMode("project"); setDocumentationError(""); }} className={`rounded-lg px-3 py-2.5 text-xs font-semibold transition ${documentationMode === "project" ? "bg-violet-600 text-white shadow" : "text-[var(--muted)] hover:text-[var(--foreground)]"}`}>Project Docs</button>
                  </div>
                </div>

                {documentationMode === "general" ? (
                  <>
                    <div>
                      <label className="mb-2 block text-xs font-semibold text-[var(--foreground)]" htmlFor="documentation-topic">Topic and requirements</label>
                      <textarea id="documentation-topic" value={documentationTopic} onChange={(event) => setDocumentationTopic(event.target.value)} rows={6} placeholder="Describe the topic, goal, audience, depth, key areas and any examples you need..." className="w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-3 py-3 text-sm leading-6 text-[var(--foreground)] outline-none transition focus:border-violet-500 focus:ring-2 focus:ring-violet-500/10" />
                    </div>
                    <div>
                      <label className="mb-2 block text-xs font-semibold text-[var(--foreground)]" htmlFor="documentation-type">Document format</label>
                      <select id="documentation-type" value={documentationType} onChange={(event) => setDocumentationType(event.target.value)} className="w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-3 py-3 text-sm text-[var(--foreground)] outline-none focus:border-violet-500">
                        <option value="technical">Technical documentation</option>
                        <option value="tutorial">Tutorial / step-by-step guide</option>
                        <option value="research">Research document</option>
                        <option value="report">Professional report</option>
                        <option value="user-guide">User guide</option>
                      </select>
                    </div>
                  </>
                ) : (
                  <>
                    <div>
                      <p className="text-xs font-semibold text-[var(--foreground)]">Upload project archive</p>
                      <p className="mt-1 text-xs leading-5 text-[var(--muted)]">Upload a ZIP to analyze its structure, source files, setup process, APIs and architecture.</p>
                    </div>
                    <input ref={documentationInputRef} type="file" accept=".zip,application/zip" onChange={(event) => setDocumentationFile(event.target.files?.[0] || null)} className="block w-full text-xs text-[var(--muted)] file:mr-2 file:rounded-lg file:border-0 file:bg-violet-600 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-white" />
                    {documentationFile && <div className="rounded-xl border border-violet-500/20 bg-violet-500/10 p-3 text-xs text-violet-200"><p className="break-all font-semibold">{documentationFile.name}</p><p className="mt-1 opacity-75">{(documentationFile.size / (1024 * 1024)).toFixed(2)} MB</p></div>}
                    <div>
                      <label className="mb-2 block text-xs font-semibold text-[var(--foreground)]" htmlFor="project-doc-notes">Additional instructions</label>
                      <textarea id="project-doc-notes" value={documentationTopic} onChange={(event) => setDocumentationTopic(event.target.value)} rows={4} placeholder="Mention required sections, target audience or special technical details..." className="w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-3 py-3 text-sm leading-6 text-[var(--foreground)] outline-none focus:border-violet-500" />
                    </div>
                  </>
                )}

                <button type="button" onClick={() => void generateDocumentation()} disabled={documentationLoading} className="w-full rounded-xl bg-gradient-to-r from-violet-600 to-fuchsia-600 px-4 py-3 text-sm font-bold text-white shadow-lg shadow-violet-900/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50">
                  {documentationLoading ? <span className="inline-flex items-center gap-2"><span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />Generating your document...</span> : documentationContent ? "↻  Regenerate document" : "✦  Generate documentation"}
                </button>
                {documentationLoading && <p className="text-center text-xs leading-5 text-[var(--muted)]">Analyzing your request and preparing structured documentation. Larger projects may take longer.</p>}
                {documentationError && <p className="rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-xs leading-5 text-red-300">{documentationError}</p>}

                <div className="border-t border-[var(--border)] pt-4">
                  <p className="text-xs font-bold uppercase tracking-wider text-[var(--muted)]">02 / Document tools</p>
                  <div className="mt-3 grid grid-cols-2 gap-2">
                    <button type="button" onClick={() => { setDocumentationContent(""); setDocumentationTitle("NEXORA AI Documentation"); setQualityReport(""); setQualityError(""); setQualityDisclaimer(""); }} className="rounded-lg border border-[var(--border)] px-3 py-2 text-xs font-medium text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)]">＋ New document</button>
                    <button type="button" onClick={() => setShowDocumentationToc((value) => !value)} className="rounded-lg border border-[var(--border)] px-3 py-2 text-xs font-medium text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)]">{showDocumentationToc ? "Hide" : "Show"} outline</button>
                  </div>
                  <p className="mt-3 text-[11px] leading-5 text-[var(--muted)]">Tip: Add the intended audience, expected depth and practical examples to get a more useful first draft.</p>
                </div>
              </aside>

              {/* DOCUMENT EDITOR AND PREVIEW */}
              <main className="flex min-h-0 min-w-0 flex-col overflow-y-auto p-3 sm:p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <label htmlFor="documentation-title" className="mb-1 block text-[10px] font-bold uppercase tracking-wider text-[var(--muted)]">Document title</label>
                    <input id="documentation-title" value={documentationTitle} onChange={(event) => setDocumentationTitle(event.target.value)} placeholder="Untitled documentation" className="w-full min-w-0 border-0 bg-transparent p-0 text-lg font-bold text-[var(--foreground)] outline-none placeholder:text-[var(--muted)] sm:text-xl" />
                    <p className="mt-1 text-xs text-[var(--muted)]">{documentationContent ? `${documentationContent.trim().split(/\s+/).filter(Boolean).length.toLocaleString()} words · ${documentationContent.length.toLocaleString()} characters` : "Your generated document will appear here"}</p>
                  </div>
                  <div className="flex items-center gap-1 rounded-xl border border-[var(--border)] bg-[var(--surface-secondary)] p-1">
                    <button type="button" onClick={() => setDocumentationView("edit")} className={`rounded-lg px-3 py-2 text-xs font-semibold ${documentationView === "edit" ? "bg-violet-600 text-white" : "text-[var(--muted)]"}`}>✎ Edit</button>
                    <button type="button" onClick={() => setDocumentationView("preview")} className={`rounded-lg px-3 py-2 text-xs font-semibold ${documentationView === "preview" ? "bg-violet-600 text-white" : "text-[var(--muted)]"}`}>▤ Preview</button>
                  </div>
                </div>

                <div className={`mt-4 grid min-h-[520px] flex-none gap-3 ${showDocumentationToc ? "lg:grid-cols-[minmax(0,1fr)_190px]" : "lg:grid-cols-1"}`}>
                  <section className="flex min-h-[520px] min-w-0 flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface-secondary)]">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border)] px-4 py-3">
                      <div className="flex items-center gap-2"><span className={`h-2 w-2 rounded-full ${documentationContent ? "bg-emerald-400" : "bg-slate-500"}`} /><span className="text-xs font-semibold text-[var(--foreground)]">{documentationView === "edit" ? "Markdown editor" : "Live document preview"}</span></div>
                      <span className="text-[10px] text-[var(--muted)]">{documentationView === "edit" ? "Markdown supported" : "Formatted output"}</span>
                    </div>
                    {documentationView === "edit" ? (
                      <textarea value={documentationContent} onChange={(event) => { setDocumentationContent(event.target.value); setQualityReport(""); setQualityError(""); }} placeholder={"Your documentation will appear here.\n\nYou can edit the Markdown directly, add headings, code examples, tables and Mermaid diagrams, then switch to Preview."} spellCheck={false} className="min-h-[470px] w-full flex-1 resize-y bg-[var(--background)] p-4 font-mono text-xs leading-6 text-[var(--foreground)] outline-none sm:p-5" />
                    ) : (
                      <div className="min-h-[470px] flex-1 overflow-y-auto bg-[var(--background)] p-4 sm:p-6">
                        {documentationContent.trim() ? <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>{documentationContent}</ReactMarkdown> : <div className="flex h-full min-h-[300px] flex-col items-center justify-center text-center"><span className="text-4xl text-[var(--muted)]">▤</span><p className="mt-3 text-sm font-semibold text-[var(--foreground)]">Nothing to preview yet</p><p className="mt-1 text-xs text-[var(--muted)]">Generate a document or add Markdown in the editor.</p></div>}
                      </div>
                    )}
                  </section>

                  {showDocumentationToc && (
                    <aside className="hidden min-w-0 rounded-2xl border border-[var(--border)] bg-[var(--surface-secondary)] p-3 lg:block">
                      <p className="text-[10px] font-bold uppercase tracking-wider text-[var(--muted)]">On this page</p>
                      <div className="mt-3 max-h-[360px] space-y-1 overflow-y-auto">
                        {documentationContent.split("\n").map((line, index) => {
                          const match = line.match(/^(#{1,3})\s+(.+)$/);
                          if (!match) return null;
                          const heading = match[2].replace(/\*\*/g, "").replace(/`/g, "").trim();
                          return <a key={`${index}-${heading}`} href={`#${documentationSlug(heading)}`} onClick={() => setDocumentationView("preview")} title={heading} className={`block truncate rounded-lg px-2 py-1.5 text-[11px] leading-4 text-[var(--muted)] transition hover:bg-violet-500/10 hover:text-violet-300 ${match[1].length === 1 ? "font-bold text-[var(--foreground)]" : match[1].length === 2 ? "pl-3" : "pl-5"}`}>{heading}</a>;
                        })}
                        {!/^#{1,3}\s+/m.test(documentationContent) && <p className="text-xs leading-5 text-[var(--muted)]">Headings will appear here when your document contains Markdown sections.</p>}
                      </div>
                    </aside>
                  )}
                </div>

                {/* AI QUALITY REVIEW */}
                <section className="mt-4 rounded-2xl border border-cyan-500/20 bg-cyan-500/[0.04] p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-start gap-3"><div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-cyan-500/10 text-lg text-cyan-300">✧</div><div><p className="text-sm font-bold text-[var(--foreground)]">AI Document Quality Checker</p><p className="mt-1 max-w-2xl text-xs leading-5 text-[var(--muted)]">Review factual consistency, SQL logic, DBMS concepts, calculations, grammar and document structure before exporting.</p></div></div>
                    <button type="button" onClick={() => void checkDocumentationQuality()} disabled={!documentationContent.trim() || qualityLoading} className="rounded-xl bg-cyan-600 px-4 py-2.5 text-xs font-bold text-white transition hover:bg-cyan-500 disabled:cursor-not-allowed disabled:opacity-40">{qualityLoading ? "Reviewing..." : "Run quality check →"}</button>
                  </div>
                  {qualityLoading && <p className="mt-3 text-xs text-[var(--muted)]">AI is reviewing the document. Please wait...</p>}
                  {qualityError && <p className="mt-3 rounded-lg border border-red-500/20 bg-red-500/10 p-3 text-xs text-red-300">{qualityError}</p>}
                  {qualityReport && <div className="mt-4 max-h-[560px] overflow-y-auto rounded-xl border border-cyan-500/15 bg-[var(--background)] p-4 sm:p-6 shadow-inner"><div className="mb-3 flex items-center justify-between gap-2 border-b border-[var(--border)] pb-3"><p className="text-xs font-bold uppercase tracking-wider text-cyan-300">Quality review report</p><button type="button" onClick={() => void navigator.clipboard.writeText(qualityReport).catch(() => setQualityError("Unable to copy the quality report."))} className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-[11px] text-[var(--foreground)] hover:bg-[var(--surface-secondary)]">Copy report</button></div><div className="prose prose-invert prose-sm max-w-none break-words leading-7 [&_h1]:mb-4 [&_h1]:mt-2 [&_h1]:text-xl [&_h1]:font-bold [&_h2]:mt-7 [&_h2]:border-b [&_h2]:border-[var(--border)] [&_h2]:pb-2 [&_h2]:text-lg [&_h2]:font-bold [&_h3]:mt-5 [&_h3]:text-base [&_h3]:font-semibold [&_p]:my-3 [&_li]:my-1 [&_table]:block [&_table]:w-full [&_table]:overflow-x-auto [&_th]:border [&_th]:border-[var(--border)] [&_th]:bg-[var(--surface-secondary)] [&_th]:p-2 [&_td]:border [&_td]:border-[var(--border)] [&_td]:p-2 [&_code]:break-words">{<ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>{qualityReport}</ReactMarkdown>}</div>{qualityDisclaimer && <p className="mt-3 border-t border-[var(--border)] pt-3 text-[11px] leading-5 text-[var(--muted)]">{qualityDisclaimer}</p>}</div>}
                </section>

                {/* EXPORT BAR */}
                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] pt-4">
                  <p className="text-[11px] text-[var(--muted)]">Review AI-generated content before publishing or sharing.</p>
                  <div className="flex flex-wrap gap-2">
                    <button type="button" onClick={() => void copyDocumentation()} disabled={!documentationContent.trim()} className="rounded-lg border border-[var(--border)] px-3 py-2 text-xs font-semibold text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)] disabled:opacity-40">Copy</button>
                    <button type="button" onClick={() => void exportDocumentation("markdown")} disabled={!documentationContent.trim()} className="rounded-lg border border-[var(--border)] px-3 py-2 text-xs font-semibold text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)] disabled:opacity-40">↓ Markdown</button>
                    <button type="button" onClick={() => void exportDocumentation("docx")} disabled={!documentationContent.trim()} className="rounded-lg border border-[var(--border)] px-3 py-2 text-xs font-semibold text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)] disabled:opacity-40">↓ DOCX</button>
                    <button type="button" onClick={() => void exportDocumentation("pdf")} disabled={!documentationContent.trim()} className="rounded-lg bg-gradient-to-r from-violet-600 to-fuchsia-600 px-4 py-2 text-xs font-bold text-white shadow-md shadow-violet-900/20 transition hover:brightness-110 disabled:opacity-40">↓ Export PDF</button>
                  </div>
                </div>
              </main>
            </div>
            <div className="flex items-center justify-between border-t border-[var(--border)] px-5 py-3"><p className="text-[10px] text-[var(--muted)]">NEXORA AI · Documentation workspace</p><button type="button" onClick={() => setShowDocumentation(false)} className="rounded-lg border border-[var(--border)] px-4 py-2 text-xs font-semibold text-[var(--foreground)] transition hover:bg-[var(--surface-secondary)]">Close workspace</button></div>
          </div>
        </div>
      )}

      {/* IMAGE BILLING / UPI PAYMENT MODAL */}
      {showBilling && (
        <div className="fixed inset-0 z-[140] flex items-center justify-center bg-black/80 p-3 backdrop-blur-sm sm:p-6">
          <div className="flex max-h-[94vh] w-full max-w-5xl flex-col overflow-hidden rounded-3xl border border-[var(--border)] bg-[var(--surface)] shadow-2xl">
            <div className="flex items-center justify-between border-b border-[var(--border)] p-5 sm:p-6">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-purple-400">NEXORA AI · IMAGE CREDITS</p>
                <h2 className="mt-1 text-xl font-bold text-[var(--foreground)]">Image generation payments</h2>
                <p className="mt-1 text-xs text-[var(--muted)]">One free image, then only ₹2 per successful generation.</p>
              </div>
              <button type="button" onClick={() => setShowBilling(false)} className="rounded-xl border border-[var(--border)] px-3 py-2 text-[var(--muted)] hover:bg-[var(--surface-secondary)]" aria-label="Close billing">✕</button>
            </div>

            <div className="grid min-h-0 flex-1 gap-5 overflow-y-auto p-5 lg:grid-cols-[0.9fr_1.1fr] sm:p-6">
              {isBillingAdmin && (
                <section className="lg:col-span-2 rounded-2xl border border-blue-500/20 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-semibold text-[var(--foreground)]">Admin · Payment verification</h3><p className="mt-1 text-xs text-[var(--muted)]">Verify each transaction in your UPI/bank account before approving.</p></div><button type="button" onClick={() => void loadAdminPayments()} disabled={adminLoading} className="rounded-lg border border-[var(--border)] px-3 py-2 text-xs text-[var(--foreground)]">{adminLoading ? "Loading..." : "↻ Refresh requests"}</button></div>
                  <div className="mt-3 space-y-2">
                    {adminPayments.length === 0 ? <p className="text-xs text-[var(--muted)]">No pending payment requests.</p> : adminPayments.map((payment) => (
                      <div key={payment.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[var(--surface-secondary)] p-3">
                        <div className="min-w-0"><p className="text-sm font-semibold text-[var(--foreground)]">UTR: {payment.utr}</p><p className="mt-1 text-xs text-[var(--muted)]">User: {payment.user_email || `#${payment.user_id ?? "—"}`} · ₹{payment.amount}</p></div>
                        <div className="flex gap-2"><button type="button" disabled={adminActionId === payment.id} onClick={() => void reviewPayment(payment.id, "approve")} className="rounded-lg bg-green-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-50">Approve</button><button type="button" disabled={adminActionId === payment.id} onClick={() => void reviewPayment(payment.id, "reject")} className="rounded-lg border border-red-500/30 px-3 py-2 text-xs text-red-300 disabled:opacity-50">Reject</button></div>
                      </div>
                    ))}
                  </div>
                </section>
              )}
              <section className="space-y-4">
                <div className="grid grid-cols-2 gap-3">
                  <div className="rounded-2xl border border-green-500/20 bg-green-500/5 p-4">
                    <p className="text-xs text-[var(--muted)]">Free image</p>
                    <p className="mt-2 text-2xl font-bold text-green-400">{billingStatus?.free_image_available ? "Available" : "Used"}</p>
                  </div>
                  <div className="rounded-2xl border border-purple-500/20 bg-purple-500/5 p-4">
                    <p className="text-xs text-[var(--muted)]">Paid credits</p>
                    <p className="mt-2 text-2xl font-bold text-purple-300">{billingStatus?.paid_credits ?? "—"}</p>
                  </div>
                </div>
                <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface-secondary)] p-4">
                  <div className="flex items-center justify-between"><span className="text-sm text-[var(--muted)]">Price per image</span><strong className="text-xl text-[var(--foreground)]">₹{billingStatus?.image_price ?? 2}</strong></div>
                  <div className="mt-2 flex items-center justify-between"><span className="text-sm text-[var(--muted)]">Pending payments</span><strong className="text-sm text-amber-300">{billingStatus?.pending_payments ?? 0}</strong></div>
                  <button type="button" onClick={() => void loadBillingStatus()} className="mt-3 text-xs text-blue-400 hover:underline">↻ Refresh credit status</button>
                </div>
                <div className="rounded-2xl border border-amber-500/20 bg-amber-500/5 p-3 text-xs leading-5 text-amber-200">
                  After paying, submit the UTR below. Credits are added only after the administrator verifies the transaction in the payment account. A UTR alone is not proof of payment.
                </div>
                <div className="rounded-2xl border border-[var(--border)] p-4">
                  <h3 className="font-semibold text-[var(--foreground)]">Payment history</h3>
                  <div className="mt-3 space-y-2">
                    {paymentHistory.length === 0 ? <p className="text-xs text-[var(--muted)]">No payment submissions yet.</p> : paymentHistory.map((payment) => (
                      <div key={payment.id} className="flex items-center justify-between gap-3 rounded-xl bg-[var(--surface-secondary)] p-3 text-xs">
                        <div><p className="font-medium text-[var(--foreground)]">UTR: {payment.utr}</p><p className="mt-1 text-[var(--muted)]">₹{payment.amount} {payment.created_at ? `· ${new Date(payment.created_at).toLocaleString()}` : ""}</p></div>
                        <span className={`rounded-full px-2 py-1 capitalize ${payment.status === "approved" ? "bg-green-500/10 text-green-400" : payment.status === "rejected" ? "bg-red-500/10 text-red-400" : "bg-amber-500/10 text-amber-300"}`}>{payment.status}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </section>

              <section className="rounded-2xl border border-[var(--border)] bg-[var(--surface-secondary)] p-4 sm:p-5">
                <div className="text-center">
                  <p className="text-sm font-semibold text-[var(--foreground)]">Scan with any UPI app</p>
                  <p className="mt-1 text-3xl font-bold text-purple-300">₹2.00</p>
                  <img src="/upi-qr.png" alt="NEXORA UPI payment QR code" className="mx-auto mt-4 w-full max-w-[310px] rounded-2xl border border-[var(--border)] bg-white object-contain p-2" />
                  <p className="mt-3 break-all text-xs text-[var(--muted)]">UPI ID: marusahil8141-1@oksbi</p>
                </div>
                <form onSubmit={submitImagePayment} className="mt-5 space-y-3">
                  <label className="block text-sm font-medium text-[var(--foreground)]" htmlFor="image-payment-utr">UPI UTR / Transaction ID</label>
                  <input id="image-payment-utr" value={paymentUtr} onChange={(event) => setPaymentUtr(event.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))} minLength={6} maxLength={32} placeholder="Enter transaction reference" className="w-full rounded-xl border border-[var(--border)] bg-[var(--background)] px-4 py-3 text-sm text-[var(--foreground)] outline-none focus:border-purple-500" />
                  <button type="submit" disabled={paymentSubmitting || paymentUtr.trim().length < 6} className="w-full rounded-xl bg-purple-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-purple-500 disabled:cursor-not-allowed disabled:opacity-50">{paymentSubmitting ? "Submitting..." : "Submit payment reference"}</button>
                </form>
                {paymentMessage && <p className="mt-3 rounded-xl border border-green-500/20 bg-green-500/10 p-3 text-xs text-green-300">{paymentMessage}</p>}
                {paymentError && <p className="mt-3 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-xs text-red-300">{paymentError}</p>}
              </section>

            </div>
            <div className="flex items-center justify-between border-t border-[var(--border)] p-4"><p className="text-xs text-[var(--muted)]">Securely managed by NEXORA AI billing.</p><button type="button" onClick={() => setShowBilling(false)} className="rounded-xl border border-[var(--border)] px-4 py-2 text-sm text-[var(--foreground)]">Close</button></div>
          </div>
        </div>
      )}

      {/* GITHUB REPOSITORIES MODAL */}
      {showGithub && (
        <div className="fixed inset-0 z-[130] flex items-center justify-center bg-black/80 p-3 backdrop-blur-sm sm:p-6">
          <div className="flex max-h-[85vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)] shadow-2xl">
            <div className="flex items-center justify-between border-b border-[var(--border)] p-5">
              <div>
                <h2 className="text-lg font-semibold text-[var(--foreground)]">GitHub Repositories</h2>
                <p className="mt-1 text-xs text-[var(--muted)]">Public and private repositories available to your account</p>
              </div>
              <button type="button" onClick={() => setShowGithub(false)} className="rounded-lg px-3 py-2 text-[var(--muted)] hover:bg-[var(--surface-secondary)] hover:text-[var(--foreground)]" aria-label="Close GitHub">✕</button>
            </div>

            <div className="flex-1 overflow-y-auto p-5">
              {githubError && <p className="mb-4 rounded-xl border border-red-500/20 bg-red-500/10 p-3 text-sm text-red-300">{githubError}</p>}
              {githubLoading ? (
                <p className="py-10 text-center text-sm text-blue-300">Loading repositories...</p>
              ) : githubRepositories.length === 0 ? (
                <p className="py-10 text-center text-sm text-[var(--muted)]">No repositories found. Click Refresh to try again.</p>
              ) : (
                <div className="space-y-3">
                  {githubRepositories.map((repo) => (
                    <a key={repo.id} href={repo.html_url} target="_blank" rel="noopener noreferrer" className="block rounded-xl border border-[var(--border)] bg-[var(--surface-secondary)] p-4 transition hover:border-blue-500/40">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-medium text-blue-300">{repo.full_name || repo.name}</span>
                        <span className={`rounded-full px-2 py-1 text-[11px] ${repo.private ? "bg-amber-500/10 text-amber-300" : "bg-green-500/10 text-green-300"}`}>
                          {repo.private ? "Private" : "Public"}
                        </span>
                      </div>
                      {repo.description && <p className="mt-2 text-sm text-[var(--muted)]">{repo.description}</p>}
                      {repo.default_branch && <p className="mt-2 text-xs text-[var(--muted)]">Default branch: {repo.default_branch}</p>}
                    </a>
                  ))}
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border)] p-4">
              <span className="text-xs text-[var(--muted)]">{githubRepositories.length} repositories</span>
              <div className="flex gap-2">
                <button type="button" onClick={() => void loadGithubRepositories()} disabled={githubLoading} className="rounded-xl border border-[var(--border)] px-4 py-2 text-sm text-[var(--foreground)] hover:bg-[var(--surface-secondary)] disabled:opacity-50">Refresh</button>
                <button type="button" onClick={() => void disconnectGithub()} disabled={githubLoading} className="rounded-xl border border-red-500/20 px-4 py-2 text-sm text-red-300 hover:bg-red-500/10 disabled:opacity-50">Disconnect</button>
                <button type="button" onClick={() => setShowGithub(false)} className="rounded-xl border border-[var(--border)] px-4 py-2 text-sm text-[var(--foreground)] hover:bg-[var(--surface-secondary)]">Close</button>
              </div>
            </div>
          </div>
        </div>
      )}

    </main>
  );
}
