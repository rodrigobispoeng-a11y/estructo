"""Os detalhes típicos do telhamento (AS.9b): a seção da telha, a costura lateral, a disposição das telhas na água ou na parede e as fixações que vão nos
cortes. A forma dos detalhes é a do manual «Desenho de Estruturas Metálicas» (SENAI, 1979), módulo 9; os parafusos e as medidas são dos catálogos atuais
(D-3587) e, desde a AS.2z6, dos manuais de instalação da Kingspan Isoeste (`modelo.fixacoes_fechamento`, D-4587). Sem Qt."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from estructo.aplicacoes import metalica_vistas as mv
from estructo.aplicacoes import sapata_desenho as sd
from estructo.aplicacoes.metalica_folha import (
    COTA_1,
    COTA_2,
    N_CHAPA,
    N_COTA,
    N_FURO,
    N_MARCA,
    N_OCULTA,
    N_PERFIL,
    N_QUADRO,
    SUBTITULO_MM,
    _escala,
    _Folha,
    _largura,
    _mm,
)
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import fixacoes_fechamento as fx
from estructo.modelo import pecas_detalhadas as pd
from estructo.modelo import produtos_fechamento as pr
from estructo.modelo.produtos_fechamento import POR_TELHA, nas_ondas

# mm: Eternit 02/2022, Ananda, Tuper e Isoeste; as outras não têm no catálogo
TOTAL = {"Isotelha trapezoidal 1000": 1085.0, "Trapezoidal 40/980": 1040.0, "Trapezoidal 25/1020": 1061.0, "Trapezoidal 35/1050": 1096.0, "Trapezoidal 100/952": 995.0, "Ondulada 17/995": 1092.0}
COSTURA = (fx.COSTURA.texto, fx.COSTURA.compr)
VEDACAO, DA_COSTURA = "COM ARRUELA E NEOPRENE", "01x A CADA 500 mm"
FIM_DO_PARAFUSO = 60.0       # mm, do parafuso de costura à ponta do arremate
JUNTO_DA_PONTA = 0.10                                         # m: a longarina da própria borda do vão
FITA = 0.08                  # a inclinação abaixo da qual o transpasse leva fita, nas telhas sem manual (Ananda)
DA_BORDA = 8.0               # mm, o menos que a costura fica da ponta da aba
ENCOSTA = 4.0                # mm: a mesa a menos disto da telha é apoio dela
PARALELA = 0.03              # desvio entre a mesa e a telha, por mm de mesa
ESCALAS_DA_DISPOSICAO = (10, 20, 25, 30, 40, 50, 75, 100)
DISPOSICAO_MM = (330.0, 170.0)              # no papel
LARGURA_DA_COSTURA = 115.0                  # mm no papel


# --- fixações -------------------------------------------------------------------------------------------------------
def na_terca(produto, variante) -> tuple[str, float] | None:
    """(o parafuso, o comprimento em mm) que prende a telha no apoio; None quando a fixação é própria do fabricante."""
    x = fx.no_apoio(produto, variante)
    return x and (x.texto, x.compr)


def por_telha(d) -> int:
    """Os parafusos de cada telha em cada apoio (AS.9t)."""
    return len(nas_ondas(max(1, round(d.p.produto.util / d.p.produto.passo)), d.macro.parametros.get("parafusos", POR_TELHA)))


def parafuso(f: _Folha, p, n, compr: float, d: float = 5.5) -> None:
    """O autoperfurante com a cabeça em p (mm) e a ponta para o lado contrário de `n`, com a arruela de vedação."""
    p, n = np.asarray(p, float), np.asarray(n, float) / np.linalg.norm(n)
    u = np.array([n[1], -n[0]])

    def q(a, b):
        return p + a * u + b * n
    f.anel(N_FURO, [q(*k) for k in ((-8, 0), (8, 0), (8, 2), (4.5, 2), (4.5, 7), (-4.5, 7), (-4.5, 2), (-8, 2))])
    f.anel(N_FURO, [q(*k) for k in ((-d / 2, 0), (d / 2, 0), (d / 2, 5 - compr), (0, -compr), (-d / 2, 5 - compr))])
    for k in range(1, int((compr - 6) / 4)):
        f.reta(N_FURO, q(-d / 2, -4.0 * k - 1), q(d / 2, -4.0 * k + 1))


def quebra(f: _Folha, a, b) -> tuple:
    """A linha de interrupção de a até b (mm da peça), que passa 2 mm de papel de cada lado. Devolve as pontas dela, em m da folha."""
    a, b = np.array(f.p(a)), np.array(f.p(b))
    d = (b - a) / max(float(np.linalg.norm(b - a)), 1e-9)
    n, m = np.array([-d[1], d[0]]), (a + b) / 2
    z = min(1.2 * f.mm, 0.25 * float(np.linalg.norm(b - a)) + 0.4 * f.mm)
    pontos = [a - 2.0 * f.mm * d, m - z * d, m - 0.4 * z * d + z * n, m + 0.4 * z * d - z * n, m + z * d, b + 2.0 * f.mm * d]
    f.prim(N_QUADRO, "Polilinha", [tuple(map(float, q)) for q in pontos])
    return tuple(map(float, pontos[0])), tuple(map(float, pontos[-1]))


def quebras(f: _Folha, ls, meia, mapa) -> list:
    """A interrupção onde a janela do corte parte as peças, de fora a fora de cada uma. Devolve as linhas, em m da folha. `mapa`: do corte para a folha, em mm."""
    (x0, x1), (y0, y1) = meia
    feitas = []
    for eixo, valor in ((0, x0), (0, x1), (1, y0), (1, y1)):
        das_pecas: dict[object, list[float]] = {}
        for x in ls:
            if not x.oculta:
                das_pecas.setdefault(x.corpo.dados if x.corpo.tipo == pd.CHAPA and isinstance(x.corpo.dados, str) else id(x.corpo), []).extend(q[1 - eixo] for q in (x.a, x.b) if abs(q[eixo] - valor) < 0.6)
        trechos: list[list[float]] = []
        for a, b in sorted((min(v), max(v)) for v in das_pecas.values() if v):
            if trechos and a - trechos[-1][1] < 25.0:
                trechos[-1][1] = max(trechos[-1][1], b)
            else:
                trechos.append([a, b])
        for a, b in trechos:
            if b - a > 5.0:                                  # numa chapa fina a linha da interrupção vira um borrão
                pontas = [mapa((valor, v) if eixo == 0 else (v, valor)) for v in (a, b)]
                feitas.append(quebra(f, *pontas))
    return feitas


def _encostada(ls, p, u, n) -> float | None:
    """O meio da mesa cortada que encosta na face de baixo da telha em `p`, medido ao longo de `u`. A mesa é paralela à telha: a da terça da cumeeira, que
    acompanha a outra água ou fica de nível, só a toca de quina."""
    achados = []
    for x in ls:
        if x.corpo.tipo == pd.PERFIL and not x.oculta:
            a, b = (np.array(q) - p for q in (x.a, x.b))
            s = sorted((float(a @ u), float(b @ u)))
            if max(abs(a @ n), abs(b @ n)) < ENCOSTA and s[1] - s[0] > 15.0 and abs((b - a) @ n) < PARALELA * (s[1] - s[0]) and s[0] < 60.0 and s[1] > -60.0:
                achados.append(s)
    return sum(max(achados, key=lambda s: s[1] - s[0])) / 2 if achados else None


def _fita(f: _Folha, a, u, n, larga: float, e: float = 1.5) -> None:
    """A fita de vedação cortada, da largura `larga` ao longo de `u` a partir de `a` (mm)."""
    a, u, n = (np.asarray(v, float) for v in (a, u, n))
    f.anel(N_OCULTA, [a, a + larga * u, a + larga * u + e * n, a + e * n])
    for k in range(1, int(larga / 2.5)):
        f.reta(N_OCULTA, a + 2.5 * k * u, a + 2.5 * k * u + e * n)


def _na_emenda(f: _Folha, oc: mv.Ocupado, d, c, na_folha, texto_da_telha: str) -> list:
    """AS.2z6: no transpasse das telhas, a costura na onda alta junto da ponta da telha de cima e a fita entre as duas."""
    (a, b, _lado), *_r = c.medidas
    a, b = na_folha(a), na_folha(b)
    u = (b - a) / np.linalg.norm(b - a)
    n = _para_cima_de(u)
    parafuso(f, a + 50.0 * u, n, COSTURA[1], 6.3)
    oc.reta(f.p(a + 50.0 * u + 7 * n), f.p(a + 50.0 * u - COSTURA[1] * n))
    _fita(f, a + 12.0 * u - 1.5 * n, u, n, 22.2)
    return [([COSTURA[0], f"{fx.costura_no_transpasse(d.p.produto):02d}x POR TELHA NA ONDA ALTA"], tuple(a + 50.0 * u + 5 * n)),
            ([fx.FITA_DO_TRANSPASSE, "EM TODA A LARGURA DAS TELHAS"], tuple(a + 22.0 * u))]


def _para_cima_de(u) -> np.ndarray:
    n = np.array([-u[1], u[0]])
    return n if n[1] > 1e-9 or abs(n[1]) <= 1e-9 and n[0] > 0 else -n


def _clipes(f: _Folha, oc: mv.Ocupado, d, c, na_folha, visivel) -> list:
    """AS.2z6: o Isofachada em cada apoio de um corte ao longo dele: o clipe escondido no encaixe e os dois parafusos; no RB, só os parafusos."""
    para, e, chamadas = np.cross(c.direita, c.cima), 1000 * d.p.variante.nucleo or 1000 * d.p.variante.e, []
    sem_clipe = fx.rb(d.p.produto)
    x = fx.do_painel(fx.NO_ENCAIXE_RB, d.p.variante) if sem_clipe else fx.NO_CLIPE
    for face in d.p.faces:
        t = np.array(face.t)
        if abs(t @ para) < 0.99:
            continue
        onde = float((c.centro - 1000 * face.no_espaco(0.0, 0.0, 0.0)) @ t) / 1000
        if not face.regiao.bounds[0] <= onde <= face.regiao.bounds[2]:
            continue
        for s in face.apoios:
            a, b, topo = (na_folha(1000 * face.no_espaco(onde, *q)) for q in ((s, 0.0), (s + 0.01, 0.0), (s, 0.1)))
            if not visivel(a):
                continue
            u, n = ((v - a) / np.linalg.norm(v - a) for v in (b, topo))
            fundo = (e - 14.0 if sem_clipe else 9.0)                                  # onde a cabeça encosta
            if not sem_clipe:
                m = fx.DO_CLIPE / 2
                q = [a + i * u + j * n for i, j in ((-m, 9.0), (m, 9.0), (m, e - 7.0), (-m, e - 7.0))]
                for p, r in zip(q, q[1:] + q[:1]):
                    f.reta(N_OCULTA, p, r, False)
                if not chamadas:
                    chamadas.append(([f"CLIPE PAINEL {_mm(e)} mm", "01x POR PAINEL EM CADA LONGARINA"], tuple(a + m * u + 0.55 * e * n)))
            for v in (-20.0, 20.0):
                parafuso(f, a + v * u + fundo * n, n, x.compr)
                oc.reta(f.p(a + v * u + (fundo + 7) * n), f.p(a + v * u + (fundo - x.compr) * n))
            if len(chamadas) < 2 - sem_clipe:
                chamadas.append(([x.texto, "02x POR PAINEL EM CADA LONGARINA"] if sem_clipe else [x.texto, "02x POR CLIPE"], tuple(a - 20.0 * u - (x.compr - fundo - 4.0) * n)))
    return chamadas


def fixar(f: _Folha, oc: mv.Ocupado, d, c, ls, na_folha, visivel, abas, texto_da_telha: str, apoio: str, barras_em) -> list:
    """Os parafusos da telha no apoio e os de costura dos arremates. Devolve as chamadas a escrever, [(textos, ponto em mm)]. `barras_em(face, s)`: os trechos (t, t)
    das barras de apoio em s."""
    chamadas = []
    if fx.do_isofachada(d.p.produto):
        return _clipes(f, oc, d, c, na_folha, visivel)
    tipo = na_terca(d.p.produto, d.p.variante)
    if tipo is None:
        return chamadas
    texto, compr = tipo
    para = np.cross(c.direita, c.cima)
    pela_crista = fx.onde(d.p.produto) == fx.ONDA_ALTA
    e = 1000 * (d.p.produto.alto(d.p.variante) if pela_crista else d.p.variante.nucleo or d.p.variante.e)
    postos = []
    for k, face in enumerate(d.p.faces):
        t = np.array(face.t)
        o = 1000 * face.no_espaco(0.0, 0.0, 0.0)
        if abs(t @ para) > 0.99:                             # ao longo da telha: um em cada apoio
            onde = float((c.centro - o) @ t) / 1000
            if not face.regiao.bounds[0] <= onde <= face.regiao.bounds[2]:
                continue
            for s in face.apoios:
                a, b, topo = (na_folha(1000 * face.no_espaco(onde, *q)) for q in ((s, 0.0), (s + 0.01, 0.0), (s, 0.1)))
                if visivel(a):
                    u, n = ((v - a) / np.linalg.norm(v - a) for v in (b, topo))
                    m = _encostada(ls, a, u, n)
                    if m is not None:
                        postos.append((a + m * u + e * n, n))
        elif k == c.face:                                    # de través: as ondas baixas que levam parafuso
            q = c.centro - o
            s = float(np.interp(0.0, *zip(*sorted((float((1000 * face.no_espaco(0.0, v, 0.0) - o - q) @ (face.no_espaco(0.0, v + 0.01, 0.0) - face.no_espaco(0.0, v, 0.0))), v)
                                                  for v in np.linspace(face.regiao.bounds[1], face.regiao.bounds[3], 200)))))
            trechos = barras_em(face, s)
            ondas = max(1, round(d.p.produto.util / d.p.produto.passo))
            passo = d.p.produto.util / ondas
            for chapa in d.p.chapas:
                ts = [v[0] for v in chapa.contorno]
                if chapa.face != k or not min(v[1] for v in chapa.contorno) < s < max(v[1] for v in chapa.contorno):
                    continue
                # a onda da junta com a telha vizinha só leva parafuso quando todas levam
                for i in (nas_ondas(ondas, por_telha(d)) if pela_crista else [*nas_ondas(ondas - 1, por_telha(d)), *([ondas - 1] if por_telha(d) == ondas else [])]):
                    x = chapa.t0 + (i + (0.0 if pela_crista else 1.0)) * passo
                    if min(ts) + 0.02 < x < (max(ts) if i < ondas - 1 else face.regiao.bounds[2]) - 0.02 and any(a + 0.02 < x < b - 0.02 for a, b in trechos):
                        a, topo = (na_folha(1000 * face.no_espaco(x, s, h)) for h in (0.0, 0.1))
                        n = (topo - a) / np.linalg.norm(topo - a)
                        if visivel(a) and all(np.linalg.norm(a + e * n - p) > 1.0 for p, _n in postos):      # no transpasse, um só
                            postos.append((a + e * n, n))
    for p, n in postos:
        parafuso(f, p, n, compr)
        oc.reta(f.p(p + 7 * n), f.p(p - compr * n))
    if postos:
        p, n = postos[0]
        chamadas.append(([texto, VEDACAO, f"{por_telha(d):02d}x POR TELHA EM CADA {apoio}"], tuple(p + 5 * n)))
    if c.titulo.startswith("EMENDA") and c.medidas and d.p.produto.passo and d.macro.tipo == cj.COBRIR:
        chamadas += _na_emenda(f, oc, d, c, na_folha, texto_da_telha)
    na_cumeeira = c.titulo == "CUMEEIRA"
    consumo = [f"{fx.costura_no_transpasse(d.p.produto):02d}x POR TELHA EM CADA ABA", f"SOBRE {fx.FITA_DO_TRANSPASSE}"] if na_cumeeira else [DA_COSTURA]
    return chamadas + _costurar(f, oc, ls, _abas_na_telha(d, c, na_folha, abas), texto_da_telha, consumo, na_cumeeira)


def _abas_na_telha(d, c, na_folha, abas) -> list:
    """[(ponta solta, dobra, para fora)] das abas deitadas na telha; a que ela encosta de topo não se costura."""
    normais = []
    for face in d.p.faces:
        s = sum(face.regiao.bounds[1::2]) / 2
        n = na_folha(c.centro + 100.0 * _unitario(face.no_espaco(0.0, s, 1.0) - face.no_espaco(0.0, s, 0.0))) - na_folha(c.centro)
        if np.linalg.norm(n) > 30.0:
            normais.append(_unitario(n))
    saida = []
    for a, b in abas:
        u = _unitario(b - a)
        if (n := next((n for n in normais if abs(u @ n) < 0.3), None)) is not None:
            v = np.array([-u[1], u[0]])
            saida.append((a, b, v if v @ n > 0 else -v))
    return saida


def _unitario(v) -> np.ndarray:
    return np.asarray(v, float) / np.linalg.norm(v)


def _costurar(f: _Folha, oc: mv.Ocupado, ls, abas, texto_da_telha: str, consumo=(DA_COSTURA,), com_fita: bool = False) -> list:
    """Um parafuso de costura em cada aba que toca a onda alta: a 60 mm da ponta solta ou no meio da crista mais perto dela."""
    postos = []
    das_telhas = [(np.array(x.a), np.array(x.b)) for x in ls if x.corpo.dados == texto_da_telha and not x.oculta]
    for solta, dobra, fora in abas:
        n = float(np.linalg.norm(dobra - solta))
        u = (dobra - solta) / n
        toques = sorted(t for p, q in das_telhas if (t := _toque((p - solta) @ u, (p - solta) @ fora, (q - solta) @ u, (q - solta) @ fora, n)))
        contatos: list[list[float]] = []
        for a, b in toques:
            if contatos and a - contatos[-1][1] < 1.0:
                contatos[-1][1] = max(contatos[-1][1], b)
            else:
                contatos.append([a, b])
        no_meio = [(a + b) / 2 for a, b in contatos if b - a > 6.0 and (a + b) / 2 >= DA_BORDA]
        if any(a + 8.0 <= FIM_DO_PARAFUSO <= b - 8.0 for a, b in contatos):
            postos.append((solta + FIM_DO_PARAFUSO * u, fora))
            if com_fita:
                _fita(f, solta + (FIM_DO_PARAFUSO - 48.0) * u - 1.7 * fora, u, fora, 22.2)
        elif no_meio:
            postos.append((solta + min(no_meio) * u, fora))
    for p, n in postos:
        parafuso(f, p, n, COSTURA[1], 6.3)
        oc.reta(f.p(p + 7 * n), f.p(p - COSTURA[1] * n))
    return [([COSTURA[0], *consumo], tuple(postos[0][0] + 5 * postos[0][1]))] if postos else []


def _toque(x0: float, y0: float, x1: float, y1: float, n: float) -> tuple[float, float] | None:
    """O trecho de 0 a n em que a linha fica a menos de `ENCOSTA` da aba."""
    if x0 > x1:
        x0, y0, x1, y1 = x1, y1, x0, y0
    a, b = max(x0, 0.0), min(x1, n)
    if x1 - x0 < 0.5:
        return None
    m = (y1 - y0) / (x1 - x0)
    if abs(m) > 1e-9:
        q = sorted(x0 + (v - y0) / m for v in (-ENCOSTA, ENCOSTA))
        a, b = max(a, q[0]), min(b, q[1])
    elif abs(y0) > ENCOSTA:
        return None
    return (a, b) if b - a > 0.5 else None


def crista(d, c, ls, partes, no_corte) -> list:
    """A onda alta que se vê atrás do plano num corte ao longo da telha, onde a vista não a mostra: [(corpo, a, b)] em mm do corte. A profundidade da
    janela pode parar antes dela ou no meio dela."""
    if not d.p.produto.passo:
        return []
    para, alto, saida = np.cross(c.direita, c.cima), d.p.produto.alto(d.p.variante), []
    corpo = next((x.corpo for x in ls if x.corpo.dados == caixa_alta(d)), None)
    if corpo is None:
        return []
    das_telhas = [(np.array(x.a), np.array(x.b)) for x in ls if x.corpo.dados == caixa_alta(d) and not x.oculta]
    for face in d.p.faces:
        t = np.array(face.t)
        onde = float((c.centro - 1000 * face.no_espaco(0.0, 0.0, 0.0)) @ t) / 1000
        if abs(t @ para) < 0.99:
            continue
        for chapa in d.p.chapas:
            for s0, s1 in _em_t(chapa, onde) if d.p.faces[chapa.face] is face else ():
                cotas = [s0, *(float(s) for s in face.s[1:-1] if s0 < s < s1), s1]
                q = [[no_corte(1000 * face.no_espaco(onde, s, h))[:2] for s in cotas] for h in (alto - d.p.produto.altura, alto)]
                for a, b in [*pairwise(q[1]), (q[0][0], q[1][0]), (q[0][-1], q[1][-1])]:
                    for meia in partes:
                        if (r := _aparada(a, b, meia)) is not None and not any(_coberta(r, x) for x in das_telhas):
                            saida.append((corpo, *r))
    return saida


def _em_t(chapa, t: float) -> list[tuple[float, float]]:
    """De que s a que s vai a chapa em t: dois trechos na que contorna uma janela."""
    from shapely.geometry import LineString, Polygon
    ts, ss = zip(*chapa.contorno)
    if not min(ts) < t < max(ts):
        return []
    nela = Polygon(chapa.contorno).intersection(LineString([(t, min(ss) - 1), (t, max(ss) + 1)]))
    return [(x.bounds[1], x.bounds[3]) for x in getattr(nela, "geoms", [nela]) if x.length > 1e-3]


def _aparada(a, b, meia) -> tuple | None:
    from shapely.geometry import LineString, box
    (x0, x1), (y0, y1) = meia
    nela = LineString([a, b]).intersection(box(x0, y0, x1, y1))
    return tuple(np.array(q) for q in nela.coords) if nela.geom_type == "LineString" and nela.length > 2.0 else None


def _coberta(r, x) -> bool:
    """A linha r já está desenhada pela x, por ao menos quatro quintos dela."""
    a, b = r
    n = float(np.linalg.norm(b - a))
    u = (b - a) / n
    v = np.array([-u[1], u[0]])
    if any(abs((q - a) @ v) > 1.5 for q in x):
        return False
    s0, s1 = sorted((q - a) @ u for q in x)
    return min(s1, n) - max(s0, 0.0) > 0.8 * n


def caixa_alta(d) -> str:
    """O nome do produto nas chamadas, sem trocar a unidade."""
    return re.sub(r"(?<=\d) M\b", " m", d.p.produto.nome.upper()) + f", {d.p.variante.nome}"


# --- a seção e a costura --------------------------------------------------------------------------------------------
def onda(produto, a: float, b: float) -> list[tuple[float, float]]:
    """A face de baixo da telha de través, em mm, entre a e b, com a crista em x = 0: a telha começa e acaba na onda alta."""
    p = 1000 * produto.util / max(1, round(produto.util / produto.passo))
    h, meia, r = 1000 * produto.altura, 500 * produto.crista, 1000 * produto.rampa

    def alto(x: float) -> float:
        x = abs((x + p / 2) % p - p / 2)
        if not produto.crista:
            return h * (1 + math.cos(2 * math.pi * x / p)) / 2
        return h if x <= meia else max(0.0, h * (1 - (x - meia) / r))
    if produto.crista:
        quinas = [k * p + s * v for k in range(math.floor(a / p) - 1, math.ceil(b / p) + 2) for s in (-1, 1) for v in (meia, meia + r)]
    else:
        quinas = [a + (b - a) * k / 200 for k in range(201)]
    return [(x, alto(x)) for x in sorted({a, b, *(q for q in quinas if a < q < b)})]


def largura_total(produto) -> float:
    return TOTAL.get(produto.nome, 0.0)


def secao(f: _Folha, d, x0: float, y: float, apoio: str) -> float:
    """A telha inteira de través, com as medidas e os parafusos na onda que o manual manda, em cima do apoio. Devolve a direita (m)."""
    produto, variante = d.p.produto, d.p.variante
    util, h = 1000 * produto.util, 1000 * produto.altura
    ondas = max(1, round(produto.util / produto.passo))
    p, e = util / ondas, 1000 * variante.nucleo
    alem = max(0.0, (largura_total(produto) - util) / 2) or p / 4
    f.sublinhado(f"SEÇÃO DA TELHA {caixa_alta(d)}", (x0, y), f"1:{f.escala}")
    f.em(x0 + (0.8 * p / f.escala + 10.0) * f.mm, y - 36.0 * f.mm - (h + e) / f.escala * f.mm)
    linha = onda(produto, -alem, util + alem)
    if e:                                                    # a de cima e a chapa plana de baixo, com o isolante no meio
        f.anel(N_CHAPA, [(-alem, 0.0), *((x, e + v) for x, v in linha), (util + alem, 0.0)])
    else:
        f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in linha])
        for k in (-1, 1):                                    # as vizinhas, tracejadas
            a, b = (util - alem, util + 0.8 * p) if k > 0 else (-0.8 * p, alem)
            for q, r in pairwise([(x, v + (1.5 * k)) for x, v in onda(produto, a, b)]):
                f.reta(N_OCULTA, q, r, False)
    f.reta(N_PERFIL, (-alem - 40, 0.0), (util + alem + 40, 0.0))
    f.reta(N_PERFIL, (-alem - 40, -3.0), (util + alem + 40, -3.0))
    texto, compr = na_terca(produto, variante)
    alto = h + e
    pela_crista = fx.onde(produto) == fx.ONDA_ALTA
    cabeca = alto if pela_crista else e
    vales = [(k + (0.0 if pela_crista else 0.5)) * p for k in nas_ondas(ondas, por_telha(d))]
    for x in vales:
        parafuso(f, (x, cabeca), (0.0, 1.0), compr)
    f.cadeia([p * k for k in range(ondas + 1)] if p > 90.0 else [0.0, p], lambda v: (v, alto), (0.0, 1.0), COTA_1)
    f.medida((0.0, alto), (util, alto), (0.0, 1.0), COTA_2, f"LARGURA ÚTIL {_mm(util)}")
    if largura_total(produto):
        f.medida((-alem, alto), (util + alem, alto), (0.0, 1.0), 2 * COTA_2 - COTA_1, f"LARGURA TOTAL {_mm(largura_total(produto))}")
    f.medida((-alem, 0.0), (-alem, alto), (-1.0, 0.0), 0.8 * p / f.escala / 2.0 + 2.0)
    direita = f.p((util + alem, 0.0))[0]
    fundo = f.p((0.0, min(0.0, cabeca - compr)))[1] - 6.0 * f.mm
    _nota(f, [f"{texto} {VEDACAO}", f"{por_telha(d):02d}x POR TELHA EM CADA {apoio}"], (vales[0], cabeca + 1.0 - compr), (f.p((vales[0], 0))[0] + 8.0 * f.mm, fundo), 1.0)
    _nota(f, [apoio], (util - 0.75 * p, -3.0), (f.p((util - 0.75 * p, 0))[0] + 8.0 * f.mm, fundo), 1.0)
    f.em(0.0, 0.0)
    return direita + 12.0 * f.mm


def costura(f: _Folha, d, x0: float, y: float) -> float:
    """O recobrimento lateral de duas telhas na onda alta, com o parafuso de costura. Devolve a direita (m)."""
    produto = d.p.produto
    p, h = 1000 * produto.util / max(1, round(produto.util / produto.passo)), 1000 * produto.altura
    alem = max(0.0, (largura_total(produto) - 1000 * produto.util) / 2) or p / 4
    k = f.escala / 2.0
    k = 2.0 if f.escala == 5 else k                          # 1:2,5: a chapa de cima se separa da de baixo
    m = 0.5 * p + 25.0
    f.sublinhado("RECOBRIMENTO LATERAL", (x0, y), "1:2,5")
    f.em(x0 + (m * k / f.escala + 6.0) * f.mm, y - 32.0 * f.mm - h * k / f.escala * f.mm, k)
    f.prim(N_CHAPA, "Polilinha", [f.p(q) for q in onda(produto, -m, alem)])
    f.prim(N_CHAPA, "Polilinha", [f.p((x, v + 1.5)) for x, v in onda(produto, -alem, m)])
    for x in (-m, m):
        quebra(f, (x, -6.0), (x, 8.0))
    parafuso(f, (0.0, h + 1.5), (0.0, 1.0), COSTURA[1], 6.3)
    larga = min(9.5, 500 * produto.crista - 5.0) if produto.crista else 9.5
    _fita(f, (-5.0 - larga, h), (1.0, 0.0), (0.0, 1.0), larga)
    if largura_total(produto):
        f.medida((-alem, h), (alem, h), (0.0, 1.0), COTA_2 + 1.0)
    fundo = f.p((0.0, 0.0))[1] - 8.0 * f.mm
    _nota(f, [COSTURA[0], VEDACAO, DA_COSTURA], (2.0, h - 12.0), (f.p((alem, 0))[0] + 2.0 * f.mm, fundo), 1.0)
    _nota(f, [fx.FITA_DA_COSTURA, "ENTRE AS TELHAS"], (-9.0, h), (f.p((-alem, 0))[0] - 1.0 * f.mm, fundo - 3.0 * f.mm), -1.0)
    direita = max(f.p((m, 0))[0], f.p((alem, 0))[0] + 2.0 * f.mm + _largura(VEDACAO, sd.TEXTO_MM) * f.mm)
    f.em(0.0, 0.0)
    return direita + 12.0 * f.mm


def _nota(f: _Folha, textos, alvo, onde, lado: float) -> None:
    """A chamada com o texto em `onde` (m da folha) e a seta no alvo (mm da peça)."""
    mv.chamada(f, textos, f.p(alvo), (onde[0] - lado * 2.4 * f.mm, onde[1]), lado)


# --- a disposição ---------------------------------------------------------------------------------------------------
@dataclass
class Disposicao:
    """O corte ao longo das telhas, do beiral à cumeeira ou do pé ao topo."""
    centro: np.ndarray                        # mm
    direita: np.ndarray
    meia: tuple
    faces: list                               # [(face, t, s0, s1)]


def disposicao(d) -> Disposicao | None:
    """O plano passa onde as telhas não têm vão, na primeira água e nas que ficam no mesmo corte."""
    from shapely.geometry import LineString

    def inteira(face, t) -> tuple | None:
        """De que s a que s vai a água em t, se nenhum vão a parte."""
        _t0, s0, _t1, s1 = face.regiao.bounds
        nela = face.regiao.intersection(LineString([(t, s0 - 1), (t, s1 + 1)]))
        return (nela.bounds[1], nela.bounds[3]) if nela.geom_type == "LineString" and nela.length > 0.1 else None
    if not d.p.faces or d.p.produto.em_placas or d.macro.tipo == cj.AREA:
        return None
    face = d.p.faces[0]
    t0, _s0, t1, _s1 = face.regiao.bounds
    ts = [t0 + u * (t1 - t0) for u in (0.37, 0.63, 0.2, 0.8, 0.1, 0.9, 0.5)]
    # fora dos vãos, se der: a chapa de cima de um portão não é a da parede
    t = next((v for v in ts if inteira(face, v) and not any(x0 - 0.05 < v < x1 + 0.05 for x0, x1, *_z in face.vaos)), ts[0])
    if inteira(face, t) is None:
        return None
    eixo = np.array(face.t)
    onde = float(face.no_espaco(t, 0.0, 0.0) @ eixo)
    faces = [(face, t, *inteira(face, t))]
    if d.macro.tipo == cj.COBRIR:
        for x in d.p.faces[1:]:
            if abs(np.dot(x.t, eixo)) > 0.999:
                v = (onde - float(x.no_espaco(0.0, 0.0, 0.0) @ eixo)) * float(np.sign(np.dot(x.t, eixo)))
                if x.regiao.bounds[0] < v < x.regiao.bounds[2] and (ate := inteira(x, v)):
                    faces.append((x, v, *ate))
    pontos = np.array([1000 * x.no_espaco(v, s, 0.0) for x, v, s0, s1 in faces for s in (*x.s[1:-1], s0, s1)])
    if d.macro.tipo == cj.COBRIR:
        direita = np.cross(eixo, mv.Z)
    else:
        direita = face.no_espaco(t, 0.0, 1.0) - face.no_espaco(t, 0.0, 0.0)
        direita[2] = 0.0
    if np.linalg.norm(direita) < 1e-6:
        return None
    direita = direita / np.linalg.norm(direita)
    xs, zs = pontos @ direita, pontos[:, 2]
    centro = np.array([1000 * onde * eixo[0], 1000 * onde * eixo[1], 0.0]) + (xs.min() + xs.max()) / 2 * direita + (zs.min() + zs.max()) / 2 * np.array(mv.Z)
    a, b = (xs.max() - xs.min()) / 2, (zs.max() - zs.min()) / 2
    meia = ((-a - 60.0, a + 60.0), (-b - 260.0, b + 120.0)) if d.macro.tipo == cj.COBRIR else ((-a - 230.0, a + 120.0), (-b - 20.0, b + 20.0))
    return Disposicao(centro, direita, meia, faces)


def desenhar_disposicao(f: _Folha, d, x: Disposicao, tudo, x0: float, y: float, inclinacao) -> float:
    """O corte, com os vãos entre apoios, os balanços, o comprimento de cada telha e o recobrimento. Devolve a direita (m)."""
    (a, b), (p, q) = x.meia
    escala = _escala(ESCALAS_DA_DISPOSICAO, (b - a, DISPOSICAO_MM[0]), (q - p, DISPOSICAO_MM[1]))
    titulo = "DISPOSIÇÃO " + ("DAS TELHAS" if d.p.produto.linha in pr.TELHAS else "DOS PAINÉIS")
    f.sublinhado(titulo, (x0, y), f"1:{escala}")
    desde = len(f.objetos)
    k, em_pe = f.escala / escala, d.macro.tipo != cj.COBRIR
    f.em(x0 + (20.0 if em_pe else 8.0) * f.mm - a * k / 1000, y - 30.0 * f.mm - q * k / 1000, k)
    Z = np.array(mv.Z, float)
    ls = mv.linhas(f, mv.na_caixa(tudo, *mv.caixa_da_janela(x.centro, x.direita, Z, x.meia, 0.0, 70.0)), x.centro, x.direita, Z, mv.janela(x.centro, x.direita, Z, x.meia, 0.0, 70.0))
    borda = [v for m in x.meia for v in m]
    mv.desenhar(f, [v for v in ls if (v.corpo.tipo == pd.CHAPA or v.corpo.tipo == pd.PERFIL and v.cortada) and not na_janela(v, borda)])

    def na_folha(v) -> np.ndarray:
        v = 1000 * np.asarray(v, float) - x.centro
        return np.array([v @ x.direita, v[2]])
    alto = d.p.produto.alto(d.p.variante)
    for face, t, s0, s1 in x.faces:
        if not _reta(face):                                  # a água dobrada ou curva se mede na planta
            continue
        o, topo = na_folha(face.no_espaco(t, s0, 0.0)), na_folha(face.no_espaco(t, s0, 0.1))
        n = (topo - o) / np.linalg.norm(topo - o)

        def em(s, h=alto, face=face, t=t):
            return na_folha(face.no_espaco(t, s, h))
        apoios = [s for s in face.apoios if s0 < s < s1]
        for s in apoios:
            f.prim(N_FURO, "Linha", [tuple(np.array(f.p(em(s, 0.0))) + v * f.mm * n) for v in (-2.0, 3.0)])
        _corrente(f, [em(s) for s in [s0, *apoios, s1]], n, COTA_1, _na_cumeeira(face), any(g is not face and math.dist(na_folha(g.no_espaco(v, a, 0.0)), o) < 700.0 for g, v, a, _b in x.faces))
        dela = sorted((c for c in d.p.chapas if d.p.faces[c.face] is face and c.t0 <= t < c.t0 + d.p.produto.util), key=lambda c: c.fiada)
        pontas = [(max(s0, min(v[1] for v in c.contorno)), min(s1, max(v[1] for v in c.contorno)), c) for c in dela]
        for i, (u, v, c) in enumerate(pontas):
            f.medida(tuple(em(u)), tuple(em(v)), tuple(n), COTA_2 + (COTA_2 - COTA_1) * (i % 2), d.marcas[c] + (f"  L={1000 * (v - u):.0f}" if fc.corte_da(c) != "Recortada" else ""))
        for (_u, v, _c), (w, _x, _d) in pairwise(pontas):
            a, b = np.array(em(w, 0.0)), np.array(em(v, 0.0))
            f.medida(tuple(a), tuple(b), tuple(-n), COTA_2, " ")
            _numero(f, (np.array(f.p(a)) + f.p(b)) / 2 - (COTA_2 + 1.7) * f.t * n, f"R={1000 * (v - w):.0f}", b - a)
        if not em_pe:
            entre = [(u + v) / 2 for u, v in pairwise([s0, *apoios, s1]) if v - u > 0.5] or [(s0 + s1) / 2]            # longe das terças
            m, r = np.array(f.p(em(min(entre, key=lambda v: abs(v - (s0 + s1) / 2)), 0.0))) - 6.0 * f.mm * n, em(s1) - em(s0)
            f.texto(N_MARCA, f"i = {inclinacao(face)}", tuple(m), altura_mm=SUBTITULO_MM, angulo=math.atan(r[1] / r[0]) if abs(r[0]) > 1e-6 else 0.0)
    direita = max(f.caixa(f.objetos[desde:])[2], x0 + _largura(titulo, SUBTITULO_MM) * f.mm)
    f.em(0.0, 0.0)
    return direita + 12.0 * f.mm


def _reta(face) -> bool:
    ds = [np.subtract(b, a) / math.dist(a, b) for a, b in pairwise(face.pontos)]
    return all(d @ ds[0] > 1 - 1e-6 for d in ds)


def _corrente(f: _Folha, pontos, n, afastamento: float, encontra: bool = False, na_calha: bool = False) -> None:
    """As cotas em fila ao longo da água. O número que não cabe sai para além da ponta ou, no meio, para fora da linha. Onde a água `encontra` a outra,
    ou quando a de baixo cai na mesma calha que ela (AS.9o), ele recua para dentro dela."""
    for i, (a, b) in enumerate(pairwise(pontos)):
        v = math.dist(a, b)
        if v < 0.05:
            continue
        texto = f"{v:.0f}"
        largo = _largura(texto, sd.TEXTO_MM) * f.mm
        cabe = v * f.k / 1000 > largo
        f.medida(tuple(a), tuple(b), tuple(n), afastamento, texto if cabe else " ")
        if not cabe:
            u = (np.array(b) - a) / v
            recuo = -1.0 if encontra and i == len(pontos) - 2 else 1.0 if na_calha and i == 0 else 0.0
            ponta = i in (0, len(pontos) - 2) and not recuo
            m = np.array(f.p(a if i == 0 else b)) + (-1 if i == 0 else 1) * (largo / 2 + 2.0 * f.mm) * u if ponta else (np.array(f.p(a)) + f.p(b)) / 2
            m = m + recuo * largo / 2 * u + n * (afastamento + (0.0 if ponta else 1.7)) * f.t
            _numero(f, m, texto, u)


def _numero(f: _Folha, m, texto: str, u) -> None:
    """O texto de uma cota ao longo de `u`, sem ficar de cabeça para baixo."""
    ang = math.atan2(u[1], u[0])
    f.texto(N_COTA, texto, tuple(m), angulo=ang + math.pi if ang <= -math.pi / 2 or ang > math.pi / 2 + 1e-6 else ang)


def na_janela(x, borda) -> bool:
    """A linha é o contorno da janela do corte, e não uma peça."""
    x0, x1, y0, y1 = borda
    return any(abs(x.a[0] - v) < 0.6 and abs(x.b[0] - v) < 0.6 for v in (x0, x1)) or any(abs(x.a[1] - v) < 0.6 and abs(x.b[1] - v) < 0.6 for v in (y0, y1))


def _na_cumeeira(face) -> bool:
    return any(b[0] == ar.CUMEEIRA for b in face.bordas)


# --- notas ----------------------------------------------------------------------------------------------------------
def tem_onda(d) -> bool:
    return na_terca(d.p.produto, d.p.variante) is not None and d.p.produto.passo > 0


def _sem_apoio(face, vao: int, lado: int) -> float:
    """m da ponta do painel, embaixo (-1) ou em cima (1) do vão, à longarina mais próxima do lado dele; sem nenhuma, à outra ponta da parede."""
    s, fim = face.vaos[vao][3 if lado > 0 else 2], face.regiao.bounds[3 if lado > 0 else 1]
    return min((abs(a - s) for a in face.no_vao[vao] if (a - s) * lado > -JUNTO_DA_PONTA), default=abs(fim - s))


def notas(d) -> list[str]:
    """As do desenho dos detalhes, com o que passa do usual para verificar."""
    saida = []
    cobre = d.macro.tipo == cj.COBRIR
    peca = "a telha" if d.p.produto.linha in pr.TELHAS else "o painel"
    if tem_onda(d):
        saida.append("PFS: parafuso autoperfurante. Tipos, quantidades e largura total típicos de catálogo; confirmar com o fabricante e com a sucção do vento do projeto.")
        saida.append("Parafusos da telha no apoio e os de costura na onda alta." if fx.onde(d.p.produto) == fx.ONDA_ALTA else
                     "Parafusos da telha no apoio na onda baixa; os de costura, na onda alta.")
        if d.macro.parametros.get("parafuso_tracao"):                                                                    # AS.9t
            saida.append(f"Parafusos da telha no apoio com resistência nominal à tração de {d.macro.parametros['parafuso_tracao']:.2f} kN ou mais.".replace(".", ",", 1))
    elif not fx.com_detalhe(d.p.produto, d.p.variante):
        saida.append("Fixação nos apoios, juntas e encaixes pelo fabricante; não está desenhada.")
    if cobre and not all(_reta(face) for face in d.p.faces):
        saida.append("Água curva ou dobrada: as distâncias entre as terças estão na planta de telhamento.")
    if cobre and not fx.fonte(d.p.produto) and any(face.inclinacao < FITA for face in d.p.faces) and any(c.fiada for c in d.p.chapas):
        saida.append(f"Inclinação abaixo de {100 * FITA:.0f} %: fita de vedação nos transpasses e nas costuras.")
    if cobre:
        maior = max((face.apoios[0] - face.regiao.bounds[1] for face in d.p.faces if face.apoios and "Beiral" in face.arremates), default=0.0)
        pode = fx.maior_balanco(d.p.produto)
        if 1000 * maior > pode + 1.0:
            saida.append(f"VERIFICAR: {peca} passa {1000 * maior:.0f} mm da última terça no beiral; {'o manual aceita' if fx.fonte(d.p.produto) else 'o usual é'} até {pode:.0f} mm.")
        if (menor := fx.menor_inclinacao(d.p.produto)) and any(face.inclinacao < menor - 1e-4 for face in d.p.faces):
            saida.append(f"VERIFICAR: o manual pede inclinação de {100 * menor:.0f} % ou mais.")
        if d.p.produto.passo and fx.fonte(d.p.produto) and any(c.fiada for c in d.p.chapas) and 1000 * d.valores["recobrimento"] < fx.DO_TRANSPASSE - 1.0:
            saida.append(f"VERIFICAR: o recobrimento na emenda é de {1000 * d.valores['recobrimento']:.0f} mm; o manual pede {fx.DO_TRANSPASSE:.0f} mm.")
    if fx.com_detalhe(d.p.produto, d.p.variante) and not cobre:
        for onde, v in (("no pé", max((x.apoios[0] - x.regiao.bounds[1] for x in d.p.faces if x.apoios), default=0.0)),
                        ("no topo", max((x.regiao.bounds[3] - x.apoios[-1] for x in d.p.faces if x.apoios), default=0.0)),
                        ("no peitoril", max((_sem_apoio(x, k, -1) for x in d.p.faces for k, v in enumerate(x.vaos) if k in x.no_vao and not v[4]), default=0.0)),
                        ("na verga", max((_sem_apoio(x, k, 1) for x in d.p.faces for k in x.no_vao), default=0.0))):
            if 1000 * v > fx.ALEM_DO_PAINEL + 1.0:
                saida.append(f"VERIFICAR: {onde} o painel passa {1000 * v:.0f} mm da longarina mais próxima; sem apoio na ponta, o manual aceita até {fx.ALEM_DO_PAINEL:.0f} mm.")
    curtas: dict[str, float] = {}
    for face in d.p.faces if tem_onda(d) else ():
        if face.apoios:
            _t0, s0, _t1, s1 = face.regiao.bounds
            pe, topo = ("no beiral", "na cumeeira" if _na_cumeeira(face) else "no alto") if cobre else ("no pé", "no topo")
            for onde, v in ((pe, face.apoios[0] - s0), (topo, s1 - face.apoios[-1])):
                if 1000 * v < FIM_DO_PARAFUSO - 1:
                    curtas[onde] = min(curtas.get(onde, math.inf), max(0.0, 1000 * v))
    for onde, v in curtas.items():
        saida.append(f"VERIFICAR: {onde} {peca} acaba a {v:.0f} mm do eixo do apoio e o parafuso fica sem borda; "
                     + ("prever uma terça de cada lado." if onde == "na cumeeira" else f"prever ao menos {FIM_DO_PARAFUSO:.0f} mm."))
    return saida
