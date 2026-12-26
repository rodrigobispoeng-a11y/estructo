"""AS.6 (D-3660 a D-3662): o vão das peças do piso de grade e de chapa xadrez entre as vigas.

Cada faixa de 1 m trabalha num sentido só, simplesmente apoiada em cada vão: a continuidade da peça sobre as vigas do meio não alivia o vão, que
fica do lado da segurança. O balanço da ponta conta com o giro do vão vizinho. A resistência é a do começo do escoamento, W·fy/γa1 (NBR 8800:2024,
5.4.2), sem a reserva plástica. A chapa xadrez com nervuras embaixo segue em `aco.nervuras`. A força concentrada fica num quadrado de 20 cm e só as barras (ou a chapa) embaixo dele a levam."""
from __future__ import annotations

import math
import re
from functools import lru_cache

from estructo.aco import barras as ba
from estructo.aco import nervuras as nv
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.materiais import E, GAMA_A1, PESO_ESPECIFICO
from estructo.aco.materiais import aco as buscar_aco
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import macros_piso as mp
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo.perfis_metalicos import catalogo

PISO = "Peça de piso"
QUADRADO = 0.20                          # m, o lado da área da força concentrada


def secao_da_grade(grade: str) -> tuple[float, float]:
    """(I em m⁴, W em m³) por metro de largura, só com as barras portantes."""
    h, t, passo, _ligacao = (x / 1000.0 for x in ps.medidas_da_grade(grade))
    return t * h ** 3 / 12 / passo, t * h ** 2 / 6 / passo


def secao_da_chapa(t: float) -> tuple[float, float]:
    """(I em m⁴, W em m³) por metro de largura, com a espessura da base em m: o relevo não conta."""
    return t ** 3 / 12, t ** 2 / 6


def largura_que_ajuda(v: dict, livre: float = QUADRADO) -> float:
    """m embaixo da força concentrada, numa peça com `livre` m de largura ali: na grade, as portantes inteiras que cabem."""
    livre = min(livre, QUADRADO)
    if v["piso"] != cj.DE_GRADE:
        return livre
    passo = ps.medidas_da_grade(v["grade"])[2] / 1000.0
    return max(1, math.floor(livre / passo + 1e-6)) * passo


def largura_livre(fs, f, s: float) -> float:
    """m seguidos de peça, de lado, na posição `s` do vão da faixa `f`: a força concentrada não passa por cima de um recorte."""
    t0, t1 = f.t0, f.t1
    for x in sorted((x for x in fs if x.a - 1e-6 <= s <= x.b + 1e-6), key=lambda x: x.t0):
        if abs(x.t0 - t1) < 1e-5:
            t1 = x.t1
    for x in sorted((x for x in fs if x.a - 1e-6 <= s <= x.b + 1e-6), key=lambda x: -x.t1):
        if abs(x.t1 - t0) < 1e-5:
            t0 = x.t0
    return t1 - t0


def flecha_do_balanco(q: float, c: float, vao: float, ei: float) -> float:
    """m na ponta do balanço `c` com carga só nele e o vão ao lado simplesmente apoiado: q·c³(4L + 3c)/(24EI)."""
    return q * c ** 3 * (4 * vao + 3 * c) / (24 * ei)


def peso_do_piso(v: dict) -> float:
    """kN/m²."""
    t = mp.espessura(v)
    return (ps.ChapaMetalica(espessura=t, grade=v["grade"]) if v["piso"] == cj.DE_GRADE else ps.ChapaMetalica(espessura=t, xadrez=True)).cheio * t / 1000 * PESO_ESPECIFICO


def pior_com_nervuras(fs, nervuras, v: dict, gamas: dict, balanco: bool = False) -> float:
    """O maior aproveitamento dos vãos entre vigas com estas nervuras ou, com `balanco`, o das bordas além da última viga, em que elas não ajudam."""
    metros2 = sum(f.largura * (f.b - f.a) for f in fs)
    proprio = peso_do_piso(v) + sum((n.s1 - n.s0) * n.secao.area for n in nervuras) * PESO_ESPECIFICO / metros2
    return max((x.aproveitamento for x in da_peca(fs, v, v["permanente"], proprio, gamas, nervuras)[1] if x.combinacao.startswith("Balanço") == balanco), default=0.0)


