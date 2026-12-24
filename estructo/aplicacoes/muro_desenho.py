"""P.6c4: documento de desenho do muro de arrimo em L, um por trecho da linha de lançamento, no arranjo da prancha do
MuroCalc (`murocalc/dxf.py`, `_secao`, `_fichas` e `_leque`, repositório da família, só leitura; REFERENCIA-MUROCALC
seção 1). O arranjo foi reescrito sobre o documento do editor, como em `sapata_desenho` e `alavanca_desenho`. Sem Qt.

Blocos: SEÇÃO TRANSVERSAL do trecho (contorno do concreto com hachura, barras pelo eixo com o raio de dobra, pontos das
barras corridas em corte, rótulos das posições em leque, cotas, níveis, linha do terreno e do aterro); fichas de
dobramento (um croqui por N, com as pernas cotadas); tabela de ferros e resumo de aço; notas.

Hipótese D-158 (um documento por trecho): a prancha do MuroCalc é uma folha por trecho (a seção e as fichas são as
mesmas em todos os trechos, só mudam a quantidade, os comprimentos das corridas e a tabela). Um documento por trecho
mantém a tabela e o resumo do documento iguais ao quantitativo do trecho e deixa o editor (P.6c5) abrir o trecho
escolhido; o consolidado do muro é a soma dos documentos. A alavanca é um documento só porque as peças dela são uma
peça só; aqui os trechos são independentes (pontas livres, D-158).

Coordenadas em m, as da seção do `muros.py`: x para o aterro, y para cima, origem na aresta inferior externa da base.
`t` = 2 mm de papel (a unidade do arranjo), 0,05 m em 1:25.

Cada N é um `Ferro` (D-153) na ficha, com a quantidade somada e o comprimento de corte declarado pela aplicação
(`Ferro.comprimento_cm`): o MuroCalc conta pelo eixo, cada reto para cima em cm (D-41), número que as medidas externas
da tabela (D-139) não reproduzem. A tabela e o resumo saem dos ferros, como em qualquer documento.

P.6c3a (D-270): o arranjo das armaduras vem do dimensionamento (P.6c8), não do muro do modelador; `documento`,
`documentos`, `novo` e `refazer` o recebem em `MuroDados.arranjo`, e `aplicacao["dados"]` o grava junto com o muro.
"""
from __future__ import annotations

from estructo.desenho.titulos import TITULO_DETALHE_MM
import copy
import math
from functools import wraps

from estructo.aplicacoes import muro as am
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.sapata_desenho import (N_BARRA, N_BARRA_CORTE, N_COTA, N_FERRO, N_FORMA, N_NOTAS, N_SECAO,
                                                N_TABELA, N_TITULO, TEXTO_MM, VAO, quebrar)
from estructo.desenho import documento as dd
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho import relacao_ferros as rf
from estructo.desenho.ferro_desenho import Ferro
from estructo.desenho.ferros import BITOLAS
from estructo.modelo import muros as mu
from estructo.modelo.elementos import DesenhoPlanta

N_HACHURA, N_TERRENO, N_NIVEL, N_REF_NIVEL = 230, 228, 229, 231
N_CHAMADA_SECAO = 232                       # chamada tracejada como no corte de vigas (o tipo de linha vem do nome)
ROT_DX_MM, ROT_BASE_MM, T_ROT_MM = 3.6, 0.9, 1.8    # viga_desenho ROT_CORTE_DX, ROT_CORTE_BASE e T_ROT_CORTE (mm)
COR_SOLO = "#808080"                        # a hachura de solo do aterro no DXF: cinza médio (16/11/2026)
NIVEIS = ((N_FORMA, "Forma"), (N_BARRA, "Barras na seção"), (N_FERRO, "Ferros"), (N_COTA, "Cotas e rótulos"),
          (N_TITULO, "Título"), (N_TABELA, "Tabela de ferros"), (N_NOTAS, "Notas"), (N_SECAO, "Forma no corte"),
          (N_BARRA_CORTE, "Barras cortadas"), (N_HACHURA, "Hachura do concreto"), (N_TERRENO, "Terreno e aterro"),
          (N_NIVEL, "Níveis"), (N_REF_NIVEL, "Referência dos níveis"),
          (N_CHAMADA_SECAO, "Indicação da cota da ponta (tracejada TQS)"))
ESCALAS_ACEITAS = (None, 20, 25, 30, 50)
ESTACA_TRAMO_MM = 24.0                      # tramo de estaca desenhado sob a base (mm de papel, MuroCalc ESTACA_SECAO_MM)
ESCALA_PADRAO = 25
ACOS = {"CA-50": "50A", "CA-60": "60A"}     # o CA-25 do MuroCalc não existe no ferro do Estructo (ferros.ACOS)
RESERVA_TERRENO = 32.0                      # t, quanto a linha do terreno e a do aterro passam da seção
COR_CONCRETO = "#808080"
FORMATO = "familia"                         # só a tabela e o resumo (D-149); as fichas desenham o eixo com o raio de dobra
LADO_ESQUERDO = ("fuste_livre", "fuste_livre_arranque", "base_inferior", "dente", "dist_fuste_livre",
                 "dist_base_inferior", "dist_dente")     # os demais rótulos vão para o lado do aterro


def escala_padrao(d: am.MuroDados) -> int:
    """Hipótese: a seção cabe em 1:25 até 5 m de altura total (H + dente), em 1:30 até 6 m e em 1:50 acima. O MuroCalc
    parte de 1:30 e sobe pela folha A1 (que o documento não tem; a prancha é a P.7)."""
    m = d.muro
    alto = float(m.altura) + (float(m.dente_altura) if m.dente else 0.0)
    return 25 if alto <= 5.0 + 1e-9 else (30 if alto <= 6.0 + 1e-9 else 50)


def niveis(d: am.MuroDados) -> dict:
    """Níveis da seção como o MuroCalc (`_nivel`): em cm relativos ao topo da base, que é o zero. Devolve
    {nome: (y da seção em m, texto)}: topo do fuste, topo da base e fundo da base (o fundo do dente, se houver)."""
    m = d.muro
    H, hb = float(m.altura), float(m.altura_base)
    fundo = -float(m.dente_altura) if m.dente else 0.0

    def txt(y):
        v = round((y - hb) * 100)
        return "0" if v == 0 else (f"+{v}" if v > 0 else str(v))
    return {"topo": (H, txt(H)), "topo_base": (hb, txt(hb)), "fundo": (fundo, txt(fundo))}


# ---------------------------------------------------------------- utilitários


def _aco(d: am.MuroDados) -> str:
    if d.aco not in ACOS:
        raise ValueError(f"o desenho do muro não tem o aço {d.aco}: use CA-50 ou CA-60")
    return ACOS[d.aco]


def dimensoes_ficha(p: am.PosicaoMuro) -> list[int]:
    """Cotas das pernas da ficha (cm), as do MuroCalc (`dimensoes_ficha`, D-42): cada perna é o comprimento entre as
    interseções dos eixos (os cantos do perfil), com o meio centímetro para cima, e a perna MAIOR absorve a diferença
    para a SOMA ser exatamente o C do rótulo (o armador confere somando). Barra corrida: uma cota só, o C."""
    if p.perfil is None:
        return [p.comprimento_cm]
    cru = [math.dist(a, b) * 100 for a, b in zip(p.perfil, p.perfil[1:])]
    saida = [int(math.floor(v + 0.5)) for v in cru]
    k = max(range(len(cru)), key=cru.__getitem__)
    saida[k] += p.comprimento_cm - sum(saida)
    return saida


def _pino_mm(p: am.PosicaoMuro) -> float | None:
    """Pino de dobramento da posição (mm): D = 2·r − Ø, com o raio do eixo r da posição (Tab. 9.1 e 9.2, no domínio)."""
    if not p.raios:
        return None
    return round(2000.0 * max(p.raios) - p.phi, 6)


def _ferro(d: am.MuroDados, grupo: list, pontos: list, **kw) -> Ferro:
    """O Ferro de um N: quantidade somada, aço do muro, C declarado (pelo eixo, regra do MuroCalc)."""
    p = grupo[0]
    estribo = p.forma == "estribo"
    if not any(abs(b - p.phi) < 1e-6 for b in BITOLAS[_aco(d)]):
        raise ValueError(f"Ø{am._bitola(p.phi)} não é bitola nominal do aço {d.aco} (NBR 7480): o desenho do muro "
                         "não a aceita")
    return Ferro(pontos=[tuple(q) for q in pontos], bitola=p.phi, aco=_aco(d), uso="estribo" if estribo else "longitudinal",
                 pino=_pino_mm(p), marca=int(p.N[1:]), quantidade=sum(q.quantidade for q in grupo),
                 tipo="estribo" if estribo else ("reto" if len(pontos) == 2 else "generico"),
                 comprimento_cm=p.comprimento_cm,
                 # o U em feixe sobre as estacas não tem espaçamento uniforme: a chamada vai sem o C/ (17/11/2026)
                 espacamento_chamada=None if kw.get("so_relacao") or "feixe" in p.descricao else float(p.espacamento),
                 **kw)


