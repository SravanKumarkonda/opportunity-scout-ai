import React, { useEffect, useState } from 'react';
import { DollarSign, RefreshCw, ExternalLink, AlertCircle } from 'lucide-react';
import './usage.css';

const usd = value => value == null ? 'Unknown' : new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 6, maximumFractionDigits: 6 }).format(value);
const number = value => value == null ? 'Unknown' : value.toLocaleString('en-US');
const labels = { orchestrator: 'Planning', research: 'Research', verification: 'Verification', sales: 'Sales analysis', connection: 'Connection test' };
const fields = [
  ['input_per_million', 'Input / 1M tokens'], ['cached_input_per_million', 'Cached input / 1M'],
  ['cache_write_per_million', 'Cache writes / 1M'], ['output_per_million', 'Output / 1M tokens'],
  ['long_input_per_million', 'Long-context input / 1M'], ['long_cached_input_per_million', 'Long-context cached input / 1M'],
  ['long_cache_write_per_million', 'Long-context cache writes / 1M'], ['long_output_per_million', 'Long-context output / 1M'],
  ['search_per_thousand', 'Web search / 1,000 requests'], ['long_context_threshold', 'Long-context input threshold'],
];

function Totals({ summary: s }) {
  const known = key => <>{number(s[key])}{s.missing_counts[key] > 0 && <small> + unreported usage</small>}</>;
  return <div className="usage-totals">
    <div><span>Input tokens</span><strong>{known('input_tokens')}</strong><small>{number(s.cached_input_tokens)} cached · {number(s.cache_write_tokens)} cache writes</small></div>
    <div><span>Output tokens</span><strong>{known('output_tokens')}</strong><small>{number(s.reasoning_tokens)} reported reasoning tokens, included in output</small></div>
    <div><span>Total tokens</span><strong>{known('total_tokens')}</strong><small>{s.request_attempts} request attempts</small></div>
    <div><span>Billable search requests</span><strong>{known('web_search_requests')}</strong><small>{number(s.web_search_calls)} observed tool calls (not billing units)</small></div>
    <div><span>Model cost · known portion</span><strong>{usd(s.model_usd)}</strong></div>
    <div><span>Search cost · known portion</span><strong>{usd(s.search_usd)}</strong></div>
    <div className="usage-total"><span>{s.total_usd == null ? 'Known subtotal · incomplete' : 'Estimated total · USD'}</span><strong>{usd(s.total_usd ?? s.known_subtotal_usd)}</strong><small>{s.total_usd == null ? 'The final total is unknown.' : 'Based on the saved rate card.'}</small></div>
  </div>;
}

export function UsageCard({ ledger, sample = false, active = false, title = 'Usage & cost' }) {
  if (!ledger) return <section className="usage-panel"><h2><DollarSign size={19} />{title}</h2><p>Detailed usage was not recorded for this older run. Its cost cannot be reconstructed reliably. Start a new run to track tokens and USD estimates.</p></section>;
  const s = ledger.summary;
  return <section className="usage-panel"><div className="usage-heading"><h2><DollarSign size={19} />{title}</h2><span className="badge muted">{sample ? 'Sample · no API charges' : active ? 'Usage received so far' : 'Estimated · USD'}</span></div><Totals summary={s} />
    {s.unaccounted_attempts > 0 && <div className="usage-warning"><AlertCircle size={17} /><span>{s.unaccounted_attempts} attempt(s) have incomplete usage or pricing, including {s.pending_attempts} in progress. Missing usage is not treated as free. Final charges may be higher.</span></div>}
    {!sample && <p className="usage-note">{ledger.pricing.deployment_type} pricing assumption for GPT-6 Luna. Your Azure invoice may differ. Rates are saved with this run.</p>}
    <details className="usage-breakdown"><summary>Request breakdown and pricing</summary>
      <div className="usage-table-wrap"><table><thead><tr><th>Agent / request</th><th>Status</th><th>Input</th><th>Cached</th><th>Output</th><th>Search requests</th><th>Estimated total</th></tr></thead><tbody>{ledger.requests.map(row => <React.Fragment key={row.id}><tr><td>{labels[row.agent] || row.agent}<small>Request {row.logical_request} · attempt {row.attempt}</small></td><td>{row.status.replaceAll('_', ' ')}</td><td>{number(row.usage?.input_tokens)}</td><td>{number(row.usage?.cached_input_tokens)}</td><td>{number(row.usage?.output_tokens)}</td><td>{number(row.usage?.web_search_requests)}</td><td>{usd(row.cost.total_usd)}{row.cost.total_usd == null && <small>Known: {usd(row.cost.known_subtotal_usd)}</small>}</td></tr>{row.cost.issues.length > 0 && <tr className="usage-issue"><td colSpan={7}>{row.cost.issues.join(' ')}</td></tr>}</React.Fragment>)}</tbody></table></div>
      {!ledger.requests.length && <p>No API request attempts recorded.</p>}
      <RateDetails rates={ledger.pricing} />
    </details>
  </section>;
}

