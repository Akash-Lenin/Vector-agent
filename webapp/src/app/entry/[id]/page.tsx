"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { supabase } from "@/lib/supabase";
import { VocRow, VOC_FIELDS } from "@/lib/types";
import Link from "next/link";

function emptyRow(): Partial<VocRow> {
  const row: Record<string, unknown> = {};
  for (const f of VOC_FIELDS) {
    if (f.type === "number") row[f.key] = null;
    else if (f.type === "date") row[f.key] = "";
    else row[f.key] = "";
  }
  return row as Partial<VocRow>;
}

export default function EntryPage() {
  const params = useParams();
  const router = useRouter();
  const isNew = params.id === "new";
  const entryId = isNew ? null : Number(params.id);

  const [form, setForm] = useState<Partial<VocRow>>(emptyRow());
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    if (!isNew && entryId) {
      setLoading(true);
      supabase
        .from("voc_tb_1")
        .select("*")
        .eq("id", entryId)
        .single()
        .then(({ data, error: fetchError }) => {
          if (fetchError || !data) {
            setError("Entry not found.");
          } else {
            setForm(data as VocRow);
          }
          setLoading(false);
        });
    }
  }, [isNew, entryId]);

  function setValue(key: keyof VocRow, value: unknown) {
    setForm((prev) => ({ ...prev, [key]: value }));
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");

    // Strip id, created_at, updated_at for insert
    const payload = { ...form };
    if (isNew) {
      delete payload.id;
      delete payload.created_at;
      delete payload.updated_at;
    }

    // Clean empty strings to null for date and number fields
    for (const f of VOC_FIELDS) {
      const key = f.key as keyof typeof payload;
      if ((f.type === "date" || f.type === "number") && payload[key] === "") {
        (payload as Record<string, unknown>)[key] = null;
      }
    }

    if (isNew) {
      const { error: insertError } = await supabase.from("voc_tb_1").insert(payload);
      if (insertError) {
        setError(insertError.message);
      } else {
        setSuccess("Entry created.");
        setTimeout(() => router.push("/"), 800);
      }
    } else {
      const { error: updateError } = await supabase
        .from("voc_tb_1")
        .update(payload)
        .eq("id", entryId!);
      if (updateError) {
        setError(updateError.message);
      } else {
        setSuccess("Entry updated.");
        setTimeout(() => router.push("/"), 800);
      }
    }
    setSaving(false);
  }

  async function handleDelete() {
    if (!entryId || !confirm("Delete this entry?")) return;
    const { error: delError } = await supabase.from("voc_tb_1").delete().eq("id", entryId);
    if (delError) {
      setError(delError.message);
    } else {
      router.push("/");
    }
  }

  if (loading) {
    return (
      <div className="px-6 py-12 text-center text-gray-400">Loading...</div>
    );
  }

  return (
    <div className="px-6 py-6 max-w-3xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <Link href="/" className="text-sm text-gray-500 hover:text-gray-800">
            ← Back to dashboard
          </Link>
          <h1 className="text-2xl font-semibold mt-1">
            {isNew ? "New VOC Entry" : "Edit Entry"}
          </h1>
        </div>
        {!isNew && (
          <button
            onClick={handleDelete}
            className="text-sm text-red-600 hover:text-red-800 border border-red-200 px-3 py-1.5 rounded-lg hover:bg-red-50 transition-colors"
          >
            Delete
          </button>
        )}
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded-lg mb-4 text-sm">
          {error}
        </div>
      )}
      {success && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 px-4 py-3 rounded-lg mb-4 text-sm">
          {success}
        </div>
      )}

      <form onSubmit={handleSubmit} className="bg-white rounded-xl border border-gray-200 shadow-sm">
        <div className="p-6 space-y-5">
          {VOC_FIELDS.map((field) => (
            <div key={field.key}>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                {field.label}
                {field.required && <span className="text-red-500 ml-0.5">*</span>}
              </label>

              {field.type === "select" ? (
                <select
                  value={(form[field.key] as string) ?? ""}
                  onChange={(e) => setValue(field.key, e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  required={field.required}
                >
                  <option value="">Select...</option>
                  {field.options?.map((opt) => (
                    <option key={opt} value={opt}>
                      {opt}
                    </option>
                  ))}
                </select>
              ) : field.type === "textarea" ? (
                <textarea
                  value={(form[field.key] as string) ?? ""}
                  onChange={(e) => setValue(field.key, e.target.value)}
                  rows={3}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-y"
                  required={field.required}
                />
              ) : field.type === "number" ? (
                <input
                  type="number"
                  value={form[field.key] != null ? String(form[field.key]) : ""}
                  onChange={(e) =>
                    setValue(field.key, e.target.value === "" ? null : Number(e.target.value))
                  }
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  required={field.required}
                />
              ) : field.type === "date" ? (
                <input
                  type="date"
                  value={(form[field.key] as string) ?? ""}
                  onChange={(e) => setValue(field.key, e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  required={field.required}
                />
              ) : (
                <input
                  type="text"
                  value={(form[field.key] as string) ?? ""}
                  onChange={(e) => setValue(field.key, e.target.value)}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                  required={field.required}
                />
              )}
            </div>
          ))}
        </div>

        <div className="border-t border-gray-200 px-6 py-4 flex items-center justify-end gap-3">
          <Link
            href="/"
            className="text-sm text-gray-600 hover:text-gray-800 px-4 py-2"
          >
            Cancel
          </Link>
          <button
            type="submit"
            disabled={saving}
            className="bg-blue-600 text-white px-5 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {saving ? "Saving..." : isNew ? "Create Entry" : "Save Changes"}
          </button>
        </div>
      </form>
    </div>
  );
}
