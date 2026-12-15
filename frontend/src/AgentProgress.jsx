import React, { useState } from 'react';
import { Activity, Check, CircleStop, Globe2, Layers3, LoaderCircle, ShieldCheck, Sparkles } from 'lucide-react';

const stages = [{ key: 'orchestrator', label: 'Plan', icon: Layers3 }, { key: 'research', label: 'Research', icon: Globe2 }, { key: 'verification', label: 'Verify', icon: ShieldCheck }, { key: 'sales', label: 'Match', icon: Sparkles }];
const dateText = value => new Date(value).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
const fact = value => value?.value || 'Not disclosed';

export default function AgentProgress({ run, onCancel }) {
  const [selected, setSelected] = useState(null);
  const events = run.events || [];
  const running = ['queued', 'running'].includes(run.status);
  const last = events.at(-1);
  const currentIndex = stages.findIndex(stage => stage.key === last?.agent);
  const stageEvents = events.filter(event => event.agent === selected && event.title !== 'Research complete');
  const opportunities = run.result?.opportunities || [];
  const stageStatus = (stage, index) => {
    const started = events.some(event => event.agent === stage.key && event.title !== 'Research complete');
    if (run.status === 'completed') return started ? 'Completed' : 'Not needed';
    if (started && currentIndex > index) return 'Completed';
    if (started) return running ? 'In progress' : 'Stopped';
    return 'Not started';
  };
  const renderEvent = (event, index) => <div className="activity-item" key={index}><span>{dateText(event.at)}</span><div><strong>{event.title}</strong><p>{event.detail}</p>{event.queries && <ul>{event.queries.map(query => <li key={query}>{query}</li>)}</ul>}</div></div>;
  return <div className="agent-panel">
    <div className="agent-heading"><span><Activity size={17} /><strong>{running ? 'Your research team is working' : run.status === 'completed' ? 'Research activity' : 'Research stopped'}</strong>{run.request.mode === 'sample' && <span className="badge muted">Sample</span>}</span>{running ? <button className="text-button" onClick={onCancel}><CircleStop size={15} />Cancel</button> : <span className="muted-text">{dateText(run.created_at)}</span>}</div>
    <div className="agent-stages" aria-label="Research stages">{stages.map((stage, index) => {
      const status = stageStatus(stage, index);
      const Icon = stage.icon;
      return <button type="button" key={stage.key} id={`stage-${stage.key}`} aria-expanded={selected === stage.key} aria-controls="stage-details" className={'agent-stage ' + (status === 'Completed' ? 'done ' : status === 'In progress' ? 'working ' : '') + (selected === stage.key ? 'selected' : '')} onClick={() => setSelected(selected === stage.key ? null : stage.key)}><span>{status === 'Completed' ? <Check size={16} /> : <Icon size={16} />}</span>{stage.label}{status === 'In progress' && <LoaderCircle className="spin" size={14} />}</button>;
    })}</div>
    {running && <p className="current-task" aria-live="polite">{last?.title || 'Preparing research…'}</p>}
    {selected && <section className="stage-details" id="stage-details" aria-labelledby={`stage-${selected}`}>
      <div className="stage-detail-heading"><strong>{stages.find(stage => stage.key === selected).label} details</strong><span className="badge muted">{stageStatus(stages.find(stage => stage.key === selected), stages.findIndex(stage => stage.key === selected))}</span></div>
      {stageEvents.map(renderEvent)}
      {!stageEvents.length && <p>{run.status === 'completed' ? 'This stage was not needed for this run.' : 'Not started. Details will appear when this stage runs.'}</p>}
      {selected === 'research' && run.result && <><h4>Sources found</h4>{run.result.sources.length ? <div className="sources-list">{run.result.sources.map(source => <a key={source.id} href={source.url} target="_blank" rel="noreferrer"><div><strong>{source.title}</strong><small>{source.url}</small></div></a>)}</div> : <p>No sources recorded.</p>}</>}
      {selected === 'verification' && run.result && <><p>{run.result.research_note}</p>{opportunities.map(opp => <article className="stage-result" key={opp.id}><h4>{fact(opp.name)}</h4><p>{opp.opportunity_kind} · Tender status: {fact(opp.tender_status)}</p><p>Owner: {fact(opp.owner)} · Deadline: {fact(opp.deadline)}</p>{opp.uncertainties?.length > 0 && <><strong>Missing or uncertain information</strong><ul>{opp.uncertainties.map((item, index) => <li key={index}>{item}</li>)}</ul></>}</article>)}</>}
      {selected === 'sales' && run.result && opportunities.map(opp => <article className="stage-result" key={opp.id}><h4>{fact(opp.name)} · {opp.analysis.relevance}/100 fit</h4><p>{opp.analysis.relevance_reason}</p><p><strong>Offering fit:</strong> {opp.analysis.matched_offerings.join(', ')}</p><p><strong>Potential buyer:</strong> {opp.analysis.buyer_hypothesis}</p><p><strong>Next action:</strong> {opp.analysis.next_action}</p></article>)}
      {!run.result && selected !== 'orchestrator' && stageEvents.length > 0 && <p className="muted-text">{running ? 'Activity updates appear here as research runs. Detailed results appear when the run completes.' : 'No final results are available for this stopped run.'}</p>}
    </section>}
    <details className="activity-details"><summary>View all activity and research plan</summary>{events.map(renderEvent)}</details>
  </div>;
}
