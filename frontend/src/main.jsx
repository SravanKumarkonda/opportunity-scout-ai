import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Radar, Search, Bookmark, Building2, Settings2, Sparkles, Globe2, MapPin, ExternalLink, X, Check, LoaderCircle, AlertCircle, Download, Clock3, ChevronRight, SlidersHorizontal, FileText, Send, Copy, Trash2, ShieldCheck, Activity, CircleStop, RefreshCw, Layers3, Plus, CheckCircle2 } from 'lucide-react';
import './styles.css';
import AgentProgress from './AgentProgress';

const DEFAULT_PROFILE = { company: 'Your company', offering: 'AI automation, computer vision inspection, and custom software development', geography: 'Australia', industries: 'Telecom, manufacturing, infrastructure' };
const DEFAULT_QUERY = 'Find upcoming projects in Australia that could need inspection automation, computer vision, or AI-based quality assurance. Prioritize recent announcements and open procurement.';
const text = fact => fact?.value || 'Not disclosed';
const dateText = date => new Date(date).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });

async function api(path, options = {}) {
  let response;
  try { response = await fetch('/api' + path, { ...options, headers: { 'Content-Type': 'application/json', ...options.headers } }); }
  catch { throw new Error('Cannot reach the local server. Check that start.ps1 is running.'); }
  let body;
  try { body = await response.json(); } catch { throw new Error('The server returned an unreadable response.'); }
  if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : body.message || 'The request could not be completed. Check your input.');
  return body;
}

