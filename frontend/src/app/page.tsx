"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import type { ChartLine } from "@/components/TradingViewLikeChart";
import TradingViewLikeChart from "@/components/TradingViewLikeChart";
import {
  ASSETS,
  Comparable,
  DEFAULT_GROUPS,
  getMockAssetSeries,
  normalizeWeights,
  AssetGroup,
  PricePoint,
} from "@/lib/marketData";

type RangePreset = "7D" | "30D" | "YTD" | "1Y" | "CUSTOM";

type RankedItem = {
  id: string;
  name: string;
  type: "asset" | "group";
  returnPct: number;
};

const LINE_COLORS = [
  "#2563eb",
  "#16a34a",
  "#dc2626",
  "#7c3aed",
  "#d97706",
  "#0f766e",
  "#be123c",
  "#0891b2",
];

function getStartDateByPreset(preset: RangePreset): Date | null {
  const now = new Date();
  if (preset === "YTD") {
    return new Date(now.getFullYear(), 0, 1);
  }

  if (preset === "1Y") {
    return new Date(now.getTime() - 365 * 24 * 60 * 60 * 1000);
  }

  if (preset === "30D") {
    return new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000);
  }

  if (preset === "7D") {
    return new Date(now.getTime() - 7 * 24 * 60 * 60 * 1000);
  }

  return null;
}

function filterSeriesByDate(
  series: PricePoint[],
  rangePreset: RangePreset,
  customStart: string,
  customEnd: string,
): PricePoint[] {
  if (!series.length) {
    return [];
  }

  let startDate: Date | null = getStartDateByPreset(rangePreset);
  let endDate: Date | null = null;

  if (rangePreset === "CUSTOM") {
    startDate = customStart ? new Date(customStart) : null;
    endDate = customEnd ? new Date(customEnd) : null;
  }

  return series.filter((point) => {
    const d = new Date(point.date);
    if (startDate && d < startDate) {
      return false;
    }
    if (endDate && d > endDate) {
      return false;
    }
    return true;
  });
}

