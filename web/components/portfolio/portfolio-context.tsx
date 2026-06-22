"use client";

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from "react";

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export type PortfolioFund = {
  name: string;
  amount: number;
  currency: "PEN" | "USD";
  percentage: number;
};

export type InvestigationStatus = "pending" | "investigating" | "done";

export type PortfolioState = {
  funds: PortfolioFund[];
  confirmed: boolean;
  investigationStatus: Map<string, InvestigationStatus>;
};

type PortfolioContextValue = PortfolioState & {
  setFunds: (funds: PortfolioFund[]) => void;
  setConfirmed: (confirmed: boolean) => void;
  updateInvestigationStatus: (
    fundName: string,
    status: InvestigationStatus,
  ) => void;
};

// ---------------------------------------------------------------------------
// Context
// ---------------------------------------------------------------------------

const PortfolioContext = createContext<PortfolioContextValue | null>(null);

// ---------------------------------------------------------------------------
// Provider
// ---------------------------------------------------------------------------

export function PortfolioProvider({ children }: { children: ReactNode }) {
  const [funds, setFundsState] = useState<PortfolioFund[]>([]);
  const [confirmed, setConfirmedState] = useState(false);
  const [investigationStatus, setInvestigationStatus] = useState<
    Map<string, InvestigationStatus>
  >(new Map());

  const setFunds = useCallback((newFunds: PortfolioFund[]) => {
    setFundsState(newFunds);
  }, []);

  const setConfirmed = useCallback((value: boolean) => {
    setConfirmedState(value);
  }, []);

  const updateInvestigationStatus = useCallback(
    (fundName: string, status: InvestigationStatus) => {
      setInvestigationStatus((prev) => {
        const next = new Map(prev);
        next.set(fundName, status);
        return next;
      });
    },
    [],
  );

  const value = useMemo<PortfolioContextValue>(
    () => ({
      funds,
      confirmed,
      investigationStatus,
      setFunds,
      setConfirmed,
      updateInvestigationStatus,
    }),
    [
      funds,
      confirmed,
      investigationStatus,
      setFunds,
      setConfirmed,
      updateInvestigationStatus,
    ],
  );

  return (
    <PortfolioContext.Provider value={value}>
      {children}
    </PortfolioContext.Provider>
  );
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function usePortfolio(): PortfolioContextValue {
  const ctx = useContext(PortfolioContext);
  if (!ctx) {
    throw new Error("usePortfolio must be used within a PortfolioProvider");
  }
  return ctx;
}