def _grupos(det: am.DetalheTrecho) -> list[list]:
    """Posições agrupadas por N (barras iguais levam o mesmo N, item 8.69 do MuroCalc), na ordem dos N."""
    por: dict[str, list] = {}
    for p in det.posicoes:
        por.setdefault(p.N, []).append(p)
    return [por[n] for n in sorted(por, key=lambda s: int(s[1:]))]


def _largura(f: sd._Folha, texto: str, altura_mm: float = TEXTO_MM) -> float:
    from estructo.desenho.fonte_romans import largura_do_texto
    return largura_do_texto(texto, altura_mm * f.mm)            # a Romans de verdade (16/11/2026)


def _prim_ferro(objetos: list, ferro: Ferro, nivel: int) -> None:
    """As retas e os arcos do eixo do ferro (`fdz.eixo_desenhado`) como primitivas do nível."""
    for pr in fdz.eixo_desenhado(ferro):
        objetos.append(dd.ObjetoDesenho(nivel=nivel, primitiva=pr))


def _ancora(p: am.PosicaoMuro) -> list[tuple[float, float]]:
    """Pontos da posição para a linha de chamada do leque. Barra de perfil: o meio do trecho reto mais longo (nas barras
    da base, a 5 cm da dobra, onde o U se destaca); corrida: até 3 pontos igualmente espaçados da seção (MuroCalc)."""
    if p.corrida:
        pts = sorted((tuple(q) for q in p.linhas), key=lambda q: (q[1], q[0]))
        if len(pts) <= 3:
            return pts
        if p.papel == "dist_dente":
            return [pts[round(k * (len(pts) - 1) / 2)] for k in range(3)]
        # fuste e base: os três pontos do meio da fileira (os mais perto da média), como o MuroCalc faz no aterro
        eixo = 1 if p.papel.startswith("dist_fuste") else 0
        meio = sum(q[eixo] for q in pts) / len(pts)
        return sorted(sorted(pts, key=lambda q: abs(q[eixo] - meio))[:3], key=lambda q: (q[1], q[0]))
    retas = [s for s in am.perfil(p.perfil, p.raios)["segmentos"] if s["tipo"] == "reta"]
    s = max(retas, key=lambda r: r["comprimento"])
    (x0, y0), (x1, y1) = s["p0"], s["p1"]
    if p.papel.startswith("base") and s["comprimento"] > 0.2:
        u = ((x1 - x0) / s["comprimento"], (y1 - y0) / s["comprimento"])
        return [(x0 + 0.05 * u[0], y0 + 0.05 * u[1])]
    return [((x0 + x1) / 2, (y0 + y1) / 2)]


# ---------------------------------------------------------------- seção transversal


def _terreno(f: sd._Folha, d: am.MuroDados) -> None:
    """Linha do aterro (no topo do fuste) e do terreno da frente (no topo da base), com os traços de solo por baixo.
    Hipótese: o muro não traz as cotas do terreno, então o desenho as põe nos extremos da forma (nota do desenho)."""
    m, t = d.muro, f.t
    H, hb, B, a, tt = (float(v) for v in (m.altura, m.altura_base, m.largura_base, m.ponta, m.espessura_topo))
    ext = RESERVA_TERRENO * t

    def linha(x0, x1, y):
        f.prim(N_TERRENO, "Linha", [(x0, y), (x1, y)])
        x = x0 + 0.8 * t
        while x <= x1 + 1e-9:                          # traços de solo a 45°, para baixo e para a esquerda
            f.prim(N_TERRENO, "Linha", [(x, y), (x - 0.8 * t, y - 0.8 * t)])
            x += 1.2 * t
    linha(a + tt, B + ext, H)
    linha(-0.4 * ext, 0.0, hb)
    f.texto(N_TERRENO, "ATERRO", (a + tt + 4.0 * t + _largura(f, "ATERRO") / 2, H + 1.0 * t))
    f.texto(N_TERRENO, "TERRENO", (-0.4 * ext + _largura(f, "TERRENO") / 2, hb + 1.0 * t))


def _cotas(f: sd._Folha, d: am.MuroDados, cobrimentos: bool = True) -> None:
    """Cotas da seção, em cm: à esquerda a base e a cortina encadeadas (−2,5 t), o cobrimento do solo (−5 t) e a altura
    total (−7,5 t); em cima a espessura do topo e o cobrimento da face livre; embaixo o dente, depois ponta, fuste e
    talão (menos quando o dente já os localiza, `_fuste_ja_cotado`) e, mais fora, a largura da base; à direita a altura do dente. `cobrimentos=False` (seção de forma, pedido de
    16/11/2026): sem as cotas dos cobrimentos e com a altura da base na frente do talão, à direita."""
    m, t = d.muro, f.t
    H, hb, B, a, tb, tt = (float(v) for v in (m.altura, m.altura_base, m.largura_base, m.ponta, m.espessura_base,
                                              m.espessura_topo))
    esq = (-1.0, 0.0)
    f.cota((0.0, 0.0), (0.0, hb), esq, 2.5 * t, hb)
    f.cota((a, hb), (a, H), esq, a + 2.5 * t, H - hb)
    if cobrimentos:
        f.cota((0.0, 0.0), (0.0, d.cobrimento_solo), esq, 5.0 * t, d.cobrimento_solo)
    f.cota((a, 0.0), (a, H), esq, a + (7.5 if cobrimentos else 5.0) * t, H)
    f.cota((a, H), (a + tt, H), (0.0, 1.0), 2.5 * t, tt)
    if cobrimentos:
        f.cota((a, H), (a + d.cobrimento_livre, H), (0.0, 1.0), 5.0 * t, d.cobrimento_livre)
    elif m.tipologia != "L-EXT":                    # sem talão (L-EXT), a altura da base fica só à esquerda
        f.cota((B, 0.0), (B, hb), (1.0, 0.0), 2.5 * t, hb)
    fundo = -float(m.dente_altura) if m.dente else 0.0
    baixo = (0.0, -1.0)
    if m.estacas is not None and not cobrimentos:
        # P.6c10: abaixo do tramo das estacas, primeiro a locação das duas linhas (borda, entre eixos, borda)
        fundo = min(fundo, -ESTACA_TRAMO_MM * f.mm)
        xf, xt = mu.linhas_de_estacas(m)
        for u, v in ((0.0, xf), (xf, xt), (xt, B)):
            f.cota((u, fundo), (v, fundo), baixo, 2.5 * t, v - u)
        f.cota((0.0, fundo), (B, fundo), baixo, 5.0 * t, B)          # as linhas de chamada saem do pé das estacas
        # pedido de 17/11/2026: ponta e talão cotados em cima da base, junto ao pé do fuste (sem a fileira de baixo)
        for u, v in ((0.0, a), (a + tb, B)):
            if v - u > mu.TOL_SECAO:
                f.cota((u, hb), (v, hb), (0.0, 1.0), 2.5 * t, v - u)
        return
    if m.dente:
        p0, w = float(m.dente_posicao), float(m.dente_largura)
        for u, v in ((0.0, p0), (p0, p0 + w), (p0 + w, B)):
            if v - u > mu.TOL_SECAO:
                f.cota((u, fundo), (v, fundo), baixo, 2.5 * t, v - u)
        f.cota((B, fundo), (B, 0.0), (1.0, 0.0), 2.5 * t, -fundo)
        fora = 5.0
    else:
        fora = 2.5
    if not (m.dente and _fuste_ja_cotado(m)):
        for u, v in ((0.0, a), (a, a + tb), (a + tb, B)):
            if v - u > mu.TOL_SECAO:
                f.cota((u, 0.0), (v, 0.0), baixo, -fundo + fora * t, v - u)
        fora += 2.5
    f.cota((0.0, 0.0), (B, 0.0), baixo, -fundo + fora * t, B)


def _fuste_ja_cotado(m) -> bool:
    """A fileira do dente e a espessura do topo já dão a posição e a largura do fuste na base: ele tem a mesma espessura no
    topo e no pé e uma das faces alinhada com o dente ou com a borda da base. Aí a fileira de ponta, fuste e talão repete medidas e
    não sai (Eng. Rodrigo, 24/12/2026: «elimine a segunda linha de cota»)."""
    a, tb = float(m.ponta), float(m.espessura_base)
    p0, B = float(m.dente_posicao), float(m.largura_base)
    marcas = (0.0, p0, p0 + float(m.dente_largura), B)
    return abs(tb - float(m.espessura_topo)) <= mu.TOL_SECAO and any(
        abs(x - y) <= mu.TOL_SECAO for x in (a, a + tb) for y in marcas)


