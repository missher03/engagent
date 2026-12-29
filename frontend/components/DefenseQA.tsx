"use client";
import { useEffect, useRef, useState } from "react";
import { api, post, speakSeq } from "@/lib/api";
import { startDictation } from "@/lib/dictation";
import Icon from "./Icon";
import ImportPack from "./ImportPack";

type Item = { question: string; answer: string; points: string[]; followup: string; last_score: number | null };
type PSet = { id: number; title: string; groups: { name: string; items: Item[] }[] };
type Grade = { content_score: number; language_band: number; feedback_vi: string; corrected: string; missing_vi?: string[]; followup?: string };

const say = (text: string, rate = 0.95) => speakSeq([{ text, lang: "en-US", rate }]);

function shuffled<T>(xs: T[]): T[] {
  const a = [...xs];
  for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
  return a;
}

/** Một câu hỏi. Được gắn key theo câu nên mọi trạng thái bắt đầu lại khi chuyển câu. */
function Question({ setId, it }: { setId: number; it: Item }) {
  const [answer, setAnswer] = useState("");
  const [hint, setHint] = useState(false);
  const [model, setModel] = useState(false);
  const [grade, setGrade] = useState<Grade | null>(null);
  const [listening, setListening] = useState(false);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const rec = useRef<any>(null);

  useEffect(() => {
    say(it.question);
    return () => { rec.current?.abort?.(); window.speechSynthesis?.cancel(); };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  function mic() {
    if (listening) { rec.current?.stop(); return; }
    window.speechSynthesis?.cancel(); setErr(null);
    const before = answer.trim();
    const r = startDictation((t) => setAnswer(before ? `${before} ${t}` : t), () => setListening(false), "en-US");
    if (!r) { setErr("Trình duyệt không hỗ trợ nhận giọng nói. Hãy dùng Chrome hoặc Edge, hoặc gõ câu trả lời."); return; }
    rec.current = r; setListening(true);
  }
  async function submit() {
    rec.current?.stop(); setLoading(true); setErr(null);
    try { setGrade(await post<Grade>(`/api/practice/sets/${setId}/grade`, { question: it.question, answer })); }
    catch (e: any) { setErr(e.message); }
    setLoading(false);
  }
  return (
    <div>
      <div className="card">
        <div className="section-label" style={{ marginTop: 0 }}>Hội đồng hỏi</div>
        <h2 style={{ margin: "4px 0 10px" }}>{it.question}</h2>
        <div className="row">
          <button className="ghost" onClick={() => say(it.question)}><Icon name="volume" size={16} /> Nghe câu hỏi</button>
          <button className="ghost" onClick={() => setHint(!hint)}>{hint ? "Ẩn gợi ý" : "Gợi ý ý chính"}</button>
          <button className="ghost" onClick={() => setModel(!model)}>{model ? "Ẩn câu trả lời mẫu" : "Xem câu trả lời mẫu"}</button>
        </div>
        {hint && <ul>{it.points.map((p) => <li key={p}>{p}</li>)}</ul>}
        {model && <div className="example" style={{ marginTop: 10 }}>
          <p style={{ margin: 0 }}>{it.answer}</p>
          <button className="ghost" style={{ marginTop: 8 }} onClick={() => say(it.answer, 0.9)}><Icon name="volume" size={14} /> Nghe để nói theo</button>
        </div>}
      </div>
      <div className="card">
        <div className="section-label" style={{ marginTop: 0 }}>Câu trả lời của bạn</div>
        <textarea value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Bấm Trả lời bằng giọng nói, hoặc gõ tiếng Anh vào đây…" style={{ minHeight: 120 }} />
        <div className="row">
          <button className={listening ? "danger" : ""} onClick={mic}><Icon name="mic" size={16} /> {listening ? "Dừng ghi" : "Trả lời bằng giọng nói"}</button>
          <button onClick={submit} disabled={loading || listening || answer.trim().split(/\s+/).length < 5}>{loading ? "Đang chấm…" : "Chấm câu trả lời"}</button>
        </div>
        {err && <p className="error">{err}</p>}
        {grade && <div style={{ marginTop: 12 }}>
          <div className="scores">
            <div className="score"><b>{grade.content_score}/10</b><span>Nội dung</span></div>
            <div className="score"><b>{Number(grade.language_band).toFixed(1)}</b><span>Tiếng Anh (band)</span></div>
          </div>
          <p>{grade.feedback_vi}</p>
          {grade.missing_vi && grade.missing_vi.length > 0 && <><div className="section-label">Còn thiếu</div><ul>{grade.missing_vi.map((m) => <li key={m}>{m}</li>)}</ul></>}
          <div className="section-label">Câu của bạn, nói tự nhiên hơn</div>
          <div className="example"><p style={{ margin: 0 }}>{grade.corrected}</p></div>
          {grade.followup && <><div className="section-label">Hội đồng có thể hỏi tiếp</div>
            <p><b>{grade.followup}</b> <button className="ghost icon" title="Nghe" onClick={() => say(grade.followup!)}><Icon name="volume" size={14} /></button></p></>}
        </div>}
      </div>
    </div>
  );
}

function Practice({ setId, items, onBack }: { setId: number; items: Item[]; onBack: () => void }) {
  const [i, setI] = useState(0);
  return (
    <div>
      <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
        <button className="ghost" onClick={onBack}><Icon name="back" size={16} /> Danh sách câu hỏi</button>
        <span className="muted small">Câu {i + 1}/{items.length}</span>
      </div>
      <Question key={items[i].question} setId={setId} it={items[i]} />
      <div className="row" style={{ justifyContent: "space-between" }}>
        <button className="ghost" disabled={i === 0} onClick={() => setI(i - 1)}><Icon name="back" size={16} /> Câu trước</button>
        <button disabled={i >= items.length - 1} onClick={() => setI(i + 1)}>Câu tiếp <Icon name="arrow" size={16} /></button>
      </div>
    </div>
  );
}

export default function DefenseQA() {
  const [sets, setSets] = useState<PSet[] | null>(null);
  const [run, setRun] = useState<{ setId: number; items: Item[] } | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const load = () => api<PSet[]>("/api/practice/sets").then(setSets).catch((e) => setErr(e.message));
  useEffect(() => { load(); }, []);

  if (run) return <Practice setId={run.setId} items={run.items} onBack={() => { setRun(null); load(); }} />;
  if (err) return <p className="error">{err}</p>;
  if (!sets) return <p className="muted">Đang tải…</p>;
  return (
    <div>
      {sets.length === 0 && <div className="card"><h2 style={{ marginTop: 0 }}>Chưa có bộ câu hỏi nào</h2>
        <p className="muted">Nhập file bộ luyện (.json) để bắt đầu. Câu hỏi được lưu riêng trong tài khoản của bạn, người dùng khác không thấy.</p></div>}
      {sets.map((s) => {
        const all = s.groups.flatMap((g) => g.items);
        const done = all.filter((x) => x.last_score != null).length;
        return (
          <div key={s.id}>
            <div className="card">
              <div className="row" style={{ justifyContent: "space-between" }}>
                <div><h2 style={{ margin: 0 }}>{s.title}</h2><span className="muted small">{all.length} câu hỏi · đã luyện {done}</span></div>
                <button onClick={() => setRun({ setId: s.id, items: shuffled(all).slice(0, 5) })}><Icon name="sparkle" size={16} /> Thi thử 5 câu ngẫu nhiên</button>
              </div>
            </div>
            {s.groups.map((g) => (
              <details key={g.name} className="card">
                <summary style={{ cursor: "pointer" }}><b>{g.name}</b> <span className="muted small">{g.items.length} câu · đã luyện {g.items.filter((x) => x.last_score != null).length}</span></summary>
                <div style={{ marginTop: 10 }}>
                  {g.items.map((x, i) => (
                    <div key={x.question} className="lesson-row" style={{ cursor: "pointer", display: "flex", gap: 12, padding: "8px 0" }} onClick={() => setRun({ setId: s.id, items: [...g.items.slice(i), ...g.items.slice(0, i)] })}>
                      <span style={{ flex: 1 }}>{x.question}</span>
                      <span className="muted small" style={{ whiteSpace: "nowrap" }}>{x.last_score != null ? `${x.last_score}/10` : "Chưa luyện"}</span>
                    </div>))}
                </div>
              </details>))}
            <button className="ghost" style={{ marginBottom: 16 }} onClick={async () => { if (!window.confirm("Xóa bộ câu hỏi này?")) return; try { await api(`/api/practice/sets/${s.id}`, { method: "DELETE" }); load(); } catch (e: any) { setErr(e.message); } }}>Xóa bộ câu hỏi</button>
          </div>);
      })}
      <ImportPack onDone={load} />
    </div>
  );
}
