"use client";

/**
 * PortfolioSummary — interactive card for human-in-the-loop portfolio confirmation.
 *
 * Features:
 * - Lists each fund with name, amount, currency, percentage
 * - Per-fund "Editar" and "Eliminar" action buttons
 * - "Agregar fondo" button below the list
 * - Prominent "Confirmar portafolio" button
 * - Edit mode: inline inputs per row
 * - Delete: confirmation dialog
 * - Confirm: sends "Confirmo mi portafolio" via the runtime's append()
 * - After confirm: card becomes read-only, shows "✓ Confirmado" badge
 */

import { type Dispatch, type SetStateAction, useState } from "react";
import { useThreadRuntime } from "@assistant-ui/react";
import { PencilIcon, Trash2Icon, PlusIcon, CheckIcon } from "lucide-react";
import type { PortfolioFund } from "@/components/portfolio/portfolio-context";

// ---------------------------------------------------------------------------
// Formatters
// ---------------------------------------------------------------------------

function formatMoney(amount: number, currency: "PEN" | "USD"): string {
  const symbol = currency === "PEN" ? "S/ " : "$ ";
  return `${symbol}${amount.toLocaleString("es-PE", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  })}`;
}

// ---------------------------------------------------------------------------
// Types for local state
// ---------------------------------------------------------------------------

type LocalFund = PortfolioFund & { id: string };

type EditState = {
  name: string;
  amount: string;
  currency: "PEN" | "USD";
};

// ---------------------------------------------------------------------------
// Delete confirmation dialog
// ---------------------------------------------------------------------------