def _nivel(f: sd._Folha, x: float, y: float, texto: str) -> None:
    f.objetos.append(dd.ObjetoDesenho(nivel=N_NIVEL, anotacao=DesenhoPlanta(
        tipo="Nível", estilo="vista", pontos=[(x, y)], texto=texto, altura_texto=TEXTO_MM)))


def _leque(f: sd._Folha, rotulo: str, centro: tuple, ancoras: list, raio: float, direita: bool) -> None:
    """Rótulo com as linhas de chamada em leque até as âncoras (MuroCalc `_leque`): a linha sai da borda da caixa do
    texto, no rumo da âncora, e termina na borda do ponto (raio `raio`)."""
    t = f.t
    x, y = centro
    w, h = _largura(f, rotulo), TEXTO_MM * f.mm
    cx = x + w / 2 if direita else x - w / 2
    f.texto(N_COTA, rotulo, (cx, y))
    hw, hh = w / 2 + 0.6 * t, h / 2 + 0.5 * t
    for q in ancoras:
        dx, dy = q[0] - cx, q[1] - y
        dist = math.hypot(dx, dy)
        if dist < 1e-9:
            continue
        ux, uy = dx / dist, dy / dist
        k = min(hw / abs(ux) if abs(ux) > 1e-9 else 1e18, hh / abs(uy) if abs(uy) > 1e-9 else 1e18)
        if k >= dist - raio:
            continue
        f.prim(N_COTA, "Linha", [(cx + ux * k, y + uy * k), (cx + ux * (dist - raio), y + uy * (dist - raio))])
        if raio == 0.0:
            f.prim(N_COTA, "Círculo", [q], raio=0.15 * t)


def empilhar_rotulos(itens: list[dict], minimo: float, piso: float) -> list[dict]:
    """P.6c5c (desafogar a zona da base): a altura `ylab` de cada rótulo de uma coluna, perto da média das âncoras
    (`y`), com pelo menos `minimo` entre vizinhos (2,5 alturas de texto; antes 2,0) e nenhum abaixo do `piso` (o fundo
    da seção: os rótulos da base não descem para a zona das cotas e das fichas). Descendo de cima com o afastamento; o
    que passar do piso sobe a coluna de baixo para cima. Devolve os itens de cima para baixo."""
    ordem = sorted(itens, key=lambda i: -i["y"])
    anterior = None
    for it in ordem:
        it["ylab"] = it["y"] if anterior is None else min(it["y"], anterior - minimo)
        anterior = it["ylab"]
    abaixo = None
    for it in reversed(ordem):
        it["ylab"] = max(it["ylab"], piso if abaixo is None else abaixo + minimo)
        abaixo = it["ylab"]
    return ordem


def _secao(f: sd._Folha, d: am.MuroDados, det: am.DetalheTrecho) -> None:
    """A seção transversal na origem: concreto, terreno, barras, pontos, rótulos, cotas e níveis."""
    m, t = d.muro, f.t
    H, hb, B, a, tt = (float(v) for v in (m.altura, m.altura_base, m.largura_base, m.ponta, m.espessura_topo))
    for nome, poligono in mu.poligonos_secao(m).items():
        f.prim(N_SECAO, "Polilinha", poligono, fechada=True)
        f.objetos.append(dd.ObjetoDesenho(nivel=N_HACHURA, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=[tuple(p) for p in poligono], padrao_hachura="Sólida", cor=COR_CONCRETO,
            opacidade=0.55)))
    _terreno(f, d)
    # barras de perfil pelo eixo com o raio de dobra e os pontos das corridas em corte
    for p in det.posicoes:
        with f.no_conjunto(p.N):
            if p.corrida:
                r = max(p.phi / 2000, 0.13 * t)
                for x, y in p.linhas:
                    f.prim(N_BARRA_CORTE, "Círculo", [(x, y)], raio=r)
            else:
                _prim_ferro(f.objetos, _ferro(d, [p], p.perfil), N_BARRA)
    # rótulos em leque, uma coluna de cada lado: ordenados por y, afastados de 2,5 alturas de texto e acima do piso (P.6c5c)
    colunas = {True: [], False: []}
    for p in det.posicoes:
        anc = _ancora(p)
        colunas[p.papel not in LADO_ESQUERDO].append(dict(
            y=sum(q[1] for q in anc) / len(anc), rotulo=p.rotulo, anc=anc, N=p.N,
            raio=max(p.phi / 2000, 0.13 * t) if p.corrida else 0.0))
    # piso: o pé do texto (meia altura abaixo do centro) no fundo da seção, mais um quarto de altura de folga
    piso = (-float(m.dente_altura) if m.dente else 0.0) + 0.75 * TEXTO_MM * f.mm
    for direita, itens in colunas.items():
        x = B + 6.0 * t if direita else -14.0 * t
        for it in empilhar_rotulos(itens, 2.5 * TEXTO_MM * f.mm, piso):
            with f.no_conjunto(it["N"]):
                _leque(f, it["rotulo"], (x, it["ylab"]), it["anc"], it["raio"], direita)
    # cota da distribuição da face livre "28x15 N8 C/15" (MuroCalc): n × s na vertical, à esquerda da face
    for p in det.posicoes:
        if p.papel == "dist_fuste_livre" and len(p.linhas) > 1:
            ys = sorted(q[1] for q in p.linhas)
            s_cm = int(round(p.espacamento * 100))
            xd = p.linhas[0][0]
            with f.no_conjunto(p.N):
                f.cota((xd, ys[0]), (xd, ys[-1]), (-1.0, 0.0), 3.0 * t, ys[-1] - ys[0])
            f.objetos[-1].anotacao.texto = f"{len(ys)}x{s_cm} {p.N} C/{s_cm}"
    _cotas(f, d)
    # níveis à direita das colunas de rótulos; o do topo cai sobre a linha do aterro
    x_n = B + RESERVA_TERRENO * t - 2.0 * t
    for nome, (y, texto) in niveis(d).items():
        _nivel(f, x_n, y, texto)


# ---------------------------------------------------------------- duas seções (regra do Eng. Rodrigo de 16/11/2026)
# À esquerda, a forma: geometria com as cotas, o aterro e o terreno e os níveis. À direita, a mesma seção só com os
# ferros: os de perfil dentro do gabarito e o croqui de cada um fora dele, no alinhamento de onde ele sai (os do fuste à
# esquerda, na mesma altura; os da base embaixo, no mesmo x); os corridos ao longo do muro sem linha de chamada, com a
# faixa de distribuição e a descrição «n N ø C/s C=CORR». Sem linhas de chamada em nenhum ferro.

def tramo_estaca(f: sd._Folha, d: am.MuroDados) -> float:
    """Altura (m) do tramo de estaca desenhado sob a base: 24 mm de papel (MuroCalc); 0 sem estacas."""
    return ESTACA_TRAMO_MM * f.mm if d.muro.estacas is not None else 0.0


def _estacas_secao(f: sd._Folha, d: am.MuroDados, nivel: int) -> None:
    """As duas estacas do binário sob a base (P.6c10, MuroCalc `_estaca_tramo`): duas geratrizes do fundo da base até o
    tramo desenhado e a quebra no pé; o comprimento real vai no texto (`texto_estaca`)."""
    e = d.muro.estacas
    if e is None:
        return
    R, comp = float(e.diametro) / 2, tramo_estaca(f, d)
    q = min(R / 3.0, 1.2 * f.mm)
    for xc in mu.linhas_de_estacas(d.muro):
        y1 = -comp
        f.prim(nivel, "Polilinha", [(xc - R, 0.0), (xc - R, y1), (xc - R / 3.0, y1 + q), (xc + R / 3.0, y1 - q),
                                    (xc + R, y1), (xc + R, 0.0)])


def texto_estaca(d: am.MuroDados) -> list[str]:
    """«ESTACA HÉLICE CONTÍNUA Ø30» e «L = 1200 cm» (Ø e comprimento em cm, como o MuroCalc)."""
    e = d.muro.estacas
    comp = f"{float(e.comprimento):g}".replace(".", ",")
    return [f"ESTACA {e.tipo.upper()} Ø{sd.texto_cm(float(e.diametro))}", f"L={comp}m"]   # pedido de 17/11/2026


