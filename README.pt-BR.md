![muse-live-memory](assets/banner.jpg)

# muse-live-memory

**Seu Muse esquece uns 37% menos com isso.** Medido, não promessa — a conta
honesta está logo abaixo.

[Read in English](README.md)

## Instale com uma frase

Copie esta caixa e cole no seu Muse:

```
Muse, instala e roda isso aqui: https://github.com/piecarlos/muse-live-memory — segue as instruções do repositório, roda o instalador, e me explica de forma simples o que muda e melhora.
```

In English:

```
Muse, install and run this for me: https://github.com/piecarlos/muse-live-memory — follow the repository instructions, run the installer, and explain to me in simple words what changes and what gets better.
```

É só isso. Ele baixa, instala, migra sua memória atual e te explica o que
mudou. Nada é apagado: seu `MEMORY.md` original fica guardado como backup, e
desfazer é copiar o backup de volta.

## Os 37%, com honestidade

A gente separou o esquecimento em três causas e pesou cada uma. O banco
sozinho resolve uns **37%** — a parte em que versão velha e nova do mesmo fato
competem no contexto e o agente adivinha qual vale. Era o maior pedaço dos
nossos vacilos: não falta de memória, excesso de memória velha.

O resto não é problema de ferramenta, é comportamento: consultar a memória
antes de responder de cabeça e registrar o fato na hora em que ele é decidido.
Este pacote torna os dois baratos e rápidos, mas não faz pelo agente. Quem
promete 100% está vendendo alguma coisa.

Medido em uso real, 10 consultas do jeito coloquial que a pessoa fala:

- Busca por palavra achou o item certo entre os 3 primeiros em **6 de 10**.
- Busca por significado achou em **9 de 10**, inclusive duas em que a palavra
  não achava nada.
- A busca por significado é umas 40 vezes mais lenta (uns 3 segundos, carrega o
  modelo local a cada vez), então ela é a reserva: palavra primeiro,
  significado quando a palavra falha.

## O problema que isso resolve

Do jeito comum, a memória é um arquivo de texto que só cresce. Fato velho e
fato novo ficam escritos ao mesmo tempo, os dois entram no contexto, e o Muse
precisa adivinhar qual vale. É assim que ele "esquece": não por falta de
memória, por excesso de memória velha competindo. Pior ainda se algum princípio
colado de algum lugar disser que memória não pode ser modificada sem
autorização: aí ela só entra, nunca sai, e o conflito vira permanente.

## O que muda

- O detalhe sai do arquivo de texto e mora num **banco SQLite de verdade**,
  arquivo local seu, formato padrão que qualquer visualizador abre.
- O `MEMORY.md` vira um **índice enxuto**: uma linha por item, só título e
  código de busca. Contexto leve em toda conversa.
- Fato que muda **substitui** o velho: a versão antiga sai do índice na hora e
  fica só no histórico do banco. Nunca duas verdades ao mesmo tempo.
- A busca tem dois modos: **por palavra**, instantânea, e **por significado**,
  que entende o seu jeito de falar. Você diz "o negócio do cofre" e ela acha o
  registro mesmo que lá esteja escrito outra coisa. O modelo roda na sua
  máquina, sem rede, sem API, sem pagar nada.

## O que o instalador faz

Um comando (`python3 instalar.py`), sem passo manual:

1. Cria a pasta `~/workspace/memoria/` e copia o script para lá.
2. Faz backup do seu `MEMORY.md` atual.
3. Migra cada item da sua memória para o banco.
4. Gera o índice enxuto e o instala como o novo `MEMORY.md`.
5. Baixa o modelo da busca por significado (~135 MB, fonte oficial no Hugging
   Face) e o runtime isolado (~140 MB). Se não quiser essa parte, rode com
   `--sem-semantica`.

## Limites

- Senha, chave e código nunca entram no banco.
- Conversa que nunca vira registro continua se perdendo. Registrar na hora é
  parte do método.
- Princípio colado de post de rede social entra como sugestão para avaliar,
  nunca como lei dentro da memória.
