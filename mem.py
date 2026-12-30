#!/usr/bin/env python3
"""Memória SQLite para o Muse: buscar/mostrar/adicionar/substituir/duplicatas/indice.
Uso: mem.py buscar <termo> | semantica <termo> | hibrida <termo> | mostrar <id> |
     adicionar "título" "corpo" [tags] | substituir <id> "título" "corpo" |
     duplicatas | indice | importar | vetorizar | stats
buscar = palavra (FTS5, instantâneo). semantica = significado (e5-small local, ~4s).
hibrida = palavra + significado fundidos (RRF). Se buscar der nada, tente semantica.
Saída curta de propósito (economia de tokens). Sem segredos: senhas/chaves/códigos fora."""
import sqlite3, sys, os, re, glob, datetime, unicodedata
BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "memoria.db")
HOME = os.path.expanduser("~")
SECRET_RE = re.compile(r"(?i)(senha|password|api[_ -]?key|token|secret|chave de api)\s*[:=]\s*\S+")

def conn():
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS itens(
      id TEXT PRIMARY KEY, titulo TEXT NOT NULL, corpo TEXT NOT NULL,
      tags TEXT DEFAULT '', fonte TEXT DEFAULT '',
      criado_em TEXT, atualizado_em TEXT,
      status TEXT DEFAULT 'ativo', substituido_por TEXT)""")
    try:
        c.execute("CREATE VIRTUAL TABLE IF NOT EXISTS itens_fts USING fts5(id, titulo, corpo, tags)")
    except sqlite3.OperationalError:
        pass
    return c

def now(): return datetime.datetime.now().isoformat(timespec="seconds")
def clean(s): return SECRET_RE.sub(r"\1: [fora do banco]", s)
def next_id(c):
    r = c.execute("SELECT MAX(CAST(substr(id,5) AS INTEGER)) m FROM itens").fetchone()
    return f"mem-{(r['m'] or 0)+1:04d}"
def insert(c, titulo, corpo, tags="", fonte=""):
    i = next_id(c); t = now()
    c.execute("INSERT INTO itens VALUES (?,?,?,?,?,?,?,?,NULL)",
              (i, clean(titulo.strip()), clean(corpo.strip()), tags, fonte, t, t, "ativo"))
    try: c.execute("INSERT INTO itens_fts VALUES (?,?,?,?)", (i, titulo, corpo, tags))
    except sqlite3.OperationalError: pass
    gerar_vetores(c, i, clean(titulo.strip()), clean(corpo.strip()))
    return i

# --- busca semântica local (multilingual-e5-small quantizado, ONNX, sem rede) ---
# Modelo em modelo-e5/, runtime em .venv-semantica/ (onnxruntime + tokenizers).
# Vetores int8 na tabela vetores, um por trecho do corpo; busca só itens ativos.
_MODELO = None
def _carrega_modelo():
    global _MODELO
    if _MODELO is not None: return _MODELO
    import glob as _g
    for sp in _g.glob(os.path.join(BASE, ".venv-semantica/lib/python*/site-packages")):
        if sp not in sys.path: sys.path.insert(0, sp)
    import numpy as np
    from tokenizers import Tokenizer
    import onnxruntime as ort
    tok = Tokenizer.from_file(os.path.join(BASE, "modelo-e5/tokenizer.json"))
    try: tok.enable_truncation(max_length=512)
    except AttributeError: pass  # tokenizers >= 1.0: corte manual em _embed
    so = ort.SessionOptions(); so.intra_op_num_threads = 2; so.enable_cpu_mem_arena = False
    sess = ort.InferenceSession(os.path.join(BASE, "modelo-e5/model_quantized.onnx"),
                                so, providers=["CPUExecutionProvider"])
    _MODELO = (np, tok, sess)
    return _MODELO

def _embed(textos, prefixo):
    np, tok, sess = _carrega_modelo()
    listas = [tok.encode(prefixo + t).ids[:512] for t in textos]
    maxlen = max(len(l) for l in listas)
    ids = np.zeros((len(listas), maxlen), dtype=np.int64); att = np.zeros_like(ids)
    for i, l in enumerate(listas):
        ids[i, :len(l)] = l; att[i, :len(l)] = 1
    out = sess.run(None, {"input_ids": ids, "attention_mask": att,
                          "token_type_ids": np.zeros_like(ids)})[0]
    mask = att[:, :, None].astype(np.float32)
    v = (out * mask).sum(1) / mask.sum(1)
    return v / np.linalg.norm(v, axis=1, keepdims=True)

def _trechos(titulo, corpo):
    corpo = re.sub(r"\s+", " ", corpo)
    partes, i = [], 0
    while True:
        partes.append(f"{titulo}. {corpo[i:i+1400]}")
        if i + 1400 >= len(corpo): break
        i += 1200
    return partes

def _tabela_vetores(c):
    c.execute("""CREATE TABLE IF NOT EXISTS vetores(
      item_id TEXT, trecho INTEGER, vetor BLOB, PRIMARY KEY(item_id, trecho))""")

def gerar_vetores(c, item_id, titulo, corpo):
    """Gera e grava os vetores de um item. Falha em silêncio (não quebra insert)."""
    try:
        np, _, _ = _carrega_modelo()
        _tabela_vetores(c)
        partes = _trechos(titulo, corpo)
        vecs = []
        for i in range(0, len(partes), 8):
            vecs.append(_embed(partes[i:i+8], "passage: "))
        V = np.vstack(vecs)
        c.execute("DELETE FROM vetores WHERE item_id=?", (item_id,))
        for n, v in enumerate(V):
            c.execute("INSERT INTO vetores VALUES (?,?,?)",
                      (item_id, n, np.round(v * 127).astype(np.int8).tobytes()))
        return len(partes)
    except Exception as e:
        print(f"aviso: vetor não gerado p/ {item_id}: {e}", file=sys.stderr)
        return 0

def _ranking_semantico(c, termo, limite=8):
    np, _, _ = _carrega_modelo()
    _tabela_vetores(c)
    rows = c.execute("""SELECT v.item_id, v.vetor, i.titulo FROM vetores v
      JOIN itens i ON i.id=v.item_id WHERE i.status='ativo'""").fetchall()
    if not rows: return []
    V = np.frombuffer(b"".join(r["vetor"] for r in rows), dtype=np.int8)
    V = V.reshape(len(rows), -1).astype(np.float32) / 127.0
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    q = _embed([termo], "query: ")[0]
    sims = V @ q
    melhor = {}
    for s, r in zip(sims, rows):
        if r["item_id"] not in melhor or s > melhor[r["item_id"]][0]:
            melhor[r["item_id"]] = (float(s), r["titulo"])
    return sorted(melhor.items(), key=lambda x: -x[1][0])[:limite]

def semantica(termo):
    res = _ranking_semantico(conn(), termo)
    for i, (s, t) in res: print(f"{i} [{s:.3f}] {t}")
    if not res: print("nada achado (rode: mem.py vetorizar)")

def _ranking_palavra(c, termo, limite=8):
    try:
        rows = c.execute("""SELECT i.id,i.titulo FROM itens_fts f JOIN itens i ON i.id=f.id
          WHERE itens_fts MATCH ? AND i.status='ativo' ORDER BY rank LIMIT ?""",
          (" AND ".join(f'"{w}"' for w in termo.split()), limite)).fetchall()
        return [(r["id"], r["titulo"]) for r in rows]
    except sqlite3.OperationalError:
        return []

def hibrida(termo):
    c = conn()
    pontos, titulos = {}, {}
    for pos, (i, t) in enumerate(_ranking_palavra(c, termo)):
        pontos[i] = pontos.get(i, 0) + 1 / (60 + pos + 1); titulos[i] = t
    for pos, (i, (s, t)) in enumerate(_ranking_semantico(c, termo)):
        pontos[i] = pontos.get(i, 0) + 1 / (60 + pos + 1); titulos[i] = t
    for i, p in sorted(pontos.items(), key=lambda x: -x[1])[:8]:
        print(f"{i} [{p:.4f}] {titulos[i]}")
    if not pontos: print("nada achado")

def vetorizar():
    c = conn(); _tabela_vetores(c)
    rows = c.execute("SELECT id,titulo,corpo FROM itens WHERE status='ativo' ORDER BY id").fetchall()
    total = 0
    for r in rows:
        total += gerar_vetores(c, r["id"], r["titulo"], r["corpo"])
    c.commit(); print(f"vetorizados: {len(rows)} itens ativos, {total} trechos")


def titulo_de(texto):
    m = re.match(r"^-?\s*\*\*(.+?)\*\*", texto)
    if m: return m.group(1).strip()[:110]
    t = re.sub(r"^-?\s*", "", texto)
    t = re.split(r"[.:;—-]\s", t)[0]
    return t.strip()[:110]

def importar(origem=None):
    c = conn()
    if c.execute("SELECT COUNT(*) n FROM itens").fetchone()["n"]:
        print("banco já tem itens; importação pulada (apague memoria.db p/ reimportar)"); return
    src = origem or os.path.join(HOME, "MEMORY.md")
    if not os.path.exists(src):
        print(f"arquivo não encontrado: {src}"); return
    secao, n = "geral", 0
    for linha in open(src, encoding="utf-8", errors="replace"):
        linha = linha.rstrip("\n")
        if linha.startswith("## "): secao = linha[3:].strip(); continue
        if linha.startswith("- ") and len(linha) > 15:
            insert(c, titulo_de(linha), linha[2:], tags=secao, fonte="MEMORY.md"); n += 1
    m = 0
    for path in sorted(glob.glob(os.path.join(HOME, "memory/topics/*.md"))):
        corpo = open(path, encoding="utf-8", errors="replace").read()
        nome = os.path.basename(path)
        head = next((l.lstrip("# ").strip() for l in corpo.splitlines() if l.startswith("#")), nome)
        insert(c, f"Tópico: {head}"[:110], corpo, tags="topico", fonte=f"~/memory/topics/{nome}"); m += 1
    c.commit(); print(f"importados: {n} itens do MEMORY.md + {m} tópicos = {n+m}")

def buscar(termo):
    c = conn(); rows = []
    try:
        rows = c.execute("""SELECT i.id,i.titulo,i.status FROM itens_fts f JOIN itens i ON i.id=f.id
          WHERE itens_fts MATCH ? ORDER BY (i.status='ativo') DESC, rank LIMIT 8""",
          (" AND ".join(f'"{w}"' for w in termo.split()),)).fetchall()
    except sqlite3.OperationalError: pass
    if not rows:
        rows = c.execute("SELECT id,titulo,status FROM itens WHERE titulo LIKE ? OR corpo LIKE ? LIMIT 8",
                         (f"%{termo}%", f"%{termo}%")).fetchall()
    for r in rows: print(f"{r['id']} [{r['status']}] {r['titulo']}")
    if not rows: print("nada achado")

def mostrar(i):
    r = conn().execute("SELECT * FROM itens WHERE id=?", (i,)).fetchone()
    if not r: print("id não existe"); return
    print(f"{r['id']} [{r['status']}] fonte={r['fonte']} atualizado={r['atualizado_em']}")
    print(r["titulo"]); print(r["corpo"][:4000])

def norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return set(re.findall(r"[a-z0-9]{3,}", "".join(ch for ch in s if not unicodedata.combining(ch))))

def duplicatas(limiar=0.45):
    rows = conn().execute("SELECT id,titulo,corpo FROM itens WHERE status='ativo'").fetchall()
    toks = [(r, norm(r["titulo"] + " " + r["corpo"][:1500])) for r in rows]
    pares = []
    for a in range(len(toks)):
        for b in range(a+1, len(toks)):
            A, B = toks[a][1], toks[b][1]
            if not A or not B: continue
            j = len(A & B) / len(A | B)
            if j >= limiar: pares.append((j, toks[a][0], toks[b][0]))
    for j, x, y in sorted(pares, reverse=True)[:20]:
        print(f"{j:.2f} {x['id']} {x['titulo'][:60]}  ~  {y['id']} {y['titulo'][:60]}")
    print(f"pares candidatos (>={limiar}): {len(pares)} de {len(rows)} itens ativos")

def _header():
    extra = ""
    cab = os.path.join(BASE, "cabecalho.md")
    if os.path.exists(cab):
        conteudo = re.sub(r"<!--.*?-->", "", open(cab, encoding="utf-8").read(), flags=re.S).strip()
        if conteudo: extra = "\n" + conteudo + "\n"
    return f"""# MEMORY.md — índice da memória SQLite