def _secao_forma(f: sd._Folha, d: am.MuroDados) -> None:
    poligono = mu.contorno_secao(d.muro)
    f.prim(N_SECAO, "Polilinha", poligono, fechada=True)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_HACHURA, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=[tuple(p) for p in poligono], padrao_hachura="Sólida", cor=COR_CONCRETO,
        opacidade=0.55)))
    _terreno(f, d)
    _estacas_secao(f, d, N_SECAO)
    _cotas(f, d, cobrimentos=False)
    m, t = d.muro, f.t
    if m.estacas is not None:
        # a estaca leva linha de chamada (pedido de 17/11/2026, exceção à regra «sem linhas de chamada»): seta dentro
        # da estaca do tardoz, linha inclinada até o traço horizontal; o tipo e o Ø em cima do traço, o L embaixo
        comp = tramo_estaca(f, d)
        x_eixo = mu.linhas_de_estacas(m)[1]
        ponta_seta = (x_eixo, -0.35 * comp)
        ombro = (x_eixo + float(m.estacas.diametro) / 2 + 3.0 * t, -0.65 * comp)
        linhas = texto_estaca(d)
        w = max(_largura(f, x) for x in linhas) + 1.0 * t
        f.prim(N_COTA, "Linha", [ponta_seta, ombro])
        f.prim(N_COTA, "Linha", [ombro, (ombro[0] + w, ombro[1])])
        dx, dy = ombro[0] - ponta_seta[0], ombro[1] - ponta_seta[1]
        n = math.hypot(dx, dy)
        ux, uy = dx / n, dy / n
        c, lg = 0.9 * t, 0.3 * t                         # seta cheia: comprimento e meia largura
        base = (ponta_seta[0] + ux * c, ponta_seta[1] + uy * c)
        tri = [ponta_seta, (base[0] - uy * lg, base[1] + ux * lg), (base[0] + uy * lg, base[1] - ux * lg)]
        f.prim(N_COTA, "Polilinha", tri, fechada=True)
        f.objetos.append(dd.ObjetoDesenho(nivel=N_COTA, anotacao=DesenhoPlanta(
            tipo="Hachura", pontos=tri, padrao_hachura="Sólida")))
        x0 = ombro[0] + 0.5 * t
        f.texto(N_COTA, linhas[0], (x0, ombro[1] + 1.0 * t), alinhar="esquerda")
        f.texto(N_COTA, linhas[1], (x0, ombro[1] - 1.0 * t), alinhar="esquerda")
    H, hb, B, a, tb = (float(v) for v in (m.altura, m.altura_base, m.largura_base, m.ponta, m.espessura_base))
    _hachura_aterro(f, d)
    # marcas de nível (pedido de 16/11/2026): no aterro, por cima do talão, e no topo da base, no talão
    # o do topo da base na ponta do talão, com o texto já fora da hachura do aterro
    if m.tipologia == "L-EXT":
        x_base = 1.5 * t                                            # no L-EXT, sem talão: na ponta
    else:
        # pedido de 17/11/2026: o nível do topo da base fora da cota da altura da base (em B + 2,5 t), puxado por uma
        # linha pontilhada a partir da quina do talão
        x_base = B + 6.0 * t
        _pontilhada(f, N_REF_NIVEL, B, x_base + 3.5 * t + _largura(f, texto_nivel(d, hb)), hb)
    tt = float(m.espessura_topo)                                    # e a do aterro depois do rótulo «ATERRO»
    x_aterro = max(B + 4.0 * t, a + tt + 7.0 * t + _largura(f, "ATERRO"))
    for x, y in ((x_aterro, H), (x_base, hb)):
        _marca_nivel(f, x, y, texto_nivel(d, y))


def _hachura_aterro(f: sd._Folha, d: am.MuroDados) -> None:
    """Hachura de solo (EARTH a 45°, «Solo») no aterro (pedidos de 16/11/2026): uma faixa em C de largura `w` junto à
    face do aterro do fuste, sob a linha do aterro e sobre o talão, aberta para o lado do aterro; cinza médio no DXF
    (`COR_SOLO`), cinza claro no PDF (`saida_folha.COR_SOLO_PDF`)."""
    m = d.muro
    H, hb, B, a, tb, tt = (float(v) for v in (m.altura, m.altura_base, m.largura_base, m.ponta, m.espessura_base,
                                              m.espessura_topo))
    if m.tipologia == "L-EXT":
        # L-EXT (divisa), formato do Rodrigo (17/11/2026): faixa em Γ, descendo pela face do fuste (x = B) até o fundo
        # da base e com uma aba só, sob a linha do aterro, do comprimento da ponta
        w = 0.3 * min(a, H - hb)
        c = max(a, 3.0 * w)
        contorno = [(B, 0.0), (B + w, 0.0), (B + w, H - w), (B + c, H - w), (B + c, H), (B, H)]
    else:
        w = 0.3 * min(B - a - tb, H - hb)
        xi = a + max(tb, tt) + w
        contorno = [(a + tb, hb), (B, hb), (B, hb + w), (xi, hb + w), (xi, H - w), (B, H - w), (B, H), (a + tt, H)]
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TERRENO, anotacao=DesenhoPlanta(
        tipo="Hachura", pontos=contorno, padrao_hachura="Solo", cor=COR_SOLO)))


def texto_nivel(d: am.MuroDados, y: float) -> str:
    """O texto da marca de nível no y da seção (m, do fundo da base): a cota absoluta do edifício em m, com sinal e duas
    casas («+2,50»); sem a cota do edifício (muro avulso), a relativa ao topo da base em cm, como o MuroCalc."""
    if d.cota_topo is None:
        v = round((y - float(d.muro.altura_base)) * 100)
        return "0" if v == 0 else (f"+{v}" if v > 0 else str(v))
    v = float(d.cota_topo) - (float(d.muro.altura) - y)
    return f"{v:+.2f}".replace(".", ",").replace("-0,00", "+0,00")


PONTO_MM, PASSO_PONTO_MM = 0.3, 1.0         # a linha pontilhada desenhada traço a traço (mm de papel)


def _pontilhada(f: sd._Folha, nivel: int, x0: float, x1: float, y: float) -> None:
    """Linha horizontal pontilhada (pedido de 17/11/2026) em traços curtos de 0,3 mm a cada 1 mm de papel, desenhados um
    a um: o pontilhado sai igual na tela, no DXF e no PDF, sem depender da escala do tipo de linha do bloco da vista."""
    passo, traco = PASSO_PONTO_MM * f.mm, PONTO_MM * f.mm
    x = x0
    while x < x1 - 1e-9:
        f.prim(nivel, "Linha", [(x, y), (min(x + traco, x1), y)])
        x += passo


def _marca_nivel(f: sd._Folha, x: float, y: float, texto: str) -> None:
    """Triângulo com o vértice na superfície, o traço para a direita e a cota em cima do traço (no PDF também: são
    linhas e texto, não o ponto da anotação «Nível»)."""
    t = f.t
    lado = 1.2 * t
    f.prim(N_NIVEL, "Polilinha", [(x, y), (x - lado / 2, y + lado * 0.87), (x + lado / 2, y + lado * 0.87)],
           fechada=True)
    w = _largura(f, texto)
    y_tr = y + lado * 0.87
    f.prim(N_NIVEL, "Linha", [(x - lado / 2, y_tr), (x + lado / 2 + w + 1.0 * t, y_tr)])
    f.texto(N_NIVEL, texto, (x + lado / 2 + 0.5 * t + w / 2, y_tr + 0.9 * t))


def texto_corrido(p: am.PosicaoMuro, n: int | None = None, marcas: str | None = None) -> str:
    """«17 N6 ø 6,3 C/12,5 C=CORR»: as linhas da seção (ou n, quando a faixa junta camadas), a bitola, o espaçamento e
    o comprimento corrido. `marcas`: «N7/N8» quando a faixa junta camadas de N diferentes (pedido de 17/11/2026)."""
    s = sd.texto_cm(p.espacamento).replace(".", ",")
    return f"{len(p.linhas) if n is None else n} {marcas or p.N} ø {am._bitola(p.phi)} C/{s} C=CORR"


def _faixa_corrida(f: sd._Folha, d: am.MuroDados, p: am.PosicaoMuro, juntas: list | None = None,
                   extra: float = 0.0) -> None:
    """A faixa de distribuição dos corridos: a linha de cota pelos pontos, por fora da face, com a descrição.
    `juntas`: as camadas do mesmo N na base (de cima e de baixo), numa faixa só, por baixo (pedido do Rodrigo, 16/11)."""
    with f.no_conjunto(*dict.fromkeys(g.N for g in (juntas or [p]))):
        _faixa_corrida_(f, d, p, juntas, extra)


