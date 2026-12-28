"""A macro das chapas nas mesas da viga, com a chapa simples na alma, no 3D (MET.38b). Sem Qt.

A ligação é a da calculadora: `aco.ligacao_mesas` sugere as medidas e monta as peças num sistema próprio, com o eixo da viga em Z = 0 e o do pilar em X = 0.
Aqui se lê o encontro no modelo, monta-se a ligação com os perfis dele e leva-se o resultado ao lugar, como na macro do assento.
No pilar de tubo (MET.25u e MET.25w), que a calculadora não tem, as medidas saem com um H que o circunscreve. No redondo, a borda das chapas se recorta na curva dele.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np

from estructo.aco import ligacao_mef as mef
from estructo.aco import ligacao_mesas as ms
from estructo.aco import ligacao_tipos as lt
from estructo.aco import ligacoes as lig
from estructo.aco.fabricacao import PARAFUSOS
from estructo.aco.secoes import secao_i
from estructo.geometria import boca_de_lobo as bl
from estructo.geometria import chapa_na_curva as cc
from estructo.geometria import ligacoes_assento as la
from estructo.geometria import ligacoes_metalicas as gl
from estructo.geometria.ligacoes_metalicas import Feito, Vista, _conferir_furos, _Obra, _retangulo
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

VIGA, PILAR = la.VIGA, la.PILAR
COMO = {lm.PARAFUSADA: ms.PARAFUSADAS, lm.SOLDADA: ms.SOLDADAS}
DE_TUBO = "TR", "TC"
DE_CIMA, DE_BAIXO, DA_ALMA = "CM1", "CM2", "CA"
MESMO_LUGAR = 0.040                                         # m: o enrijecedor que a ligação do outro lado do pilar já pôs


def _pilar(nome: str, face: _Face | None = None) -> lt.Barra:
    """O pilar da calculadora: o do modelo ou, no tubo, o H de altura e largura iguais às dele, com a parede dele nas mesas e na alma."""
    barra, p = la._barra(PILAR, nome), pf.perfil(nome)  # noqa: SLF001
    h, b = (face.fundo, face.y1 - face.y0) if face else (p.h, p.h)
    return replace(barra, secao=secao_i(h / 1000, b / 1000, p.tw / 1000, p.tw / 1000)) if p.forma in DE_TUBO else barra


@dataclass(frozen=True)
class _Face:
    """A face do tubo retangular em que a viga chega, mm: de `y0` a `y1` na largura, a contar do eixo da viga, e `fundo` até a face de trás. `canto`: o raio de fora, que a chapa não cobre: a
    solda fica na parte plana, como na chapa de topo soldada."""
    y0: float
    y1: float
    fundo: float
    canto: float

    @classmethod
    def de(cls, e) -> _Face | None:
        if pf.perfil(e.w.nome).forma != "TR":
            return None
        (y0, y1), (x0, x1) = (gl._extensao(e.w, e, eixo) for eixo in (e.Y, e.X))  # noqa: SLF001
        return cls(y0, y1, x1 - x0, gl._raio_de_fora(pf.perfil(e.w.nome)))  # noqa: SLF001

    @property
    def cabe(self) -> float:
        """mm, a chapa mais larga, centrada na viga, na parte plana da face."""
        return 2 * (min(-self.y0, self.y1) - self.canto)

    def larguras(self, p: lt.Parametros) -> None:
        """A NBR 16239 pede a chapa de metade da face até a face inteira: a soldada estreita demais passa a mais larga que a mesa da viga, e a que sobra do tubo, a mais estreita."""
        m, cabe = p.mesas, 5.0 * math.floor(self.cabe / 5 + 1e-9)
        sup, inf = m.largura_sup, m.largura_inf
        meia = 5.0 * math.ceil((self.y1 - self.y0) / 10 - 1e-9)
        if m.como == ms.PARAFUSADAS:
            m.largura_sup, m.largura_inf = min(max(sup, meia), cabe), min(max(inf, meia), cabe)
        else:
            larga = max(inf, meia)
            estreita = larga if sup < meia and larga <= cabe else min(sup, cabe)
            m.largura_sup, m.largura_inf = estreita, larga if larga <= cabe else estreita

    def conferir(self, p: lt.Parametros, pilar: str) -> None:
        for largura in (p.mesas.largura_sup, p.mesas.largura_inf):
            if largura > self.cabe + 0.5:
                raise LigacaoInvalida(f"a chapa de {largura:.0f} mm de largura não cabe na parte plana da face de {self.y1 - self.y0:.0f} mm de {pilar}: há {max(self.cabe, 0.0):.0f} mm onde a viga chega. "
                                      "Estreite a chapa, centre a viga ou use um tubo maior")


def medidas(v: dict, viga: str, pilar: str, auto: dict | None = None, face: _Face | None = None) -> lt.Parametros:
    """Os `Parametros` da calculadora com o que o usuário pediu; em `auto`, o que ele deixou em aberto."""
    auto = {} if auto is None else auto
    parafusada = v["prender"] == lm.PARAFUSADA
    d = PARAFUSOS[v["diametro"]][0] if v["diametro"] != lm.AUTOMATICO else 22.2
    p = ms.sugerir(la._barra(VIGA, viga), _pilar(pilar, face), d, COMO[v["prender"]])  # noqa: SLF001
    if face:
        face.larguras(p)
    p.casos = {"Geometria": (0.0,) * 6}

    def pedido(chave: str, sugerido: float) -> float:
        auto[chave] = sugerido
        return sugerido if v[chave] is None else float(v[chave])
    p.t_tala = pedido("t_mesa", p.t_tala)
    for chave, campo in (("perna_mesa", "solda_mesa"), ("perna", "solda_alma")):
        setattr(p, campo, pedido(chave, round(math.sqrt(2) * getattr(p, campo), 1)) / math.sqrt(2))
    if not parafusada:
        p.mesas.solda = pedido("perna_viga", round(math.sqrt(2) * p.mesas.solda, 1)) / math.sqrt(2)
    p = ms.com_folga(p, pedido("folga", max(p.folga, gl._acima(ms.folga_minima(p)))))  # noqa: SLF001
    diametro = v["diametro"] if v["diametro"] != lm.AUTOMATICO else min(PARAFUSOS, key=lambda k: abs(PARAFUSOS[k][0] - p.furos.d))
    d, furo = PARAFUSOS[diametro][:2]
    auto["diametro"] = diametro
    comum = {"d": d, "classe": v["classe"], "folga": furo - d}
    if parafusada:
        xs, ys = (sorted({q[k] for q in p.furos_mesa.posicoes}) for k in (0, 1))
        vaos = la._filas(v, "na_mesa", "passos_mesa", xs)  # noqa: SLF001
        comeca, gabarito = pedido("borda_mesa", xs[0]), pedido("gabarito", ys[-1] - ys[0])
        p.furos_mesa = replace(p.furos_mesa, posicoes=[(comeca + sum(vaos[:k]), y) for k in range(len(vaos) + 1) for y in (-gabarito / 2, gabarito / 2)], **comum)
        auto.update(na_mesa=len(vaos) + 1, **({"passos_mesa": la._texto(vaos)} if vaos else {}))  # noqa: SLF001
        minima = float(math.ceil(gabarito + 2 * lig.borda_minima(d) - 1e-9))
        p.mesas.largura_sup, p.mesas.largura_inf = max(p.mesas.largura_sup, minima), max(p.mesas.largura_inf, minima)
    else:
        p.mesas.comprimento = pedido("comprimento", p.mesas.comprimento)
    p.mesas.largura_sup, p.mesas.largura_inf = pedido("largura_cima", p.mesas.largura_sup), pedido("largura_baixo", p.mesas.largura_inf)
    # a chapa da alma acompanha as linhas
    zs, x = sorted({z for _x, z in p.furos.posicoes}), p.furos.posicoes[0][0]
    na_altura, na_ponta = p.altura_chapa - (zs[-1] - zs[0]), p.largura_chapa - x
    vaos = la._filas(v, "linhas", "passos", zs)  # noqa: SLF001
    auto.update(linhas=len(vaos) + 1, **({"passos": la._texto(vaos)} if vaos else {}))  # noqa: SLF001
    x = pedido("borda", x)
    p.altura_chapa, p.largura_chapa, p.t_chapa = pedido("altura", sum(vaos) + na_altura), pedido("largura", x + na_ponta), pedido("espessura", p.t_chapa)
    p.furos = replace(p.furos, posicoes=[(x, sum(vaos[:k]) - sum(vaos) / 2) for k in range(len(vaos) + 1)], **comum)
    if v["enrijecer"] and pf.perfil(pilar).forma not in DE_TUBO:   # dentro do tubo não se solda
        p.enrijecedores = pedido("t_enrijecedor", p.enrijecedores)
    else:
        p.enrijecedores = 0.0
    p.chanfro = pedido("chanfro_enrijecedor", p.chanfro)
    return p


def montar(v: dict, viga: str, pilar: str, auto: dict | None = None, face: _Face | None = None) -> tuple[lt.Parametros, mef.Ligacao]:
    try:
        p = medidas(v, viga, pilar, auto, face)
        return p, lt.montar(p)
    except mef.LigacaoInvalida as erro:
        raise LigacaoInvalida(str(erro)) from None


def _conferir(obra: _Obra, e, viga: str, pilar: str) -> None:
    if pf.perfil(obra.de[viga][0].nome).forma != "I":
        raise LigacaoInvalida(f"{obra.nome(viga)} não é um perfil I ou H: as chapas nas mesas são ligação deles")
    if (forma := pf.perfil(obra.de[pilar][0].nome).forma) not in ("I", *DE_TUBO):
        raise LigacaoInvalida(f"{obra.nome(pilar)} não é um perfil I, H ou tubo: as chapas nas mesas da viga são ligação com eles")
    if not e.em_pe:
        raise LigacaoInvalida("as chapas nas mesas da viga vão num pilar: entre duas vigas, use a chapa simples ou as cantoneiras")
    if forma in DE_TUBO:
        if abs(float(e.w.R[:, 0] @ e.Z)) < 0.9999:
            raise LigacaoInvalida(f"{obra.nome(pilar)} está inclinado: as chapas das mesas só se soldam no tubo a prumo")
    elif forma == "I" and gl._extensao(e.w, e, e.X)[1] > 1.0:  # noqa: SLF001
        raise LigacaoInvalida(f"{obra.nome(viga)} chega à alma de {obra.nome(pilar)}: as chapas das mesas se soldam na mesa do pilar. Gire o pilar ou use outra ligação")
    if abs(la._graus(e.tan)) > 0:  # noqa: SLF001
        raise LigacaoInvalida(f"{obra.nome(viga)} chega inclinada: as chapas das mesas pedem viga de nível. Use a chapa de topo ou a viga soldada")


def _caber_no_pilar(obra: _Obra, e, p: lt.Parametros, pilar: str) -> None:
    """As chapas se soldam na mesa do pilar com o filete por cima e por baixo: ele tem de passar delas."""
    ate = p.viga.secao.h / 2 + (p.t_tala + math.sqrt(2) * p.solda_mesa) / 1000
    zs = [float((q.origem + s * q.R[:, 0] - e.o) @ e.Z) for q in obra.de[pilar] for s in (q.s0, q.s1)]
    for falta, onde, faz in ((ate - max(zs), "em cima", "suba"), (ate + min(zs), "embaixo", "desça")):
        if falta > 1e-6:
            raise LigacaoInvalida(f"{obra.nome(pilar)} acaba antes da chapa de {onde}: {faz} o pilar {math.ceil(1000 * falta)} mm ou use a chapa de topo ou a viga soldada")


def _ja_postos(obra: _Obra, f: Feito, lugar, g: mef.Ligacao) -> set[str]:
    """Os enrijecedores da montagem que a viga do outro lado do pilar já pôs à mesma altura."""
    minhas = set(obra.x.criadas.values())
    outras = [c for c in (*obra.e.chapas_metalicas, *f.chapas.values()) if c.id not in minhas and abs(c.normal[2]) > 0.99]
    centro = lambda c: np.mean([c.ponto(*q) for q in c.contorno], axis=0)  # noqa: E731
    postas = [centro(c) for c in outras]
    saem = set()
    for x in g.pecas:
        if x.nome.startswith("Enrijecedor"):
            aqui = lugar.ponto(x.poligonos[0].mean(0))
            if any(abs(c[2] - aqui[2]) < MESMO_LUGAR and math.dist(c[:2], aqui[:2]) < MESMO_LUGAR for c in postas):
                saem.add(x.nome)
    return saem


@dataclass(frozen=True)
class _Curva:
    """O tubo do pilar no plano das chapas, nos eixos da montagem, m."""
    centro: tuple[float, float]
    raio: float

    @classmethod
    def de(cls, e, lugar) -> _Curva | None:
        if pf.perfil(e.w.nome).forma != "TC":
            return None
        x, y, _z = lugar.de + lugar.E.T @ (e.w.origem - lugar.para)
        return cls((float(x), float(y)), pf.perfil(e.w.nome).h / 2000)

    def recortar(self, x: mef.Peca, face: float) -> mef.Peca:
        """A chapa com a borda que está na `face` do pilar levada à curva dele."""
        p = x.poligonos[0]
        ks = [k for k in range(len(p)) if abs(p[k, 0] - face) < 1e-6]
        k = next(k for k in ks if (k + 1) % len(p) in ks)
        a, b = p[k], p[(k + 1) % len(p)]
        try:
            xy = cc.borda(self.centro, self.raio, float(a[1]), float(b[1]))
        except bl.ForaDoTubo:
            largura, d = (f"{1000 * v:.0f}" for v in (np.ptp(p[:, 1]), 2 * self.raio))
            raise LigacaoInvalida(f"a chapa de {largura} mm de largura é mais larga que o tubo de {d} mm no lugar em que chega: ela passa ao lado dele. "
                                  "Estreite a chapa ou use um tubo maior") from None
        if abs(a[2] - b[2]) > 1e-6:                          # a da alma, em pé: a borda continua reta
            xy = xy[[0, -1]]
        nova = np.column_stack([xy, np.linspace(a[2], b[2], len(xy))])
        return replace(x, poligonos=[np.vstack([nova, np.roll(p, -(k + 2), axis=0)[:len(p) - 2]])])


def fazer(obra: _Obra, v: dict, f: Feito) -> None:
    viga, pilar = obra.x.pecas[:2]
    for k, e in enumerate(gl._encontros(obra, viga, pilar)):  # noqa: SLF001
        s, e = gl._numero(k), la._para_cima(e)  # noqa: SLF001
        _conferir(obra, e, viga, pilar)
        face = _Face.de(e)
        p, g = montar(v, e.q.nome, e.w.nome, f.auto, face)
        if face:
            face.conferir(p, obra.nome(pilar))
        _caber_no_pilar(obra, e, p, pilar)
        # D-4245: a chapa da alma fica de um lado só dela, e na viga espelhada a montagem é o reflexo
        refletida = sum(viga in getattr(obra.x, c) for c in lm.DO_ESPELHO) % 2 == 1
        lugar = la._Lugar(np.column_stack([e.X, (-1.0 if refletida else 1.0) * np.cross(e.Z, e.X), e.Z]), lt._face(p) * lt.X, e.o)  # noqa: SLF001
        chaves = {ms.CHAPA_DE[1]: DE_CIMA, ms.CHAPA_DE[-1]: DE_BAIXO, "Chapa simples": DA_ALMA}
        curva = _Curva.de(e, lugar)
        ja, enrijecedores = _ja_postos(obra, f, lugar, g), []
        for x in sorted(g.pecas, key=lambda x: x.nome not in chaves):          # os enrijecedores por último: a tela escolhe a primeira, que tem alças
            if x.barra or x.nome in ja:
                continue
            if x.nome not in chaves:
                enrijecedores.append(f"EN{len(enrijecedores) + 1}{s}")
            if curva:
                x = curva.recortar(x, lt._face(p))  # noqa: PLW2901, SLF001
            la._chapa(f, chaves[x.nome] + s if x.nome in chaves else enrijecedores[-1], x, lugar, v["aco"])  # noqa: SLF001
        la._parafusos(obra, f, g, lugar, v, s)  # noqa: SLF001
        _soldar(f, v, p, viga, pilar, enrijecedores, s)
        f.cortar(viga, *e.corte(p.folga), -e.X)
        if f.vista is None:
            _vista(f, p, e, v, curva, face)


def _soldar(f: Feito, v: dict, p: lt.Parametros, viga: str, pilar: str, enrijecedores: list[str], s: str) -> None:
    filete = lambda garganta: {"solda": ps.FILETE, "perna": round(math.sqrt(2) * garganta, 1)}  # noqa: E731
    f.soldar(f"S1{s}", pilar, [DE_CIMA + s, DE_BAIXO + s], filete(p.solda_mesa), lados=ps.DOIS_LADOS)
    f.soldar(f"S2{s}", pilar, [DA_ALMA + s], filete(p.solda_alma), lados=ps.DOIS_LADOS)
    if enrijecedores:
        f.soldar(f"SE{s}", pilar, enrijecedores, filete(p.solda_alma), lados=ps.CONTORNO)
    if v["prender"] == lm.SOLDADA:                          # a mais estreita que a mesa leva o cordão da ponta; a mais larga, só os da borda da mesa
        b = 1000 * p.viga.secao.b
        for j, (chave, largura) in enumerate(((DE_CIMA, p.mesas.largura_sup), (DE_BAIXO, p.mesas.largura_inf)), 3):
            f.soldar(f"S{j}{s}", viga, [chave + s], filete(p.mesas.solda), ps.OBRA, ps.CONTORNO if largura < b else ps.DOIS_LADOS)


def _vista(f: Feito, p: lt.Parametros, e, v: dict, curva: _Curva | None, face: _Face | None) -> None:
    """A chapa de cima, vista de cima, com a viga e o pilar."""
    larg, b, bp = p.mesas.largura_sup / 2, pf.perfil(e.q.nome).b / 2, pf.perfil(e.w.nome).b / 2
    comprimento = 1000 * ms._alem_dos_furos(p.furos_mesa) if v["prender"] == lm.PARAFUSADA else p.mesas.comprimento  # noqa: SLF001
    contorno = _retangulo(-larg, larg, 0.0, comprimento)
    if curva:
        no_tubo = lambda y0, y1: [(1000 * y, 1000 * x - 1000 * lt._face(p)) for x, y in cc.borda(curva.centro, curva.raio, y0, y1).tolist()]  # noqa: E731, SLF001
        contorno = [*no_tubo(-larg / 1000, larg / 1000), (larg, comprimento), (-larg, comprimento)]
    furos = [(y, x, p.furos_mesa.d + p.furos_mesa.folga) for x, y in p.furos_mesa.posicoes] if v["prender"] == lm.PARAFUSADA else []
    if furos:
        _conferir_furos(f, contorno, furos, p.furos_mesa.d)
    larga = max(larg, bp) + 20
    y0, raio = (1000 * curva.centro[1], 1000 * curva.raio) if curva else (0.0, 0.0)
    pilar = no_tubo((y0 - raio) / 1000, (y0 + raio) / 1000) if curva else _retangulo(face.y0, face.y1, -30.0, 0.0) if face else _retangulo(-larga, larga, -30.0, 0.0)
    f.vista = Vista(contorno, furos, [_retangulo(-b, b, p.folga, comprimento + 80), pilar], "Chapa da mesa de cima, vista de cima")
