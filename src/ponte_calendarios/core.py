"""Núcleo do ARA 602 — Ponte de Calendários.

Parser ICS (RFC 5545, subconjunto real), unificação de agendas,
detecção de conflitos, horários livres e exportação ICS mesclada.
Tudo local e determinístico; rede só em `baixar_ics`, chamada apenas
com a URL que o próprio usuário indicar na linha de comando.
"""
import hashlib
import re
import urllib.request
from datetime import datetime, timedelta, timezone

VERSAO = "1.0.0"


class ErroCalendario(ValueError):
    pass


# ---------------------------------------------------------------- ICS parse
def _desdobrar(texto):
    """Desdobra linhas continuadas do ICS (começam com espaço/tab)."""
    linhas = []
    for bruta in texto.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if bruta[:1] in (" ", "\t") and linhas:
            linhas[-1] += bruta[1:]
        elif bruta.strip():
            linhas.append(bruta.rstrip())
    return linhas


def _desescapar(valor):
    return (valor.replace("\\n", "\n").replace("\\N", "\n")
            .replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\"))


def _escapar(valor):
    return (valor.replace("\\", "\\\\").replace("\n", "\\n")
            .replace(",", "\\,").replace(";", "\\;"))


def parse_data(valor):
    """Aceita 20261215, 20261215T140000 e ...T140000Z. Retorna datetime naive UTC."""
    valor = valor.strip()
    if re.fullmatch(r"\d{8}", valor):
        return datetime.strptime(valor, "%Y%m%d"), True
    m = re.fullmatch(r"(\d{8}T\d{6})(Z)?", valor)
    if not m:
        raise ErroCalendario(f"data ICS inválida: {valor!r}")
    return datetime.strptime(m.group(1), "%Y%m%dT%H%M%S"), False


def _parse_rrule(valor):
    regra = {}
    for parte in valor.split(";"):
        if "=" in parte:
            k, v = parte.split("=", 1)
            regra[k.strip().upper()] = v.strip().upper()
    return regra


def expandir_recorrencia(inicio, fim, regra, teto=366):
    """Expande RRULE FREQ=DAILY/WEEKLY/MONTHLY com COUNT/UNTIL/INTERVAL."""
    if not regra:
        return [(inicio, fim)]
    freq = regra.get("FREQ", "")
    passo = {"DAILY": timedelta(days=1), "WEEKLY": timedelta(weeks=1)}.get(freq)
    if passo is None and freq != "MONTHLY":
        return [(inicio, fim)]  # frequência fora do subconjunto: só a primeira
    intervalo = max(1, int(regra.get("INTERVAL", "1") or 1))
    count = int(regra["COUNT"]) if regra.get("COUNT", "").isdigit() else None
    until = None
    if regra.get("UNTIL"):
        until, _ = parse_data(regra["UNTIL"])
    duracao = fim - inicio
    ocorrencias, atual, n = [], inicio, 0
    while n < teto:
        if count is not None and n >= count:
            break
        if until is not None and atual > until:
            break
        ocorrencias.append((atual, atual + duracao))
        n += 1
        if freq == "MONTHLY":
            mes = atual.month + intervalo
            ano = atual.year + (mes - 1) // 12
            mes = (mes - 1) % 12 + 1
            dia = min(atual.day, [31, 29 if ano % 4 == 0 and (ano % 100 or ano % 400 == 0)
                                  else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mes - 1])
            atual = atual.replace(year=ano, month=mes, day=dia)
        else:
            atual = atual + passo * intervalo
        if count is None and until is None:
            break  # sem limite declarado, não inventa infinito
    return ocorrencias


def parse_ics(texto, agenda="agenda"):
    """Lê um texto ICS e devolve lista de eventos (dicts) já expandidos."""
    eventos, atual, dentro = [], None, False
    for linha in _desdobrar(texto):
        if linha == "BEGIN:VEVENT":
            atual, dentro = {}, True
            continue
        if linha == "END:VEVENT":
            if atual is not None:
                eventos.extend(_fechar_evento(atual, agenda))
            atual, dentro = None, False
            continue
        if not dentro or ":" not in linha:
            continue
        nome_params, valor = linha.split(":", 1)
        nome = nome_params.split(";", 1)[0].strip().upper()
        atual[nome] = valor.strip()
    return eventos


def _fechar_evento(bruto, agenda):
    if "DTSTART" not in bruto:
        raise ErroCalendario("VEVENT sem DTSTART")
    inicio, dia_inteiro = parse_data(bruto["DTSTART"])
    if "DTEND" in bruto:
        fim, _ = parse_data(bruto["DTEND"])
    elif dia_inteiro:
        fim = inicio + timedelta(days=1)
    else:
        fim = inicio + timedelta(hours=1)
    if fim < inicio:
        raise ErroCalendario(f"DTEND antes de DTSTART em {bruto.get('SUMMARY', '?')}")
    titulo = _desescapar(bruto.get("SUMMARY", "(sem título)"))
    uid = bruto.get("UID") or hashlib.sha256(
        f"{agenda}|{titulo}|{inicio.isoformat()}".encode()).hexdigest()[:16]
    regra = _parse_rrule(bruto["RRULE"]) if bruto.get("RRULE") else {}
    saida = []
    for ini, fim_oc in expandir_recorrencia(inicio, fim, regra):
        saida.append({
            "uid": uid, "titulo": titulo, "agenda": agenda,
            "inicio": ini, "fim": fim_oc, "dia_inteiro": dia_inteiro,
            "local": _desescapar(bruto.get("LOCATION", "")),
            "descricao": _desescapar(bruto.get("DESCRIPTION", "")),
            "recorrente": bool(regra),
        })
    return saida


# ------------------------------------------------------------- unificação
def unir(calendarios):
    """calendarios: dict nome->texto ICS. Dedup por (uid, início) — a
    primeira agenda a trazer o evento fica com ele; ordena por início."""
    vistos, eventos, duplicados = set(), [], 0
    for nome in calendarios:
        for ev in parse_ics(calendarios[nome], nome):
            chave = (ev["uid"], ev["inicio"])
            if chave in vistos:
                duplicados += 1
                continue
            vistos.add(chave)
            eventos.append(ev)
    eventos.sort(key=lambda e: (e["inicio"], e["fim"], e["titulo"]))
    return eventos, duplicados


def conflitos(eventos):
    """Pares que se sobrepõem (encostar fim=início não é conflito)."""
    pares = []
    ordenados = sorted(eventos, key=lambda e: (e["inicio"], e["fim"]))
    for i, a in enumerate(ordenados):
        for b in ordenados[i + 1:]:
            if b["inicio"] >= a["fim"]:
                break
            if a["inicio"] < b["fim"] and b["inicio"] < a["fim"]:
                pares.append({
                    "a": a["titulo"], "agenda_a": a["agenda"],
                    "b": b["titulo"], "agenda_b": b["agenda"],
                    "de": max(a["inicio"], b["inicio"]).isoformat(),
                    "ate": min(a["fim"], b["fim"]).isoformat(),
                    "minutos": int((min(a["fim"], b["fim"])
                                    - max(a["inicio"], b["inicio"])).total_seconds() // 60),
                })
    return pares


def horarios_livres(eventos, dia, hora_inicio=8, hora_fim=20, duracao_min=60):
    """Janelas livres de um dia (AAAA-MM-DD) com pelo menos duracao_min."""
    base = datetime.strptime(dia, "%Y-%m-%d")
    janela_ini = base.replace(hour=hora_inicio)
    janela_fim = base.replace(hour=hora_fim)
    ocupados = sorted(
        (max(e["inicio"], janela_ini), min(e["fim"], janela_fim))
        for e in eventos if e["inicio"] < janela_fim and e["fim"] > janela_ini)
    livres, cursor = [], janela_ini
    for ini, fim in ocupados:
        if ini > cursor and (ini - cursor).total_seconds() >= duracao_min * 60:
            livres.append({"de": cursor.strftime("%H:%M"), "ate": ini.strftime("%H:%M"),
                           "minutos": int((ini - cursor).total_seconds() // 60)})
        cursor = max(cursor, fim)
    if janela_fim > cursor and (janela_fim - cursor).total_seconds() >= duracao_min * 60:
        livres.append({"de": cursor.strftime("%H:%M"), "ate": janela_fim.strftime("%H:%M"),
                       "minutos": int((janela_fim - cursor).total_seconds() // 60)})
    return livres


def exportar_ics(eventos, nome="Ponte de Calendários"):
    linhas = ["BEGIN:VCALENDAR", "VERSION:2.0",
              "PRODID:-//ARA 602 Ponte de Calendarios//PT-BR",
              f"X-WR-CALNAME:{_escapar(nome)}"]
    for e in eventos:
        fmt = "%Y%m%d" if e["dia_inteiro"] else "%Y%m%dT%H%M%SZ"
        linhas += ["BEGIN:VEVENT", f"UID:{e['uid']}",
                   f"DTSTART:{e['inicio'].strftime(fmt)}",
                   f"DTEND:{e['fim'].strftime(fmt)}",
                   f"SUMMARY:{_escapar(e['titulo'])}"]
        if e["local"]:
            linhas.append(f"LOCATION:{_escapar(e['local'])}")
        linhas.append(f"X-ARA-AGENDA:{_escapar(e['agenda'])}")
        linhas.append("END:VEVENT")
    linhas.append("END:VCALENDAR")
    return "\r\n".join(linhas) + "\r\n"


def mascarar_url(url):
    """Esconde token/senha em URL de calendário antes de mostrar/logar."""
    url = re.sub(r"(://[^:/@]+):[^@/]+@", r"\1:••••@", url)
    return re.sub(r"([?&](?:token|key|senha|password|auth)=)[^&#]+",
                  r"\1••••", url, flags=re.I)


def baixar_ics(url, timeout=15):
    """Único caminho com rede: baixa a URL que o USUÁRIO indicou."""
    if not re.match(r"https?://", url):
        raise ErroCalendario("URL precisa começar com http:// ou https://")
    req = urllib.request.Request(url, headers={"User-Agent": "ARA602/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read().decode("utf-8", errors="replace")


# ------------------------------------------------------------------- demo
DEMO_TRABALHO = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:reuniao-equipe@trabalho
DTSTART:20261215T140000Z
DTEND:20261215T150000Z
SUMMARY:Reunião de equipe
LOCATION:Sala 3
END:VEVENT
BEGIN:VEVENT
UID:standup@trabalho
DTSTART:20261215T090000Z
DTEND:20261215T093000Z
SUMMARY:Standup diária
RRULE:FREQ=DAILY;COUNT=3
END:VEVENT
BEGIN:VEVENT
UID:entrega@trabalho
DTSTART:20261216T180000Z
DTEND:20261216T190000Z
SUMMARY:Entrega da versão
END:VEVENT
END:VCALENDAR
"""

DEMO_PESSOAL = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:dentista@pessoal
DTSTART:20261215T143000Z
DTEND:20261215T153000Z
SUMMARY:Dentista
LOCATION:Clínica Central
END:VEVENT
BEGIN:VEVENT
UID:aniversario@pessoal
DTSTART:20261220
DTEND:20261221
SUMMARY:Aniversário da mãe
END:VEVENT
BEGIN:VEVENT
UID:reuniao-equipe@trabalho
DTSTART:20261215T140000Z
DTEND:20261215T150000Z
SUMMARY:Reunião de equipe
END:VEVENT
END:VCALENDAR
"""

DEMO_FAMILIA = """BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
UID:almoco@familia
DTSTART:20261215T120000Z
DTEND:20261215T133000Z
SUMMARY:Almoço de domingo adiantado
END:VEVENT
BEGIN:VEVENT
UID:escola@familia
DTSTART:20261215T070000Z
DTEND:20261215T073000Z
SUMMARY:Levar as crianças à escola
RRULE:FREQ=WEEKLY;COUNT=2
END:VEVENT
END:VCALENDAR
"""

DEMO_CALENDARIOS = {"trabalho": DEMO_TRABALHO, "pessoal": DEMO_PESSOAL,
                    "familia": DEMO_FAMILIA}


def _serializar(ev):
    return {"uid": ev["uid"], "titulo": ev["titulo"], "agenda": ev["agenda"],
            "inicio": ev["inicio"].isoformat(), "fim": ev["fim"].isoformat(),
            "dia_inteiro": ev["dia_inteiro"], "local": ev["local"],
            "recorrente": ev["recorrente"]}


def analisar(calendarios):
    eventos, duplicados = unir(calendarios)
    por_agenda = {}
    for e in eventos:
        por_agenda[e["agenda"]] = por_agenda.get(e["agenda"], 0) + 1
    conf = conflitos(eventos)
    dia = eventos[0]["inicio"].strftime("%Y-%m-%d") if eventos else "2026-12-15"
    return {
        "agendas": sorted(calendarios), "eventos": [_serializar(e) for e in eventos],
        "total_eventos": len(eventos), "duplicados_removidos": duplicados,
        "por_agenda": dict(sorted(por_agenda.items())),
        "conflitos": conf, "total_conflitos": len(conf),
        "livres_no_dia": {"dia": dia, "janelas": horarios_livres(eventos, dia)},
        "simulacao_local": True,
    }


def demo():
    resultado = analisar(DEMO_CALENDARIOS)
    resultado["nota"] = ("simulação local com agendas de exemplo embutidas; "
                         "nenhuma conexão externa foi feita")
    return resultado


def grafico_svg():
    d = demo()
    agendas = list(d["por_agenda"].items())
    maior = max(v for _, v in agendas) or 1
    barras, y = [], 96
    cores = {"trabalho": "#b5533c", "pessoal": "#2e7d6b", "familia": "#c9932b"}
    for nome, valor in agendas:
        largura = int(420 * valor / maior)
        barras.append(
            f'<text x="40" y="{y + 16}" font-size="15" fill="#26343b">{nome}</text>'
            f'<rect x="150" y="{y}" width="{largura}" height="24" rx="4" '
            f'fill="{cores.get(nome, "#557")}"/>'
            f'<text x="{160 + largura}" y="{y + 16}" font-size="15" '
            f'fill="#26343b">{valor} eventos</text>')
        y += 44
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="720" height="330" '
        'viewBox="0 0 720 330" font-family="Georgia, serif">\n'
        '<rect width="720" height="330" fill="#f4ecd9"/>\n'
        '<text x="40" y="46" font-size="24" fill="#26343b">ARA 602 — Ponte de '
        'Calendários</text>\n'
        f'<text x="40" y="72" font-size="15" fill="#5a6a72">demo local: '
        f'{d["total_eventos"]} eventos unificados · '
        f'{d["duplicados_removidos"]} duplicado removido · '
        f'{d["total_conflitos"]} conflito</text>\n'
        + "\n".join(barras) + "\n"
        '<path d="M40 300 Q360 250 680 300" stroke="#8a5a33" stroke-width="5" '
        'fill="none"/>\n'
        '<line x1="180" y1="300" x2="180" y2="262" stroke="#8a5a33" stroke-width="5"/>\n'
        '<line x1="540" y1="300" x2="540" y2="262" stroke="#8a5a33" stroke-width="5"/>\n'
        '</svg>\n')
