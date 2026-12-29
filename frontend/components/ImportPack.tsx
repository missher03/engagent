"use client";
import { useRef, useState } from "react";
import { post } from "@/lib/api";
import Icon from "./Icon";

/** Nhập bộ luyện (.json) gồm bài đọc và bộ hỏi đáp vào tài khoản đang đăng nhập. */
export default function ImportPack({ onDone }: { onDone: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  async function pick(f?: File) {
    if (!f) return;
    setBusy(true); setMsg(null);
    try {
      let data: any;
      try { data = JSON.parse(await f.text()); } catch { throw new Error("File không phải JSON hợp lệ."); }
      if (data?.format !== "engagent-practice") throw new Error("Đây không phải file bộ luyện của EngAgent.");
      const r = await post("/api/practice/import", data);
      setMsg({ ok: true, text: `Đã nhập "${r.title}": ${r.lessons} bài đọc (ở Nghe & đọc) và ${r.questions} câu hỏi (ở Luyện nói › Hỏi đáp bảo vệ).` });
      onDone();
    } catch (e: any) { setMsg({ ok: false, text: e.message }); }
    setBusy(false);
    if (input.current) input.current.value = "";
  }
  return (
    <div>
      <input ref={input} type="file" accept=".json,application/json" style={{ display: "none" }} onChange={(e) => pick(e.target.files?.[0])} />
      <button className="ghost" disabled={busy} onClick={() => input.current?.click()}><Icon name="plus" size={16} /> {busy ? "Đang nhập…" : "Nhập bộ luyện (.json)"}</button>
      {msg && <p className={msg.ok ? "ok small" : "error small"}>{msg.text}</p>}
    </div>
  );
}
