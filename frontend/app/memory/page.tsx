"use client";

import { useEffect, useState } from "react";
import { API_BASE, apiFetch } from "@/lib/auth";

const API_URL = API_BASE;

interface Memory {
  id: number;
  memory: string;
  created_at: string;
}

export default function MemoryDashboard() {
  const [memories, setMemories] = useState<Memory[]>([]);
  const [search, setSearch] = useState("");
  const [newMemory, setNewMemory] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editingText, setEditingText] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function loadMemories() {
    try {
      setError("");

      const response = await apiFetch(`${API_URL}/memories/`);

      if (!response.ok) {
        throw new Error("Failed to load memories");
      }

      const data = await response.json();
      setMemories(data.memories || []);
    } catch {
      setError("Backend connection failed. Check your server.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadMemories();
  }, []);

  async function addMemory() {
    if (!newMemory.trim()) return;

    try {
      setSaving(true);
      setError("");

      const response = await apiFetch(`${API_URL}/memories/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          memory: newMemory.trim(),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not add memory");
      }

      setNewMemory("");
      await loadMemories();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Something went wrong"
      );
    } finally {
      setSaving(false);
    }
  }

  async function updateMemory(id: number) {
    if (!editingText.trim()) return;

    try {
      setSaving(true);
      setError("");

      const response = await apiFetch(`${API_URL}/memories/${id}`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          memory: editingText.trim(),
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not update memory");
      }

      setEditingId(null);
      setEditingText("");
      await loadMemories();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Something went wrong"
      );
    } finally {
      setSaving(false);
    }
  }

  async function deleteMemory(id: number) {
    const confirmDelete = window.confirm(
      "Are you sure you want to delete this memory?"
    );

    if (!confirmDelete) return;

    try {
      setError("");

      const response = await apiFetch(`${API_URL}/memories/${id}`, {
        method: "DELETE",
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not delete memory");
      }

      await loadMemories();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Something went wrong"
      );
    }
  }

  const filteredMemories = memories.filter((item) =>
    item.memory.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <main className="min-h-screen bg-[#080b14] text-white">
      <div className="mx-auto max-w-6xl px-5 py-10 md:px-10">

        {/* HEADER */}
        <header className="mb-10 flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="mb-2 text-sm font-semibold tracking-[0.3em] text-cyan-400">
              NEXORA AI
            </p>

            <h1 className="text-3xl font-bold md:text-4xl">
              Memory Dashboard
            </h1>

            <p className="mt-2 text-sm text-gray-400">
              Manage everything your AI remembers.
            </p>
          </div>

          <a
            href="/"
            className="rounded-xl border border-white/10 bg-white/5 px-5 py-3 text-sm transition hover:bg-white/10"
          >
            ← Back to Chat
          </a>
        </header>

        {/* ERROR */}
        {error && (
          <div className="mb-6 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300">
            {error}
          </div>
        )}

        {/* STATS */}
        <section className="mb-8 grid gap-5 md:grid-cols-2">
          <div className="rounded-2xl border border-cyan-500/20 bg-gradient-to-br from-cyan-500/10 to-blue-500/5 p-6">
            <p className="text-sm text-gray-400">Total Memories</p>

            <h2 className="mt-3 text-4xl font-bold text-cyan-400">
              {memories.length}
            </h2>

            <p className="mt-2 text-xs text-gray-500">
              Saved in your database
            </p>
          </div>

          <div className="rounded-2xl border border-purple-500/20 bg-gradient-to-br from-purple-500/10 to-blue-500/5 p-6">
            <p className="text-sm text-gray-400">Memory System</p>

            <h2 className="mt-3 text-2xl font-bold text-purple-400">
              {loading ? "Loading..." : "Active"}
            </h2>

            <p className="mt-2 text-xs text-gray-500">
              Connected to NEXORA Database
            </p>
          </div>
        </section>

        {/* ADD MEMORY */}
        <section className="mb-8 rounded-2xl border border-white/10 bg-[#111827] p-6">
          <h2 className="mb-4 text-lg font-semibold">
            + Add New Memory
          </h2>

          <div className="flex flex-col gap-3 md:flex-row">
            <input
              value={newMemory}
              onChange={(e) => setNewMemory(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") addMemory();
              }}
              placeholder="Example: My favorite programming language is Python"
              className="min-w-0 flex-1 rounded-xl border border-white/10 bg-[#080b14] px-4 py-3 text-sm outline-none transition focus:border-cyan-400"
            />

            <button
              onClick={addMemory}
              disabled={saving || !newMemory.trim()}
              className="rounded-xl bg-cyan-500 px-7 py-3 text-sm font-semibold text-black transition hover:bg-cyan-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save Memory"}
            </button>
          </div>
        </section>

        {/* MEMORY LIST */}
        <section className="rounded-2xl border border-white/10 bg-[#111827] p-6">

          <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-xl font-bold">
                Your Memories
              </h2>

              <p className="mt-1 text-sm text-gray-400">
                View, edit and manage saved information.
              </p>
            </div>

            <button
              onClick={loadMemories}
              className="rounded-lg border border-white/10 px-4 py-2 text-sm transition hover:bg-white/10"
            >
              ↻ Refresh
            </button>
          </div>

          {/* SEARCH */}
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="🔍 Search memories..."
            className="mb-6 w-full rounded-xl border border-white/10 bg-[#080b14] px-4 py-3 text-sm outline-none transition focus:border-cyan-400"
          />

          {/* LOADING */}
          {loading && (
            <p className="py-10 text-center text-gray-400">
              Loading memories...
            </p>
          )}

          {/* EMPTY */}
          {!loading && filteredMemories.length === 0 && (
            <div className="py-12 text-center">
              <div className="mb-3 text-4xl">🧠</div>

              <p className="font-semibold">
                No memories found
              </p>

              <p className="mt-2 text-sm text-gray-500">
                Add a new memory or try another search.
              </p>
            </div>
          )}

          {/* LIST */}
          <div className="space-y-4">
            {filteredMemories.map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-white/10 bg-[#080b14] p-5 transition hover:border-cyan-500/30"
              >
                {editingId === item.id ? (
                  <div className="space-y-3">
                    <input
                      value={editingText}
                      onChange={(e) => setEditingText(e.target.value)}
                      className="w-full rounded-lg border border-cyan-500/30 bg-[#111827] px-4 py-3 text-sm outline-none"
                    />

                    <div className="flex gap-3">
                      <button
                        onClick={() => updateMemory(item.id)}
                        disabled={saving}
                        className="rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-black disabled:opacity-50"
                      >
                        Save
                      </button>

                      <button
                        onClick={() => setEditingId(null)}
                        className="rounded-lg bg-white/10 px-4 py-2 text-sm"
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div className="flex min-w-0 flex-1 gap-3">
                        <span className="text-xl">🧠</span>

                        <div className="min-w-0">
                          <p className="break-words text-sm leading-7 text-gray-200">
                            {item.memory}
                          </p>

                          <p className="mt-2 text-xs text-gray-500">
                            Memory ID: {item.id}
                            {item.created_at
                              ? ` • ${new Date(item.created_at + "Z").toLocaleString()}`
                              : ""}
                          </p>
                        </div>
                      </div>

                      <div className="flex gap-2">
                        <button
                          onClick={() => {
                            setEditingId(item.id);
                            setEditingText(item.memory);
                          }}
                          className="rounded-lg border border-cyan-500/20 px-3 py-2 text-xs text-cyan-400 transition hover:bg-cyan-500/10"
                        >
                          Edit
                        </button>

                        <button
                          onClick={() => deleteMemory(item.id)}
                          className="rounded-lg border border-red-500/20 px-3 py-2 text-xs text-red-400 transition hover:bg-red-500/10"
                        >
                          Delete
                        </button>
                      </div>
                    </div>
                  </>
                )}
              </div>
            ))}
          </div>

        </section>

        {/* FOOTER */}
        <footer className="mt-8 text-center text-xs text-gray-600">
          NEXORA AI • Intelligent Memory Management System
        </footer>

      </div>
    </main>
  );
}