function DeleteConfirmDialog({
  fundName,
  onConfirm,
  onCancel,
}: {
  fundName: string;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="flex items-center gap-2 rounded-lg bg-red-50 border border-red-100 px-3 py-2 text-xs">
      <span className="text-red-700">
        ¿Eliminar <strong>{fundName}</strong>?
      </span>
      <button
        type="button"
        onClick={onConfirm}
        className="rounded bg-red-600 px-2 py-0.5 text-white hover:bg-red-700 transition-colors"
      >
        Eliminar
      </button>
      <button
        type="button"
        onClick={onCancel}
        className="rounded bg-white border border-slate-200 px-2 py-0.5 text-[#64748B] hover:bg-slate-50 transition-colors"
      >
        Cancelar
      </button>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Fund row — view mode
// ---------------------------------------------------------------------------

function FundViewRow({
  fund,
  confirmed,
  onEdit,
  onDelete,
}: {
  fund: LocalFund;
  confirmed: boolean;
  onEdit: () => void;
  onDelete: () => void;
}) {
  return (
    <div className="flex items-center gap-2 py-2">
      <div className="flex-1 min-w-0">
        <p className="truncate text-sm font-medium text-[#1E293B]">
          {fund.name}
        </p>
        <p className="tabular-nums text-xs text-[#64748B]">
          {formatMoney(fund.amount, fund.currency)}{" "}
          <span className="text-[#64748B]">·</span>{" "}
          <span>{fund.percentage.toFixed(1)}%</span>
        </p>
      </div>

      {!confirmed && (
        <div className="flex shrink-0 items-center gap-1">
          <button
            type="button"
            onClick={onEdit}
            aria-label={`Editar ${fund.name}`}
            className="flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-[#64748B] transition-colors hover:border-[#1A365D] hover:text-[#1A365D]"
          >
            <PencilIcon className="h-3 w-3" aria-hidden="true" />
            Editar
          </button>
          <button
            type="button"
            onClick={onDelete}
            aria-label={`Eliminar ${fund.name}`}
            className="flex items-center gap-1 rounded-md border border-slate-200 bg-white px-2 py-1 text-xs text-red-500 transition-colors hover:border-red-300 hover:bg-red-50"
          >
            <Trash2Icon className="h-3 w-3" aria-hidden="true" />
            Eliminar
          </button>
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Fund row — edit mode
// ---------------------------------------------------------------------------

function FundEditRow({
  draft,
  onSave,
  onCancel,
  onChange,
}: {
  draft: EditState;
  onSave: () => void;
  onCancel: () => void;
  onChange: (field: keyof EditState, value: string) => void;
}) {
  return (
    <div className="flex flex-col gap-2 rounded-lg border border-[#1A365D]/20 bg-blue-50 p-2">
      <input
        type="text"
        value={draft.name}
        onChange={(e) => onChange("name", e.target.value)}
        placeholder="Nombre del fondo"
        className="w-full rounded border border-slate-200 bg-white px-2 py-1 text-sm text-[#1E293B] focus:border-[#1A365D] focus:outline-none"
      />
      <div className="flex gap-2">
        <input
          type="number"
          value={draft.amount}
          onChange={(e) => onChange("amount", e.target.value)}
          placeholder="Monto"
          min={0}
          className="flex-1 rounded border border-slate-200 bg-white px-2 py-1 text-sm tabular-nums text-[#1E293B] focus:border-[#1A365D] focus:outline-none"
        />
        <select
          value={draft.currency}
          onChange={(e) => onChange("currency", e.target.value)}
          className="rounded border border-slate-200 bg-white px-2 py-1 text-sm text-[#1E293B] focus:border-[#1A365D] focus:outline-none"
        >
          <option value="PEN">PEN</option>
          <option value="USD">USD</option>
        </select>
      </div>
      <div className="flex gap-2">
        <button
          type="button"
          onClick={onSave}
          className="flex-1 rounded-md bg-[#1A365D] px-3 py-1 text-xs font-medium text-white transition-colors hover:bg-[#1e4080]"
        >
          Guardar
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-md border border-slate-200 bg-white px-3 py-1 text-xs text-[#64748B] transition-colors hover:bg-slate-50"
        >
          Cancelar
        </button>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Props
// ---------------------------------------------------------------------------

export interface PortfolioSummaryProps {
  funds: PortfolioFund[];
  confirmed: boolean;
  onEdit?: (index: number, updated: PortfolioFund) => void;
  onDelete?: (index: number) => void;
  onAdd?: (fund: PortfolioFund) => void;
  onConfirm?: () => void;
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export function PortfolioSummary({
  funds: initialFunds,
  confirmed: initialConfirmed,
}: PortfolioSummaryProps) {
  const threadRuntime = useThreadRuntime();

  const [localFunds, setLocalFunds] = useState<LocalFund[]>(() =>
    initialFunds.map((f, i) => ({ ...f, id: `fund-${i}-${f.name}` })),
  );
  const [confirmed, setConfirmed] = useState(initialConfirmed);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState<EditState>({
    name: "",
    amount: "",
    currency: "PEN",
  });
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [addingNew, setAddingNew] = useState(false);
  const [newFundDraft, setNewFundDraft] = useState<EditState>({
    name: "",
    amount: "",
    currency: "PEN",
  });

  // ------ Edit handlers ------

  const startEdit = (fund: LocalFund) => {
    setEditingId(fund.id);
    setEditDraft({
      name: fund.name,
      amount: String(fund.amount),
      currency: fund.currency,
    });
  };

  const saveEdit = () => {
    if (!editingId) return;
    const amount = parseFloat(editDraft.amount);
    if (!editDraft.name.trim() || isNaN(amount)) return;

    setLocalFunds((prev) =>
      prev.map((f) =>
        f.id === editingId
          ? { ...f, name: editDraft.name.trim(), amount, currency: editDraft.currency }
          : f,
      ),
    );
    setEditingId(null);

    // Notify agent
    threadRuntime.append({
      role: "user",
      content: [
        {
          type: "text",
          text: `He actualizado el fondo "${editDraft.name.trim()}" a ${editDraft.currency} ${amount}.`,
        },
      ],
    });
  };

  // ------ Delete handlers ------

  const confirmDelete = () => {
    if (!deletingId) return;
    const fund = localFunds.find((f) => f.id === deletingId);
    setLocalFunds((prev) => prev.filter((f) => f.id !== deletingId));
    setDeletingId(null);

    if (fund) {
      threadRuntime.append({
        role: "user",
        content: [
          {
            type: "text",
            text: `He eliminado el fondo "${fund.name}" del portafolio.`,
          },
        ],
      });
    }
  };

  // ------ Add handlers ------

  const saveNewFund = () => {
    const amount = parseFloat(newFundDraft.amount);
    if (!newFundDraft.name.trim() || isNaN(amount)) return;

    const totalAmount = localFunds.reduce((sum, f) => sum + f.amount, 0) + amount;
    const newFund: LocalFund = {
      id: `fund-new-${Date.now()}`,
      name: newFundDraft.name.trim(),
      amount,
      currency: newFundDraft.currency,
      percentage: totalAmount > 0 ? (amount / totalAmount) * 100 : 0,
    };

    // Recalculate percentages
    const allFunds = [...localFunds, newFund];
    const total = allFunds.reduce((sum, f) => sum + f.amount, 0);
    const updated = allFunds.map((f) => ({
      ...f,
      percentage: total > 0 ? (f.amount / total) * 100 : 0,
    }));

    setLocalFunds(updated);
    setAddingNew(false);
    setNewFundDraft({ name: "", amount: "", currency: "PEN" });

    threadRuntime.append({
      role: "user",
      content: [
        {
          type: "text",
          text: `He agregado el fondo "${newFund.name}" (${newFund.currency} ${amount}) al portafolio.`,
        },
      ],
    });
  };

  // ------ Confirm handler ------

  const handleConfirm = () => {
    setConfirmed(true);
    threadRuntime.append({
      role: "user",
      content: [{ type: "text", text: "Confirmo mi portafolio" }],
    });
  };

  // ------ Draft change helper ------

  const updateDraft = (
    setter: Dispatch<SetStateAction<EditState>>,
  ) => (field: keyof EditState, value: string) => {
    setter((prev) => ({ ...prev, [field]: value }));
  };

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-100 bg-[#F8FAFC] px-4 py-3">
        <h3 className="text-sm font-semibold text-[#1A365D]">
          Resumen de portafolio
        </h3>
        {confirmed && (
          <span className="inline-flex items-center gap-1 rounded-full bg-green-50 px-2.5 py-0.5 text-xs font-medium text-green-700">
            <CheckIcon className="h-3 w-3" aria-hidden="true" />
            Confirmado
          </span>
        )}
      </div>

      {/* Fund list */}
      <div className="flex flex-col divide-y divide-slate-100 px-4">
        {localFunds.map((fund) => (
          <div key={fund.id}>
            {editingId === fund.id ? (
              <div className="py-2">
                <FundEditRow
                  draft={editDraft}
                  onSave={saveEdit}
                  onCancel={() => setEditingId(null)}
                  onChange={updateDraft(setEditDraft)}
                />
              </div>
            ) : deletingId === fund.id ? (
              <div className="py-2">
                <DeleteConfirmDialog
                  fundName={fund.name}
                  onConfirm={confirmDelete}
                  onCancel={() => setDeletingId(null)}
                />
              </div>
            ) : (
              <FundViewRow
                fund={fund}
                confirmed={confirmed}
                onEdit={() => startEdit(fund)}
                onDelete={() => setDeletingId(fund.id)}
              />
            )}
          </div>
        ))}
      </div>

      {/* Add new fund */}
      {!confirmed && (
        <div className="px-4">
          {addingNew ? (
            <FundEditRow
              draft={newFundDraft}
              onSave={saveNewFund}
              onCancel={() => setAddingNew(false)}
              onChange={updateDraft(setNewFundDraft)}
            />
          ) : (
            <button
              type="button"
              onClick={() => setAddingNew(true)}
              className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-dashed border-slate-300 py-2 text-xs text-[#64748B] transition-colors hover:border-[#1A365D] hover:text-[#1A365D]"
            >
              <PlusIcon className="h-3.5 w-3.5" aria-hidden="true" />
              Agregar fondo
            </button>
          )}
        </div>
      )}

      {/* Confirm button */}
      <div className="border-t border-slate-100 px-4 py-3">
        {confirmed ? (
          <p className="text-center text-xs text-[#64748B]">
            Portafolio enviado al agente para análisis.
          </p>
        ) : (
          <button
            type="button"
            onClick={handleConfirm}
            disabled={localFunds.length === 0}
            className="w-full rounded-lg bg-[#1A365D] py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-[#1e4080] disabled:cursor-not-allowed disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-[#1A365D] focus:ring-offset-2"
          >
            Confirmar portafolio
          </button>
        )}
      </div>
    </div>
  );
}
