"""VI.11l2 (D-3944): no Modelo VI as lajes se dimensionam com os esforços do pórtico espacial, como o TQS.

Oráculos: os momentos característicos (Mk) das faixas FAP/FAN do Tipo no EST-OP-LAJES-C50, processado do zero no TQS V26.8
(`tools/obra_padrao_lajes_c50_tqs.py`), iguais aos do .WOD dos superelementos do pórtico (FOR0005MSEE2p0N); e a estática de
uma laje sem vigas, à mão."""
from __future__ import annotations

import math
import pickle

import numpy as np
import pytest

from estructo.analitico import combinacoes as cm
from estructo.lajes import do_portico as ldp
from estructo.lajes import processamento as pl
from estructo.modelo import Criterio
from tools import obra_padrao_puncao_tqs as lisa
from tools.obra_padrao_lajes_c50_tqs import projeto_lajes_c50

TF = 9.80665
GAMA = 1.4


def _resolver(proj):
    from estructo.aplicacoes import pilares_do_modelo as pm
    ed = proj.edificios[0]
    ldp.guardar(proj, ed, pm.portico_resolvido(proj, ed, "teste"))
    return proj, ed


def _pavimento(ed, nome):
    return next(p for p in ed.pavimentos if p.nome == nome)


def _grelha(proj, ed, pav):
    from estructo.vigas import processamento as vp
    return vp.resolver_grelha(proj, ed, pav.id)


@pytest.fixture(scope="module")
def sem_vigas():
    """Laje lisa de 18 × 10 m sem viga nenhuma, três pisos, Modelo VI."""
    proj, ed = _resolver(lisa.projeto_puncao())
    pav = _pavimento(ed, "Piso 1")
    return proj, ed, pav, _grelha(proj, ed, pav)


# os critérios que a importação lê da pasta do EST-OP-LAJES-C50 e que diferem dos padrões do Estructo
DO_TQS = {"gama_g_favoravel": 1.4, "psi0_variavel": 0.8, "psi1_variavel": 0.7, "psi2_variavel": 0.6, "peso_especifico_concreto_armado": 2.5 * TF,
          "p_delta_aplicar": "0,95·γz sem limite", "portico_lepmol": 3.0, "grelha_redmol": 1.0, "grelha_lepmol": 3.0}


@pytest.fixture(scope="module")
def c50(lajes_padrao_tqs_d2463):
    proj = projeto_lajes_c50()
    proj.criterios += [Criterio(k, v, "edifício", proj.edificios[0].id) for k, v in DO_TQS.items()]
    proj, ed = _resolver(proj)
    pav = _pavimento(ed, "Tipo")
    grelha = _grelha(proj, ed, pav)
    return proj, ed, pav, grelha, pl.processar_pavimento(proj, ed, pav.id, proc=grelha)


# --- contra o TQS ------------------------------------------------------------------------------------------------------
# Mk em tf·m/m: (pilar, direção, linha da malha em m) → FAN do TQS
NEGATIVOS = {("P6", "x", 5.775): 55.0727, ("P7", "x", 5.775): 53.3150, ("P6", "x", 6.300): 34.5929, ("P7", "x", 6.300): 35.1610,
             ("P6", "y", 7.700): 31.2556, ("P6", "y", 8.225): 29.1971, ("P7", "y", 12.775): 31.3810, ("P7", "y", 13.300): 32.3250}


@pytest.mark.lento
@pytest.mark.parametrize("caso", sorted(NEGATIVOS))
def test_negativo_sobre_o_capitel_como_o_tqs(c50, caso):
    """As linhas que passam no pilar com capitel, a 0,5 %. Com a grelha isolada o P6 em x dava 40,4 contra 55,1 tf·m/m."""
    pilar, direcao, linha = caso
    lp = next(iter(c50[4].lajes.values()))
    picos = {round(a.coord, 3): a.m / GAMA / TF for f in lp.faixas_pilar if (f.pilar, f.direcao) == (pilar, direcao) for a in f.alinhamentos}
    assert picos[linha] == pytest.approx(NEGATIVOS[caso], rel=5e-3)