function App() {
  const [tab, setTab] = useState('discover');
  const [profile, setProfile] = useState(DEFAULT_PROFILE);
  const [query, setQuery] = useState(DEFAULT_QUERY);
  const [mode, setMode] = useState('live');
  const [config, setConfig] = useState(null);
  const [run, setRun] = useState(null);
  const [runs, setRuns] = useState([]);
  const [saved, setSaved] = useState([]);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState('');
  const [toast, setToast] = useState('');
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState('All opportunities');
  const [search, setSearch] = useState('');
  const [sort, setSort] = useState('relevance');
  const active = run && ['queued', 'running'].includes(run.status);

  const refreshSaved = async () => setSaved(await api('/saved'));
  useEffect(() => {
    Promise.all([api('/config'), api('/profile'), api('/saved'), api('/runs')]).then(async ([c, p, s, r]) => {
      setConfig(c); if (p) setProfile(p); setSaved(s); setRuns(r);
      const recent = r.find(item => ['queued', 'running'].includes(item.status)) || r[0];
      if (recent) setRun(await api('/runs/' + recent.id));
    }).catch(e => setError(e.message));
  }, []);

  useEffect(() => {
    if (!active) return;
    let disposed = false;
    let timer;
    async function poll() {
      try {
        const updated = await api('/runs/' + run.id);
        if (disposed) return;
        setRun(updated);
        if (['queued', 'running'].includes(updated.status)) timer = setTimeout(poll, 1400);
        else setRuns(await api('/runs'));
      } catch (e) {
        if (!disposed) { setError(e.message); timer = setTimeout(poll, 4000); }
      }
    }
    timer = setTimeout(poll, 400);
    return () => { disposed = true; clearTimeout(timer); };
  }, [run?.id, active]);

  useEffect(() => { if (!toast) return; const timer = setTimeout(() => setToast(''), 3500); return () => clearTimeout(timer); }, [toast]);

  const start = async e => {
    e.preventDefault(); setBusy(true); setError(''); setSelected(null);
    try {
      const next = await api('/runs', { method: 'POST', body: JSON.stringify({ profile, query, mode }) });
      setRun(next); setFilter('All opportunities'); setSearch('');
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  };
  const save = async (opportunity, runId) => {
    try { await api('/saved', { method: 'POST', body: JSON.stringify({ run_id: runId, opportunity_id: opportunity.id }) }); await refreshSaved(); setToast('Added to your shortlist'); }
    catch (e) { setError(e.message); }
  };
  const open = (opportunity, sources, runId) => setSelected({ opportunity, sources, runId });
  const opportunities = run?.result?.opportunities || [];
  const filtered = opportunities.filter(o => (filter === 'All opportunities' || o.opportunity_kind === filter) && [text(o.name), text(o.owner), text(o.location)].join(' ').toLowerCase().includes(search.toLowerCase())).sort((a, b) => sort === 'relevance' ? b.analysis.relevance - a.analysis.relevance : (a.deadline.value || '9999').localeCompare(b.deadline.value || '9999'));
  const selectedSaved = selected && saved.find(s => s.run_id === selected.runId && s.opportunity.id === selected.opportunity.id);

  return <div className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="#" onClick={e => { e.preventDefault(); setTab('discover'); }}><span className="brand-icon"><Radar size={27} /></span><span>Opportunity<span className="brand-second">Scout <b>AI</b></span></span></a>
      <div className="workspace-label">SALES WORKSPACE</div>
      <nav aria-label="Main navigation">
        {[['discover', Search, 'Discover'], ['shortlist', Bookmark, 'Shortlist'], ['profile', Building2, 'Company profile']].map(([key, Icon, label]) => <button key={key} aria-label={label} className={'nav-item ' + (tab === key ? 'active' : '')} onClick={() => { setTab(key); setError(''); }}><Icon size={19} />{label}{key === 'shortlist' && <span className="nav-count">{saved.length}</span>}</button>)}
      </nav>
      <div className="sidebar-note"><div className="small-icon"><Sparkles size={19} /></div><strong>A better starting point.</strong><p>Turn public project signals into your next sales conversation.</p></div>
      <div className="sidebar-bottom"><span className="avatar">{profile.company.slice(0, 2).toUpperCase()}</span><div><strong>{profile.company}</strong><span>Local workspace</span></div><Settings2 size={16} /></div>
    </aside>

    <main className="main">
      <header className="topbar"><div className="breadcrumb">Workspace <ChevronRight size={14} /> <span>{{ discover: 'Discover opportunities', shortlist: 'Your shortlist', profile: 'Company profile' }[tab]}</span></div><span className="local-badge"><span /> Running locally</span></header>
      <div className="page-content">
        {error && <div className="alert error" role="alert"><AlertCircle size={18} /><span>{error}</span><button aria-label="Dismiss error" onClick={() => setError('')}><X size={16} /></button></div>}
        {tab === 'discover' && <>
          <div className="page-heading"><div><div className="eyebrow">FIND WHAT’S NEXT</div><h1>Good opportunities.<br /><span>Less searching.</span></h1><p>Your offering. The right projects. A clear next step.</p></div><div className="heading-art" aria-hidden="true"><div className="radar-ring ring-1" /><div className="radar-ring ring-2" /><div className="radar-ring ring-3" /><Radar size={64} strokeWidth={1} /><span className="radar-mark one" /><span className="radar-mark two" /></div></div>
          <form className="search-panel" onSubmit={start}>
            <div className="panel-heading"><span><Sparkles size={18} /> What would you like to find?</span><div className="segmented" aria-label="Research mode">{['live', 'sample'].map(item => <button key={item} type="button" disabled={active} aria-pressed={mode === item} className={mode === item ? 'selected' : ''} onClick={() => setMode(item)}>{item === 'live' ? 'Live research' : 'Sample walkthrough'}</button>)}</div></div>
            <label className="sr-only" htmlFor="query">Describe your opportunity search</label><textarea id="query" value={query} onChange={e => setQuery(e.target.value)} minLength={10} maxLength={3000} required placeholder="Find projects that could need what we sell…" disabled={active} />
            <div className="search-bottom"><button className="profile-chip" type="button" onClick={() => setTab('profile')}><Building2 size={15} /><span>{profile.company}</span><span className="chip-divider" /><MapPin size={14} /><span>{profile.geography}</span><SlidersHorizontal size={14} /></button><button className="button primary" disabled={active || busy || (mode === 'live' && !config?.configured)}>{active || busy ? <LoaderCircle className="spin" size={17} /> : <Search size={17} />}{active ? 'Research in progress' : 'Discover opportunities'}</button></div>
            {mode === 'sample' ? <div className="form-note amber"><FileText size={14} /> Fictional sample data. No web search or model calls.</div> : !config?.configured ? <div className="form-note"><AlertCircle size={14} /> Add your Azure key in .env to start live research. </div> : <div className="form-note"><ShieldCheck size={14} /> Public sources · Evidence-linked results · Up to 10 model requests per run</div>}
          </form>

          {run && <AgentProgress key={run.id} run={run} onCancel={async () => { try { setRun(await api('/runs/' + run.id + '/cancel', { method: 'POST' })); } catch (e) { setError(e.message); } }} />}
          {run?.status === 'failed' && <div className="alert error" role="alert"><AlertCircle size={19} /><div><strong>Research could not finish</strong><p>{run.error}</p></div></div>}
          {run?.status === 'cancelled' && <div className="alert"><CircleStop size={18} />{run.error}</div>}

          {run?.status === 'completed' ? <>
            {run.request.mode === 'sample' && <div className="sample-banner"><FileText size={17} /><span><strong>Sample walkthrough</strong> — these projects are fictional and are not sales leads.</span></div>}
            <div className="stats-grid"><Stat label="Opportunities found" value={opportunities.length} icon={Layers3} /><Stat label="Strong fit · 80+" value={opportunities.filter(o => o.analysis.relevance >= 80).length} icon={Sparkles} /><Stat label="Sources discovered" value={run.result.sources.length} icon={Globe2} /><Stat label="Web search calls" value={run.result.metrics.web_search_calls} icon={Activity} /></div>
            <div className="section-heading"><div><h2>Opportunity radar <span>{opportunities.length}</span></h2><p>{run.request.mode === 'sample' ? 'Illustrative results for your rehearsal.' : 'Ranked by fit to the company profile used for this run.'}</p></div><div className="results-actions"><label className="sr-only" htmlFor="sort">Sort results</label><select id="sort" value={sort} onChange={e => setSort(e.target.value)}><option value="relevance">Highest relevance</option><option value="deadline">Earliest deadline</option></select></div></div>
            <div className="result-toolbar"><div className="filter-tabs">{['All opportunities', 'Confirmed procurement', 'Potential lead'].map(item => <button key={item} className={filter === item ? 'active' : ''} onClick={() => setFilter(item)}>{item}</button>)}</div><label className="inline-search"><Search size={16} /><input aria-label="Filter results" placeholder="Filter results…" value={search} onChange={e => setSearch(e.target.value)} /></label></div>
            <div className="opportunity-grid">{filtered.map(opp => <OpportunityCard key={opp.id} opportunity={opp} isSaved={saved.some(s => s.run_id === run.id && s.opportunity.id === opp.id)} onSave={() => save(opp, run.id)} onOpen={() => open(opp, run.result.sources, run.id)} />)}</div>
            {!filtered.length && <div className="empty-state compact"><Search size={30} /><h3>{opportunities.length ? 'No matching results' : 'No supported opportunities found'}</h3><p>{opportunities.length ? 'Try another filter or search term.' : 'Try broadening your offering, location, or search window.'}</p></div>}
            <p className="research-note"><ShieldCheck size={15} /><span>{run.result.research_note} Relevance scores indicate fit, not the probability of winning a contract. Review cited sources before acting.</span></p>
          </> : !active && !run && <div className="intro-grid"><Intro icon={Globe2} title="Discover the signals" text="Find projects, tenders and expansion plans across public sources." /><Intro icon={ShieldCheck} title="See the evidence" text="Know what’s confirmed, what’s inferred and what’s still unknown." /><Intro icon={Sparkles} title="Find your angle" text="Understand the product fit, potential buyer and next sales action." /></div>}
          {runs.length > 0 && <details className="history"><summary><Clock3 size={16} /> Recent research <span>{runs.length}</span></summary><div>{runs.slice(0, 8).map(item => <button key={item.id} disabled={active || busy} onClick={async () => { try { setRun(await api('/runs/' + item.id)); setSearch(''); setFilter('All opportunities'); } catch (e) { setError(e.message); } }}><span>{item.request.mode === 'sample' ? 'Sample · ' : ''}{item.request.query}</span><small>{dateText(item.created_at)} · {item.status}</small></button>)}</div></details>}
        </>}

        {tab === 'shortlist' && <><PageTitle eyebrow="YOUR SALES PIPELINE" title="Worth a closer look." description="Saved opportunities, next steps and conversations in progress." action={saved.length > 0 && <a className="button secondary" href="/api/export"><Download size={17} />Export CSV</a>} />{saved.length ? <div className="opportunity-grid">{saved.map(item => <OpportunityCard key={item.id} opportunity={item.opportunity} isSaved status={item.status} onOpen={() => open(item.opportunity, item.sources, item.run_id)} onSave={() => open(item.opportunity, item.sources, item.run_id)} />)}</div> : <div className="empty-state"><Bookmark size={34} /><h3>Your next opportunity belongs here</h3><p>Save projects from Discover to track your research and outreach.</p><button className="button primary" onClick={() => setTab('discover')}>Discover opportunities</button></div>}</>}
        {tab === 'profile' && <Profile profile={profile} onSave={async p => { await api('/profile', { method: 'PUT', body: JSON.stringify(p) }); setProfile(p); setToast('Company profile saved'); }} />}
        <footer><span><Radar size={15} /> OpportunityScout AI</span><span>Research with evidence. Sell with context.</span></footer>
      </div>
    </main>
    {toast && <div className="toast" role="status"><CheckCircle2 size={18} />{toast}</div>}
    {selected && <Detail key={selected.runId + selected.opportunity.id} selected={selected} saved={selectedSaved} onClose={() => setSelected(null)} onSave={() => save(selected.opportunity, selected.runId)} onUpdate={async values => { await api('/saved/' + encodeURIComponent(selectedSaved.id), { method: 'PATCH', body: JSON.stringify(values) }); await refreshSaved(); setToast('Opportunity updated'); }} onRemove={async () => { await api('/saved/' + encodeURIComponent(selectedSaved.id), { method: 'DELETE' }); await refreshSaved(); setSelected(null); setToast('Removed from shortlist'); }} />}
  </div>;
}

function PageTitle({ eyebrow, title, description, action }) { return <div className="page-title"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action}</div>; }
function Intro({ icon: Icon, title, text }) { return <div className="intro"><Icon size={23} /><h3>{title}</h3><p>{text}</p></div>; }
function Stat({ label, value, icon: Icon }) { return <div className="stat"><div><span>{label}</span><strong>{value}</strong></div><Icon size={20} /></div>; }

