"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import type { ChartLine } from "@/components/TradingViewLikeChart";
import TradingViewLikeChart from "@/components/TradingViewLikeChart";
import { API_ENDPOINTS } from "@/config/appConfig";

type RangePreset = "7D" | "30D" | "YTD" | "1Y" | "CUSTOM";

type RankingItem = {
  id: string;
  name: string;
  type: "asset" | "group";
  return_pct: number;
};

type Comparable = {
  id: string;
  name: string;
  type: "asset" | "group";
};

type Asset = {
  id: string;
  symbol: string;
  name: string;
};

type GroupMemberInput = {
  member_type: "asset" | "group";
  member_id: string;
  weight: number;
};

type Group = {
  id: string;
  name: string;
  members: GroupMemberInput[];
};

type CompareLinePoint = {
  time: string;
  value: number;
};

type CompareLineResponse = {
  id: string;
  name: string;
  type: "asset" | "group";
  data: CompareLinePoint[];
};

type CompareResponse = {
  lines: CompareLineResponse[];
  ranking: RankingItem[];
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

function normalizeWeights(values: Record<string, number>): Array<{ memberId: string; weight: number }> {
  const positiveEntries = Object.entries(values).filter(([, value]) => value > 0);
  const total = positiveEntries.reduce((sum, [, value]) => sum + value, 0);
  if (total <= 0) {
    return [];
  }

  return positiveEntries.map(([memberId, weight]) => ({ memberId, weight: weight / total }));
}

export default function HomePage() {
  const queryClient = useQueryClient();
  const [rangePreset, setRangePreset] = useState<RangePreset>("30D");
  const [customStart, setCustomStart] = useState("");
  const [customEnd, setCustomEnd] = useState("");
  const [searchKeyword, setSearchKeyword] = useState("");

  const [selectedIds, setSelectedIds] = useState<string[] | null>(null);

  const [newGroupName, setNewGroupName] = useState("");
  const [draftWeights, setDraftWeights] = useState<Record<string, number>>({});
  const [createError, setCreateError] = useState("");

  const assetsQuery = useQuery({
    queryKey: ["assets"],
    queryFn: async (): Promise<Asset[]> => {
      const response = await fetch(API_ENDPOINTS.assets());
      if (!response.ok) {
        throw new Error("Failed to fetch assets");
      }
      return response.json() as Promise<Asset[]>;
    },
  });

  const groupsQuery = useQuery({
    queryKey: ["groups"],
    queryFn: async (): Promise<Group[]> => {
      const response = await fetch(API_ENDPOINTS.groups());
      if (!response.ok) {
        throw new Error("Failed to fetch groups");
      }
      return response.json() as Promise<Group[]>;
    },
  });

  const comparables = useMemo<Comparable[]>(() => {
    const assets = assetsQuery.data ?? [];
    const groups = groupsQuery.data ?? [];
    return [
      ...assets.map((asset) => ({
        id: asset.id,
        name: `${asset.name} (${asset.symbol})`,
        type: "asset" as const,
      })),
      ...groups.map((group: Group) => ({
        id: group.id,
        name: group.name,
        type: "group" as const,
      })),
    ];
  }, [assetsQuery.data, groupsQuery.data]);

  const groupMemberCandidates = comparables;
  const effectiveSelectedIds = selectedIds ?? comparables.slice(0, 3).map((item) => item.id);
  const effectiveSelectedComparables = useMemo(
    () => comparables.filter((item) => effectiveSelectedIds.includes(item.id)),
    [comparables, effectiveSelectedIds],
  );

  const filteredCandidates = useMemo(() => {
    const keyword = searchKeyword.trim().toLowerCase();
    return comparables
      .filter((item) => !effectiveSelectedIds.includes(item.id))
      .filter((item) => {
        if (!keyword) {
          return true;
        }
        return item.name.toLowerCase().includes(keyword);
      });
  }, [comparables, effectiveSelectedIds, searchKeyword]);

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

  const compareQuery = useQuery({
    queryKey: ["compare", effectiveSelectedIds, rangePreset, customStart, customEnd],
    queryFn: async (): Promise<CompareResponse> => {
      const params = new URLSearchParams();
      effectiveSelectedIds.forEach((id) => params.append("selected_ids", id));
      params.append("range_preset", rangePreset);
      if (rangePreset === "CUSTOM") {
        if (customStart) {
          params.append("custom_start", customStart);
        }
        if (customEnd) {
          params.append("custom_end", customEnd);
        }
      }

      const response = await fetch(API_ENDPOINTS.compare(params));
      if (!response.ok) {
        throw new Error("Failed to fetch compare data");
      }
      return response.json() as Promise<CompareResponse>;
    },
    enabled: effectiveSelectedIds.length > 0 && !!assetsQuery.data && !!groupsQuery.data,
  });

  const createGroupMutation = useMutation({
    mutationFn: async (payload: { name: string; members: GroupMemberInput[] }) => {
      const response = await fetch(API_ENDPOINTS.groups(), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        throw new Error("Failed to create group");
      }
      return response.json() as Promise<Group>;
    },
    onSuccess: async (group) => {
      setSelectedIds((prev) => {
        const base = prev ?? effectiveSelectedIds;
        return base.includes(group.id) ? base : [...base, group.id];
      });
      setNewGroupName("");
      setDraftWeights({});
      setCreateError("");
      await queryClient.invalidateQueries({ queryKey: ["groups"] });
      await queryClient.invalidateQueries({ queryKey: ["compare"] });
    },
    onError: () => {
      setCreateError("创建资产组失败，请稍后重试。");
    },
  });

  const chartSeries = useMemo<ChartLine[]>(() => {
    const lines = compareQuery.data?.lines ?? [];
    return lines.map((line, index) => ({
      id: line.id,
      name: `${line.name} [${line.type === "asset" ? "资产" : "资产组"}]`,
      color: LINE_COLORS[index % LINE_COLORS.length],
      data: line.data,
    }));
  }, [compareQuery.data?.lines]);

  const ranking = useMemo(() => compareQuery.data?.ranking ?? [], [compareQuery.data?.ranking]);

  const rangeButtons: RangePreset[] = ["7D", "30D", "YTD", "1Y", "CUSTOM"];

  const weightTotal = Object.values(draftWeights).reduce((sum, value) => sum + value, 0);

  const canCreateGroup = newGroupName.trim().length > 0 && weightTotal > 0;

  const handleAddComparable = (id: string) => {
    setSelectedIds((prev) => {
      const base = prev ?? effectiveSelectedIds;
      return base.includes(id) ? base : [...base, id];
    });
  };

  const handleRemoveComparable = (id: string) => {
    setSelectedIds((prev) => {
      const base = prev ?? effectiveSelectedIds;
      return base.filter((item) => item !== id);
    });
  };

  const handleCreateGroup = () => {
    const scopedDraftWeights = groupMemberCandidates.reduce<Record<string, number>>(
      (acc, candidate) => {
        acc[candidate.id] = draftWeights[candidate.id] ?? 0;
        return acc;
      },
      {},
    );
    const members = normalizeWeights(scopedDraftWeights).map((member) => {
      const target = groupMemberCandidates.find((candidate) => candidate.id === member.memberId);
      return {
        member_type: target?.type ?? "asset",
        member_id: member.memberId,
        weight: member.weight,
      } satisfies GroupMemberInput;
    });
    if (!members.length || !newGroupName.trim()) {
      return;
    }

    createGroupMutation.mutate({
      name: newGroupName.trim(),
      members,
    });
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
              {effectiveSelectedComparables.map((item) => (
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
            {compareQuery.isLoading || assetsQuery.isLoading || groupsQuery.isLoading ? (
              <p className="py-24 text-center text-slate-500">正在加载行情数据...</p>
            ) : compareQuery.isError || assetsQuery.isError || groupsQuery.isError ? (
              <p className="py-24 text-center text-rose-600">数据加载失败，请稍后重试。</p>
            ) : chartSeries.length ? (
              <TradingViewLikeChart series={chartSeries} height={520} />
            ) : (
              <p className="py-24 text-center text-slate-500">请先添加至少两个可比较对象，或调整时间区间。</p>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
            <h2 className="text-base font-semibold">区间收益率排名</h2>
            <div className="mt-3 space-y-2">
              {ranking.map((item, index) => (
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
                  <span className={item.return_pct >= 0 ? "text-emerald-600" : "text-rose-600"}>
                    {item.return_pct >= 0 ? "+" : ""}
                    {item.return_pct.toFixed(2)}%
                  </span>
                </div>
              ))}
              {!ranking.length && <p className="text-sm text-slate-500">暂无排名数据。</p>}
            </div>
          </section>
        </div>
      </section>
      {createError && (
        <div className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
          {createError}
        </div>
      )}
    </main>
  );
}