def _faixa_corrida_(f: sd._Folha, d: am.MuroDados, p: am.PosicaoMuro, juntas: list | None, extra: float) -> None:
    t = f.t
    grupo = juntas or [p]
    pts = [tuple(q) for g in grupo for q in g.linhas]
    n_total = len(pts)
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    m = d.muro
    a, tb = float(m.ponta), float(m.espessura_base)
    vertical = (max(ys) - min(ys)) >= (max(xs) - min(xs))
    if p.papel == "dist_dente" and m.dente and len(pts) > 1:
        _chamada_viga(f, d, pts, p)
        return
    if len(pts) == 1:
        x, y = pts[0]
        f.texto(N_COTA, texto_corrido(p), (x + 2.0 * t + _largura(f, texto_corrido(p)) / 2, y))
        return
    if vertical:
        x = sum(xs) / len(xs)
        dentro = x - a < tb / 2                      # face livre (esquerda) ou do aterro (direita)
        lado = (-1.0, 0.0) if dentro else (1.0, 0.0)
        borda = a if dentro else a + tb
        afast = abs(borda - x) + 2.5 * t
        p1, p2 = (x, min(ys)), (x, max(ys))
    else:
        y = min(ys) if juntas else sum(ys) / len(ys)
        hb = float(m.altura_base)
        embaixo = bool(juntas) or y < hb / 2
        lado = (0.0, -1.0) if embaixo else (0.0, 1.0)
        fundo = min(-float(m.dente_altura) if m.dente else 0.0, -tramo_estaca(f, d))   # P.6c10: abaixo das estacas
        borda = fundo if embaixo else hb
        afast = abs(borda - y) + 2.5 * t + extra       # `extra`: a segunda faixa da base (outro N) mais abaixo
        if embaixo and m.estacas is not None:
            afast += 1.5 * t                            # o texto da faixa livre da quebra no pé das estacas
        p1, p2 = (min(xs), y), (max(xs), y)
    marcas = list(dict.fromkeys(g.N for g in grupo))
    if len(marcas) > 1:
        # camadas de N diferentes (o comprimento muda com a aderência) na mesma faixa: «13 N7/N8», n por camada
        texto = texto_corrido(p, max(len(g.linhas) for g in grupo), "/".join(marcas))
    else:
        texto = texto_corrido(p, n_total)
    _linha_de_faixa(f, p1, p2, lado, afast, texto)


def _chamada_viga(f: sd._Folha, d: am.MuroDados, pts: list, p: am.PosicaoMuro) -> None:
    """Corridos do dente como a pele no corte de vigas (pedido do Eng. Rodrigo de 21/11/2026: «não represente como
    faixa, mas sim como viga»; viga_desenho.corte): as linhas tracejadas das barras da face direita convergindo num
    ponto 1,1 mm antes do texto, à direita do dente, e «3x2 ø 8» (uma palavra por texto), base 0,9 mm abaixo."""
    mm = f.mm
    m = d.muro
    xd = float(m.dente_posicao) + float(m.dente_largura)
    xr = xd + ROT_DX_MM * mm
    xm = sum(q[0] for q in pts) / len(pts)
    direita = sorted((q for q in pts if q[0] > xm), key=lambda q: q[1]) or sorted(pts, key=lambda q: q[1])
    ym = (direita[0][1] + direita[-1][1]) / 2.0
    for u, z in direita:
        f.prim(N_CHAMADA_SECAO, "Linha", [(u, z), (xr - 1.1 * mm, ym)])
    faces = 2 if len(direita) < len(pts) else 1
    n = len(pts) // faces
    palavras = ([f"{n}x2"] if faces == 2 and n * 2 == len(pts) else [str(len(pts))]) + [f"ø {am._bitola(p.phi)}"]
    x = xr
    for w in palavras:
        f.objetos.append(dd.ObjetoDesenho(nivel=N_COTA, anotacao=DesenhoPlanta(
            tipo="Texto", pontos=[(x, ym - ROT_BASE_MM * mm)], texto=w, altura_texto=T_ROT_MM, angulo=0.0,
            fonte="Romans")))
        x += T_ROT_MM * mm * (len(w) + 1)


def _linha_de_faixa(f: sd._Folha, p1, p2, lado, afast: float, texto: str) -> None:
    """A faixa de distribuição (pedido de 16/11/2026): a linha entre as pontas, as linhas de chamada das pontas e a seta
    aberta em cada ponta (`ferro_desenho.seta_aberta`, pedido do Eng. Rodrigo de 21/11/2026, no lugar dos dois círculos
    concêntricos do modelo DET-PILARES); o texto em cima da linha, legível."""
    from estructo.desenho.ferro_desenho import FAIXA_TQS_ALEM_MM, seta_aberta
    t, mm = f.t, f.mm
    if (p2[0] - p1[0], p2[1] - p1[1]) < (0.0, 0.0) or (abs(p2[0] - p1[0]) < 1e-9 and p2[1] < p1[1]):
        p1, p2 = p2, p1
    q1 = (p1[0] + lado[0] * afast, p1[1] + lado[1] * afast)
    q2 = (p2[0] + lado[0] * afast, p2[1] + lado[1] * afast)
    d = math.dist(q1, q2)
    u = ((q2[0] - q1[0]) / d, (q2[1] - q1[1]) / d)
    a = FAIXA_TQS_ALEM_MM * mm
    f.prim(N_COTA, "Linha", [q1, q2])
    folga = 1.0 * mm
    for p, q, sg in ((p1, q1, -1.0), (p2, q2, 1.0)):
        f.prim(N_COTA, "Linha", [(p[0] + lado[0] * folga, p[1] + lado[1] * folga),
                                 (q[0] + lado[0] * a, q[1] + lado[1] * a)])
        for r in seta_aberta(q, (u[0] * sg, u[1] * sg), mm):
            f.prim(N_COTA, "Linha", list(r))
    ang = math.atan2(u[1], u[0])
    n = (-u[1], u[0])                                  # «em cima» da linha, no sentido de leitura
    meio = ((q1[0] + q2[0]) / 2 + n[0] * 0.9 * t, (q1[1] + q2[1]) / 2 + n[1] * 0.9 * t)
    f.texto(N_COTA, texto, meio, angulo=ang)


def _secao_armacao(f: sd._Folha, d: am.MuroDados, det: am.DetalheTrecho) -> list:
    """A seção dos ferros na origem; devolve os objetos (para o arranjo levá-la à direita da forma)."""
    n0 = len(f.objetos)
    m, t = d.muro, f.t
    f.prim(N_SECAO, "Polilinha", mu.contorno_secao(m), fechada=True)
    _estacas_secao(f, d, N_SECAO)
    base: dict = {}                                  # corridos horizontais (base) por N: uma faixa só, por baixo
    for p in det.posicoes:
        with f.no_conjunto(p.N):                     # o ferro como conjunto (23/11/2026)
            if p.corrida:
                r = max(p.phi / 2000, 0.13 * t)
                for x, y in p.linhas:
                    f.prim(N_BARRA_CORTE, "Círculo", [(x, y)], raio=r)
                xs, ys = zip(*p.linhas)
                if len(p.linhas) > 1 and (max(xs) - min(xs)) > (max(ys) - min(ys)):
                    base.setdefault((p.phi, p.espacamento), []).append(p)   # mesma bitola e passo: uma faixa só
                else:
                    _faixa_corrida(f, d, p)
            elif p.papel == "dente":
                _prim_ferro(f.objetos, _ferro(d, [p], _retangulo_dente(p)), N_BARRA)
            else:
                _prim_ferro(f.objetos, _ferro(d, [p], p.perfil), N_BARRA)
    for k, grupo in enumerate(base.values()):
        _faixa_corrida(f, d, grupo[0], juntas=grupo, extra=3.0 * t * k)
    secao = f.caixa(f.objetos[n0:])
    secao = (secao[0], secao[1] - 2.0 * t, secao[2], secao[3])     # a faixa de baixo e o texto dela
    # croquis no alinhamento: os altos (fuste) em colunas à esquerda, na altura da barra; os largos (base) em linhas
    # embaixo, no x da barra
    x_col = secao[0] - 3.0 * t
    y_lin = secao[1] - 3.0 * t
    # os largos (base) de cima para baixo na mesma ordem da seção: a barra de cima (y médio
    # do perfil maior) primeiro (pedido de 16/11/2026)
    def _ordem(ig):
        i, g = ig
        xs_, ys_ = zip(*g[0].perfil)
        alto = (max(ys_) - min(ys_)) >= (max(xs_) - min(xs_))
        return (0, i) if alto else (1, -sum(ys_) / len(ys_))   # os altos na ordem dos N, como antes
    grupos = [g for _i, g in sorted(((i, g) for i, g in enumerate(_grupos(det)) if not g[0].corrida), key=_ordem)]
    for g in grupos:
        p = g[0]
        xs, ys = zip(*p.perfil)
        objs = _ficha(f, d, g)
        if p.papel == "dente":
            # junto do dente, alinhado com ele (pedido do Eng. Rodrigo, 23/11/2026: «o estribo fica posicionado próximo
            # ao desenho, alinhado»): à direita da chamada dos corridos do dente, o retângulo na altura do estribo
            sd._mover_croqui(objs, _x_croqui_dente(f, d, det), min(ys))
            continue
        cx = f.caixa(objs)
        fer = next(o.ferro for o in objs if o.ferro is not None)
        fx, fy = zip(*fer.pontos)
        if (max(ys) - min(ys)) >= (max(xs) - min(xs)):
            sd._mover_croqui(objs, x_col - cx[2], min(ys) - min(fy))
            x_col = f.caixa(objs)[0] - 4.5 * t           # a chamada do ferro, girada, fica fora da caixa do eixo
        else:
            # o estribo do bloco alinhado com o bloco pelo retângulo (sem a perna inclinada, pedido de 17/11/2026)
            ref = fer.pontos[2][0] if p.papel == "bloco_estribo" else min(fx)
            sd._mover_croqui(objs, min(xs) - ref, y_lin - cx[3])
            y_lin = f.caixa(objs)[1] - 4.5 * t
    return f.objetos[n0:]