@pytest.mark.lento
def test_aco_do_pico_como_o_tqs(c50):
    """FAN do P6 em x: 67,05 cm²/m com d = 31,25 cm; do P7, 64,46."""
    lp = next(iter(c50[4].lajes.values()))
    for pilar, area in (("P6", 67.0487), ("P7", 64.4564)):
        maior = max(f.camada.as_necessaria for f in lp.faixas_pilar if (f.pilar, f.direcao) == (pilar, "x"))
        assert maior == pytest.approx(area, rel=0.01)


@pytest.mark.lento
def test_positivos_como_o_tqs(c50):
    """O maior positivo de cada direção (FAP): 4,8657 tf·m/m em x e 4,1138 em y; com a grelha ficavam 22 e 7 % acima."""
    lp = next(iter(c50[4].lajes.values()))
    for direcao, mk in (("x", 4.8657), ("y", 4.1138)):
        maior = max(divisao[2] for divisao in lp.momentos.agrupamentos[direcao].divisoes) / GAMA / TF
        assert maior == pytest.approx(mk, rel=0.01)


@pytest.mark.lento
def test_entram_as_duas_repeticoes_e_o_vento(c50):
    proj, ed, pav, grelha, _res = c50
    proc, avisos = ldp.com_o_portico(proj, ed, pav.id, grelha)
    nomes = [c.nome for c in proc.combinacoes]
    assert not avisos and len(set(nomes)) == len(nomes)
    assert {n.split("ocorrência ")[1][0] for n in nomes} == {"1", "2"}
    casos = {r.caso for r in proc.resultados.values()}
    assert len(casos - {r.caso for r in grelha.resultados.values()}) >= 4             # o vento só está no pórtico


# --- estática à mão ------------------------------------------------------------------------------------------------------
SECOES = (7.55, 9.05, 10.55)


def _momento_na_secao(snap, resultados, combinacao, x: float, componente: int = 4) -> float:
    """ΣM (kN·m, tração embaixo) das barras em x cortadas pela seção `x` da laje inteira; com `componente` 2, ΣV (kN)."""
    total = 0.0
    for b in snap.barras:
        a, c = snap.no(b.no_i), snap.no(b.no_j)
        if b.tipo != "grelha_laje" or abs(a.y - c.y) > 1e-6 or not min(a.x, c.x) < x < max(a.x, c.x):
            continue
        est = cm.Estacao(b.id, abs(x - a.x), "esq")
        total -= sum(f * float(cm.esforcos_na_estacao(snap, resultados[n], est)[componente]) for n, f in combinacao.parcelas)
    return total


def _curvatura(proc) -> float:
    """O maior M(9,05) − [M(7,55) + M(10,55)]/2 das combinações."""
    return max(m9 - (m7 + m10) / 2 for m7, m9, m10 in (
        [_momento_na_secao(proc.snapshot, proc.resultados, c, x) for x in SECOES] for c in proc.combinacoes))


def test_a_curvatura_do_momento_e_a_carga_da_laje(sem_vigas):
    """Entre as filas de pilares de x = 6 e x = 12 m não há apoio: na seção inteira da laje, M(9,05) − [M(7,55) + M(10,55)]/2 = w·B·L²/8,
    com B = 10 m, L = 3 m (seções entre os nós da malha de 35 cm) e w = 1,4 × (0,22 × 25 + 0,45 × 9,80665) kN/m². Fora do pórtico resolvido, só estática."""
    proj, ed, pav, grelha = sem_vigas
    proc, avisos = ldp.com_o_portico(proj, ed, pav.id, grelha)
    assert not avisos
    assert _curvatura(proc) == pytest.approx(GAMA * (0.22 * 25.0 + 0.45 * TF) * 10.0 * 3.0 ** 2 / 8.0, rel=0.03)