O detalhe mora no banco `memoria.db`, ao lado do script `mem.py` (mesma pasta deste índice
gerado). Aqui fica só ID + uma linha por item ativo. Consultar antes de responder de cabeça:
`python3 mem.py buscar <termo>` (palavra, instantâneo); se der nada ou vier fraco,
`python3 mem.py hibrida <termo>` (significado, ~3s). Detalhe: `python3 mem.py mostrar <id>`.
Fato novo entra com `adicionar`; fato que muda entra com `substituir` (o velho sai do índice,
fica no histórico). Nunca guardar senha, chave ou código no banco.
{extra}
## Índice
"""

def indice(dest=None):
    rows = conn().execute("SELECT id,titulo FROM itens WHERE status='ativo' ORDER BY id").fetchall()
    txt = _header() + "\n".join(f"- {r['id']} — {r['titulo']}" for r in rows) + "\n"
    dest = dest or os.path.join(BASE, "MEMORY-index.md")
    open(dest, "w", encoding="utf-8").write(txt)
    print(f"índice: {len(rows)} itens, {txt.count(chr(10))} linhas, {len(txt)} bytes -> {dest}")

def main():
    a = sys.argv[1:]
    if not a: print(__doc__); return
    cmd, rest = a[0], a[1:]
    if cmd == "importar": importar(rest[0] if rest else None)
    elif cmd == "buscar": buscar(" ".join(rest))
    elif cmd == "semantica": semantica(" ".join(rest))
    elif cmd == "hibrida": hibrida(" ".join(rest))
    elif cmd == "vetorizar": vetorizar()
    elif cmd == "mostrar": mostrar(rest[0])
    elif cmd == "adicionar":
        c = conn(); i = insert(c, rest[0], rest[1], tags=rest[2] if len(rest) > 2 else "", fonte="manual")
        c.commit(); print(f"criado {i}")
    elif cmd == "substituir":
        c = conn(); i = insert(c, rest[1], rest[2], fonte=f"substitui {rest[0]}")
        c.execute("UPDATE itens SET status='substituído', substituido_por=?, atualizado_em=? WHERE id=?",
                  (i, now(), rest[0]))
        _tabela_vetores(c)
        c.execute("DELETE FROM vetores WHERE item_id=?", (rest[0],))
        c.commit(); print(f"{rest[0]} substituído por {i}")
    elif cmd == "duplicatas": duplicatas(float(rest[0]) if rest else 0.45)
    elif cmd == "indice": indice(rest[0] if rest else None)
    elif cmd == "stats":
        c = conn()
        for r in c.execute("SELECT status, COUNT(*) n FROM itens GROUP BY status"):
            print(r["status"], r["n"])
        _tabela_vetores(c)
        print("vetores:", c.execute("SELECT COUNT(*) n FROM vetores").fetchone()["n"])
        print("db bytes:", os.path.getsize(DB))
    else: print(__doc__)

if __name__ == "__main__": main()