function OpportunityCard({ opportunity: opp, isSaved, status, onSave, onOpen }) {
  return <article className="opportunity-card"><div className="card-top"><span className={'badge ' + (opp.sample ? 'sample' : opp.opportunity_kind === 'Confirmed procurement' ? 'green' : 'blue')}>{opp.sample ? 'Fictional sample' : opp.opportunity_kind}</span><button className={'icon-button bookmark ' + (isSaved ? 'saved' : '')} aria-label={isSaved ? 'Saved opportunity' : 'Save opportunity'} aria-pressed={isSaved} disabled={isSaved && !status} onClick={onSave}><Bookmark size={19} fill={isSaved ? 'currentColor' : 'none'} /></button></div><button className="card-title" onClick={onOpen}>{text(opp.name)}</button><p className="owner"><Building2 size={14} />{text(opp.owner)}</p><p className="card-summary">{text(opp.summary)}</p><div className="card-meta"><span><MapPin size={14} />{text(opp.location)}</span><span><Clock3 size={14} />{text(opp.stage)}</span></div><div className="match-box"><div className="score"><strong>{opp.analysis.relevance}<small>/100</small></strong><span>{opp.sample ? 'Illustrative fit' : 'Relevance'}</span></div><p>{opp.analysis.relevance_reason}</p></div><div className="card-bottom"><span>{status ? <span className="badge muted">{status}</span> : opp.deadline.value ? `Due ${opp.deadline.value}` : 'Procurement timing unconfirmed'}</span><button className="text-button" onClick={onOpen}>View opportunity</button></div></article>;
}