def test_o_no_livre_do_portico_esta_em_equilibrio(sem_vigas):
    """Cada barra toma as forças da barra certa: num nó da laje longe dos pilares a soma das forças verticais das pontas das barras é a
    carga nodal, nula aqui (as cargas estão nas barras)."""
    proj, ed, pav, grelha = sem_vigas
    proc, _avisos = ldp.com_o_portico(proj, ed, pav.id, grelha)
    snap = proc.snapshot
    no = min(snap.nos, key=lambda n: math.dist((n.x, n.y), (7.7, 2.8)))
    c = proc.combinacoes[0]
    soma = maior = 0.0
    for b in snap.barras:
        if b.tipo != "grelha_laje" or no.id not in (b.no_i, b.no_j):
            continue
        L = math.dist((snap.no(b.no_i).x, snap.no(b.no_i).y), (snap.no(b.no_j).x, snap.no(b.no_j).y))
        est = cm.Estacao(b.id, 0.0 if b.no_i == no.id else L, "esq")
        v = sum(f * float(cm.esforcos_na_estacao(snap, proc.resultados[n], est)[2]) for n, f in c.parcelas)
        soma += v if b.no_i == no.id else -v
        maior = max(maior, abs(v))
    assert maior > 1.0 and abs(soma) < 1e-3 * maior


# --- quando vale, e o que acontece sem o pórtico ---------------------------------------------------------------------------
def test_no_modelo_iv_e_com_o_criterio_desligado_fica_a_grelha(sem_vigas):
    _proj, _ed, _pav, grelha = sem_vigas
    for mudar in (lambda p, e: setattr(e, "modelo_estrutural", "IV"),
                  lambda p, e: p.criterios.append(Criterio(ldp.CRITERIO, False, "edifício", e.id))):
        proj = lisa.projeto_puncao()
        ed = proj.edificios[0]
        mudar(proj, ed)
        proc, avisos = ldp.com_o_portico(proj, ed, _pavimento(ed, "Piso 1").id, grelha)
        assert proc is grelha and avisos == [] and ldp.garantir(proj, ed) is None and ldp.ATRIBUTO not in proj.__dict__


def test_os_esforcos_vao_com_o_projeto_aos_processos_e_caem_quando_o_modelo_muda(sem_vigas, monkeypatch):
    from estructo import execucao_global as eg
    chamadas = []

    def resolver(*_a, **_k):
        chamadas.append(1)
        raise RuntimeError("sem pórtico neste teste")
    monkeypatch.setattr(eg, "portico_completo", resolver)
    proj, ed, pav, grelha = sem_vigas
    copia = pickle.loads(pickle.dumps(proj))
    ec = copia.edificios[0]
    novo, avisos = ldp.com_o_portico(copia, ec, pav.id, grelha)
    assert novo is not grelha and not avisos and not chamadas
    _pavimento(ec, "Piso 1").lajes[0].espessura = 0.25
    for _ in range(2):                                       # a falha também fica guardada
        novo, avisos = ldp.com_o_portico(copia, ec, pav.id, grelha)
        assert novo is grelha and avisos == [ldp.SEM_PORTICO] and len(chamadas) == 1


def test_falha_no_calculo_vale_como_sem_portico(monkeypatch):
    proj = lisa.projeto_puncao()
    ed = proj.edificios[0]
    monkeypatch.setattr(ldp, "calcular", lambda *_a: 1 / 0)
    assert ldp.guardar(proj, ed, object()) is None and ldp.em_dia(proj, ed)


def test_o_global_guarda_os_esforcos_das_lajes(monkeypatch):
    """Também sem a punção: laje com vigas em todo o contorno, ou o critério da punção desligado."""
    from estructo import execucao_global as eg
    proj = lisa.projeto_puncao()
    ed = proj.edificios[0]
    proj.criterios.append(Criterio("puncao_esforcos_do_portico", False, "edifício", ed.id))
    pedidos = []
    monkeypatch.setattr(ldp, "calcular", lambda _p, _e, portico: pedidos.append(portico) or {})
    portico = object()
    eg._guardar_esforcos_das_lajes(proj, ed, portico)
    eg._guardar_esforcos_das_lajes(proj, ed, portico)
    assert pedidos == [portico]