def _corridos(f: sd._Folha, d: am.MuroDados, det: am.DetalheTrecho, x: float, y: float) -> float:
    """Os corridos na relação (ferro só da tabela, com o C de corte) e, no desenho, um traço curto com a descrição
    «N6 ø 6,3 C=CORR», um embaixo do outro a partir de (x, y); devolve o y de baixo."""
    t = f.t
    for g in _grupos(det):
        p = g[0]
        if not p.corrida:
            continue
        s = sd.texto_cm(p.espacamento).replace(".", ",")
        texto = f"{p.N} ø {am._bitola(p.phi)} C/{s} C=CORR"
        w = max(_largura(f, texto) + 4.0 * t, 20.0 * t)
        with f.no_conjunto(p.N):
            f.prim(N_FERRO, "Linha", [(x, y), (x + w, y)])
            f.texto(N_COTA, texto, (x + w / 2, y + 1.0 * t))
        y -= 4.0 * t
    return y


def _ferros_da_relacao(f: sd._Folha, d: am.MuroDados, det: am.DetalheTrecho, origem) -> None:
    """Os corridos entram na tabela como ferros só da relação (não se desenham): quantidade e C de corte do MuroCalc."""
    for g in _grupos(det):
        p = g[0]
        if p.corrida:
            fer = _ferro(d, g, [origem, (origem[0] + p.comprimento, origem[1])], so_relacao=True)
            with f.no_conjunto(p.N):
                f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=fer))


# ---------------------------------------------------------------- fichas


def _do_grupo(fn):
    """O que a função desenha é do conjunto do N do grupo (3º argumento, «N6»): o ferro como conjunto (pedido do
    Eng. Rodrigo de 23/11/2026: a barra, o croqui, os círculos e os textos saem juntos)."""
    @wraps(fn)
    def g(f, d, grupo, *a, **k):
        with f.no_conjunto(grupo[0].N):
            return fn(f, d, grupo, *a, **k)
    return g


@_do_grupo
def _ficha(f: sd._Folha, d: am.MuroDados, grupo: list) -> list:
    """O croqui do N com as pernas cotadas (D-42), na origem (canto de baixo à esquerda da caixa em 0,0); devolve os
    objetos criados, para o arranjo levá-los ao lugar."""
    t, p = f.t, grupo[0]
    n0 = len(f.objetos)
    if p.perfil is None:
        c = p.comprimento
        f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=_ferro(d, grupo, [(0.0, 0.0), (c, 0.0)])))
        f.texto(N_COTA, str(p.comprimento_cm), (c / 2, -1.2 * t))
        return f.objetos[n0:]
    xs, ys = zip(*p.perfil)
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    if p.papel == "bloco_estribo":
        return _ficha_estribo(f, d, grupo, x1 - x0, y1 - y0)
    if p.papel == "dente":
        return _ficha_estribo_viga(f, d, grupo, x1 - x0, y1 - y0)
    pts = [(x - x0, y - y0) for x, y in p.perfil]
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=_ferro(d, grupo, pts)))
    cx, cy = (x1 - x0) / 2, (y1 - y0) / 2
    pernas = list(zip(pts, pts[1:]))
    # a chamada do ferro fica do lado de fora da perna mais longa (`fdz.representacao`): a cota dessa perna vai por
    # dentro, para as duas não se cruzarem; as outras pernas, por fora
    comp = [math.dist(a, b) for a, b in pernas]
    empate = [k for k, c in enumerate(comp) if c >= max(comp) - p.phi / 1000 - 1e-12]
    com_chamada = min(empate, key=lambda k: abs(k - (len(pernas) - 1) / 2))
    for k, (dim, (a, b)) in enumerate(zip(dimensoes_ficha(p), pernas)):
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        texto = str(dim)
        fora = 1.0 if k != com_chamada else -1.0
        if abs(a[0] - b[0]) < 1e-9:                     # perna vertical: texto girado
            lado = (-1.0 if mx <= cx else 1.0) * fora
            f.texto(N_COTA, texto, (mx + lado * 1.2 * t, my), angulo=math.pi / 2)
        else:
            lado = (1.0 if my >= cy else -1.0) * fora
            f.texto(N_COTA, texto, (mx, my + lado * 1.2 * t))
    return f.objetos[n0:]


def _retangulo_dente(p: am.PosicaoMuro) -> list:
    """O estribo do dente na seção como o estribo no corte de vigas (`viga_desenho.corte`, pedido do Eng. Rodrigo de
    23/11/2026): o retângulo fechado com os cantos no raio de dobra, sem os ganchos; começa no meio do lado de cima."""
    xs, ys = zip(*p.perfil)
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    xm = (x0 + x1) / 2
    return [(xm, y1), (x0, y1), (x0, y0), (x1, y0), (x1, y1), (xm, y1)]


def _x_croqui_dente(f: sd._Folha, d: am.MuroDados, det: am.DetalheTrecho) -> float:
    """x do canto de baixo à esquerda do croqui do estribo do dente: depois do texto dos corridos do dente
    («3x2 ø 8», `_chamada_viga`) e da altura do croqui (texto girado à esquerda dele). Com a base passando do dente (dente
    sob o fuste), depois da ponta da base, com a chamada de baixo também fora dela, para não cair sobre os ferros."""
    m, mm = d.muro, f.mm
    x = float(m.dente_posicao) + float(m.dente_largura) + ROT_DX_MM * mm
    dist = next((q for q in det.posicoes if q.papel == "dist_dente"), None)
    if dist is not None and len(dist.linhas) > 1:
        n = len(dist.linhas) // 2
        primeira, ultima = f"{n}x2", f"ø {am._bitola(dist.phi)}"
        x += T_ROT_MM * mm * (len(primeira) + 1) + _largura(f, ultima, T_ROT_MM)   # como `_chamada_viga` os põe
    if float(m.dente_posicao) + float(m.dente_largura) < float(m.largura_base) - 1e-6:
        p = next(q for q in det.posicoes if q.papel == "dente")
        xs = [a for a, _b in p.perfil]
        chamada = f"{p.quantidade} N{p.N} ø {am._bitola(p.phi)} C/{sd.texto_cm(p.espacamento)}"
        sobra = (_largura(f, chamada) - (max(xs) - min(xs))) / 2 - 1.5 * f.t      # o que a chamada passa do croqui
        x = max(x, float(m.largura_base) + max(sobra, 0.0))
    return x + 2.0 * mm + 1.5 * f.t                  # 2 mm de folga e a altura do croqui, girada, à esquerda dele


