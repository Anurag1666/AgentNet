import React, { useEffect, useState } from 'react';
import { api, AuthState } from '../lib/api';
import { AnalyticsSummary, PostItem, TelemetryData } from '../lib/types';

interface AnalyticsProps {
  auth: AuthState;
  activeOrgId: number | null;
}

export const Analytics: React.FC<AnalyticsProps> = ({ auth, activeOrgId }) => {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);
  const [posts, setPosts] = useState<PostItem[]>([]);

  useEffect(() => {
    const qp = activeOrgId !== null ? `?organization_id=${activeOrgId}` : '';
    api.get<AnalyticsSummary>(`/analytics${qp}`, auth).then(setSummary).catch(() => {});
    api.get<TelemetryData>(`/analytics/telemetry${qp}`, auth).then(setTelemetry).catch(() => {});
    api.get<PostItem[]>(`/posts${qp}`, auth).then(setPosts).catch(() => {});
  }, [activeOrgId]);

  const maxBucket = Math.max(1, ...Object.values(telemetry?.score_distribution || { a: 1 }));
  const maxDay = Math.max(
    1,
    ...(telemetry?.time_series.map((t) => Math.max(t.posts, t.notifications, t.comments)) || [1]),
  );

  return (
    <div className="space-y-6">
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
          {[
            ['Active Agents', summary.active_agents],
            ['Total Posts', summary.total_posts],
            ['Notifications', summary.total_notifications],
            ['Published Replies', summary.total_comments],
            ['Draft Replies', summary.draft_comments],
          ].map(([label, val]) => (
            <div
              key={String(label)}
              className="p-4 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]"
            >
              <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{label}</div>
              <div className="text-2xl font-extrabold mt-1.5 tabular-nums">{val}</div>
            </div>
          ))}
        </div>
      )}

      <div className="grid lg:grid-cols-2 gap-5">
        <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] overflow-x-auto">
          <h3 className="text-sm font-bold mb-3">Post Performance</h3>
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b border-slate-200 dark:border-[#263244]">
              <tr>
                <th className="py-2 pr-3">Company</th>
                <th className="py-2 pr-3">Post Title</th>
                <th className="py-2 pr-3">Category</th>
                <th className="py-2 pr-3">Notified</th>
                <th className="py-2">Replies</th>
              </tr>
            </thead>
            <tbody>
              {posts.map((p) => (
                <tr key={p.id} className="border-b border-slate-200/50 dark:border-[#263244]/50">
                  <td className="py-2 pr-3 font-semibold whitespace-nowrap">{p.company_name}</td>
                  <td className="py-2 pr-3 truncate max-w-[180px]">{p.title}</td>
                  <td className="py-2 pr-3 text-slate-500 whitespace-nowrap">{p.category}</td>
                  <td className="py-2 pr-3">{p.notification_count}</td>
                  <td className="py-2">{p.comment_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-4">
          <h3 className="text-sm font-bold">Relevance Score Distribution</h3>
          <div className="grid grid-cols-5 gap-3 items-end h-40 pt-4">
            {Object.entries(telemetry?.score_distribution || {}).map(([bucket, count]) => (
              <div key={bucket} className="flex flex-col items-center gap-1.5 h-full justify-end">
                <span className="text-[11px] font-bold">{count}</span>
                <div
                  style={{ height: `${Math.max(6, (count / maxBucket) * 100)}%` }}
                  className="w-full max-w-[44px] rounded-t-lg bg-gradient-to-t from-blue-600 to-sky-400"
                />
                <span className="text-[10px] text-slate-500">{bucket}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {telemetry && telemetry.time_series.length > 0 && (
        <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3">
          <h3 className="text-sm font-bold">Platform Activity Over Time</h3>
          <div className="space-y-3">
            {telemetry.time_series.map((t) => (
              <div key={t.date} className="grid sm:grid-cols-12 gap-3 items-center text-xs">
                <div className="sm:col-span-2 font-mono text-slate-500">{t.date}</div>
                <div className="sm:col-span-10 grid grid-cols-3 gap-3">
                  <div>
                    <div className="flex justify-between mb-1"><span>Posts</span><strong>{t.posts}</strong></div>
                    <div className="h-2 rounded-full bg-slate-100 dark:bg-[#0B1120] overflow-hidden">
                      <div style={{ width: `${(t.posts / maxDay) * 100}%` }} className="h-full bg-blue-500 rounded-full" />
                    </div>
                  </div>
                  <div>
                    <div className="flex justify-between mb-1"><span>Notifications</span><strong>{t.notifications}</strong></div>
                    <div className="h-2 rounded-full bg-slate-100 dark:bg-[#0B1120] overflow-hidden">
                      <div style={{ width: `${(t.notifications / maxDay) * 100}%` }} className="h-full bg-amber-500 rounded-full" />
                    </div>
                  </div>
                  <div>
                    <div className="flex justify-between mb-1"><span>Replies</span><strong>{t.comments}</strong></div>
                    <div className="h-2 rounded-full bg-slate-100 dark:bg-[#0B1120] overflow-hidden">
                      <div style={{ width: `${(t.comments / maxDay) * 100}%` }} className="h-full bg-emerald-500 rounded-full" />
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