function RateDetails({ rates }) {
  return <div className="rate-details"><p>USD per million tokens: input ${rates.input_per_million}, cached input ${rates.cached_input_per_million}, cache writes ${rates.cache_write_per_million}, output ${rates.output_per_million}. Search: ${rates.search_per_thousand} per 1,000 reported requests.</p><p>Above {number(rates.long_context_threshold)} input tokens per request, long-context rates apply to the whole request: input ${rates.long_input_per_million}, cached ${rates.long_cached_input_per_million}, writes ${rates.long_cache_write_per_million}, output ${rates.long_output_per_million} per million. Reasoning tokens are included in output, not added twice.</p><p>Public reference sources checked {rates.sources_checked}. Custom rates are user-supplied. Excludes tax, private discounts and other Azure services. Extended-retention cache writes are flagged as unpriced.</p><div className="pricing-sources"><a href={rates.model_source} target="_blank" rel="noreferrer">Microsoft model rates <ExternalLink size={13} /></a><a href={rates.search_source} target="_blank" rel="noreferrer">Microsoft search rates <ExternalLink size={13} /></a><a href={rates.billing_source} target="_blank" rel="noreferrer">Search metering guidance <ExternalLink size={13} /></a></div></div>;
}

export function UsagePage({ api, onOpenRun }) {
  const [workspace, setWorkspace] = useState(null);
  const [rates, setRates] = useState(null);
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const refresh = async () => { try { setWorkspace(await api('/usage')); setError(''); } catch (e) { setError(e.message); } };
  useEffect(() => {
    let mounted = true;
    Promise.all([api('/usage'), api('/pricing')]).then(([u, p]) => { if (mounted) { setWorkspace(u); setRates(p); setDraft(p.current); } }).catch(e => { if (mounted) setError(e.message); });
    const timer = setInterval(() => { api('/usage').then(u => { if (mounted) setWorkspace(u); }).catch(e => { if (mounted) setError(e.message); }); }, 5000);
    return () => { mounted = false; clearInterval(timer); };
  }, []);
  return <><div className="page-title"><div><div className="eyebrow">KEEP TRACK OF YOUR RESEARCH</div><h1>Usage & cost.</h1><p>Reported tokens and estimated USD charges across this local workspace.</p></div><button className="button secondary" onClick={refresh}><RefreshCw size={16} />Refresh</button></div>
    {error && <div className="alert error" role="alert">{error}</div>}
    {workspace && <><section className="usage-panel"><h2>Recorded workspace usage</h2><Totals summary={workspace.summary} /><p className="usage-note">Includes tracked live research and connection tests, including failed and cancelled attempts. Sample walkthroughs are excluded. This is not your whole Azure subscription bill.</p>{(workspace.untracked_records > 0 || workspace.summary.unaccounted_attempts > 0) && <div className="usage-warning"><AlertCircle size={18} /><span>{workspace.untracked_records} older record(s) have no detailed usage. {workspace.summary.unaccounted_attempts} tracked attempt(s) have incomplete accounting. The figures above cover the known portion only.</span></div>}</section>
    <section className="usage-panel"><h2>Usage history</h2><div className="usage-table-wrap"><table><thead><tr><th>When</th><th>Activity</th><th>Status</th><th>Reported tokens</th><th>Estimated total</th></tr></thead><tbody>{workspace.records.map(row => <tr key={row.id}><td>{new Date(row.created_at).toLocaleString()}</td><td>{row.kind === 'research' ? <button className="text-button" onClick={() => onOpenRun(row.id)}>Open research</button> : 'Connection test'}</td><td>{row.status}</td><td>{number(row.summary.total_tokens)}{row.summary.missing_counts.total_tokens > 0 && <small>Partial</small>}</td><td>{row.summary.total_usd == null ? <>Unknown<small>Known: {usd(row.summary.known_subtotal_usd)}</small></> : usd(row.summary.total_usd)}</td></tr>)}</tbody></table></div>{workspace.records.length === 0 && <p>No live usage recorded yet. New runs and connection tests will appear here.</p>}</section></>}
    {draft && <form className="usage-panel" onSubmit={async e => { e.preventDefault(); setBusy(true); setMessage(''); setError(''); try { const saved = await api('/pricing', { method: 'PUT', body: JSON.stringify(draft) }); setDraft(saved); setMessage('Pricing saved for future runs. Historical estimates remain unchanged.'); } catch (e) { setError(e.message); } finally { setBusy(false); } }}><h2>Pricing assumptions</h2><p>Default: Microsoft’s public Global Standard rates. The app cannot detect your deployment tier or negotiated pricing from the endpoint.</p><label className="pricing-tier">Deployment pricing<select value={draft.deployment_type} onChange={e => { const tier = e.target.value; setDraft(tier === 'Custom' ? { ...draft, deployment_type: tier } : rates.presets[tier]); }}>{['Global Standard', 'Data Zone US', 'Data Zone EU', 'Custom'].map(t => <option key={t}>{t}</option>)}</select></label><div className="pricing-fields">{fields.map(([key, label]) => <label key={key}>{label}<input type="number" min={key === 'long_context_threshold' ? 1 : 0} max={key === 'long_context_threshold' ? 2000000 : key === 'search_per_thousand' ? 100000 : 10000} step={key === 'long_context_threshold' ? 1 : 'any'} value={draft[key]} disabled={draft.deployment_type !== 'Custom'} required onChange={e => setDraft({ ...draft, [key]: e.target.value === '' ? '' : Number(e.target.value) })} /></label>)}</div><RateDetails rates={draft} /><div className="form-actions"><span>{message}</span><button className="button primary" disabled={busy}>{busy ? 'Saving…' : 'Save pricing'}</button></div></form>}
  </>;
}
