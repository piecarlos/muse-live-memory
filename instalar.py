#!/usr/bin/env python3
"""Instalador da memória SQLite para o Muse. Um comando, sem passo manual.

Uso: python3 instalar.py [--destino PASTA] [--memory ARQUIVO] [--sem-semantica]

O que ele faz, nesta ordem:
1. Cria a pasta de destino (padrão: ~/workspace/memoria) e copia o mem.py para lá.
2. Faz backup do seu MEMORY.md atual dentro da pasta de destino (nada é apagado).
3. Migra cada item do MEMORY.md (e de ~/memory/topics/*.md, se existirem) para o
   banco SQLite memoria.db.
4. Gera o índice enxuto (ID + uma linha por item) e o instala como o novo
   ~/MEMORY.md. O original fica guardado no backup; desfazer é copiar de volta.
5. Busca por significado (opcional, ligada por padrão): baixa o modelo local
   multilingual-e5-small quantizado da fonte oficial no Hugging Face
   (Xenova/multilingual-e5-small, ~135 MB no total) e instala o runtime
   (onnxruntime + tokenizers + numpy, ~140 MB) num ambiente isolado na pasta de
   destino. Sem rede no uso depois disso, sem API, nada pago. Se o download
   falhar, a instalação continua sem ela e avisa. Use --sem-semantica para pular.

Rodar de novo é seguro: banco com itens não é reimportado e backup existente
não é sobrescrito.
"""
import os, sys, shutil, subprocess, datetime, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
MODELO_URLS = {
    "model_quantized.onnx":
        "https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/onnx/model_quantized.onnx",
    "tokenizer.json":
        "https://huggingface.co/Xenova/multilingual-e5-small/resolve/main/tokenizer.json",
}

def arg(nome, padrao=None):
    if nome in sys.argv:
        i = sys.argv.index(nome)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) else padrao
    return padrao

def roda(cmd, **kw):
    print("+", " ".join(cmd))
    return subprocess.run(cmd, **kw)

def main():
    destino = os.path.expanduser(arg("--destino", "~/workspace/memoria"))
    memory = os.path.expanduser(arg("--memory", "~/MEMORY.md"))
    semantica = "--sem-semantica" not in sys.argv
    os.makedirs(destino, exist_ok=True)

    shutil.copy(os.path.join(AQUI, "mem.py"), os.path.join(destino, "mem.py"))
    print(f"mem.py copiado para {destino}")

    cab = os.path.join(destino, "cabecalho.md")
    if not os.path.exists(cab):
        with open(cab, "w", encoding="utf-8") as f:
            f.write("<!-- Opcional: escreva aqui, em poucas linhas, o que deve ficar "
                    "sempre na frente dos olhos no topo do índice (quem é a pessoa, "
                    "regras que nunca mudam). Apague este comentário e escreva. -->\n")

    backup = None
    if os.path.exists(memory):
        hoje = datetime.date.today().isoformat()
        backup = os.path.join(destino, f"MEMORY-backup-{hoje}.md")
        if not os.path.exists(backup):
            shutil.copy(memory, backup)
            print(f"backup do MEMORY.md original: {backup}")
        else:
            print(f"backup já existia, mantido: {backup}")
    else:
        print(f"aviso: {memory} não existe; banco começa vazio")

    mem_py = os.path.join(destino, "mem.py")
    if semantica:
        try:
            instalar_semantica(destino)
        except Exception as e:
            print(f"aviso: busca por significado não instalada ({e}). "
                  "O resto funciona; rode o instalador de novo para tentar outra vez.")

    origem = backup or memory
    if os.path.exists(origem):
        roda([sys.executable, mem_py, "importar", origem], check=False)
    if semantica:
        roda([sys.executable, mem_py, "vetorizar"], check=False)

    indice = os.path.join(destino, "MEMORY-index.md")
    roda([sys.executable, mem_py, "indice", indice], check=False)
    if os.path.exists(indice) and backup:
        shutil.copy(indice, memory)
        print(f"índice instalado como {memory} (original no backup acima)")

    print()
    print("Pronto. Comandos do dia a dia:")
    print(f"  python3 {mem_py} buscar <termo>      # palavra, instantâneo")
    print(f"  python3 {mem_py} hibrida <termo>     # significado, se a palavra falhar")
    print(f"  python3 {mem_py} mostrar <id>        # detalhe do item")
    print(f"  python3 {mem_py} adicionar \"título\" \"corpo\"")
    print(f"  python3 {mem_py} substituir <id> \"título novo\" \"corpo novo\"")
    print("Desfazer: copie o backup por cima do MEMORY.md e apague a pasta de destino.")

def instalar_semantica(destino):
    modelo_dir = os.path.join(destino, "modelo-e5")
    os.makedirs(modelo_dir, exist_ok=True)
    for nome, url in MODELO_URLS.items():
        alvo = os.path.join(modelo_dir, nome)
        if os.path.exists(alvo) and os.path.getsize(alvo) > 1000:
            print(f"modelo já presente: {nome}")
            continue
        print(f"baixando {nome} de {url} ...")
        urllib.request.urlretrieve(url, alvo)
        print(f"  {os.path.getsize(alvo) / 1e6:.0f} MB")
    venv = os.path.join(destino, ".venv-semantica")
    if not os.path.exists(os.path.join(venv, "bin", "python")):
        roda([sys.executable, "-m", "venv", venv], check=True)
    pip = os.path.join(venv, "bin", "pip")
    roda([pip, "install", "--quiet", "onnxruntime", "tokenizers>=0.15,<1.0", "numpy"], check=True)
    print("runtime da busca por significado instalado")

if __name__ == "__main__":
    main()