@lru_cache(maxsize=4096)
def _casos(*a) -> tuple[Verificacao, ...]:
    return tuple(nv.casos(*a))


def da_peca(fs, v: dict, g: float, proprio: float, gamas: dict, nervuras=()) -> tuple[float, list[Verificacao]]:
    """(maior vão, verificações) de uma peça; `g`, a permanente além do peso próprio, em kN/m²; `nervuras`, as `NoPiso` embaixo dela."""
    aco, t = buscar_aco(v["aco"]), mp.espessura(v) / 1000.0
    i, w = secao_da_grade(v["grade"]) if v["piso"] == cj.DE_GRADE else secao_da_chapa(t)
    rd, ei = w * aco.fy * 1000 / GAMA_A1, E * 1000 * i
    fator, _borda = mp.fator_do_recorte(fs)
    fator = fator if math.isfinite(fator) else 1.0
    fixa, movel = fator * (gamas["gama_peso_proprio"] * proprio + gamas["gama_permanente"] * g), gamas["gama_variavel"]
    q, p = fator * v["variavel"], v["concentrada"]
    servico = fator * (proprio + g + v["variavel"])
    ajuda = lambda f, s: round(largura_que_ajuda(v, largura_livre(fs, f, s)), 6)
    com = mp.trechos(fs, list(nervuras)) if nervuras else []
    # o vão da faixa conta com a chapa sozinha só onde não há nervura de viga a viga
    vencidos = [(x.t0 - 1e-5, x.t1 + 1e-5, x.vao) for x, _n in com]
    vaos = {(round(b - a, 4), ajuda(f, (a + b) / 2)) for f in fs for a, b in f.vaos_livres
            if not any(t0 <= f.t0 and f.t1 <= t1 and abs(b - a - L) < 2e-4 for t0, t1, L in vencidos)}
    balancos = {(round(c, 4), round(L, 4), min(ajuda(f, f.a), ajuda(f, f.b))) for f in fs for c, L in f.balancos if c > 0.001}
    base = (ba.Passo("I por metro", i * 1e8, "cm⁴/m"), ba.Passo("W por metro", w * 1e6, "cm³/m"), ba.Passo("fy", aco.fy, "MPa"),
            *([ba.Passo("carga a mais pelo recorte", fator, "vez")] if fator > 1.001 else []))
    na_ponta = mp.fator_do_recorte(fs, na_ponta=True)[0] / fator if com and math.isfinite(_borda) and fator > 1.0 else 1.0
    carga = nv.Carga(round(fixa, 6), round(movel * q, 6), round(servico, 6), movel * p, round(max(na_ponta, 1.0), 6))
    casos = [y for x, n in com for y in _casos(x, n, t, aco, carga, gamas["flecha_viga"])]

    def flexao(md: float, x: float, comb: str, *passos) -> None:
        casos.append(Verificacao("Flexão do piso", md, rd, "kN·m/m", md / rd, comb, "Escoamento", x, "5.4.2", (*passos, *base)))

    def flecha(d: float, limite: float, x: float, comb: str) -> None:
        casos.append(Verificacao("Flecha do piso", 1000 * d, 1000 * limite, "mm", d / limite, comb, "", x, "Tabela B.1", base))
    if p and vaos:
        L, larg = max(vaos, key=lambda x: (fixa * x[0] ** 2 / 8 + movel * p * x[0] / 4 / x[1], x))
        flexao(fixa * L ** 2 / 8 + movel * p * L / 4 / larg, L / 2, "Concentrada", ba.Passo("vão", L, "m"), ba.Passo("largura que ajuda", 100 * larg, "cm"))
    for L, _larg in sorted(vaos)[-1:]:
        flexao((fixa + movel * q) * L ** 2 / 8, L / 2, "Distribuída", ba.Passo("vão", L, "m"))
        flecha(5 * servico * L ** 4 / 384 / ei, L / gamas["flecha_viga"], L / 2, "Distribuída")
    for c, L, larg in balancos:
        flexao((fixa + movel * q) * c ** 2 / 2, 0.0, "Balanço, distribuída", ba.Passo("balanço", c, "m"))
        if p:
            flexao(fixa * c ** 2 / 2 + movel * p * c / larg, 0.0, "Balanço, concentrada", ba.Passo("balanço", c, "m"), ba.Passo("largura que ajuda", 100 * larg, "cm"))
        flecha(flecha_do_balanco(servico, c, L, ei), 2 * c / gamas["flecha_viga"], c, "Balanço, distribuída")
    return max((*(L for L, _larg in vaos), *(x.vao for x, _n in com)), default=0.0), casos


