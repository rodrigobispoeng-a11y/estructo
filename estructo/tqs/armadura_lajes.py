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


def _e_titulo_de_laje(texto: str) -> bool:
    t = texto.strip().upper()
    return len(t) >= 2 and t[0] == "L" and t[1:].isdigit()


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
            # D-1743: os títulos das lajes do desenho, para achar a parte da planta que o desenhista moveu
            d.setdefault("titulos", {})[arq.name] = [[t.texto.strip(), t.x, t.y] for t in des.textos
                                                    if _e_titulo_de_laje(t.texto)]
            d.setdefault("vertices", {})[arq.name] = (
                [[ln.x1, ln.y1] for ln in des.linhas] + [[ln.x2, ln.y2] for ln in des.linhas]
                + [list(q) for pl in des.polilinhas for q in pl])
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
        # D-1012 (T.10f, OBRA-3 02-SUPERIOR ARN N3: reto 268, dobra 12 e 2ª dobra 20 → C=300 da tabela): a 2ª dobra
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
                # posição sem espaçamento gravado (OBRA-1, 02-SUPERIOR, T.10): o espaçamento sai da própria faixa,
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


# ------------------------------------------------------------------ D-1743: parte da planta movida no desenho do TQS
TOL_GRUPO_CM = 150.0        # títulos da mesma parte: deslocamentos (centro da laje − título) até isso uns dos outros
MOVIDA_CM = 200.0           # parte com deslocamento maior que isso em relação à parte fixa conta como movida
BUSCA_VERTICE_CM = 60.0     # refino: vértice do desenho até isso do vértice da laje deslocada


def _caixa(contorno):
    xs, ys = [q[0] for q in contorno], [q[1] for q in contorno]
    return min(xs), min(ys), max(xs), max(ys)


def _distancia_caixa(ponto, caixa) -> float:
    x, y = ponto
    dx = max(caixa[0] - x, 0.0, x - caixa[2])
    dy = max(caixa[1] - y, 0.0, y - caixa[3])
    return math.hypot(dx, dy)


def _mediana(v):
    v = sorted(v)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def _refino(d0: float, do_desenho, do_modelo, meias) -> float:
    """O deslocamento em uma direção, perto de `d0` (até `BUSCA_VERTICE_CM`, passo de 0,5 cm), que mais leva
    coordenadas do desenho (as faces das vigas e pilares) sobre as das lajes do modelo, elas mesmas ou afastadas das
    meias larguras `meias` (a borda da laje no eixo da viga e o desenho nas faces). Empate: o mais perto de `d0`."""
    alvos = sorted({round(x + s * m, 1) for x in do_modelo for m in (0.0, *meias) for s in (-1, 1)})
    if not alvos or not do_desenho:
        return d0
    import bisect
    melhor = (0, 0.0, d0)
    passos = int(BUSCA_VERTICE_CM / 0.5)
    for k in range(-passos, passos + 1):
        d = round(d0 * 2) / 2 + 0.5 * k
        n = 0
        for x in do_desenho:
            i = bisect.bisect_left(alvos, x + d - 0.3)
            if i < len(alvos) and alvos[i] <= x + d + 0.3:
                n += 1
        chave = (n, -abs(d - d0), d)
        if chave > melhor:
            melhor = chave
    return melhor[2] if melhor[0] else d0


