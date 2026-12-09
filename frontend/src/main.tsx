import React, { useEffect, useState, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';
type Target = {
    id: string;
    url: string;
    destination: string;
    max_bytes: number;
};
type State = {
    token: string;
    busy: boolean;
    revision: number;
    result: any;
    prepared: any;
    events: any[];
    rows: any[][];
    fileRows: any[][];
    targets: Target[];
    files: {
        kind: string;
        name: string;
        url: string;
    }[];
    reasoning_configured: boolean;
};
const rules = ['Describe the topic, resource type and number of results.', 'You may find five candidates and select three; both quantities are preserved.', 'Research papers use arXiv initial-submission dates. “Recent” defaults to 12 months.', 'Request papers, datasets, repositories or documentation; mixed collections are supported.', 'Downloads always need your approval of the exact URL, destination and byte limit.', 'Purchases, messaging, uploads, arbitrary code and access-rule bypass are unsupported.'];
function App() {
    const [s, setS] = useState<State | null>(null), [page, setPage] = useState('Workspace'), [command, setCommand] = useState(''), [error, setError] = useState(''), [notice, setNotice] = useState(''), [pending, setPending] = useState(false), [selected, setSelected] = useState<string[]>([]), [filter, setFilter] = useState(''), [sort, setSort] = useState(false), [saved, setSaved] = useState(''), [metrics, setMetrics] = useState<any>(null), [audio, setAudio] = useState<Blob | null>(null), [recording, setRecording] = useState(false), [voiceBusy, setVoiceBusy] = useState(false);
    const recorder = useRef<MediaRecorder | null>(null), stream = useRef<MediaStream | null>(null), timer = useRef<number | null>(null), revision = useRef(-1);
    async function api(path: string, body?: unknown) { const res = await fetch('/api/' + path, { credentials: 'same-origin', ...(body !== undefined ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-NP-Token': s?.token || '' }, body: JSON.stringify(body) } : {}) }); if (!res.ok) {
        let e;
        try {
            e = await res.json();
        }
        catch { }
        throw Error(typeof e?.detail === 'string' ? e.detail : 'Request failed (' + res.status + '). Please refresh and try again.');
    } return res.json(); }
    function update(next: State) { setS(next); if (revision.current !== next.revision) {
        setSelected(next.targets.map(t => t.id));
        revision.current = next.revision;
    } }
    useEffect(() => { let alive = true; fetch('/api/session').then(r => { if (!r.ok)
        throw Error('Local server unavailable'); return r.json(); }).then(x => { if (alive)
        update(x); }).catch(e => setError(e.message)); return () => { alive = false; stream.current?.getTracks().forEach(t => t.stop()); if (timer.current)
        clearTimeout(timer.current); }; }, []);
    useEffect(() => { if (!s?.busy)
        return; let active = true; const id = setInterval(() => api('state').then(x => { if (active)
        update(x); }).catch(e => setError(e.message)), 800); return () => { active = false; clearInterval(id); }; }, [s?.busy]);
    async function act(path: string, body: any) { if (pending)
        return; setPending(true); setError(''); setNotice(''); try {
        const x = await api(path, body);
        if (x.message)
            setNotice(x.message);
        if (path === 'restore')
            setCommand(x.result?.original_instruction || '');
        update(await api('state'));
    }
    catch (e) {
        setError((e as Error).message);
    }
    finally {
        setPending(false);
    } }
    async function record() { setError(''); if (recording) {
        recorder.current?.stop();
        return;
    } try {
        stream.current = await navigator.mediaDevices.getUserMedia({ audio: true });
        const r = new MediaRecorder(stream.current);
        recorder.current = r;
        const chunks: BlobPart[] = [];
        r.ondataavailable = e => chunks.push(e.data);
        r.onstop = () => { setAudio(new Blob(chunks, { type: r.mimeType })); setRecording(false); stream.current?.getTracks().forEach(t => t.stop()); if (timer.current)
            clearTimeout(timer.current); };
        r.start();
        setRecording(true);
        timer.current = window.setTimeout(() => r.state === 'recording' && r.stop(), 29000);
    }
    catch {
        setError('Microphone access is unavailable. Allow access in your browser, upload an audio file, or type your instruction.');
    } }
    async function transcribe() { if (!audio || voiceBusy)
        return; setVoiceBusy(true); setError(''); try {
        const f = new FormData();
        f.append('audio', audio, 'instruction.webm');
        const r = await fetch('/api/transcribe', { method: 'POST', headers: { 'X-NP-Token': s?.token || '' }, body: f });
        const x = await r.json();
        if (!r.ok)
            throw Error(x.detail || 'Transcription failed');
        setCommand(x.text);
        setNotice('Transcript added. Review it before running.');
    }
    catch (e) {
        setError((e as Error).message);
    }
    finally {
        setVoiceBusy(false);
    } }
    const busy = !!s?.busy || pending;
    const result = s?.result || {};
    const status = busy ? 'RUNNING' : String(result.status || 'READY').toUpperCase();
    const stats = result.summary || {};
    const rows = (s?.rows || []).filter(r => r.join(' ').toLowerCase().includes(filter.toLowerCase())).sort((a, b) => sort ? String(a[1]).localeCompare(String(b[1])) : 0);
    const activeEvent = s?.events.at(-1)?.event?.replaceAll('_', ' ');
    function link(value: unknown) { const u = String(value || ''); return /^https?:\/\//i.test(u) ? <a href={u} target="_blank" rel="noreferrer">{u}</a> : u; }
    return <div className="shell"><aside className="sidebar"><a className="brand" href="#" onClick={e => { e.preventDefault(); setPage('Workspace'); }}><span className="brand-mark">N<span>✦</span></span><span>NeuroPilot<small>YOUR RESEARCH COMPANION</small></span></a><div className="nav-label">YOUR WORKBENCH</div><nav>{[['Workspace', '◈'], ['Downloads', '⇩'], ['Saved collections', '▤'], ['Model metrics', '◴'], ['Instruction guide', '⊙']].map(([name, icon]) => <button key={name} className={page === name ? 'nav-item active' : 'nav-item'} onClick={() => setPage(name)}><span aria-hidden>{icon}</span>{name}{name === 'Downloads' && !!s?.targets.length && <b>{s.targets.length}</b>}</button>)}</nav><div className="sidebar-note"><span className="mini-orbit">✧</span><strong>A little direction.<br />A lot less busywork.</strong><p>Find what matters. Keep every source and decision in view.</p></div><div className="local"><i /> Local workspace <small>Private session · CPU inference</small></div></aside>
 <div className="main"><header><div className="breadcrumb">Workbench <span>/</span> {page}</div><div className="connection"><i className={s ? 'online' : ''}/>{s ? 'Backend connected' : 'Connecting…'}</div></header><main>
 <div className="page-title"><div><div className="eyebrow">A MORE THOUGHTFUL WAY TO BROWSE</div><h1>{page === 'Workspace' ? 'From curiosity to collection.' : page}</h1><p>{page === 'Workspace' ? 'Tell NeuroPilot what you need. Follow the sources, then approve what to keep.' : 'Your real workspace records, with every decision accounted for.'}</p></div><span className={'badge ' + (status === 'SUCCESS' ? 'success' : status === 'FAILED' ? 'danger' : '')}>{busy && <span className="spinner"/>}{status.replaceAll('_', ' ')}</span></div>
 {!s?.reasoning_configured && s && <div className="callout warning"><strong>Simple commands are available.</strong> Complex-goal interpretation needs the server started with its secure key prompt. Your key never belongs in this page.</div>}
 {error && <div className="callout danger" role="alert">{error}</div>}{notice && <div className="callout" role="status">{notice}</div>}
 {page === 'Workspace' && <>
 <section className="card composer"><div className="section-heading"><span className="tile-icon">✧</span><div><h2>What would you like to explore?</h2><p>One instruction. A clear trail from search to result.</p></div><span className="subtle-pill">Text or voice</span></div><label className="sr-only" htmlFor="command">Instruction</label><textarea id="command" value={command} onChange={e => setCommand(e.target.value)} placeholder="Find three recent papers about image classification, open their abstracts, and prepare the PDFs for my approval." disabled={busy}/><div className="composer-bottom"><span className="hint">↳ Be specific about your topic, sources and quantities.</span><div className="actions"><button disabled={!s || pending || !s.busy} onClick={() => act('stop', {})}>Stop</button><button className="primary" disabled={!s || busy || !command.trim() || recording} onClick={() => act('run', { command, revision: s?.revision })}>Run instruction <span aria-hidden>↗</span></button></div></div><details className="voice"><summary>♩ Voice instruction <span>Record, review, then run</span></summary><div className="actions wrap"><button disabled={busy || voiceBusy} onClick={record}>{recording ? 'Stop recording' : 'Record microphone'}</button><label className="upload">Upload audio<input aria-label="Upload audio" type="file" accept="audio/*" disabled={recording || voiceBusy} onChange={e => setAudio(e.target.files?.[0] || null)}/></label><button disabled={!audio || voiceBusy || recording || busy} onClick={transcribe}>{voiceBusy ? 'Transcribing…' : 'Transcribe into instruction'}</button><button disabled={recording || voiceBusy} onClick={() => setAudio(null)}>Clear audio</button></div><p>Up to 30 seconds / 10 MiB. Transcription uses the existing local speech model. Always review the editable instruction.</p></details></section>
 <div className="metrics-strip">{[['Results selected', stats.selected ?? s?.rows.length ?? 0, '◈'], ['Verified pages', stats.verified_results ?? stats.abstracts_verified ?? 0, '◎'], ['Verified downloads', stats.downloaded_verified ?? stats.verified_downloads ?? 0, '⇩'], ['Awaiting your approval', s?.targets.length || 0, '◇']].map(([label, n, icon]) => <div className="metric" key={label}><span>{icon}</span><div><small>{label}</small><strong>{n}</strong></div></div>)}</div>
 <div className="work-grid"><section className="card"><div className="card-title"><h2>Execution journal</h2><span className="subtle-pill">Live evidence</span></div>{!s?.events.length ? <div className="empty"><span>⌁</span><h3>Ready when you are.</h3><p>Your actual steps and outcomes will appear here.<br />Nothing has been executed yet.</p></div> : <><p className="recorded-instruction">{result.original_instruction}</p><p className="activity" aria-live="polite">{activeEvent}</p><ol className="timeline">{s.events.slice(-7).map((e, i) => <li key={i}><i /><div>{e.event?.replaceAll('_', ' ')}{e.error && <small>{String(e.error)}</small>}</div></li>)}</ol><p className="hint">Recorded events only. No estimated completion percentage.</p></>}{(result.error || result.reason) && <div className="callout danger">{result.error || result.reason}</div>}{!!result.warnings?.length && <ul>{result.warnings.map((x: string, i: number) => <li key={i}>{x}</li>)}</ul>}{result.final_url && <p>Last browser page: {link(result.final_url)}</p>}<details><summary>Validated plan & raw model provenance</summary><pre>{JSON.stringify(s?.prepared || {}, null, 2)}</pre></details><details><summary>Full execution record</summary><pre>{JSON.stringify({ result, events: s?.events }, null, 2)}</pre></details></section><section className="card side-guide"><div className="card-title"><h2>Small details, better results.</h2><span aria-hidden>⊙</span></div><p>Give your search a destination, not a script.</p><ul><li><b>A topic</b><span>What are you looking for?</span></li><li><b>A quantity</b><span>How many candidates, and how many to keep?</span></li><li><b>A next step</b><span>Open abstracts, compare files, or prepare a download.</span></li></ul><div className="approval-note"><span>◇</span><p><b>You have the final say.</b> Files download only after you approve the exact targets.</p></div><button className="text-button" onClick={() => setPage('Instruction guide')}>Read the instruction guide →</button></section></div>
 <section className="card"><div className="card-title"><div><h2>Collected sources</h2><p>Observed results, with original links and metadata.</p></div><div className="actions wrap"><input aria-label="Search all collected results" placeholder="Search all results…" value={filter} onChange={e => setFilter(e.target.value)}/><button aria-pressed={sort} onClick={() => setSort(!sort)}>Title {sort ? 'A–Z' : 'order'}</button></div></div>{rows.length ? <div className="table-scroll" role="region" aria-label="Collected sources table" tabIndex={0}><table><thead><tr><th>Source / title</th><th>Metadata</th><th>Description</th></tr></thead><tbody>{rows.map((r, i) => <tr key={i}><td><small>{r[2] || 'Source'}</small><strong>{r[1]}</strong>{link(r[5])}{r[6] && <p>README: {link(r[6])}</p>}</td><td>{r[3] || '—'}<small>Relevance: {String(r[4] ?? '—')}</small></td><td>{r[7] || 'No description recorded.'}</td></tr>)}</tbody></table></div> : <div className="empty compact">{filter ? 'No results match your search.' : 'Your collection is waiting for its first source.'}</div>}<p className="hint">Search and title sorting apply to all collected results in this session.</p></section>
 </>}
 {(page === 'Downloads' || page === 'Workspace') && <section className="card"><div className="card-title"><div><h2>Download manager</h2><p>Exact source files. Explicit approval. Verified bytes.</p></div><span className="tile-icon">⇩</span></div>{s?.fileRows.length ? <div className="table-scroll" role="region" aria-label="Exact download targets table" tabIndex={0}><table className="file-table"><thead><tr>{['Result', 'Selected source', 'Filename', 'Format', 'Exact URL', 'Destination', 'Approval', 'Status', 'Issue'].map(x => <th key={x}>{x}</th>)}</tr></thead><tbody>{s.fileRows.map((r, i) => <tr key={i}>{r.map((x, j) => <td key={j}>{j === 4 ? link(x) : String(x ?? '')}</td>)}</tr>)}</tbody></table></div> : <div className="empty compact">No file targets yet. A search never implies permission to download.</div>}
 {!!s?.targets.length && <><fieldset disabled={busy}><legend>Review and select pending files</legend>{s.targets.map(t => <label className="target" key={t.id}><input type="checkbox" checked={selected.includes(t.id)} onChange={e => setSelected(e.target.checked ? [...selected, t.id] : selected.filter(x => x !== t.id))}/><span><strong>{t.destination.split(/[\\/]/).at(-1)}</strong>{t.url}<small>Destination: {t.destination}<br />Limit: {t.max_bytes.toLocaleString()} bytes</small></span></label>)}</fieldset><div className="actions wrap"><button className="primary" disabled={busy || !selected.length} onClick={() => act('decision', { ids: selected, approved: true, revision: s.revision })}>Approve selected batch</button><button disabled={busy || !selected.length} onClick={() => act('decision', { ids: selected, approved: false, revision: s.revision })}>Reject selected batch</button></div></>}
 <div className="download-grid">{['source', 'report'].map(kind => <div key={kind}><h3>{kind === 'source' ? 'Verified source files' : 'Reports & execution traces'}</h3>{s?.files.filter(f => f.kind === kind).map(f => <a className="download-link" href={f.url} key={f.url}>↧ {f.name}</a>)}{!s?.files.some(f => f.kind === kind) && <p className="hint">Nothing available yet.</p>}</div>)}</div></section>}
 {page === 'Saved collections' && <section className="card"><h2>Pick up where you left off.</h2><p>Load a recorded collection without rerunning its search or approving any files.</p><label htmlFor="saved">Collection ID</label><div className="actions wrap"><input id="saved" value={saved} onChange={e => setSaved(e.target.value)} placeholder="32-character collection ID"/><button className="primary" disabled={busy || !/^[a-f0-9]{32}$/.test(saved)} onClick={() => act('restore', { collection_id: saved })}>Load saved collection</button></div><p className="hint">The loaded result appears in Workspace and Downloads.</p></section>}
 {page === 'Model metrics' && <section className="card"><h2>Recorded model evaluations</h2><p>Original reports from artifacts/. Silver-label diagnostics are not human-reviewed gold evaluation.</p><button disabled={busy} onClick={() => api('metrics').then(setMetrics).catch(e => setError(e.message))}>Load actual evaluation reports</button>{metrics && Object.entries(metrics).map(([name, v]) => <details key={name} open><summary>{name.replaceAll('_', ' ')}</summary><pre>{JSON.stringify(v, null, 2)}</pre></details>)}</section>}
 {page === 'Instruction guide' && <section className="card guide"><h2>Give your goal a little shape.</h2><p>NeuroPilot is a bounded browser assistant. Clear constraints make outcomes easier to verify.</p>{rules.map((r, i) => <div className="rule" key={r}><b>{String(i + 1).padStart(2, '0')}</b><p>{r}</p></div>)}<h3>Know the limits</h3><p>Source access, network availability and file formats affect completion. Ambiguous targets require clarification. The existing visual detector is provisional; no model promotion or universal reliability is claimed. Downloads and read-only discovery are separate steps.</p></section>}
 <footer><span>✦ NeuroPilot</span><span>Source-backed. Approval-led. Traceable.</span></footer>
 </main></div></div>;
}
createRoot(document.getElementById('root')!).render(<App />);
