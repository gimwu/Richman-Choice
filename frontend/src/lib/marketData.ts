export type PricePoint = {
  date: string;
  close: number;
};

export type Asset = {
  id: string;
  name: string;
  symbol: string;
  market: string;
};

export type AssetGroupMember = {
  memberId: string;
  weight: number;
};

export type AssetGroup = {
  id: string;
  name: string;
  members: AssetGroupMember[];
};

export type Comparable = {
  id: string;
  name: string;
  type: "asset" | "group";
};

const DAY_MS = 24 * 60 * 60 * 1000;

function mulberry32(seed: number) {
  return function random() {
    let t = (seed += 0x6d2b79f5);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function toISODate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function generateSeries(params: {
  seed: number;
  days: number;
  basePrice: number;
  drift: number;
  volatility: number;
}): PricePoint[] {
  const { seed, days, basePrice, drift, volatility } = params;
  const random = mulberry32(seed);
  const start = new Date(Date.now() - (days - 1) * DAY_MS);
  const series: PricePoint[] = [];

  let price = basePrice;
  for (let i = 0; i < days; i += 1) {
    const noise = (random() - 0.5) * volatility;
    price = Math.max(0.5, price * (1 + drift + noise));
    const date = new Date(start.getTime() + i * DAY_MS);
    series.push({
      date: toISODate(date),
      close: Number(price.toFixed(4)),
    });
  }

  return series;
}

export const ASSETS: Asset[] = [
  { id: "a_cn_hs300", name: "沪深300", symbol: "000300.SH", market: "A股" },
  { id: "a_us_spy", name: "S&P 500 ETF", symbol: "SPY", market: "美股" },
  { id: "a_btc", name: "Bitcoin", symbol: "BTC", market: "Crypto" },
  { id: "a_eth", name: "Ethereum", symbol: "ETH", market: "Crypto" },
];

export const DEFAULT_GROUPS: AssetGroup[] = [
  {
    id: "g_balanced",
    name: "稳健组合",
    members: [
      { memberId: "a_cn_hs300", weight: 0.4 },
      { memberId: "a_us_spy", weight: 0.4 },
      { memberId: "a_btc", weight: 0.1 },
      { memberId: "a_eth", weight: 0.1 },
    ],
  },
  {
    id: "g_crypto_focus",
    name: "加密偏重组合",
    members: [
      { memberId: "a_btc", weight: 0.6 },
      { memberId: "a_eth", weight: 0.3 },
      { memberId: "a_us_spy", weight: 0.1 },
    ],
  },
];

export function getMockAssetSeries(): Record<string, PricePoint[]> {
  return {
    a_cn_hs300: generateSeries({
      seed: 301,
      days: 500,
      basePrice: 100,
      drift: 0.0002,
      volatility: 0.009,
    }),
    a_us_spy: generateSeries({
      seed: 500,
      days: 500,
      basePrice: 100,
      drift: 0.00035,
      volatility: 0.008,
    }),
    a_btc: generateSeries({
      seed: 777,
      days: 500,
      basePrice: 100,
      drift: 0.0007,
      volatility: 0.03,
    }),
    a_eth: generateSeries({
      seed: 888,
      days: 500,
      basePrice: 100,
      drift: 0.00075,
      volatility: 0.036,
    }),
  };
}

export function normalizeWeights(values: Record<string, number>): AssetGroupMember[] {
  const positiveEntries = Object.entries(values).filter(([, v]) => v > 0);
  const total = positiveEntries.reduce((sum, [, v]) => sum + v, 0);
  if (total <= 0) {
    return [];
  }

  return positiveEntries.map(([memberId, weight]) => ({
    memberId,
    weight: weight / total,
  }));
}