export default function HomePage() {
  const [rangePreset, setRangePreset] = useState<RangePreset>("30D");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [searchKeyword, setSearchKeyword] = useState("");

  const [groups, setGroups] = useState(DEFAULT_GROUPS);
  const [selectedIds, setSelectedIds] = useState<string[]>([
    "a_cn_hs300",
    "a_us_spy",
    "g_balanced",
  ]);

  const [newGroupName, setNewGroupName] = useState("");
  const [draftWeights, setDraftWeights] = useState<Record<string, number>>({});

  const query = useQuery({
    queryKey: ["mock-asset-series"],
    queryFn: async () => getMockAssetSeries(),
  });

  const comparables = useMemo<Comparable[]>(
    () => [
      ...ASSETS.map((asset) => ({
        id: asset.id,
        name: `${asset.name} (${asset.symbol})`,
        type: "asset" as const,
      })),
      ...groups.map((group) => ({
        id: group.id,
        name: group.name,
        type: "group" as const,
      })),
    ],
    [groups],
  );

  const selectedComparables = useMemo(
    () => comparables.filter((item) => selectedIds.includes(item.id)),
    [comparables, selectedIds],
  );

  const groupMemberCandidates = useMemo<Comparable[]>(
    () => [
      ...ASSETS.map((asset) => ({
        id: asset.id,
        name: `${asset.name} (${asset.symbol})`,
        type: "asset" as const,
      })),
      ...groups.map((group) => ({
        id: group.id,
        name: group.name,
        type: "group" as const,
      })),
    ],
    [groups],
  );

  const filteredCandidates = useMemo(() => {
    const keyword = searchKeyword.trim().toLowerCase();
    return comparables
      .filter((item) => !selectedIds.includes(item.id))
      .filter((item) => {
        if (!keyword) {
          return true;
        }
        return item.name.toLowerCase().includes(keyword);
      });
  }, [comparables, searchKeyword, selectedIds]);

  const sortedGroupMemberCandidates = useMemo(() => {
    return [...groupMemberCandidates].sort((a, b) => {
      const aWeighted = (draftWeights[a.id] ?? 0) > 0 ? 1 : 0;
      const bWeighted = (draftWeights[b.id] ?? 0) > 0 ? 1 : 0;

      if (aWeighted !== bWeighted) {
        return bWeighted - aWeighted;
      }

      if (aWeighted === 1 && bWeighted === 1) {
        return (draftWeights[b.id] ?? 0) - (draftWeights[a.id] ?? 0);
      }

      return a.name.localeCompare(b.name, "zh-CN");
    });
  }, [draftWeights, groupMemberCandidates]);

  const seriesByComparableId = useMemo(() => {
    if (!query.data) {
      return {};
    }

    const map: Record<string, PricePoint[]> = { ...query.data };
    const groupById = groups.reduce<Record<string, AssetGroup>>((acc, group) => {
      acc[group.id] = group;
      return acc;
    }, {});

    const computeComparableSeries = (comparableId: string, visiting: Set<string>): PricePoint[] => {
      if (map[comparableId]) {
        return map[comparableId];
      }

      const group = groupById[comparableId];
      if (!group || visiting.has(comparableId)) {
        return [];
      }

      visiting.add(comparableId);
      const memberSeriesList = group.members
        .map((member) => ({
          weight: member.weight,
          series: computeComparableSeries(member.memberId, visiting),
        }))
        .filter((item) => item.series.length > 0);

      visiting.delete(comparableId);

      if (!memberSeriesList.length) {
        map[comparableId] = [];
        return map[comparableId];
      }

      const anchorSeries = memberSeriesList.reduce(
        (longest, current) =>
          current.series.length > longest.length ? current.series : longest,
        memberSeriesList[0].series,
      );

      const mixedSeries = anchorSeries.map((point, idx) => {
        const nav = memberSeriesList.reduce((acc, memberData) => {
          const memberSeries = memberData.series;
          const base = memberSeries[0]?.close ?? 1;
          const current =
            memberSeries[idx]?.close ??
            memberSeries[memberSeries.length - 1]?.close ??
            base;
          return acc + memberData.weight * (current / base);
        }, 0);

        return {
          date: point.date,
          close: Number((nav * 100).toFixed(4)),
        };
      });

      map[comparableId] = mixedSeries;
      return mixedSeries;
    };

    for (const group of groups) {
      computeComparableSeries(group.id, new Set<string>());
    }

    return map;
  }, [groups, query.data]);

  const chartResult = useMemo(() => {
    const selected = selectedComparables
      .map((item) => {
        const rawSeries = seriesByComparableId[item.id] ?? [];
        const filteredSeries = filterSeriesByDate(rawSeries, rangePreset, customStart, customEnd);
        return { ...item, series: filteredSeries };
      })
      .filter((item) => item.series.length > 1);

    const chartSeries: ChartLine[] = selected.map((item, index) => {
      const base = item.series[0].close;
      return {
        id: item.id,
        name: `${item.name} [${item.type === "asset" ? "资产" : "资产组"}]`,
        color: LINE_COLORS[index % LINE_COLORS.length],
        data: item.series.map((point) => ({
          time: point.date,
          value: Number(((point.close / base) * 100).toFixed(2)),
        })),
      };
    });

    const ranking: RankedItem[] = selected
      .map((item) => {
        const first = item.series[0].close;
        const last = item.series[item.series.length - 1].close;
        const returnPct = ((last - first) / first) * 100;
        return { id: item.id, name: item.name, type: item.type, returnPct };
      })
      .sort((a, b) => b.returnPct - a.returnPct);

    return { chartSeries, ranking };
  }, [customEnd, customStart, rangePreset, selectedComparables, seriesByComparableId]);

  const rangeButtons: RangePreset[] = ["7D", "30D", "YTD", "1Y", "CUSTOM"];

  const weightTotal = Object.values(draftWeights).reduce((sum, value) => sum + value, 0);

  const canCreateGroup = newGroupName.trim().length > 0 && weightTotal > 0;

  const handleAddComparable = (id: string) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev : [...prev, id]));
  };

  const handleRemoveComparable = (id: string) => {
    setSelectedIds((prev) => prev.filter((item) => item !== id));
  };

  const handleCreateGroup = () => {
    const scopedDraftWeights = groupMemberCandidates.reduce<Record<string, number>>(
      (acc, candidate) => {
        acc[candidate.id] = draftWeights[candidate.id] ?? 0;
        return acc;
      },
      {},
    );
    const members = normalizeWeights(scopedDraftWeights);
    if (!members.length || !newGroupName.trim()) {
      return;
    }

    const groupId = `g_custom_${Date.now()}`;
    const nextGroup = {
      id: groupId,
      name: newGroupName.trim(),
      members,
    };

    setGroups((prev) => [...prev, nextGroup]);
    setSelectedIds((prev) => [...prev, groupId]);
    setNewGroupName("");
    setDraftWeights({});
  };

  return (
    <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-4 p-4 lg:p-6">
      <header className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <h1 className="text-2xl font-semibold">富哥的选择 | Richman&apos;s Choice</h1>
        <p className="mt-1 text-sm text-slate-600">
          单图完成资产和资产组混合对比（资产 vs 资产、资产 vs 资产组、资产组 vs 资产组）。
        </p>
      </header>

      <section className="grid gap-4 lg:grid-cols-[340px_minmax(0,1fr)]">
        <aside className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div>
            <h2 className="text-base font-semibold">添加对比对象</h2>
            <input
              type="text"
              value={searchKeyword}
              onChange={(event) => setSearchKeyword(event.target.value)}
              placeholder="搜索资产/资产组"
              className="mt-2 w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="mt-2 max-h-40 space-y-2 overflow-auto pr-1">
              {filteredCandidates.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => handleAddComparable(item.id)}
                  className="flex w-full items-center justify-between rounded-md border border-slate-200 px-2 py-1.5 text-left text-sm hover:bg-slate-100"
                >
                  <span>{item.name}</span>
                  <span className="text-xs text-slate-500">{item.type === "asset" ? "资产" : "资产组"}</span>
                </button>
              ))}
              {!filteredCandidates.length && (
                <p className="text-sm text-slate-500">没有可添加对象</p>
              )}
            </div>
          </div>

          <div>
            <h2 className="text-base font-semibold">当前对比对象</h2>
            <div className="mt-2 flex flex-wrap gap-2">
              {selectedComparables.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className="rounded-full border border-slate-300 bg-slate-100 px-3 py-1 text-xs"
                  onClick={() => handleRemoveComparable(item.id)}
                  title="点击移除"
                >
                  {item.name} ×
                </button>
              ))}
            </div>
          </div>

          <div className="space-y-2 border-t border-slate-200 pt-3">
            <h2 className="text-base font-semibold">新建资产组</h2>
            <input
              type="text"
              value={newGroupName}
              onChange={(event) => setNewGroupName(event.target.value)}
              placeholder="资产组名称"
              className="w-full rounded-md border border-slate-300 px-3 py-2 text-sm"
            />
            <div className="max-h-56 space-y-2 overflow-auto pr-1">
              {sortedGroupMemberCandidates.map((candidate) => (
                <label key={candidate.id} className="grid grid-cols-[1fr_88px] items-center gap-2 text-sm">
                  <span className="truncate">
                    {candidate.name}
                    <span className="ml-1 text-xs text-slate-500">
                      {candidate.type === "asset" ? "资产" : "资产组"}
                    </span>
                  </span>
                  <input
                    type="number"
                    min={0}
                    step={1}
                    value={draftWeights[candidate.id] ?? 0}
                    onFocus={(event) => {
                      if ((draftWeights[candidate.id] ?? 0) === 0) {
                        event.currentTarget.select();
                      }
                    }}
                    onChange={(event) =>
                      setDraftWeights((prev) => ({
                        ...prev,
                        [candidate.id]: Number(event.target.value),
                      }))
                    }
                    className="rounded-md border border-slate-300 px-2 py-1.5"
                  />
                </label>
              ))}
            </div>
            <p className="text-xs text-slate-500">当前权重和：{weightTotal.toFixed(2)}（创建时自动归一化）</p>
            <button
              type="button"
              onClick={handleCreateGroup}
              disabled={!canCreateGroup}
              className="w-full rounded-md bg-slate-900 px-3 py-2 text-sm text-white disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              创建并加入图表
            </button>
          </div>
        </aside>

        <div className="space-y-4">
          <section className="rounded-xl border border-slate-200 bg-white p-3 shadow-sm lg:p-4">
            <div className="mb-3 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <h2 className="text-base font-semibold">时间区间</h2>
              <div className="mt-2 flex flex-wrap gap-2">
                {rangeButtons.map((button) => (
                  <button
                    key={button}
                    type="button"
                    className={`rounded-md border px-3 py-1.5 text-sm ${
                      rangePreset === button
                        ? "border-blue-600 bg-blue-600 text-white"
                        : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
                    }`}
                    onClick={() => setRangePreset(button)}
                  >
                    {button}
                  </button>
                ))}
              </div>
              {rangePreset === "CUSTOM" && (
                <div className="mt-3 grid grid-cols-1 gap-2 text-sm sm:grid-cols-2">
                  <label className="flex flex-col gap-1">
                    <span>开始日期</span>
                    <input
                      type="date"
                      value={customStart}
                      onChange={(event) => setCustomStart(event.target.value)}
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5"
                    />
                  </label>
                  <label className="flex flex-col gap-1">
                    <span>结束日期</span>
                    <input
                      type="date"
                      value={customEnd}
                      onChange={(event) => setCustomEnd(event.target.value)}
                      className="rounded-md border border-slate-300 bg-white px-2 py-1.5"
                    />
                  </label>
                </div>
              )}
            </div>
            {query.isLoading ? (
              <p className="py-24 text-center text-slate-500">正在加载行情数据...</p>
            ) : query.isError ? (
              <p className="py-24 text-center text-rose-600">数据加载失败，请稍后重试。</p>
            ) : chartResult.chartSeries.length ? (
              <TradingViewLikeChart series={chartResult.chartSeries} height={520} />
            ) : (
              <p className="py-24 text-center text-slate-500">请先添加至少两个可比较对象，或调整时间区间。</p>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="text-base font-semibold">区间收益率排名</h2>
            <div className="mt-3 space-y-2">
              {chartResult.ranking.map((item, index) => (
                <div
                  key={item.id}
                  className="grid grid-cols-[28px_1fr_auto] items-center gap-2 rounded-md border border-slate-200 px-3 py-2 text-sm"
                >
                  <span className="font-semibold text-slate-500">{index + 1}</span>
                  <span>
                    {item.name}
                    <span className="ml-2 text-xs text-slate-500">
                      {item.type === "asset" ? "资产" : "资产组"}
                    </span>
                  </span>
                  <span className={item.returnPct >= 0 ? "text-emerald-600" : "text-rose-600"}>
                    {item.returnPct >= 0 ? "+" : ""}
                    {item.returnPct.toFixed(2)}%
                  </span>
                </div>
              ))}
              {!chartResult.ranking.length && <p className="text-sm text-slate-500">暂无排名数据。</p>}
            </div>
          </section>
        </div>
      </section>
    </main>
  );
}
