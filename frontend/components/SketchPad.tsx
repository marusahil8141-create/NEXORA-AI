"use client";

import { useRef, useState, useEffect } from "react";

type SketchPadProps = {
  onAttach: (file: File) => void;
  onClose: () => void;
};

export default function SketchPad({
  onAttach,
  onClose,
}: SketchPadProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const drawingRef = useRef(false);

  const [tool, setTool] = useState<"pen" | "eraser">("pen");
  const [color, setColor] = useState("#000000");
  const [brushSize, setBrushSize] = useState(4);

  const [history, setHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);

  // INITIALIZE CANVAS
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    const initial = canvas.toDataURL();

    setHistory([initial]);
    setHistoryIndex(0);
  }, []);

  // SAVE CANVAS HISTORY
  function saveHistory() {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const snapshot = canvas.toDataURL();

    setHistory((previous) => {
      const updated = previous.slice(0, historyIndex + 1);
      updated.push(snapshot);
      return updated;
    });

    setHistoryIndex((previous) => previous + 1);
  }

  // GET POINTER POSITION
  function getPosition(e: React.PointerEvent<HTMLCanvasElement>) {
    const canvas = canvasRef.current!;
    const rect = canvas.getBoundingClientRect();

    return {
      x: (e.clientX - rect.left) * (canvas.width / rect.width),
      y: (e.clientY - rect.top) * (canvas.height / rect.height),
    };
  }

  // START DRAWING
  function startDrawing(e: React.PointerEvent<HTMLCanvasElement>) {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");

    if (!canvas || !ctx) return;

    e.preventDefault();
    canvas.setPointerCapture(e.pointerId);

    drawingRef.current = true;

    const { x, y } = getPosition(e);

    ctx.beginPath();
    ctx.moveTo(x, y);

    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.lineWidth = brushSize;

    ctx.strokeStyle = tool === "eraser" ? "#ffffff" : color;

    ctx.fillStyle = ctx.strokeStyle;
    ctx.beginPath();
    ctx.arc(x, y, brushSize / 2, 0, Math.PI * 2);
    ctx.fill();

    ctx.beginPath();
    ctx.moveTo(x, y);
  }

  // DRAW
  function draw(e: React.PointerEvent<HTMLCanvasElement>) {
    if (!drawingRef.current) return;

    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");

    if (!canvas || !ctx) return;

    e.preventDefault();

    const { x, y } = getPosition(e);

    ctx.lineWidth = brushSize;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = tool === "eraser" ? "#ffffff" : color;

    ctx.lineTo(x, y);
    ctx.stroke();
  }

  // STOP DRAWING
  function stopDrawing() {
    if (!drawingRef.current) return;

    drawingRef.current = false;

    saveHistory();
  }

  // UNDO
  function undo() {
    if (historyIndex <= 0) return;

    const nextIndex = historyIndex - 1;
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");

    if (!canvas || !ctx) return;

    const image = new Image();

    image.onload = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(image, 0, 0);
      setHistoryIndex(nextIndex);
    };

    image.src = history[nextIndex];
  }

  // REDO
  function redo() {
    if (historyIndex >= history.length - 1) return;

    const nextIndex = historyIndex + 1;
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");

    if (!canvas || !ctx) return;

    const image = new Image();

    image.onload = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(image, 0, 0);
      setHistoryIndex(nextIndex);
    };

    image.src = history[nextIndex];
  }

  // CLEAR CANVAS
  function clearCanvas() {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");

    if (!canvas || !ctx) return;

    ctx.fillStyle = "#ffffff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    saveHistory();
  }

  // DOWNLOAD SKETCH
  function downloadSketch() {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const link = document.createElement("a");

    link.download = "nexora-sketch.png";
    link.href = canvas.toDataURL("image/png");

    link.click();
  }

  // ATTACH SKETCH TO AI
  function attachSketch() {
    const canvas = canvasRef.current;
    if (!canvas) return;

    canvas.toBlob((blob) => {
      if (!blob) return;

      const file = new File(
        [blob],
        "nexora-sketch.png",
        { type: "image/png" }
      );

      onAttach(file);
      onClose();
    }, "image/png");
  }

  return (
    <div className="fixed inset-0 z-[200] flex items-center justify-center bg-black/80 p-3 backdrop-blur-sm">

      <div className="flex max-h-[95vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-white/10 bg-[#18181b] shadow-2xl">

        {/* HEADER */}

        <div className="flex items-center justify-between border-b border-white/10 p-4">

          <div>
            <h2 className="text-lg font-bold text-white">
              ✏️ NEXORA Sketch
            </h2>

            <p className="text-xs text-gray-400">
              Draw anything and attach it to AI
            </p>
          </div>

          <button
            onClick={onClose}
            className="rounded-lg bg-white/10 px-3 py-2 text-gray-300 hover:bg-red-500/20 hover:text-red-400"
          >
            ✕
          </button>

        </div>

        {/* TOOLBAR */}

        <div className="flex flex-wrap items-center gap-2 border-b border-white/10 p-3">

          <button
            onClick={() => setTool("pen")}
            className={`rounded-lg px-4 py-2 text-sm ${
              tool === "pen"
                ? "bg-blue-600 text-white"
                : "bg-white/5 text-gray-300"
            }`}
          >
            ✏️ Pencil
          </button>

          <button
            onClick={() => setTool("eraser")}
            className={`rounded-lg px-4 py-2 text-sm ${
              tool === "eraser"
                ? "bg-blue-600 text-white"
                : "bg-white/5 text-gray-300"
            }`}
          >
            🧹 Eraser
          </button>

          <div className="mx-1 h-7 border-l border-white/10" />

          <label className="flex cursor-pointer items-center gap-2 text-xs text-gray-300">
            Color

            <input
              type="color"
              value={color}
              onChange={(e) => {
                setColor(e.target.value);
                setTool("pen");
              }}
              className="h-9 w-9 cursor-pointer rounded-lg border-0 bg-transparent"
            />
          </label>

          <div className="flex items-center gap-2 text-xs text-gray-300">
            Size

            <input
              type="range"
              min="1"
              max="40"
              value={brushSize}
              onChange={(e) => setBrushSize(Number(e.target.value))}
              className="w-20 accent-blue-500"
            />

            <span>{brushSize}px</span>
          </div>

          <div className="ml-auto flex items-center gap-2">

            <button
              onClick={undo}
              disabled={historyIndex <= 0}
              className="rounded-lg bg-white/10 px-3 py-2 text-sm disabled:opacity-30"
            >
              ↶ Undo
            </button>

            <button
              onClick={redo}
              disabled={historyIndex >= history.length - 1}
              className="rounded-lg bg-white/10 px-3 py-2 text-sm disabled:opacity-30"
            >
              ↷ Redo
            </button>

            <button
              onClick={clearCanvas}
              className="rounded-lg bg-red-500/10 px-3 py-2 text-sm text-red-400 hover:bg-red-500/20"
            >
              🗑 Clear
            </button>

          </div>

        </div>

        {/* CANVAS */}

        <div className="flex-1 overflow-auto bg-[#27272a] p-3 sm:p-5">

          <canvas
            ref={canvasRef}
            width={1200}
            height={650}
            onPointerDown={startDrawing}
            onPointerMove={draw}
            onPointerUp={stopDrawing}
            onPointerCancel={stopDrawing}
            onLostPointerCapture={stopDrawing}
            className="mx-auto block w-full cursor-crosshair rounded-xl bg-white shadow-lg touch-none"
            style={{
              maxHeight: "60vh",
              objectFit: "contain",
            }}
          />

          <p className="mt-3 text-center text-xs text-gray-500">
            Draw using your mouse, touch screen or stylus.
          </p>

        </div>

        {/* FOOTER */}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/10 p-4">

          <button
            onClick={downloadSketch}
            className="rounded-xl border border-white/10 px-4 py-3 text-sm text-gray-300 hover:bg-white/10"
          >
            ⬇ Download PNG
          </button>

          <button
            onClick={attachSketch}
            className="rounded-xl bg-blue-600 px-6 py-3 text-sm font-semibold text-white shadow-lg transition hover:bg-blue-500"
          >
            ✦ Attach to NEXORA AI
          </button>

        </div>

      </div>

    </div>
  );
}