def deslocamentos_das_lajes(titulos, lajes, vertices=(), meias=()) -> dict[str, tuple[float, float]]:
    """D-1743 (Eng. Rodrigo, 10/12/2026 23h23 UTC, Cobertura da OBRA-2: «a armadura da laje ficou deslocada»): no
    desenho de armação de lajes do TQS o desenhista pode mover uma parte da planta (a ala direita da Cobertura da OBRA-2
    foi aproximada da esquerda, como na entrega 025/026), e os ferros dessa parte ficam fora das lajes do modelo.

    `titulos`: [[nome, x, y]] dos títulos das lajes no desenho (cm); `lajes`: [(nome, contorno em m)] do modelo;
    `vertices`: pontos do desenho (cm), as pontas das linhas e polilinhas, para refinar; `meias`: as meias larguras
    das vigas do pavimento (cm). Devolve {nome da laje: (dx, dy)}
    em cm, o que somar às coordenadas do desenho para cair no modelo, só para as lajes das partes movidas.

    Para cada laje com título: d = centro da caixa da laje − título. Os d se agrupam (até `TOL_GRUPO_CM`); a parte
    fixa é o grupo com mais lajes, e um grupo de duas ou mais lajes a mais de `MOVIDA_CM` dela é uma parte movida. O
    deslocamento dela é refinado em cada direção pelos vértices do desenho (`_refino`). A laje sem título ou
    fora dos grupos segue o grupo da laje mais próxima no modelo."""
    por_nome = {}
    for nome, x, y in titulos:
        por_nome.setdefault(str(nome).upper(), (float(x), float(y)))
    vertices_m = {nome.upper(): [(q[0] * 100.0, q[1] * 100.0) for q in cont] for nome, cont in lajes if cont}
    caixas = {nome: _caixa(v) for nome, v in vertices_m.items()}
    deltas = {}
    for nome, cx in caixas.items():
        if nome in por_nome:
            tx, ty = por_nome[nome]
            deltas[nome] = ((cx[0] + cx[2]) / 2 - tx, (cx[1] + cx[3]) / 2 - ty)
    grupos: list[list[str]] = []
    for nome in sorted(deltas):
        d = deltas[nome]
        for g in grupos:
            m = (_mediana([deltas[n][0] for n in g]), _mediana([deltas[n][1] for n in g]))
            if math.hypot(d[0] - m[0], d[1] - m[1]) <= TOL_GRUPO_CM:
                g.append(nome)
                break
        else:
            grupos.append([nome])
    grupos = [g for g in grupos if len(g) >= 2]
    if len(grupos) < 2:
        return {}
    grupos.sort(key=lambda g: (-len(g), g[0]))
    media = lambda g: (_mediana([deltas[n][0] for n in g]), _mediana([deltas[n][1] for n in g]))   # noqa: E731
    fixo = media(grupos[0])
    movidos = [g for g in grupos[1:] if math.hypot(media(g)[0] - fixo[0], media(g)[1] - fixo[1]) > MOVIDA_CM]
    if not movidos:
        return {}
    # cada laje vai ao grupo dela; as outras, ao da laje com grupo mais próxima no modelo
    grupo_de = {n: i for i, g in enumerate(grupos) for n in g}
    for nome, cx in caixas.items():
        if nome not in grupo_de:
            centro = ((cx[0] + cx[2]) / 2, (cx[1] + cx[3]) / 2)
            perto = min((n for n in grupo_de if n in caixas), key=lambda n: _distancia_caixa(centro, caixas[n]))
            grupo_de[nome] = grupo_de[perto]
    saida = {}
    for g in movidos:
        i = grupos.index(g)
        dx, dy = media(g)
        dx, dy = dx - fixo[0], dy - fixo[1]               # o centro do título não é o da caixa: o viés da parte fixa
        alvo = [q for n, k in grupo_de.items() if k == i for q in vertices_m.get(n, ())]
        dx = _refino(dx, [v[0] for v in vertices], [q[0] for q in alvo], meias)
        dy = _refino(dy, [v[1] for v in vertices], [q[1] for q in alvo], meias)
        for n, k in grupo_de.items():
            if k == i:
                saida[n] = (round(dx, 1), round(dy, 1))
    return saida


def ajustar_partes_movidas(dados: dict, lajes, meias=()) -> list[str]:
    """D-1743: leva os ferros das partes movidas do desenho do TQS (`deslocamentos_das_lajes`) às lajes do modelo.
    Cada ferro vai com o deslocamento da laje mais próxima do ponto dele (a laje do modelo levada ao desenho). Muda
    `dados` (o de `ler_planta`) e devolve os avisos."""
    avisos = []
    lajes = [(n, c) for n, c in lajes if c]
    for face, d in dados.items():
        titulos = d.get("titulos") or {}
        vertices = d.get("vertices") or {}
        for arquivo, tits in titulos.items():
            desl = deslocamentos_das_lajes(tits, lajes, vertices.get(arquivo, ()), meias)
            if not desl:
                continue
            d.setdefault("deslocamentos", {})[arquivo] = desl      # também para as vigotas do mesmo desenho
            caixas = {n.upper(): _caixa([(q[0] * 100.0, q[1] * 100.0) for q in c]) for n, c in lajes}
            no_desenho = {n: (cx[0] - desl.get(n, (0.0, 0.0))[0], cx[1] - desl.get(n, (0.0, 0.0))[1],
                              cx[2] - desl.get(n, (0.0, 0.0))[0], cx[3] - desl.get(n, (0.0, 0.0))[1])
                          for n, cx in caixas.items()}
            movidos = 0
            for f in d.get("ferros", []):
                if f.get("arquivo") != arquivo:
                    continue
                ponto = (f["x"], f["y"])
                if f.get("faixas"):
                    x1, y1, x2, y2 = f["faixas"][0]
                    ponto = ((x1 + x2) / 2, (y1 + y2) / 2)
                laje = min(no_desenho, key=lambda n: _distancia_caixa(ponto, no_desenho[n]))
                if laje not in desl:
                    continue
                dx, dy = desl[laje]
                f["x"], f["y"] = f["x"] + dx, f["y"] + dy
                f["faixas"] = [[a + dx, b + dy, c + dx, e + dy] for a, b, c, e in f.get("faixas") or []]
                movidos += 1
            if movidos:
                partes = sorted({v for v in desl.values()})
                avisos.append(f"{arquivo}: {movidos} posição(ões) de uma parte da planta movida no desenho do TQS "
                              f"levadas às lajes ({', '.join(f'{x:+g}/{y:+g} cm' for x, y in partes)}; D-1743)")
                d.setdefault("avisos", []).append(avisos[-1])
    return avisos
