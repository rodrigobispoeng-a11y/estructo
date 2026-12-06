"""T.5N3c: as posições do «Ferro Inteligente» das plantas de armação de lajes do TQS viram os ferros das plantas de
armação de lajes do Estructo. Sem Qt.

O TQS desenha a armação de cada planta em quatro DWG na pasta da planta (lidos por `dwg_ferros`, formato em
docs/inventario/TQS-DWG-FERROS.md): ``ARP<nnnn>H`` e ``ARP<nnnn>V`` (positivos, barras horizontais e verticais) e
``ARN<nnnn>H`` e ``ARN<nnnn>V`` (negativos). As coordenadas são as da planta em cm (as mesmas do LDF importado: no
Mod-Padrão a L2 vai de x = −617 a −302 e o N3 da ARP0003H corre de −622 a −297). Cada desenho do TQS de uma planta
numera as posições a partir de N1; o Estructo junta a horizontal e a vertical numa planta só por face, com as posições
da vertical numeradas depois das da horizontal (D-526, hipótese até a conferência do Eng. Rodrigo).

Cada representação do ferro no desenho do TQS vira um `Ferro` da planta: trecho reto a partir do ponto da linha do
ferro, no ângulo dela, dobras rebatidas como as do Estructo (positiva com o U para cima na horizontal e para a esquerda
na vertical; negativa ao contrário), faixa de distribuição do TQS com o espaçamento do ferro e a quantidade da
representação. O ferro de comprimento variável (bordas inclinadas) sai com «C=VAR» e o maior comprimento desenhado.
"""

from __future__ import annotations

import math
from pathlib import Path

from estructo.tqs.dwg_ferros import DesenhoTQS, ler_dwg_tqs

ORIGEM = "TQS"
INFERIOR, SUPERIOR = "inferior", "superior"        # as faces de `lajes.dimensionamento`
_PREFIXO_FACE = {"ARP": INFERIOR, "ARN": SUPERIOR}


def dados_do_desenho(desenho: DesenhoTQS, arquivo: str = "") -> list[dict]:
    """Uma entrada serializável por representação de ferro do desenho (posição, barra, faixa e espaçamento)."""
    saida = []
    for f in desenho.ferros:
        if f.codigo_tipo != 0 or not f.linhas:
            continue
        ln = f.linhas[0]
        saida.append({"n": f.posicao, "qtd": f.quantidade, "mult": f.multiplicador, "phi": f.bitola,
                      "reto": f.comprimento_reto, "dobra_ini": f.dobra_inicio, "dobra_fim": f.dobra_fim,
                      "ponta_ini": f.ponta_inicio, "ponta_fim": f.ponta_fim,
                      "x": ln.x, "y": ln.y, "angulo": ln.angulo, "esp": f.espacamento,
                      "faixas": [[a.x1, a.y1, a.x2, a.y2] for a in f.faixas], "variaveis": list(f.comprimentos),
                      "arquivo": arquivo})
    return saida


def _sufixo(nome: str) -> str | None:
    """«H», «V» ou «» (T.10d: as duas direções num desenho só, ``ARP0004.DWG`` dos edifícios do aceite do G11T) do
    desenho ARP/ARN da planta; None se o nome não é de um desenho de armação de lajes."""
    n = nome.upper()
    if n[:3] not in _PREFIXO_FACE:
        return None
    resto = n[3:]
    if resto.isdigit():
        return ""
    if resto[:-1].isdigit() and resto[-1:] in ("H", "V"):
        return resto[-1]
    return None


def ler_planta(pasta_planta: str | Path) -> dict:
    """{face: {"origem", "arquivos", "ferros", "avisos"}} dos desenhos ARP/ARN da pasta da planta; a vertical vem
    depois da horizontal, com as posições somadas ao maior N da horizontal (D-526). O desenho sem sufixo (as duas
    direções juntas, T.10d) entra depois deles, com a numeração dele."""
    pasta = Path(pasta_planta)
    por_face: dict[str, dict] = {}
    desenhos = sorted(p for p in pasta.iterdir() if p.suffix.upper() == ".DWG" and _sufixo(p.stem) is not None)
    for sufixo in ("H", "V", ""):
        for arq in (p for p in desenhos if _sufixo(p.stem) == sufixo):
            face = _PREFIXO_FACE[arq.stem[:3].upper()]
            d = por_face.setdefault(face, {"origem": ORIGEM, "arquivos": [], "ferros": [], "avisos": []})
            des = ler_dwg_tqs(arq)
            novos = dados_do_desenho(des, arq.name)
            soma = max([f["n"] for f in d["ferros"]] + [0])
            for f in novos:
                f["n_tqs"] = f["n"]
                f["n"] += soma
            d["ferros"] += novos
            d["arquivos"].append(arq.name)
            d["avisos"] += [f"{arq.name}: {a}" for a in des.avisos]
            if soma and novos:
                d["avisos"].append(f"{arq.name}: posições N1 a N{max(f['n_tqs'] for f in novos)} do TQS numeradas a "
                                   f"partir de N{soma + 1} na planta do Estructo (D-526)")
    return por_face