function Profile({ profile, onSave }) {
  const [draft, setDraft] = useState(profile); const [busy, setBusy] = useState(false); const [error, setError] = useState('');
  return <><PageTitle eyebrow="START WITH WHAT YOU SELL" title="Your company. Your edge." description="Give the agents context to recognise the opportunities that matter to you." /><form className="settings-card profile-form" onSubmit={async e => { e.preventDefault(); setBusy(true); setError(''); try { await onSave(draft); } catch (e) { setError(e.message); } finally { setBusy(false); } }}><div className="form-card-heading"><Building2 size={22} /><div><h2>Company profile</h2><p>Used for future searches. Existing results keep their original context.</p></div></div><label>Company name<input required maxLength={200} value={draft.company} onChange={e => setDraft({ ...draft, company: e.target.value })} /></label><label>Products and services<textarea required minLength={5} maxLength={4000} rows={5} value={draft.offering} onChange={e => setDraft({ ...draft, offering: e.target.value })} /><small>Be specific about what you sell and which problems you solve.</small></label><div className="form-row"><label>Target geography<input required minLength={2} maxLength={300} value={draft.geography} onChange={e => setDraft({ ...draft, geography: e.target.value })} /></label><label>Target industries <span className="optional">optional</span><input maxLength={500} value={draft.industries} onChange={e => setDraft({ ...draft, industries: e.target.value })} /></label></div>{error && <div className="alert error" role="alert">{error}</div>}<div className="form-actions"><span>Stored locally on this computer.</span><button className="button primary" disabled={busy}>{busy ? <LoaderCircle className="spin" size={17} /> : <Check size={17} />}Save profile</button></div></form></>;
}