# --- barras que só o pórtico tem ---------------------------------------------------------------------------------------------
def test_pilar_que_nasce_na_laje():
    """Modelo do módulo com um pilar que nasce no meio do Piso 1: as barras divididas na seção dele só existem no pórtico e entram no
    lugar das da grelha. Estática: entre as seções x = 7,55 e 10,55 m a cortante da laje salta da carga dela (w·10·3) mais o que o pilar
    entrega, no máximo o peso dele e no mínimo um terço, se as três lajes iguais o dividirem."""
    from estructo.modelo.elementos import Pilar, converter_pilar_antigo, sincronizar_lances
    proj = lisa.projeto_puncao()
    ed = proj.edificios[0]
    piso, cob = _pavimento(ed, "Piso 1"), _pavimento(ed, "Cobertura")
    p = Pilar("P13", x=9.0, y=5.0, nasce_pavimento_id=piso.id, morre_pavimento_id=cob.id)
    p.nasce_em = "Laje"
    converter_pilar_antigo(ed, p)
    sincronizar_lances(ed, p)
    for lance in p.lances:
        lance.b, lance.h = 0.30, 0.30
    ed.pilares.append(p)
    _resolver(proj)
    grelha = _grelha(proj, ed, piso)
    proc, avisos = ldp.com_o_portico(proj, ed, piso.id, grelha)
    assert not avisos
    ids = {n.id for n in proc.snapshot.nos}
    assert all(b.no_i in ids and b.no_j in ids for b in proc.snapshot.barras)
    lajes = [b for b in proc.snapshot.barras if b.tipo == "grelha_laje"]
    r = next(iter(proc.resultados.values()))
    assert all(np.isfinite(r.esforcos[b.id][:6]).all() and any(r.esforcos[b.id][:6]) for b in lajes)
    da_laje, peso = GAMA * (0.22 * 25.0 + 0.45 * TF) * 10.0 * 3.0, GAMA * 25.0 * 0.30 * 0.30 * 6.0            # kN; dois lances de 3 m
    salto = max(abs(_momento_na_secao(proc.snapshot, proc.resultados, c, 10.55, 2) - _momento_na_secao(proc.snapshot, proc.resultados, c, 7.55, 2))
                for c in proc.combinacoes)
    assert da_laje + peso / 3.0 < salto < da_laje + 1.05 * peso
    res = pl.processar_pavimento(proj, ed, piso.id, proc=grelha)
    assert [lp.erro for lp in res.lajes.values()] == [None]


def test_a_taxa_de_aco_sobre_os_pilares_como_a_da_puncao_do_tqs(sem_vigas, lajes_padrao_tqs_d2463):
    """Segundo oráculo do negativo, em outra obra: a taxa ρ média que o TQS imprime na punção do Piso 1 do EST-OP-LAJES-PUN (0,57 % no P6 e 0,61 % no
    P7, internos). Com o aço necessário na largura do pilar mais 3d de cada lado, a 15 %; pela grelha as barras do P7 davam 0,85 %."""
    from tests.test_puncao_laje_bordo_d2736 import TQS
    proj, ed, pav, grelha = sem_vigas
    (lp,) = pl.processar_pavimento(proj, ed, pav.id, proc=grelha).lajes.values()
    for k in (6, 7):
        x, y, b, h = lisa.PILARES[k - 1]
        medias = []
        for direcao, centro, lado in (("x", y, h), ("y", x, b)):
            t0, t1 = centro - lado / 2 - 3 * 0.185, centro + lado / 2 + 3 * 0.185
            medias.append(sum(f.camada.as_necessaria * max(0.0, min(f.t1, t1) - max(f.t0, t0)) for f in lp.faixas_pilar
                              if (f.pilar, f.direcao) == (f"P{k}", direcao)) / (t1 - t0) / 100.0 / 18.5)
        assert math.sqrt(medias[0] * medias[1]) == pytest.approx(TQS["Piso 1", f"P{k}"][3], rel=0.15)