def ferros_da_planta(dados: dict, face: str) -> list:
    """`Ferro` (desenho) de cada representação, em m, com a marca da planta (`ler_planta`)."""
    from estructo.desenho.ferro_desenho import Ferro
    saida = []
    positiva = face != SUPERIOR
    for f in dados.get("ferros", []):
        reto = max([f["reto"]] + list(f.get("variaveis") or []))
        ang = math.radians(f["angulo"])
        ux, uy = math.cos(ang), math.sin(ang)
        a = (f["x"] / 100.0, f["y"] / 100.0)
        b = (a[0] + ux * reto / 100.0, a[1] + uy * reto / 100.0)
        # dobras rebatidas como as do Estructo (`laje_desenho._ferro`): positiva para cima / para a esquerda
        horizontal = abs(ux) >= abs(uy)
        if horizontal:
            nx, ny = 0.0, (1.0 if positiva else -1.0)
        else:
            nx, ny = (-1.0 if positiva else 1.0), 0.0
        pts = [a, b]
        # D-1012 (T.10f, Ronaldo 02-SUPERIOR ARN N3: reto 268, dobra 12 e 2ª dobra 20 → C=300 da tabela): a 2ª dobra
        # na ponta da dobra, paralela ao reto, com o sinal ao longo do ferro
        pi = float(f.get("ponta_ini") or 0.0) if f["dobra_ini"] > 0 else 0.0
        pf = float(f.get("ponta_fim") or 0.0) if f["dobra_fim"] > 0 else 0.0
        if f["dobra_ini"] > 0:
            q = (a[0] + nx * f["dobra_ini"] / 100.0, a[1] + ny * f["dobra_ini"] / 100.0)
            pts.insert(0, q)
            if abs(pi) > 1e-6:
                pts.insert(0, (q[0] + ux * pi / 100.0, q[1] + uy * pi / 100.0))
        if f["dobra_fim"] > 0:
            q = (b[0] + nx * f["dobra_fim"] / 100.0, b[1] + ny * f["dobra_fim"] / 100.0)
            pts.append(q)
            if abs(pf) > 1e-6:
                pts.append((q[0] + ux * pf / 100.0, q[1] + uy * pf / 100.0))
        qtd = int(f["qtd"]) * max(1, int(f["mult"]))
        faixa = None
        if f.get("faixas"):
            x1, y1, x2, y2 = f["faixas"][0]
            esp = (f.get("esp") or 0.0) / 100.0
            if esp <= 0.0:
                # posição sem espaçamento gravado (Rangel, 02-SUPERIOR, T.10): o espaçamento sai da própria faixa,
                # L / (n − 1); faixa de um ferro só ou sem comprimento fica sem faixa (o ferro é desenhado sozinho)
                comp = math.hypot(x2 - x1, y2 - y1) / 100.0
                esp = comp / (qtd - 1) if qtd > 1 and comp > 1e-6 else 0.0
            if esp > 0.0:
                faixa = [(x1 / 100.0, y1 / 100.0), (x2 / 100.0, y2 / 100.0), esp, qtd]
        variavel = bool(f.get("variaveis"))
        c = round(reto + f["dobra_ini"] + f["dobra_fim"] + abs(pi) + abs(pf))
        phi = float(f["phi"])
        saida.append(Ferro(pontos=pts, bitola=phi, aco="50A" if phi > 5.0 else "60A", marca=int(f["n"]),
                           quantidade=qtd, faixa=faixa, tipo="generico", comprimento_cm=c,
                           comprimento_variavel=variavel, arcos=None if phi >= 12.5 else []))   # cantos vivos abaixo de ø12,5, como o Estructo
    return saida
