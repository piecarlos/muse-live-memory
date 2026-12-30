---
name: muse-live-memory
description: Memória de longo prazo em banco SQLite com índice enxuto e busca por palavra e por significado. Usar sempre que precisar lembrar fato, decisão, preferência ou histórico da pessoa, antes de responder de cabeça; e para registrar fato novo ou atualizar fato que mudou. Substitui o MEMORY.md gigante por um índice de uma linha por item, com o detalhe no banco.
---

# Memória SQLite

O detalhe mora num banco SQLite (`memoria.db`); o `MEMORY.md` vira só um índice
com ID + uma linha por item ativo. Isso mata o problema clássico de memória que
só entra e nunca sai: versão velha e nova competindo no contexto e o agente
adivinhando qual vale. Aqui, fato que muda entra com `substituir`, o velho sai
do índice na hora e fica só no histórico do banco.

## Instalação (quando a pessoa pedir para instalar)

Um comando, sem passo manual:

```bash
python3 instalar.py
```

Ele cria `~/workspace/memoria/`, faz backup do `MEMORY.md` atual, migra cada
item para o banco, gera o índice e o instala como o novo `MEMORY.md`. Também
baixa o modelo local da busca por significado (~135 MB, fonte oficial no
Hugging Face) e o runtime isolado (~140 MB); `--sem-semantica` pula essa parte.
Rodar de novo é seguro. Depois de instalar, explique para a pessoa, em
português simples, o que mudou (ver README) e onde ficou o backup.

Opcional: preencher `~/workspace/memoria/cabecalho.md` com poucas linhas que
devem ficar sempre na frente dos olhos no topo do índice, e rodar
`python3 ~/workspace/memoria/mem.py indice` e copiar o índice gerado para
`~/MEMORY.md`.

## Uso diário

```bash
python3 ~/workspace/memoria/mem.py buscar <termo>        # palavra, instantâneo
python3 ~/workspace/memoria/mem.py hibrida <termo>       # significado, ~3s
python3 ~/workspace/memoria/mem.py mostrar <id>          # corpo completo
python3 ~/workspace/memoria/mem.py adicionar "título" "corpo" [tags]
python3 ~/workspace/memoria/mem.py substituir <id> "título novo" "corpo novo"
python3 ~/workspace/memoria/mem.py duplicatas            # candidatos a duplicata
python3 ~/workspace/memoria/mem.py indice                # regenera o índice
python3 ~/workspace/memoria/mem.py stats
```

Regras de uso:

- **Consultar antes de responder de cabeça.** Assunto que pode estar na
  memória: `buscar` primeiro; se der nada ou vier fraco, `hibrida` (ela entende
  o jeito de falar da pessoa, não só a palavra exata do registro).
- **Registrar na hora.** Decisão, preferência, número, próximo passo: entra no
  banco no mesmo turno em que acontece, não depois.
- **Mudou, substitui.** Nunca deixe duas versões ativas do mesmo fato.
- **Nunca guardar senha, chave ou código no banco.** O script mascara padrão
  óbvio, mas a regra é não colar.
- Saída é curta de propósito, para economizar contexto. `mostrar` só no item
  que importa.

## Manutenção

De tempos em tempos (ou numa rotina diária, se a pessoa quiser): rodar
`duplicatas`, mesclar o que for duplicata de verdade com `substituir` sem
apagar texto único, regenerar o índice e só reportar se mexeu.

## Limites honestos

- O banco resolve conflito de versões e barateia a consulta. Ele não obriga o
  agente a consultar: o hábito de buscar antes de falar continua sendo a outra
  metade da cura.
- Conversa que nunca vira registro continua se perdendo. Registrar na hora é
  parte do método.
- Busca por significado é reserva, não padrão: medida em uso real, ela acerta
  no top 3 em 9 de 10 consultas coloquiais contra 6 de 10 da busca por
  palavra, mas é umas 40 vezes mais lenta (carrega o modelo local a cada vez).