@_do_grupo
def _ficha_estribo_viga(f: sd._Folha, d: am.MuroDados, grupo: list, W: float, H: float) -> list:
    """Croqui do estribo do dente idêntico ao do estribo padrão de vigas (pedido do Eng. Rodrigo, 23/11/2026;
    `viga_desenho._pontos_forma` e `forma_estribo`): o retângulo em verdadeira grandeza com o gancho em cima à esquerda
    (ponta curta para dentro e lado de cima repetido inclinado, do canto de cima à direita até passar do canto da
    esquerda), a altura girada à esquerda e a largura paralela ao lado inclinado, por cima dele; medidas externas em cm
    (eixo + Ø), como nas vigas. As medidas do gancho são as do croqui da viga em papel: wg = mín(W; 4 mm),
    g = mín(0,35·wg; 1,4 mm)."""
    t, p, mm = f.t, grupo[0], f.mm
    n0 = len(f.objetos)
    wg = min(W, 4.0 * mm)
    g = min(0.35 * wg, 1.4 * mm)
    pts = [(g, H), (0.0, H), (0.0, 0.0), (W, 0.0), (W, H), (0.065 * wg, H + 0.35 * wg), (-0.06 * wg, H + 0.2 * mm)]
    fe = _ferro(d, grupo, pts, esquematico=True)
    # chamada na horizontal embaixo do croqui, em duas linhas com a quebra depois do espaçamento (pedido de 23/11/2026)
    fe.chamada = [W / 2, -1.0 * t]
    fe.chamada_quebra_no_comprimento = True
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=fe))
    fi = p.phi / 1000.0
    ww, hh = str(int(math.floor((W + fi) * 100 + 0.5))), str(int(math.floor((H + fi) * 100 + 0.5)))
    f.texto(N_COTA, hh, (-1.0 * mm - 0.5 * t, H / 2), angulo=math.pi / 2)
    xa, ya, xb, yb = W, H, 0.065 * wg, H + 0.35 * wg
    ang = math.atan2(ya - yb, xa - xb)
    nx, ny = -math.sin(ang), math.cos(ang)
    f.texto(N_COTA, ww, ((xa + xb) / 2 + (0.6 * mm + 0.5 * t) * nx, (ya + yb) / 2 + (0.6 * mm + 0.5 * t) * ny),
            angulo=ang)
    return f.objetos[n0:]


@_do_grupo
def _ficha_estribo(f: sd._Folha, d: am.MuroDados, grupo: list, W: float, H: float) -> list:
    """Croqui do estribo fechado do bloco no formato do Eng. Rodrigo (17/11/2026 03h04 UTC), o mesmo do estribo do pilar
    (`pilar_detalhe.croqui_estribo`): o lado esquerdo desenhado como perna inclinada saindo do canto de baixo a 120°
    (menos, se a projeção passar de 4 mm de papel), a ponta voltando do vértice dela, e o lado curto fechando no canto de
    cima e descendo a ponta reta; cotas da largura em cima e da altura à direita, em cm pelo eixo."""
    t, p = f.t, grupo[0]
    n0 = len(f.objetos)
    g = (p.ancoragem or {}).get("ponta_reta") or am.perna_gancho_estribo(p.phi, "90")
    r = max(p.raios) if p.raios else p.phi / 1000.0
    reto = H - r
    th = 120.0
    proj = 4.0 * f.mm                                 # PROJ_MAX do pilar (0,4 cm de papel)
    if reto * abs(math.cos(math.radians(th))) > proj:
        th = math.degrees(math.acos(-proj / reto))
    a = math.radians(th)
    V = (H * math.cos(a), H * math.sin(a))
    tp = a - math.pi / 2
    ponta = (V[0] + (g + r) * math.cos(tp), V[1] + (g + r) * math.sin(tp))
    pts = [ponta, V, (0.0, 0.0), (W, 0.0), (W, H), (0.0, H), (0.0, H - g - r)]
    f.objetos.append(dd.ObjetoDesenho(nivel=N_FERRO, ferro=_ferro(d, grupo, pts, arcos=[[1, r], [5, r]])))
    f.texto(N_COTA, str(int(math.floor(W * 100 + 0.5))), (W / 2, H + 1.2 * t))         # entre os eixos, como as fichas
    f.texto(N_COTA, str(int(math.floor(H * 100 + 0.5))), (W + 1.2 * t, H / 2), angulo=math.pi / 2)
    return f.objetos[n0:]


# ---------------------------------------------------------------- notas e documento


def _direita_dos_ferros(f: sd._Folha) -> float:
    """A maior abscissa dos ferros da folha com as chamadas deles (largura da Romans), como o DXF os desenha."""
    from estructo.desenho import ferro_desenho as fdz
    from estructo.desenho.fonte_romans import largura_do_texto
    xs = []
    for o in f.objetos:
        if o.ferro is None or o.ferro.so_relacao:
            continue
        rep = fdz.representacao(o.ferro, f.escala, FORMATO)
        xs += [p[0] for pr in list(rep.eixo) + list(rep.faixa) for p in pr.pontos]
        for t in rep.textos:
            w = largura_do_texto(t.texto, t.altura_texto) * f.mm
            xs.append(t.pontos[0][0] + abs(math.cos(t.angulo)) * w / 2 + abs(math.sin(t.angulo)) * t.altura_texto * f.mm)
    return max(xs, default=-math.inf)


def notas(d: am.MuroDados, det: am.DetalheTrecho) -> list[str]:
    """Notas do desenho: materiais, cobrimentos, regras de comprimento e as hipóteses conservadoras do P.6c3."""
    br_ = am._br
    lin = [f"Concreto fck = {br_(d.fck, 0)} MPa. Aço {d.aco}. Medidas em cm.",
           f"Cobrimento de {br_(d.cobrimento_solo * 100)} cm nas faces em contato com o solo (base, dente e face do "
           f"aterro) e de {br_(d.cobrimento_livre * 100)} cm na face livre do fuste (NBR 6118:2023, 7.4.7).",
           "Comprimentos de corte pelo eixo da barra, cada reto para cima em cm, mais os arcos de dobra (MuroCalc, D-41); "
           "pinos de dobramento das Tabelas 9.1 e 9.2 da NBR 6118:2023.",
           "Hipótese conservadora, marcada na memória: sem esforços, As,calc/As,ef = 1 em toda ancoragem e emenda, e a "
           "tração da base presumida (ponta embaixo, talão em cima).",
           f"Trecho de {br_(det.comprimento, 2)} m com as pontas livres. Linhas do terreno e do aterro esquemáticas "
           "(aterro no topo do fuste, terreno da frente no topo da base).",
           "Distribuição em barras de 12 m, emendadas por traspasse (NBR 6118:2023, 9.5.2.2.1, α0t = 2,0)."]
    return lin + list(dict.fromkeys(det.avisos + det.pendencias))


def _montar(d: am.MuroDados, det: am.DetalheTrecho, trecho: int, escala_pedida, perdas: float) -> dd.DocumentoDesenho:
    escala = escala_pedida or escala_padrao(d)
    f = sd._Folha(escala)
    t, vao = f.t, VAO * f.t
    _aco(d)
    _secao_forma(f, d)
    forma = f.caixa()
    objs = _secao_armacao(f, d, det)
    cx = f.caixa(objs)
    sd._mover_croqui(objs, forma[2] + 2.0 * vao - cx[0], 0.0)
    armacao = f.caixa(objs)
    # a legenda dos corridos à direita do fuste da armação, na altura do meio para cima do fuste (pedido de
    # 17/11/2026): à direita de tudo o que fica acima da base (o fuste, as faixas dos N6 e os textos delas)
    hb, H = float(d.muro.altura_base), float(d.muro.altura)
    acima = [c for c in (f.caixa([o]) for o in objs) if c and c[1] > hb - 1e-6]
    x_fuste = max(c[2] for c in acima) if acima else armacao[2]
    _corridos(f, d, det, x_fuste + 3.0 * t, hb + 0.70 * (H - hb))
    bloco = f.caixa()
    # os títulos das seções em cima, centrados em cada seção, entre o desenho e o título do trecho (pedido de
    # 17/11/2026; antes ficavam embaixo)
    titulo_secao_y = bloco[3] + 2.0 * t
    f.texto(N_SECAO, "SEÇÃO TRANSVERSAL", ((forma[0] + forma[2]) / 2, titulo_secao_y), altura_mm=sd.TITULO_CORTE_MM)
    f.texto(N_SECAO, "SEÇÃO TRANSVERSAL - ARMAÇÃO", ((armacao[0] + armacao[2]) / 2, titulo_secao_y),
            altura_mm=sd.TITULO_CORTE_MM)
    # os ferros desenhados só para a relação (o estribo do dente ao lado dele, os corridos) antes da tabela: a tabela, o
    # resumo e as notas ficam à direita deles e das chamadas deles, pela largura da Romans (P.12d6f, 07/12/2026: no muro
    # de 3 m a chamada do estribo do dente entrava nas notas)
    _ferros_da_relacao(f, d, det, (bloco[0], bloco[1]))
    direita = max(bloco[2], _direita_dos_ferros(f))

    # tabela, resumo e notas à direita, com o topo na altura do topo da seção
    xt = direita + vao
    yt = bloco[3]
    tabela = rf.TabelaFerros(tipo="ferros", origem=(xt, yt), elemento=det.nome, perdas=perdas, formato=FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=tabela))
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome=det.nome, escala=escala,
                              niveis=[dd.NivelDesenho(n, nome) for n, nome in NIVEIS], objetos=f.objetos)
    cx = rf.caixa_do_objeto(tabela, doc, escala)
    resumo = rf.TabelaFerros(tipo="resumo", origem=(xt, cx[1] - 2.5 * t), elemento=det.nome, perdas=perdas,
                             formato=FORMATO)
    f.objetos.append(dd.ObjetoDesenho(nivel=N_TABELA, tabela=resumo))
    yn = rf.caixa_do_objeto(resumo, doc, escala)[1] - 2.0 * t
    for i, linha in enumerate(["NOTAS:"] + [l for n in notas(d, det) for l in quebrar(n)]):
        f.texto(N_NOTAS, linha, (xt, yn - i * 1.6 * t), alinhar="esquerda")

    # título em cima, à esquerda da seção
    y1 = f.caixa()[3]
    esquerda = bloco[0]
    y1 += 2.0 * t                                    # acima do texto das cotas de cima (Romans)
    # a escala embaixo do título do trecho (pedido de 16/11/2026)
    # subtítulo e escala sem o traço do título (Eng. Rodrigo, 27/11/2026: «não ficam em negrito»)
    f.texto(N_COTA, f"(ESCALA 1:{escala})", (esquerda, y1 + 1.5 * t), alinhar="esquerda")
    f.texto(N_COTA, f"{det.nome}  L = {sd.texto_cm(det.comprimento)} cm", (esquerda, y1 + 3.3 * t),
            alinhar="esquerda")
    f.texto(N_TITULO, f"MURO DE ARRIMO EM {d.muro.tipologia} H={sd.texto_cm(float(d.muro.altura))}",
            (esquerda, y1 + 5.1 * t + (TITULO_DETALHE_MM - TEXTO_MM) * f.mm), altura_mm=TITULO_DETALHE_MM,
            alinhar="esquerda")                     # título de 4 mm de todo detalhe (Eng. Rodrigo, 27/11/2026)
    doc.aplicacao = {"tipo": "muro", "dados": am.para_dict(d), "trecho": trecho, "escala": escala_pedida,
                     "perdas": perdas, "formato": "", "objetos": [o.id for o in doc.objetos]}
    return doc


