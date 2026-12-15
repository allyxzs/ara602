import argparse
import json
import sys
from pathlib import Path

from . import core
from .server import servir

AJUDA = """ARA 602 Ponte de Calendários — agendas unificadas sem conflito.

Uso: ara602 <comando> [opções]

Comandos:
  demo                          demonstração offline (simulação local rotulada)
  unir ARQ.ics [ARQ.ics ...]    unifica agendas locais e mostra conflitos
  conflitos ARQ.ics [...]       só os pares em conflito
  livres --data AAAA-MM-DD ARQ.ics [...]   janelas livres do dia
  exportar ARQ.ics [...] [--saida F]       ICS mesclado (stdout ou arquivo)
  importar-url URL [--saida F]  baixa o ICS da URL QUE VOCÊ indicar
                                (único comando com rede; token mascarado)
  grafico [ARQUIVO]             gera assets/grafico.svg (ou o caminho dado)
  serve [--porta N]             interface web em 127.0.0.1:6020
  --version / --help

Nada sai da máquina fora do importar-url com a sua URL.
"""


def _ler_agendas(caminhos):
    agendas = {}
    for caminho in caminhos:
        p = Path(caminho)
        agendas[p.stem] = p.read_text(encoding="utf-8", errors="replace")
    return agendas


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("help", "-h", "--help"):
        print(AJUDA)
        return 0
    if argv[0] in ("--version", "version"):
        print(f"ara602 {core.VERSAO}")
        return 0
    comando, resto = argv[0], argv[1:]
    p = argparse.ArgumentParser(prog=f"ara602 {comando}")
    try:
        if comando == "demo":
            print(json.dumps(core.demo(), ensure_ascii=False, indent=2))
        elif comando in ("unir", "conflitos"):
            p.add_argument("arquivos", nargs="+")
            a = p.parse_args(resto)
            resultado = core.analisar(_ler_agendas(a.arquivos))
            if comando == "conflitos":
                resultado = {"conflitos": resultado["conflitos"],
                             "total_conflitos": resultado["total_conflitos"]}
            print(json.dumps(resultado, ensure_ascii=False, indent=2))
        elif comando == "livres":
            p.add_argument("--data", required=True)
            p.add_argument("--duracao", type=int, default=60)
            p.add_argument("arquivos", nargs="+")
            a = p.parse_args(resto)
            eventos, _ = core.unir(_ler_agendas(a.arquivos))
            print(json.dumps({"dia": a.data, "janelas": core.horarios_livres(
                eventos, a.data, duracao_min=a.duracao)}, ensure_ascii=False, indent=2))
        elif comando == "exportar":
            p.add_argument("--saida")
            p.add_argument("arquivos", nargs="+")
            a = p.parse_args(resto)
            eventos, _ = core.unir(_ler_agendas(a.arquivos))
            ics = core.exportar_ics(eventos)
            if a.saida:
                Path(a.saida).write_text(ics, encoding="utf-8", newline="")
                print(f"ICS mesclado com {len(eventos)} eventos em {a.saida}")
            else:
                sys.stdout.write(ics)
        elif comando == "importar-url":
            p.add_argument("url")
            p.add_argument("--saida")
            a = p.parse_args(resto)
            print(f"Baixando de {core.mascarar_url(a.url)} …", file=sys.stderr)
            texto = core.baixar_ics(a.url)
            eventos = core.parse_ics(texto, "importada")
            if a.saida:
                Path(a.saida).write_text(texto, encoding="utf-8")
            print(f"{len(eventos)} evento(s) lidos de {core.mascarar_url(a.url)}"
                  + (f"; salvo em {a.saida}" if a.saida else ""))
        elif comando == "grafico":
            p.add_argument("arquivo", nargs="?", default="assets/grafico.svg")
            a = p.parse_args(resto)
            destino = Path(a.arquivo)
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(core.grafico_svg(), encoding="utf-8")
            print(f"gráfico em {destino}")
        elif comando == "serve":
            p.add_argument("--porta", type=int, default=6020)
            a = p.parse_args(resto)
            servir(a.porta)
        else:
            print(f"comando desconhecido: {comando}\n\n{AJUDA}", file=sys.stderr)
            return 2
    except (core.ErroCalendario, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0
