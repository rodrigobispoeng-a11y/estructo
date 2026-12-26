"""OBRA-3 R02, folhas 019/020 (09/12/2026): as vigotas treliçadas e os blocos de enchimento que o TQS detalhou numa
planta, lidos das tabelas que ele desenha na pasta da planta, para a folha de lajes da obra importada sair com o
detalhamento do TQS (decisão recomendada no cartão de 09/12/2026, «Dados do TQS, desenho do Estructo»). Sem Qt.

Fontes (só leitura, formato dos DWG em docs/inventario/TQS-DWG-FERROS.md):
- ``TRETAB.DWG`` — «Tabela de Vigotas Treliçadas»: por tipo, laje, vigota, quantidade, LapE, Liv, LapD, Ltot, treliça
  e a armadura adicional (barras, φ, DE, DD). As colunas saem pela posição dos títulos do cabeçalho (cada valor vai
  para o título mais próximo em x), as linhas pela altura dos textos; a laje em branco é a da linha de cima.
- ``TABENC.DWG`` — «Relação de blocos de enchimento» (fabricante, letra, quantidade, largura, comprimento) e a
  «Estimativa de consumo de blocos» (inteiros, cortados).

A saída é serializável (fica em ``Pavimento.armadura_lajes_tqs["inferior"]["vigotas_tqs"]``, junto da positiva
importada dos ARP).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

from estructo.lajes.trelicada import TipoVigota

CHAVE = "vigotas_tqs"
# a ordem das colunas da tabela do TQS (TRETAB) e o nome de cada uma na saída; «No» aparece duas vezes
COLUNAS = (("Laje", "laje"), ("Vigota", "vigota"), ("No", "n"), ("LapE", "lap_e"), ("Liv", "liv"), ("LapD", "lap_d"),
           ("Ltot", "ltot"), ("Treliça", "trelica"), ("Unit", "unit"), ("Total", "total"), ("No", "n_adic"),
           ("ø", "phi"), ("DE", "de"), ("DD", "dd"), ("Unit", "unit_adic"), ("Total", "total_adic"))
TOLERANCIA_LINHA = 0.05      # unidades do desenho da tabela: textos da mesma linha


def texto(s: str) -> str:
    """O texto do DWG do TQS (página de código 850 lida como 1252: «Treli‡a» → «Treliça»)."""
    try:
        return s.encode("cp1252").decode("cp850")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def _linhas(textos, tol: float = TOLERANCIA_LINHA) -> list[list]:
    """Os textos agrupados por linha (de cima para baixo), cada linha da esquerda para a direita."""
    saida: list[list] = []
    for t in sorted(textos, key=lambda t: (-t.y, t.x)):
        if saida and abs(saida[-1][0].y - t.y) <= tol:
            saida[-1].append(t)
        else:
            saida.append([t])
    return [sorted(linha, key=lambda t: t.x) for linha in saida]


def _numero(s: str) -> float | int | None:
    s = s.strip().replace(",", ".")
    try:
        v = float(s)
    except ValueError:
        return None
    return int(v) if v.is_integer() else v


def tabela_vigotas(textos) -> list[dict]:
    """As linhas da «Tabela de Vigotas Treliçadas» (textos do TRETAB): {laje, vigota, n, lap_e, liv, lap_d, ltot,
    trelica, n_adic, phi, de, dd, unit_adic}; sem adicional, n_adic = 0."""
    linhas = _linhas(textos)
    cab = next((ln for ln in linhas if any(texto(t.texto).strip() == "LapE" for t in ln)), None)
    if cab is None:
        return []
    # os títulos estão em duas linhas (LapE…Total em cima, Laje/Vigota/No um pouco abaixo): todos os da faixa
    y_cab = cab[0].y
    nomes = {c for c, _ in COLUNAS}
    titulos = [t for ln in linhas for t in ln if abs(t.y - y_cab) <= 0.3 and
               (texto(t.texto).strip() in nomes or t.texto.strip() in nomes)]     # «ø» vem como está
    titulos.sort(key=lambda t: t.x)
    if len(titulos) != len(COLUNAS):
        return []
    xs = [(t.x, campo) for t, (_c, campo) in zip(titulos, COLUNAS)]
    # a laje fica no meio das linhas dela (célula juntada): cada linha vai para o nome de laje mais próximo em y,
    # e o nome da vigota do TQS («VT108A») já diz a laje («L108»)
    rotulos = [(t.y, texto(t.texto).strip()) for ln in linhas for t in ln if t.y < y_cab - 0.3
               and min(xs, key=lambda xc: abs(xc[0] - t.x))[1] == "laje"]
    saida = []
    for ln in linhas:
        if not any(texto(t.texto).strip().upper().startswith("VT") for t in ln):
            continue
        vals: dict = {}
        for t in ln:
            campo = min(xs, key=lambda xc: abs(xc[0] - t.x))[1]
            if campo != "laje":
                vals[campo] = texto(t.texto).strip()
        m = re.fullmatch(r"VT(\d+)[A-Z]*", vals.get("vigota", "").upper())
        nomes = {r for _y, r in rotulos}
        if m and f"L{m.group(1)}" in nomes:
            laje = f"L{m.group(1)}"
        else:
            laje = min(rotulos, key=lambda r: abs(r[0] - ln[0].y))[1] if rotulos else ""
        n_adic = _numero(vals.get("n_adic", "")) or 0
        saida.append({"laje": laje, "vigota": vals.get("vigota", ""), "n": int(_numero(vals.get("n", "")) or 0),
                      "lap_e": int(_numero(vals.get("lap_e", "")) or 0), "liv": int(_numero(vals.get("liv", "")) or 0),
                      "lap_d": int(_numero(vals.get("lap_d", "")) or 0), "ltot": int(_numero(vals.get("ltot", "")) or 0),
                      "trelica": vals.get("trelica", ""), "n_adic": int(n_adic),
                      "phi": float(_numero(vals.get("phi", "")) or 0.0) if n_adic else 0.0,
                      "de": int(_numero(vals.get("de", "")) or 0) if n_adic else 0,
                      "dd": int(_numero(vals.get("dd", "")) or 0) if n_adic else 0,
                      "unit_adic": int(_numero(vals.get("unit_adic", "")) or 0) if n_adic else 0})
    return saida


def relacao_blocos(textos) -> list[tuple[str, list, int, int]]:
    """A «Relação de blocos de enchimento» e a «Estimativa» (textos do TABENC), no formato de
    `aplicacoes.trelicada_desenho.relacao_blocos`: [(fabricante, [(letra, quantidade, largura, comprimento)],
    inteiros, cortados)]."""
    linhas = _linhas(textos)
    k_est = next((i for i, ln in enumerate(linhas) if any("Estimativa" in texto(t.texto) for t in ln)), len(linhas))
    por_nome: dict[str, list] = {}
    nome = ""
    for ln in linhas[:k_est]:
        partes = [texto(t.texto).strip() for t in ln]
        if len(partes) == 1 and _numero(partes[0]) is None and any(c.isdigit() for c in partes[0]) \
                and "/" in partes[0]:
            nome = partes[0]                              # «EPS Unidirecional H12/40/100»
            por_nome.setdefault(nome, [])
            continue
        if nome and len(partes) == 4 and _numero(partes[0]) is None and all(_numero(p) is not None
                                                                           for p in partes[1:]):
            por_nome[nome].append((partes[0], int(_numero(partes[1])), int(_numero(partes[2])),
                                   int(_numero(partes[3]))))
    estimativa: dict[str, tuple[int, int]] = {}
    for ln in linhas[k_est:]:
        partes = [texto(t.texto).strip() for t in ln]
        if len(partes) == 4 and partes[0] in por_nome and all(_numero(p) is not None for p in partes[1:]):
            estimativa[partes[0]] = (int(_numero(partes[1])), int(_numero(partes[2])))
    return [(n, linhas_n, *estimativa.get(n, (0, 0))) for n, linhas_n in por_nome.items()]


def ler_planta(pasta_planta: str | Path) -> dict | None:
    """{"tipos": tabela_vigotas, "blocos": relacao_blocos, "arquivos"} dos desenhos TRETAB/TABENC da pasta da planta;
    None sem a tabela de vigotas."""
    from estructo.tqs.dwg_ferros import ler_dwg_tqs
    pasta = Path(pasta_planta)
    arqs = {p.stem.upper(): p for p in pasta.iterdir() if p.suffix.upper() == ".DWG"}
    if "TRETAB" not in arqs:
        return None
    tipos = tabela_vigotas(ler_dwg_tqs(arqs["TRETAB"]).textos)
    if not tipos:
        return None
    dados = {"tipos": tipos, "blocos": [], "arquivos": [arqs["TRETAB"].name]}
    if "TABENC" in arqs:
        dados["blocos"] = [list(x) for x in relacao_blocos(ler_dwg_tqs(arqs["TABENC"]).textos)]
        dados["arquivos"].append(arqs["TABENC"].name)
    # a posição de cada vigota e as letras dos blocos, da planta positiva do TQS (ARP<nnnn>)
    arp = sorted(p for k, p in arqs.items() if re.fullmatch(r"ARP\d+[HV]?", k))
    if arp:
        dados["vigotas"], dados["letras"] = [], []
        for p in arp:
            des = ler_dwg_tqs(p)
            # «arquivo»: o desenho de cada item, para levar a parte que o desenhista moveu nele (D-1743)
            dados["vigotas"] += [{**v, "arquivo": p.name} for v in vigotas_da_planta(des, {t["vigota"] for t in tipos})]
            dados["letras"] += [{**le, "arquivo": p.name} for le in letras_dos_blocos(des)]
            dados.setdefault("nomes", [])
            dados["nomes"] += [{"texto": texto(t.texto).strip(), "x": t.x, "y": t.y, "angulo": t.angulo,
                                "arquivo": p.name}
                               for t in des.textos if re.fullmatch(r"L\d+[A-Z]?|h=\d+", texto(t.texto).strip())]
            dados["arquivos"].append(p.name)
    return dados


@dataclass
class TipoVigotaTQS(TipoVigota):
    """O tipo de vigota com os comprimentos que o TQS escreveu: Ltot, DE e o C da adicional vêm da tabela dele (o TQS
    arredonda cada parcela: VT101A φ6,3, Ltot 257 → C = 257 + 6 + 6 = 269; VT111D 0 + 401 + 10 → Ltot 412)."""
    ltot_tqs: int = 0
    de_tqs: int = 0
    unit_tqs: int = 0

    @property
    def ltot(self) -> int:
        return self.ltot_tqs or (self.lap_e + self.liv + self.lap_d)

    @property
    def prolongamento(self) -> int:
        return self.de_tqs if self.adicional[0] else 0

    @property
    def adicional_unit(self) -> int:
        return self.unit_tqs if self.adicional[0] else 0


def tipos_por_laje(dados: dict) -> dict[str, list]:
    """{nome da laje: [TipoVigotaTQS]} das vigotas do TQS, na ordem da tabela (coordenadas vazias: a posição de cada
    vigota fica na planta do TQS)."""
    saida: dict[str, list] = {}
    for t in (dados or {}).get("tipos", ()):
        adic = (t["n_adic"], t["phi"]) if t.get("n_adic") else (0, 0.0)
        saida.setdefault(t["laje"], []).append(
            TipoVigotaTQS(t["vigota"], [0.0] * int(t["n"]), t["lap_e"], t["liv"], t["lap_d"], t["trelica"], adic,
                          ltot_tqs=t["ltot"], de_tqs=t.get("de", 0), unit_tqs=t.get("unit_adic", 0)))
    return saida


def _uv(angulo: float):
    """As funções (x, y) → (u, v) e de volta, com u ao longo do texto e v para cima dele."""
    import math
    c, s = math.cos(angulo), math.sin(angulo)
    return (lambda x, y: (x * c + y * s, -x * s + y * c)), (lambda u, v: (u * c - v * s, u * s + v * c))


def vigotas_da_planta(desenho, nomes=None) -> list[dict]:
    """As vigotas que o TQS desenhou na planta de armação positiva (ARP): para cada rótulo «VT…», o retângulo da base
    logo abaixo dele (duas linhas paralelas ao texto) e as linhas do apoio em cada ponta. Coordenadas da planta em cm
    (as do LDF). Cada vigota: {nome, x, y, angulo (rad, o do texto), u0, u1 (vão livre ao longo do texto), v0, v1
    (bordas da base), lap_e, lap_d (apoios em cm)}. `nomes`: só esses tipos."""
    rotulos = [t for t in desenho.textos if re.fullmatch(r"VT\d+[A-Z]*", texto(t.texto).strip().upper())
               and (nomes is None or texto(t.texto).strip() in nomes)]
    saida = []
    for t in rotulos:
        para, de = _uv(t.angulo)
        ut, vt = para(t.x, t.y)
        longas, curtas = [], []
        for ln in desenho.linhas:
            (a_u, a_v), (b_u, b_v) = para(ln.x1, ln.y1), para(ln.x2, ln.y2)
            if abs(a_v - b_v) > 0.05:
                continue
            u0, u1 = sorted((a_u, b_u))
            item = (u0, u1, (a_v + b_v) / 2)
            (longas if u1 - u0 > 40.0 else curtas).append(item)
        # o lado de cima da base: a longa logo abaixo do texto, com o texto dentro do vão
        cima = [x for x in longas if x[0] - 1.0 <= ut <= x[1] and -15.0 <= x[2] - vt <= 0.5]
        if not cima:
            continue
        u0, u1, v1 = max(cima, key=lambda x: x[2])
        baixo = [x for x in longas if abs(x[0] - u0) < 1.0 and abs(x[1] - u1) < 1.0 and 4.0 <= v1 - x[2] <= 20.0]
        if not baixo:
            continue
        v0 = max(baixo, key=lambda x: x[2])[2]
        lap_e = max([u0 - x[0] for x in curtas if abs(x[1] - u0) < 0.5 and v0 - 0.5 <= x[2] <= v1 + 0.5] + [0.0])
        lap_d = max([x[1] - u1 for x in curtas if abs(x[0] - u1) < 0.5 and v0 - 0.5 <= x[2] <= v1 + 0.5] + [0.0])
        saida.append({"nome": texto(t.texto).strip(), "x": t.x, "y": t.y, "angulo": t.angulo,
                      "u0": u0, "u1": u1, "v0": v0, "v1": v1, "lap_e": round(lap_e, 1), "lap_d": round(lap_d, 1)})
    return saida


def ajustar_partes_movidas(dados: dict, deslocamentos: dict, lajes) -> str | None:
    """D-1743 nas vigotas (OBRA-2 Cobertura, 22/12/2026: as vigotas da ala que o desenhista moveu no ARP saíam fora das
    lajes): as vigotas, os títulos e as letras dos blocos vão com o deslocamento da laje deles, como os ferros.
    `deslocamentos`: {arquivo: {laje: (dx, dy)}} de `armadura_lajes.deslocamentos_das_lajes`, em cm. A laje da vigota é
    a do tipo dela na tabela; a do título, o próprio nome (o «h=» vai com o nome antes dele); a da letra, a mais
    próxima. Muda `dados` e devolve o aviso (None se nada mudou)."""
    from estructo.tqs.armadura_lajes import _caixa, _distancia_caixa
    zero = (0.0, 0.0)
    laje_do_tipo = {t["vigota"]: str(t["laje"]).upper() for t in dados.get("tipos", ())}
    movidas = 0
    for v in dados.get("vigotas", ()):
        dx, dy = deslocamentos.get(v.get("arquivo"), {}).get(laje_do_tipo.get(v["nome"]), zero)
        if (dx, dy) == zero:
            continue
        para = _uv(v["angulo"])[0]
        du, dv = para(dx, dy)
        v["x"], v["y"] = v["x"] + dx, v["y"] + dy
        v["u0"], v["u1"], v["v0"], v["v1"] = v["u0"] + du, v["u1"] + du, v["v0"] + dv, v["v1"] + dv
        movidas += 1
    laje = None
    for n in dados.get("nomes", ()):
        if n["texto"].startswith("L"):
            laje = n["texto"].upper()
        dx, dy = deslocamentos.get(n.get("arquivo"), {}).get(laje, zero)
        n["x"], n["y"] = n["x"] + dx, n["y"] + dy
    caixas = {n.upper(): _caixa([(q[0] * 100.0, q[1] * 100.0) for q in c]) for n, c in lajes if c}
    for le in dados.get("letras", ()):
        desl = deslocamentos.get(le.get("arquivo"))
        if not desl or not caixas:
            continue

        def distancia(nome):
            ox, oy = desl.get(nome, zero)
            x0, y0, x1, y1 = caixas[nome]
            return _distancia_caixa((le["x"], le["y"]), (x0 - ox, y0 - oy, x1 - ox, y1 - oy))
        dx, dy = desl.get(min(caixas, key=distancia), zero)
        le["x"], le["y"] = le["x"] + dx, le["y"] + dy
        if le.get("circulo"):
            cx, cy, raio = le["circulo"]
            le["circulo"] = [cx + dx, cy + dy, raio]
    if not movidas:
        return None
    return f"{movidas} vigota(s) de uma parte da planta movida no desenho do TQS levadas às lajes (D-1743)"


def contorno(vigota: dict) -> list[tuple[float, float]]:
    """Os quatro cantos da base da vigota (cm da planta)."""
    _para, de = _uv(vigota["angulo"])
    return [de(vigota["u0"], vigota["v0"]), de(vigota["u1"], vigota["v0"]), de(vigota["u1"], vigota["v1"]),
            de(vigota["u0"], vigota["v1"])]


def linhas_do_apoio(vigota: dict, n: int = 4) -> list[tuple[tuple, tuple]]:
    """As `n` linhas do apoio em cada ponta, como o TQS desenha (cm da planta)."""
    _para, de = _uv(vigota["angulo"])
    saida = []
    for i in range(n):
        v = vigota["v0"] + i * (vigota["v1"] - vigota["v0"]) / (n - 1)
        if vigota["lap_e"] > 0:
            saida.append((de(vigota["u0"] - vigota["lap_e"], v), de(vigota["u0"], v)))
        if vigota["lap_d"] > 0:
            saida.append((de(vigota["u1"], v), de(vigota["u1"] + vigota["lap_d"], v)))
    return saida


def letras_dos_blocos(desenho) -> list[dict]:
    """As letras dos blocos de enchimento na planta do TQS (ARP): {letra, x, y} em cm da planta, com o círculo em volta
    (`circulo`: x, y, raio; OBRA-3 R02 ARP0004: raio 12,5 cm na letra simples e 32,5 cm nos blocos cortados, «BK»)."""
    letras = []
    for t in desenho.textos:
        s = texto(t.texto).strip()
        if not re.fullmatch(r"[A-Z]{1,2}", s):
            continue
        le = {"letra": s, "x": t.x, "y": t.y}
        perto = [c for c in getattr(desenho, "circulos", ()) if math.dist((c[0], c[1]), (t.x, t.y)) < 1.5 * c[2]]
        if perto:
            c = min(perto, key=lambda c: math.dist((c[0], c[1]), (t.x, t.y)))
            le["circulo"] = [c[0], c[1], c[2]]
        letras.append(le)
    return letras