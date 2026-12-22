// Jalankan dari tools/tahap8.py di jaringan Compose kantin-kampus.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter } from 'k6/metrics';

const ids = (__ENV.BACKEND_IDS || '').split(',').filter(Boolean);
const hits = ids.map((_, i) => new Counter('backend_' + (i + 1)));
export const options = {
  stages: [
    {duration:'10s',target:10},
    {duration:'10s',target:30},
    {duration:'20s',target:30},
    {duration:'10s',target:0},
  ],
  thresholds: {
    http_req_duration: ['p(95)<300'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
  summaryTrendStats: ['avg','p(95)','max'],
  maxRedirects: 0,
};

export default function () {
  const res = http.get('http://frontend/api/menu', {timeout:'5s'});
  const id = res.headers['X-Handled-By'];
  const idx = ids.indexOf(id);
  if (idx >= 0) hits[idx].add(1);
  let data;
  try { data = res.json(); } catch (_) { data = null; }
  check(res, {
    'HTTP 200, menu dan identitas backend valid': r =>
      r.status === 200 && data && data.success === true &&
      Array.isArray(data.data) && data.data.length >= 4 &&
      !!id && data.container_id === id && (!ids.length || idx >= 0),
  });
  sleep(0.1);
}

export function handleSummary(data) {
  return {stdout: JSON.stringify({ids, metrics:data.metrics, state:data.state}, null, 2)};
}