def nervuras_de(c, chave: str, chapa, chapas: dict, barras: dict, aco_de) -> list:
    """As nervuras que a peça `chave` tem no modelo de agora, nos eixos dela; `aco_de(perfil)`, o aço dos critérios."""
    import numpy as np
    O, d, w = np.array(chapa.origem), np.array(chapa.u), np.array(chapa.v)
    local, saida = lambda p: (float((np.array(p) - O) @ d), float((np.array(p) - O) @ w)), []
    da_peca_ = re.compile(re.escape(chave) + r"N\d+")
    for k, i in {**c.criadas, **c.barras}.items():
        if not da_peca_.fullmatch(k):
            continue
        if i in chapas:
            q = chapas[i]
            xs, ys = zip(*q.contorno)
            (s0, t), (s1, _t) = local(q.ponto(min(xs), 0.0)), local(q.ponto(max(xs), 0.0))
            saida.append(mp.NoPiso(t, min(s0, s1), max(s0, s1), nv.Nervura(max(ys) - min(ys), q.espessura / 1000)))
        elif i in barras and barras[i].perfil in catalogo():
            p, (s0, t), (s1, _t) = catalogo()[barras[i].perfil], local(barras[i].inicio), local(barras[i].fim)
            n = nv.Nervura(p.h / 1000, p.tw / 1000, p.nome, aco_de(p.nome))
            saida.append(mp.NoPiso(t - (n.largura - n.t) / 2, min(s0, s1), max(s0, s1), n))
    return saida


def aco_de_partida(_perfil: str):
    """O das cantoneiras enquanto o projeto não muda o critério."""
    from estructo.criterios import POR_CHAVE
    return buscar_aco(POR_CHAVE["metalicas_perfil_u_l"].padrao)


def verificar(edificio, criterios: dict, aco_de=aco_de_partida) -> list:
    """Um `PerfilVerificado` por macro: a peça mais solicitada. A que não tem dois apoios fica com o motivo."""
    from estructo.aco.escadas import _piores
    from estructo.aco.verificacao_edificio import PerfilVerificado
    from estructo.cargas import pisos_metalicos as pc
    macros = pc.pisos(edificio)
    if not macros:
        return []
    from estructo.unidades import formatar_numero
    chapas, vigas, saida = {c.id: c for c in edificio.chapas_metalicas}, mp.vigas(edificio), []
    barras = {b.id: b for b in edificio.barras_metalicas}
    for c in macros:
        v = cj.conferir(cj.PISO, c.parametros)
        fixa, _q = pc.por_area(c, chapas, barras)
        melhor, soltas, bordas = None, [], []
        for chave, chapa, _forma, fs in pc.pecas(c, chapas, vigas, edificio):
            fator, borda = mp.fator_do_recorte(fs)
            if not math.isfinite(fator):
                soltas.append((chave, chapa))
                continue
            if borda > mp.RECORTE:
                bordas.append((borda, chave))
            vao, casos = da_peca(fs, v, v["permanente"], fixa - v["permanente"], criterios, nervuras_de(c, chave, chapa, chapas, barras, aco_de))
            pior = max((x.aproveitamento for x in casos), default=0.0)
            if melhor is None or pior > melhor[0] + 1e-9:
                melhor = (pior, chave, chapa, vao, casos)
        aco = v["aco"]
        if melhor is not None:
            _pior, chave, chapa, vao, casos = melhor
            avisos = (f"{c.nome}: borda sem apoio de até {formatar_numero(max(bordas)[0], 2)} m em {', '.join(k for _b, k in bordas)}; ponha uma viga ou uma barra ali",) \
                if bordas else ()
            saida.append(PerfilVerificado(chapa.id, f"{c.nome}-{chave}", PISO, chapa.descricao, aco, vao, (0.0, 0.0), 0.0, (), verificacoes=_piores(casos), avisos=avisos))
        for chave, chapa in soltas:
            saida.append(PerfilVerificado(chapa.id, f"{c.nome}-{chave}", PISO, chapa.descricao, aco, 0.0, (0.0, 0.0), 0.0, (),
                                          motivo="a peça não assenta em duas vigas no mesmo nível"))
    return saida
