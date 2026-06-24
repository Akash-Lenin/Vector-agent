"use client";

import { useEffect, useState, useCallback } from "react";
import { supabase } from "@/lib/supabase";
import { VocRow, VOC_FIELDS } from "@/lib/types";
import Link from "next/link";

const TABLE_COLUMNS = VOC_FIELDS.filter((f) => f.tableVisible);

const HEALTH_COLORS: Record<string, string> = {
  Green: "bg-emerald-100 text-emerald-800",
  Yellow: "bg-amber-100 text-amber-800",
  Red: "bg-red-100 text-red-800",
};

const PRIORITY_COLORS: Record<string, string> = {
  Critical: "bg-red-100 text-red-800",
  High: "bg-orange-100 text-orange-800",
  Medium: "bg-blue-100 text-blue-800",
  Low: "bg-gray-100 text-gray-600",
};

const STATUS_COLORS: Record<string, string> = {
  Open: "bg-blue-100 text-blue-800",
  "In Progress": "bg-yellow-100 text-yellow-800",
  Resolved: "bg-emerald-100 text-emerald-800",
  Closed: "bg-gray-100 text-gray-600",
  "Won't Fix": "bg-gray-200 text-gray-500",
};

function Badge({ value, colorMap }: { value: string; colorMap: Record<string, string> }) {
  const cls = colorMap[value] || "bg-gray-100 text-gray-700";
  return (
    <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-medium ${cls}`}>
      {value || "—"}
    </span>
  );
}

function CellValue({ field, value }: { field: (typeof TABLE_COLUMNS)[number]; value: unknown }) {
  const str = value != null ? String(value) : "";
  if (field.key === "health") return <Badge value={str} colorMap={HEALTH_COLORS} />;
  if (field.key === "priority") return <Badge value={str} colorMap={PRIORITY_COLORS} />;
  if (field.key === "status") return <Badge value={str} colorMap={STATUS_COLORS} />;
  if (field.key === "type_bug_enhancement") {
    const color = str === "Bug" ? "bg-red-50 text-red-700" : "bg-purple-50 text-purple-700";
    return <Badge value={str} colorMap={{ [str]: color }} />;
  }
  if (field.key === "acv" && value != null) {
    return <span className="font-mono text-sm">${Number(value).toLocaleString()}</span>;
  }
  if (field.type === "date" && str) {
    try {
      return <span className="text-sm">{new Date(str).toLocaleDateString()}</span>;
    } catch {
      return <span className="text-sm">{str}</span>;
    }
  }
  return <span className="text-sm">{str || "—"}</span>;
}

export default function DashboardPage() {
  const [rows, setRows] = useState<VocRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [filterHealth, setFilterHealth] = useState("");
  const [filterPriority, setFilterPriority] = useState("");
  const [filterStatus, setFilterStatus] = useState("");
  const [filterType, setFilterType] = useState("");
  const [sortCol, setSortCol] = useState<keyof VocRow>("account_name");
  const [sortAsc, setSortAsc] = useState(true);

  const fetchRows = useCallback(async () => {
    setLoading(true);
    let query = supabase.from("voc_tb_1").select("*").order("created_at", { ascending: false }).limit(500);

    if (filterHealth) query = query.eq("health", filterHealth);
    if (filterPriority) query = query.eq("priority", filterPriority);
    if (filterStatus) query = query.eq("status", filterStatus);
    if (filterType) query = query.eq("type_bug_enhancement", filterType);

    const { data, error } = await query;
    if (error) {
      console.error("Fetch error:", error);
      setRows([]);
    } else {
      setRows((data as VocRow[]) || []);
    }
    setLoading(false);
  }, [filterHealth, filterPriority, filterStatus, filterType]);

  useEffect(() => {
    fetchRows();
  }, [fetchRows]);

  const filtered = rows.filter((row) => {
    if (!search) return true;
    const q = search.toLowerCase();
    return TABLE_COLUMNS.some((col) => {
      const v = row[col.key];
      return v != null && String(v).toLowerCase().includes(q);
    });
  });

  const sorted = [...filtered].sort((a, b) => {
    const av = a[sortCol] ?? "";
    const bv = b[sortCol] ?? "";
    const cmp = String(av).localeCompare(String(bv), undefined, { numeric: true });
    return sortAsc ? cmp : -cmp;
  });

  function handleSort(col: keyof VocRow) {
    if (sortCol === col) {
      setSortAsc(!sortAsc);
    } else {
      setSortCol(col);
      setSortAsc(true);
    }
  }

  return (
    <div className="px-6 py-6 max-w-[1600px] mx-auto">
      {/* Top bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-semibold">VOC Tracker</h1>
          <p className="text-sm text-gray-500 mt-1">{sorted.length} entries</p>
        </div>
        <Link
          href="/entry/new"
          className="inline-flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition-colors"
        >
          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
          </svg>
          New Entry
        </Link>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-4">
        <input
          type="text"
          placeholder="Search across all fields..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="border border-gray-300 rounded-lg px-3 py-2 text-sm w-64 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
        />
        <select value={filterHealth} onChange={(e) => setFilterHealth(e.target.value)} className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
          <option value="">All Health</option>
          <option value="Green">Green</option>
          <option value="Yellow">Yellow</option>
          <option value="Red">Red</option>
        </select>
        <select value={filterPriority} onChange={(e) => setFilterPriority(e.target.value)} className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
          <option value="">All Priority</option>
          <option value="Critical">Critical</option>
          <option value="High">High</option>
          <option value="Medium">Medium</option>
          <option value="Low">Low</option>
        </select>
        <select value={filterStatus} onChange={(e) => setFilterStatus(e.target.value)} className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
          <option value="">All Status</option>
          <option value="Open">Open</option>
          <option value="In Progress">In Progress</option>
          <option value="Resolved">Resolved</option>
          <option value="Closed">Closed</option>
        </select>
        <select value={filterType} onChange={(e) => setFilterType(e.target.value)} className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500">
          <option value="">All Types</option>
          <option value="Bug">Bug</option>
          <option value="Enhancement">Enhancement</option>
        </select>
        {(filterHealth || filterPriority || filterStatus || filterType || search) && (
          <button
            onClick={() => {
              setSearch("");
              setFilterHealth("");
              setFilterPriority("");
              setFilterStatus("");
              setFilterType("");
            }}
            className="text-sm text-gray-500 hover:text-gray-800 underline"
          >
            Clear filters
          </button>
        )}
      </div>

      {/* Table */}
      <div className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="bg-gray-50 border-b border-gray-200">
                {TABLE_COLUMNS.map((col) => (
                  <th
                    key={col.key}
                    onClick={() => handleSort(col.key)}
                    className="px-4 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider cursor-pointer hover:text-gray-800 whitespace-nowrap select-none"
                  >
                    {col.label}
                    {sortCol === col.key && (
                      <span className="ml-1">{sortAsc ? "↑" : "↓"}</span>
                    )}
                  </th>
                ))}
                <th className="px-4 py-3 text-xs font-medium text-gray-500 uppercase tracking-wider w-16">
                  Edit
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {loading ? (
                <tr>
                  <td colSpan={TABLE_COLUMNS.length + 1} className="px-4 py-12 text-center text-gray-400">
                    Loading...
                  </td>
                </tr>
              ) : sorted.length === 0 ? (
                <tr>
                  <td colSpan={TABLE_COLUMNS.length + 1} className="px-4 py-12 text-center text-gray-400">
                    No entries found.{" "}
                    <Link href="/entry/new" className="text-blue-600 underline">
                      Add one
                    </Link>
                    .
                  </td>
                </tr>
              ) : (
                sorted.map((row) => (
                  <tr key={row.id ?? row.jira_ticket_number} className="hover:bg-gray-50 transition-colors">
                    {TABLE_COLUMNS.map((col) => (
                      <td key={col.key} className="px-4 py-3 max-w-[240px] truncate">
                        <CellValue field={col} value={row[col.key]} />
                      </td>
                    ))}
                    <td className="px-4 py-3">
                      <Link
                        href={`/entry/${row.id}`}
                        className="text-blue-600 hover:text-blue-800 text-sm"
                      >
                        Edit
                      </Link>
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