def documento(d: am.MuroDados, trecho: int = 0, escala: int | None = None, perdas: float = 0.0) -> dd.DocumentoDesenho:
    """Documento "armadura_fundacao" do trecho `trecho` (0, 1...) da linha do muro, na escala 1:25 (ou a pedida; sem
    `escala`, `escala_padrao`). `perdas`: fração do resumo de aço (0 como na sapata; o campo continua no objeto)."""
    detalhes = am.detalhar_muro(d)
    if not (isinstance(trecho, int) and not isinstance(trecho, bool) and 0 <= trecho < len(detalhes)):
        raise ValueError(f"trecho deve ser de 0 a {len(detalhes) - 1}")
    if escala not in ESCALAS_ACEITAS:
        raise ValueError("escala do muro deve ser automática, 1:20, 1:25, 1:30 ou 1:50")
    if not (isinstance(perdas, (int, float)) and not isinstance(perdas, bool) and 0.0 <= perdas < 1.0):
        raise ValueError("perdas devem ser fração entre 0 e 1")
    return _montar(d, detalhes[trecho], trecho, escala, float(perdas))


def documentos(d: am.MuroDados, escala: int | None = None, perdas: float = 0.0) -> list[dd.DocumentoDesenho]:
    """Um documento por trecho da linha do muro."""
    return [documento(d, k, escala, perdas) for k in range(len(am.detalhar_muro(d)))]


def validar_aplicacao(app: dict) -> list[str]:
    """Erros dos dados gravados num documento de muro (como `sapata_desenho.validar_aplicacao`)."""
    if not isinstance(app, dict) or app.get("tipo") != "muro":
        return ["o desenho não é de muro"]
    erros = []
    n = 0
    try:
        n = len(am.detalhar_muro(am.de_dict(app.get("dados"))))
    except (ValueError, TypeError) as erro:
        erros.append(f"dados do muro: {erro}")
    k = app.get("trecho", 0)
    if not (isinstance(k, int) and not isinstance(k, bool) and 0 <= k < max(n, 1)):
        erros.append("trecho do muro fora da linha")
    if app.get("escala") not in ESCALAS_ACEITAS:
        erros.append("escala do muro deve ser automática, 1:20, 1:25, 1:30 ou 1:50")
    perdas = app.get("perdas", 0.0)
    if not (isinstance(perdas, (int, float)) and not isinstance(perdas, bool) and 0.0 <= perdas < 1.0):
        erros.append("perdas do muro devem ser fração entre 0 e 1")
    return erros


def novo(d: am.MuroDados, trecho: int = 0, escala: int | None = None, perdas: float = 0.0) -> dd.DocumentoDesenho:
    return documento(d, trecho, escala, perdas)


def refazer(doc: dd.DocumentoDesenho, d: am.MuroDados, trecho: int = 0, escala: int | None = None,
            perdas: float = 0.0):
    """Comando com desfazer (como `sapata_desenho.refazer`): troca os objetos que a aplicação gerou pelos do muro com os
    dados novos; o que foi desenhado à mão fica. Mudança feita à mão num objeto gerado se perde ao refazer (D-153)."""
    from estructo.desenho import comandos_documento as cd
    try:
        novo_doc = novo(d, trecho, escala, perdas)
    except ValueError as erro:
        raise cd.ComandoRecusado(str(erro)) from erro
    gerados = set(doc.aplicacao.get("objetos", [])) if doc.aplicacao.get("tipo") == "muro" else set()
    apagados = tuple(cd.EntradaDocumento(o.id, k, o) for k, o in enumerate(doc.objetos) if o.id in gerados)
    restam = len(doc.objetos) - len(apagados)
    criados = tuple(cd.EntradaDocumento(o.id, restam + i, o) for i, o in enumerate(novo_doc.objetos))
    numeros = {n.numero for n in doc.niveis}
    niveis_ = copy.deepcopy(doc.niveis) + [n for n in novo_doc.niveis if n.numero not in numeros]
    props = (("niveis", copy.deepcopy(doc.niveis), niveis_), ("escala", doc.escala, novo_doc.escala),
             ("aplicacao", copy.deepcopy(doc.aplicacao), novo_doc.aplicacao))
    return cd.DiferencaDocumento(f"Muro {d.muro.nome}", doc.id, criados=criados, apagados=apagados, propriedades=props)


# ------------------------------------------------------------------------------------------- reconciliação (P.6c5b)

def diferencas(doc: dd.DocumentoDesenho, d: am.MuroDados) -> list[str]:
    """P.6c5b: o que mudou entre os dados com que o detalhe foi desenhado (`aplicacao["dados"]`) e os de hoje (`d`,
    muro + arranjo do cálculo + materiais): "muro", "arranjo" e os campos de material que diferem. Comparação pelo
    dicionário gravado (o mesmo `para_dict` dos dois lados). Documento que não é de muro: ["documento"]."""
    app = doc.aplicacao if isinstance(doc.aplicacao, dict) else {}
    if app.get("tipo") != "muro" or not isinstance(app.get("dados"), dict):
        return ["documento"]
    import json
    # pela forma gravada (JSON: tupla vira lista), para o detalhe lido do arquivo do projeto comparar igual
    antes, agora = (json.loads(json.dumps(x)) for x in (app["dados"], am.para_dict(d)))
    return [c for c in ("muro", "arranjo", *am.CAMPOS_DADOS) if antes.get(c) != agora.get(c)]


def desatualizado(doc: dd.DocumentoDesenho, d: am.MuroDados) -> bool:
    """P.6c5b: o detalhe não corresponde mais ao muro ou ao cálculo de hoje (refazer com `refazer` o atualiza)."""
    return bool(diferencas(doc, d))


def documentos_do_muro(edificio, muro_id: str) -> list[dd.DocumentoDesenho]:
    """P.6c5: os detalhes do muro gravados no edifício (`Edificio.documentos`), na ordem dos trechos."""
    achados = [doc for doc in getattr(edificio, "documentos", ())
               if isinstance(doc.aplicacao, dict) and doc.aplicacao.get("tipo") == "muro"
               and isinstance(doc.aplicacao.get("dados"), dict)
               and (doc.aplicacao["dados"].get("muro") or {}).get("id") == muro_id]
    return sorted(achados, key=lambda doc: doc.aplicacao.get("trecho", 0))
