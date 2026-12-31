/* ── MLOps data types ── */

export type AccuracyPoint = {
  date: string;
  accuracy: number;
  /** Accuracy of assuming next month repeats this month. */
  baseline: number | null;
};

export type DriftMetric = {
  feature: string;
  status: 'healthy' | 'warning';
  drift: number;
  p_value: number;
  test: string;
};

export type RetrainingEvent = {
  date: string;
  method: string | null;
  status: string;
  accuracy: number | null;
};

export type SystemMetrics = {
  cpu: number | null;
  memory: number | null;
  gpu: number | null;
};

export type StatusData = {
  modelStatus: 'healthy' | 'degraded' | 'unknown';
  method: string | null;
  accuracy: number | null;
  baselineAccuracy: number | null;
  horizonMonths: number | null;
  lastRetrained: string | null;
  pipelineStatus: 'active' | 'inactive';
  dataThrough: string | null;
  dataAgeDays: number | null;
  inferenceLatencyMs: number | null;
};

export type MLOpsMetrics = {
  modelAccuracy: AccuracyPoint[];
  dataDrift: DriftMetric[];
  retrainingHistory: RetrainingEvent[];
  system: SystemMetrics;
  status: StatusData;
};

export type TracingAgent = {
  name: string;
  label: string;
  model: string;
  status: 'healthy' | 'degraded' | 'idle';
  calls_last_24h: number;
  errors_last_24h: number;
  avg_latency_seconds: number | null;
  first_seen: string | null;
  last_seen: string | null;
};

export type TracingData = {
  enabled: boolean;
  project: string;
  api_key_configured: boolean;
  project_url?: string;
  agents: TracingAgent[];
  total_calls: number;
  errors_last_24h: number;
  error?: string;
};
