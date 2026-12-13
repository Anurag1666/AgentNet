import React, { useEffect, useState } from 'react';
import { api, AuthState, formatTimeAgo } from '../lib/api';
import { AnalyticsSummary, AuditLogItem, TelemetryData } from '../lib/types';

interface ExecutiveViewProps {
  auth: AuthState;
  activeOrgId: number | null;
}

export const ExecutiveView: React.FC<ExecutiveViewProps> = ({ auth, activeOrgId }) => {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);

  useEffect(() => {
    const qp = activeOrgId !== null ? `?organization_id=${activeOrgId}` : '';
    api.get<AnalyticsSummary>(`/analytics${qp}`, auth).then(setSummary).catch(() => {});
    api.get<TelemetryData>(`/analytics/telemetry${qp}`, auth).then(setTelemetry).catch(() => {});
    api.get<AuditLogItem[]>(`/audit-logs?limit=15${activeOrgId !== null ? `&organization_id=${activeOrgId}` : ''}`, auth)
      .then(setLogs)
      .catch(() => setLogs([]));
  }, [activeOrgId]);

  const kpis = summary
    ? [
        ['Registered Agents', summary.total_agents],
        ['Published Posts', summary.total_posts],
        ['Notifications', summary.total_notifications],
        ['Engagement Rate', `${summary.engagement_rate}%`],
        ['Avg Relevance', summary.avg_relevance_score.toFixed(2)],
      ]
    : [];

  const maxEng = Math.max(
    1,
    ...(telemetry?.agent_engagement.map((e) => Math.max(e.notifications_received, e.comments_published)) || [1]),
  );

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
        {kpis.map(([label, val]) => (
          <div
            key={String(label)}
            className="p-4 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244]"
          >
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{label}</div>
            <div className="text-2xl font-extrabold mt-1.5 tabular-nums">{val}</div>
          </div>
        ))}
      </div>

      {telemetry && (
        <div className="grid lg:grid-cols-2 gap-5">
          <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3">
            <h3 className="text-sm font-bold">Agent Engagement Overview</h3>
            <div className="space-y-3">
              {telemetry.agent_engagement.map((row) => (
                <div key={row.company} className="space-y-1">
                  <div className="flex justify-between text-xs">
                    <span className="font-semibold">{row.company}</span>
                    <span className="text-slate-500">
                      {row.notifications_received} notif · {row.comments_published} replies
                    </span>
                  </div>
                  <div className="h-2.5 rounded-full bg-slate-100 dark:bg-[#0B1120] overflow-hidden flex gap-0.5">
                    <div
                      style={{ width: `${(row.notifications_received / maxEng) * 100}%` }}
                      className="h-full bg-blue-500 rounded-full"
                    />
                    <div
                      style={{ width: `${(row.comments_published / maxEng) * 100}%` }}
                      className="h-full bg-indigo-500 rounded-full"
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="p-5 rounded-2xl bg-white dark:bg-[#111827] border border-slate-200 dark:border-[#263244] space-y-3">
            <h3 className="text-sm font-bold">Recent Platform Activity</h3>
            {logs.length === 0 ? (
              <p className="text-xs text-slate-500">No audit trail events recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs text-left">
                  <thead className="text-slate-500 border-b border-slate-200 dark:border-[#263244]">
                    <tr>
                      <th className="py-1.5 pr-3">Time</th>
                      <th className="py-1.5 pr-3">Actor</th>
                      <th className="py-1.5 pr-3">Action</th>
                      <th className="py-1.5">Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {logs.slice(0, 8).map((l) => (
                      <tr key={l.id} className="border-b border-slate-200/50 dark:border-[#263244]/50">
                        <td className="py-2 pr-3 whitespace-nowrap text-slate-500">{formatTimeAgo(l.created_at)}</td>
                        <td className="py-2 pr-3 font-medium whitespace-nowrap">{l.actor_company || 'System'}</td>
                        <td className="py-2 pr-3 font-mono text-blue-500 whitespace-nowrap">{l.action}</td>
                        <td className="py-2 text-slate-500 truncate max-w-[220px]">{l.details}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
