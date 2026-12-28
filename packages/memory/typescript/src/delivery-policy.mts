import type { DeliveryMode } from "./storage.mjs";

export interface DeliveryBudgets {
  alwaysOnMaxChars: number;
  alwaysOnItemMaxChars: number;
  indexMaxChars: number;
  perTurnMaxChars: number;
  perTurnMaxItems: number;
  perTurnItemMaxChars: number;
}

export interface DeliveryPolicy {
  layerDefaults: Readonly<Record<string, DeliveryMode>>;
  oversizedAlwaysOn?: Readonly<Record<string, "per_turn" | "index_only">>;
  sourceDefault: DeliveryMode;
  fallbackMode: DeliveryMode;
  budgets: DeliveryBudgets;
}

export const DEFAULT_DELIVERY_POLICY: DeliveryPolicy = {
  layerDefaults: {},
  sourceDefault: "pull_only",
  fallbackMode: "per_turn",
  budgets: {
    alwaysOnMaxChars: 2400,
    alwaysOnItemMaxChars: 240,
    indexMaxChars: 1400,
    perTurnMaxChars: 6000,
    perTurnMaxItems: 8,
    perTurnItemMaxChars: 900,
  },
};

export type DeliveryOverrides = Partial<Omit<DeliveryPolicy, "budgets">> & {
  budgets?: Partial<DeliveryBudgets>;
};

export function mergeDeliveryPolicy(
  override?: DeliveryOverrides,
  base: DeliveryPolicy = DEFAULT_DELIVERY_POLICY,
): DeliveryPolicy {
  if (!override) return base;
  return {
    layerDefaults: {
      ...base.layerDefaults,
      ...(override.layerDefaults ?? {}),
    },
    oversizedAlwaysOn: {
      ...base.oversizedAlwaysOn,
      ...override.oversizedAlwaysOn,
    },
    sourceDefault: override.sourceDefault ?? base.sourceDefault,
    fallbackMode: override.fallbackMode ?? base.fallbackMode,
    budgets: {
      ...base.budgets,
      ...(override.budgets ?? {}),
    },
  };
}