function Detail({ selected, saved, onClose, onSave, onUpdate, onRemove }) {
  const { opportunity: opp, sources } = selected;
  const [draft, setDraft] = useState(opp.analysis.outreach_draft);
  const [notes, setNotes] = useState(saved?.notes || '');
  const [status, setStatus] = useState(saved?.status || 'New');
  const [message, setMessage] = useState('');
  const [pending, setPending] = useState(false);
  const dialog = useRef(null);
  useEffect(() => {
    const old = document.activeElement; dialog.current?.focus(); const oldOverflow = document.body.style.overflow; document.body.style.overflow = 'hidden';
    const keydown = e => { if (e.key === 'Escape') onClose(); if (e.key === 'Tab') { const elements = dialog.current.querySelectorAll('button:not(:disabled), a[href], input, textarea, select, [tabindex="0"]'); const first = elements[0]; const last = elements[elements.length - 1]; if (e.shiftKey && (document.activeElement === first || document.activeElement === dialog.current)) { e.preventDefault(); last?.focus(); } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first?.focus(); } } };
    document.addEventListener('keydown', keydown); return () => { document.removeEventListener('keydown', keydown); document.body.style.overflow = oldOverflow; old?.focus(); };
  }, []);
  const citedIds = new Set(Object.values(opp).flatMap(value => value?.source_ids || []));
  const citedSources = sources.filter(s => citedIds.has(s.id));
  const perform = async action => { setPending(true); setMessage(''); try { await action(); setMessage('Saved'); } catch (e) { setMessage(e.message); } finally { setPending(false); } };
  const FactView = ({ label, field }) => <div className="fact"><dt>{label}</dt><dd>{text(opp[field])}{opp[field]?.source_ids?.map(id => { const source = sources.find(s => s.id === id); return source && <a key={id} className="source-ref" href={source.url} target="_blank" rel="noreferrer" aria-label={`Source ${id}: ${source.title}`}>[{id}]</a>; })}</dd></div>;
  return <div className="modal-backdrop" onClick={e => { if (e.target === e.currentTarget) onClose(); }}><section className="detail-panel" role="dialog" aria-modal="true" aria-labelledby="detail-title" tabIndex={-1} ref={dialog}><div className="detail-top"><span><FileText size={17} />Opportunity brief</span><button className="icon-button" aria-label="Close opportunity" onClick={onClose}><X size={21} /></button></div><div className="detail-content"><span className={'badge ' + (opp.sample ? 'sample' : 'blue')}>{opp.sample ? 'Fictional sample — not a real opportunity' : opp.opportunity_kind}</span><h2 id="detail-title">{text(opp.name)}</h2><p className="detail-summary">{text(opp.summary)}</p><div className="detail-score"><Sparkles size={22} /><div><strong>{opp.analysis.relevance}/100 relevance</strong><p>{opp.analysis.relevance_reason}</p><small>Product fit, not win probability{opp.sample ? ' · illustrative score' : ''}</small></div></div><h3>{opp.sample ? 'Illustrative project details' : 'Source-linked project facts'}</h3><dl className="facts-grid"><FactView label="Project owner" field="owner" /><FactView label="Main contractor" field="contractor" /><FactView label="Location" field="location" /><FactView label="Industry" field="industry" /><FactView label="Project stage" field="stage" /><FactView label="Procurement status" field="tender_status" /><FactView label="Total project budget" field="project_budget" /><FactView label="Procurement budget" field="procurement_budget" /><FactView label="Published deadline" field="deadline" /><FactView label="Public procurement contact" field="procurement_contact" /><FactView label="Published requirements" field="requirements" /></dl><h3>Sales assessment <span className="badge muted">AI inference</span></h3><div className="analysis-section"><h4>What you could offer</h4><div className="offering-tags">{opp.analysis.matched_offerings.map((item, i) => <span key={i}>{item}</span>)}</div><h4>Potential purchasing organisation</h4><p>{opp.analysis.buyer_hypothesis}</p><h4>Recommended next action</h4><p>{opp.analysis.next_action}</p></div>{opp.uncertainties.length > 0 && <div className="uncertainties"><strong><AlertCircle size={16} />What still needs checking</strong><ul>{opp.uncertainties.map((item, i) => <li key={i}>{item}</li>)}</ul></div>}<h3>Supporting sources <span className="badge muted">{citedSources.length}</span></h3>{citedSources.length ? <div className="sources-list">{citedSources.map(source => <a key={source.id} href={source.url} target="_blank" rel="noreferrer"><span className="source-id">{source.id}</span><div><strong>{source.title}</strong><small>{source.url}</small></div><ExternalLink size={16} /></a>)}</div> : <p className="muted-text">{opp.sample ? 'No sources: this is a fictional sample.' : 'No source references available.'}</p>}<h3>Outreach draft <span className="badge muted">Review before use</span></h3><label className="sr-only" htmlFor="outreach">Editable outreach draft</label><textarea id="outreach" className="outreach" value={draft} onChange={e => setDraft(e.target.value)} /><div className="draft-footer"><span>Edits are temporary. Copy your draft to keep it. Nothing is sent.</span><button className="text-button" onClick={async () => { try { await navigator.clipboard.writeText(draft); setMessage('Draft copied'); } catch { setMessage('Clipboard unavailable. Select and copy the draft manually.'); } }}><Copy size={15} />Copy draft</button></div>{saved && <div className="tracking"><h3>Track this opportunity</h3><label>Status<select value={status} onChange={e => setStatus(e.target.value)}>{['New', 'Reviewing', 'Contacted', 'Dismissed'].map(item => <option key={item}>{item}</option>)}</select></label><label>Notes<textarea value={notes} maxLength={8000} rows={3} onChange={e => setNotes(e.target.value)} placeholder="Your research notes and follow-up plans…" /></label></div>}{message && <div className="inline-feedback" role="status">{message}</div>}</div><div className="detail-actions">{saved ? <><button className="button danger" disabled={pending} onClick={() => perform(onRemove)}><Trash2 size={16} />Remove</button><button className="button primary" disabled={pending} onClick={() => perform(() => onUpdate({ status, notes }))}><Check size={16} />Save changes</button></> : <><span>Keep this opportunity in your pipeline.</span><button className="button primary" disabled={pending} onClick={() => perform(onSave)}><Bookmark size={16} />Save opportunity</button></>}</div></section></div>;
}

createRoot(document.getElementById('root')).render(<App />);
