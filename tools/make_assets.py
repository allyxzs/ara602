#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460) com PIL.

Cena: ponte pênsil sobre o rio, agendas nas margens, barco-conflito
navegando (elemento animado do GIF). Dados reais da demo do agente.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from ponte_calendarios import core  # noqa: E402

RAIZ = os.path.join(os.path.dirname(__file__), "..")
L, A = 820, 460


def fonte(tamanho, negrito=False):
    nomes = ["DejaVuSerif-Bold.ttf" if negrito else "DejaVuSerif.ttf",
             "DejaVuSans-Bold.ttf" if negrito else "DejaVuSans.ttf"]
    for nome in nomes:
        for pasta in ("/usr/share/fonts/truetype/dejavu/", "/usr/share/fonts/"):
            caminho = pasta + nome
            if os.path.exists(caminho):
                return ImageFont.truetype(caminho, tamanho)
    return ImageFont.load_default()


def cena(barco_x):
    d = core.demo()
    img = Image.new("RGB", (L, A), (207, 227, 232))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 300, L, A], fill=(78, 127, 140))          # rio
    for x in range(0, L, 90):
        dr.arc([x, 330, x + 90, 356], 0, 180, fill=(220, 239, 228), width=3)
        dr.arc([x + 40, 386, x + 130, 412], 0, 180, fill=(220, 239, 228), width=3)
    dr.rectangle([0, 268, 150, 306], fill=(214, 196, 150))     # margens
    dr.rectangle([670, 268, L, 306], fill=(214, 196, 150))
    # torres e tabuleiro
    for x in (215, 605):
        dr.rectangle([x - 9, 92, x + 9, 292], fill=(138, 90, 51))
    dr.line([(0, 282), (410, 256), (820, 282)], fill=(107, 68, 35), width=13)
    # cabos
    pts = []
    for i in range(41):
        t = i / 40
        x = t * L
        y = 190 - 120 * (1 - (2 * t - 1) ** 2) + 60 * abs(2 * t - 1)
        pts.append((x, y))
    dr.line(pts, fill=(55, 71, 79), width=4)
    for x in (300, 410, 520):
        topo = 190 - 120 * (1 - (2 * x / L - 1) ** 2) + 60 * abs(2 * x / L - 1)
        dr.line([(x, topo), (x, 262)], fill=(55, 71, 79), width=2)
    # placas das agendas nas margens
    for x, titulo, cor in ((12, "trabalho: 5", (181, 83, 60)),
                           (682, "pessoal: 2", (46, 125, 107))):
        dr.rounded_rectangle([x, 196, x + 126, 262], 8, fill=(247, 239, 218),
                             outline=(138, 90, 51), width=3)
        dr.text((x + 10, 206), titulo, font=fonte(17, True), fill=cor)
        dr.text((x + 10, 232), "eventos", font=fonte(14), fill=(38, 52, 59))
    # barco do conflito
    bx = barco_x
    dr.polygon([(bx, 352), (bx + 118, 352), (bx + 100, 378), (bx + 16, 378)],
               fill=(255, 248, 230), outline=(181, 83, 60), width=3)
    dr.line([(bx + 59, 352), (bx + 59, 318)], fill=(107, 68, 35), width=4)
    dr.polygon([(bx + 59, 318), (bx + 59, 348), (bx + 92, 348)], fill=(181, 83, 60))
    dr.text((bx - 8, 384), "conflito 30 min", font=fonte(14, True), fill=(255, 248, 230))
    # título e placar da demo
    dr.text((26, 22), "ARA 602 — Ponte de Calendários", font=fonte(30, True),
            fill=(38, 52, 59))
    dr.text((26, 62), f"{d['total_eventos']} eventos unificados · "
            f"{d['duplicados_removidos']} duplicado removido · "
            f"{d['total_conflitos']} conflito (Reunião × Dentista)",
            font=fonte(17), fill=(71, 98, 107))
    dr.text((26, 424), "simulação local · 127.0.0.1:6020 · nada sai da máquina",
            font=fonte(15), fill=(220, 239, 228))
    return img


def main():
    os.makedirs(os.path.join(RAIZ, "assets"), exist_ok=True)
    cena(330).save(os.path.join(RAIZ, "assets", "print.png"))
    quadros = [cena(250 + int(160 * (i / 11))) for i in range(12)]
    quadros[0].save(os.path.join(RAIZ, "assets", "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=140, loop=0)
    print("print.png e demo.gif gerados (820x460, 12 quadros)")


if __name__ == "__main__":
    main()
