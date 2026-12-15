# ARA 602 — Ponte de Calendários

![Demonstração do ARA 602](assets/demo.gif)

<img src="assets/logo.svg" width="96" alt="Logo: ponte pênsil sobre o rio">

**Agendas unificadas sem conflito — a ponte entre o trabalho e a vida, sem sair da sua máquina.**

O ARA 602 lê calendários no formato ICS (o que Google Calendar, Outlook e
Apple Calendar exportam), atravessa todos pela mesma ponte e devolve uma
agenda única: duplicados removidos, conflitos apontados como barcos no rio
e as janelas livres do dia. É uma ferramenta local e determinística em
Python (só biblioteca padrão): nada é enviado para nuvem nenhuma.

## O que ele faz

- **Parser ICS de verdade** — linhas dobradas, escapes, eventos de dia
  inteiro e recorrência `RRULE` (`DAILY`/`WEEKLY`/`MONTHLY` com
  `COUNT`/`UNTIL`/`INTERVAL`).
- **Unificação com deduplicação** — o mesmo evento presente em duas
  agendas (mesmo `UID` + início) entra uma vez só.
- **Conflitos** — pares que se sobrepõem, com o tamanho da sobreposição
  em minutos (encostar fim = início não conta).
- **Janelas livres** — buracos de pelo menos N minutos num dia, na faixa
  08:00–20:00.
- **Exportação ICS mesclada** — um arquivo só, pronto para importar onde
  você quiser.
- **Importação por URL (opcional)** — só baixa a URL que *você* indicar
  no comando `importar-url`; token/senha da URL aparecem mascarados
  (`••••`) em qualquer saída. Demo, testes e CI são 100% offline, com
  simulação local rotulada como tal.

## Demonstração (valores conferidos)

A demo embutida unifica três agendas de exemplo (`exemplo/trabalho.ics`,
`exemplo/pessoal.ics`, `exemplo/familia.ics`):

```console
$ ./bin/ara602 demo
```

Resultado: **10 eventos unificados** (trabalho 5, família 3, pessoal 2),
**1 duplicado removido** (a "Reunião de equipe" estava em duas agendas) e
**1 conflito de 30 minutos** — "Reunião de equipe" (14:00–15:00) ×
"Dentista" (14:30–15:30). Janelas livres em 2026-12-15: 08:00–09:00
(60 min), 09:30–12:00 (150 min) e 15:30–20:00 (270 min).

![Interface: ponte pênsil com as agendas nas margens](assets/print.png)

![Gráfico da demo](assets/grafico.svg)

## Como rodar

Pré-requisito: Python 3.10+. Sem dependências externas.

```bash
./bin/ara602 demo                                   # simulação local offline
./bin/ara602 unir exemplo/trabalho.ics exemplo/pessoal.ics exemplo/familia.ics
./bin/ara602 conflitos exemplo/trabalho.ics exemplo/pessoal.ics
./bin/ara602 livres --data 2026-12-15 --duracao 45 exemplo/*.ics
./bin/ara602 exportar exemplo/*.ics --saida agenda-unica.ics
./bin/ara602 importar-url "https://exemplo.com/cal.ics?token=SEU_TOKEN" --saida importada.ics
./bin/ara602 grafico                                # regenera assets/grafico.svg
./bin/ara602 serve                                  # http://127.0.0.1:6020
./bin/ara602 --version
```

## Interface web

`./bin/ara602 serve` sobe a ponte pênsil em **http://127.0.0.1:6020**
(somente localhost): agendas nas margens, tabuleiro com a agenda
unificada, barco navegando com o conflito e um formulário para colar um
ICS e analisar na hora, sem sair da máquina.

API JSON local:

| Rota | O que devolve |
|---|---|
| `GET /api/health` | `{"ok": true, "agente": "ARA 602 Ponte de Calendários", "porta": 6020}` |
| `GET /api/demo` | a análise completa da demo (simulação local) |
| `POST /api/analisar` | corpo `{"ics": "..."}` → eventos, conflitos e janelas livres |

## Testes

```bash
make test    # unittest: parser, recorrência, conflitos, CLI e servidor
make check   # testes + grafico byte a byte
```

## Privacidade

Local e privado por construção: os arquivos ICS são lidos do seu disco,
a interface escuta só em `127.0.0.1` e o único comando com rede é o
`importar-url`, restrito à URL que você mesmo passar (com segredos
mascarados na saída). Sem contas, sem telemetria, sem nuvem.

## Licença

MIT — Copyright (c) 2026 allyxzs. Veja [LICENSE](LICENSE).
