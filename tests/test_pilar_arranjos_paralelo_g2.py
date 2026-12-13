"""G2 (12/12/2026, ranking de desempenho): arranjos do mesmo lance avaliados nos processos sem lance
(`pilares.ajuda_arranjos`). Regra de aceite do Eng. Rodrigo: vale o 1º arranjo válido na ordem original e o resultado
é idêntico ao da busca em série. Oráculo de todos os testes: a MESMA chamada sem ajudantes e sem nada guardado,
comparada pelo `repr` inteiro (arranjo, recusados com os motivos na ordem, seções verificadas, detalhamento)."""
import pickle
import threading
import time

import pytest

from estructo.concreto.secao import Concreto, SecaoConcreto
from estructo.pilares import ajuda_arranjos as aj
from estructo.pilares import arranjos as ar
from estructo.pilares.contrato import EsforcoPilar, LancePilar
from estructo.pilares.secoes_lance import esbelto


def _lance():
    # 19 × 40, ℓe,y = 5,40 m: λ = 5,40·√12/0,19 = 98,5 > 90 → método geral refeito em cada arranjo (D-1842)
    return LancePilar("L2", 3.45, 1.00, 3.45, 5.40, SecaoConcreto.retangular(Concreto(30), 0.19, 0.40))


def _esf():
    return [EsforcoPilar("p", "L2", est, z, c, "ELU", "Estructo", N=350.0 * f, Mx=2.0,
                         My=6.0 * f * (1.0 if est == "topo" else -0.5))
            for c, f in (("C1", 1.0), ("C2", 0.8)) for est, z in (("base", 1.00), ("topo", 4.45))]


KW = dict(metodo="kappa_iterativo", fluencia_phi=2.5)


def _serie():
    aj.definir_canal(None)
    ar._AVALIADOS.clear()
    try:
        return ar.menor_arranjo(_lance(), _esf(), 0.0, **KW)
    finally:
        ar._AVALIADOS.clear()


def _ajudante_com_erro(canal):
    """Pega todo arranjo publicado e devolve erro: o dono tem de avaliar ele mesmo (na dúvida, recalcula)."""
    fila, estado, resultados, _t = canal
    import queue
    while not estado.get(("fim",), False):
        try:
            tid, i = fila.get(timeout=0.05)
        except queue.Empty:
            continue
        if estado.setdefault((tid, i), "falho") == "falho":
            time.sleep(0.05)
            resultados[(tid, i)] = pickle.dumps(("erro", None))


@pytest.fixture
def canal(monkeypatch):
    gerente, c = aj.abrir()
    c[1][("vagas",)] = 2
    _orig = aj.publicar

    def publicar_e_dar_tempo(args, indices):
        t = _orig(args, indices)
        time.sleep(1.5)            # os ajudantes reservam os arranjos publicados antes do dono chegar neles
        return t
    monkeypatch.setattr(aj, "publicar", publicar_e_dar_tempo)
    yield c
    aj.definir_canal(None)
    ar._AVALIADOS.clear()
    gerente.shutdown()


def test_lance_do_teste_e_esbelto_e_tem_recusas():
    assert esbelto(_lance())
    assert len(_serie().recusados) >= 3


def test_ajudantes_avaliam_e_a_escolha_e_a_da_serie(canal):
    oraculo = _serie()
    aj.definir_canal(canal)
    # ajudantes em fios do próprio processo (o mesmo `ajudar` dos processos de trabalho; sem fork, vale no Windows)
    ajudantes = [threading.Thread(target=aj.ajudar, args=(v,)) for v in (0, 1)]
    for p in ajudantes:
        p.start()
    ar._AVALIADOS.clear()
    try:
        com = ar.menor_arranjo(_lance(), _esf(), 0.0, **KW)
    finally:
        canal[1][("fim",)] = True
        for p in ajudantes:
            p.join(30)
    assert repr(com) == repr(oraculo)
    vindos = [pickle.loads(v) for v in canal[2].values()]
    assert vindos and all(v[0] == "ok" for v in vindos)       # arranjos avaliados nos ajudantes
    # o trabalho foi fechado ao achar o arranjo
    assert any(k[1] == "fim" for k in canal[1].keys() if isinstance(k, tuple) and len(k) == 2)


def test_erro_no_ajudante_o_dono_recalcula(canal):
    oraculo = _serie()
    p = threading.Thread(target=_ajudante_com_erro, args=(canal,))
    p.start()
    aj.definir_canal(canal)
    ar._AVALIADOS.clear()
    try:
        com = ar.menor_arranjo(_lance(), _esf(), 0.0, **KW)
    finally:
        canal[1][("fim",)] = True
        p.join(30)
    assert repr(com) == repr(oraculo)
    assert canal[2]                                           # o ajudante falho pegou arranjos


def test_filtro_da_uniformizacao_e_ajudantes(canal):
    """Com o filtro `aceita` (uniformização entre lances), os recusados pelo filtro não vão aos ajudantes e a ordem dos
    motivos é a da série."""
    pre = _serie()

    def mesma(x, phi=pre.arranjo.bitola_max_mm):
        return None if x.bitola_max_mm != phi else "filtro: outra bitola"
    aj.definir_canal(None)
    ar._AVALIADOS.clear()
    oraculo = ar.menor_arranjo(_lance(), _esf(), 0.0, aceita=mesma, **KW)
    ar._AVALIADOS.clear()
    aj.definir_canal(canal)
    ajudante = threading.Thread(target=aj.ajudar, args=(0,))
    ajudante.start()
    try:
        com = ar.menor_arranjo(_lance(), _esf(), 0.0, aceita=mesma, **KW)
    finally:
        canal[1][("fim",)] = True
        ajudante.join(30)
    assert repr(com) == repr(oraculo)


def test_sem_canal_nada_muda(monkeypatch):
    chamado = []
    monkeypatch.setattr(aj, "publicar", lambda *a: chamado.append(1))
    _serie()
    assert not chamado


def test_dimensionar_pilares_em_paralelo_com_ajudantes_igual_ao_serial():
    """O global de verdade: um pilar esbelto (vários arranjos com o método geral) e outros rápidos em 2 processos;
    quem acaba os rápidos ajuda no esbelto. Mesmo resultado do serial."""
    from estructo.modelo import Pavimento
    from estructo.pilares import dimensionamento as dm
    from estructo.pilares.opcoes import OpcoesPilar
    from tests.test_portico_espacial import _pilar, _projeto
    _proj, ed = _projeto([Pavimento("Fundação", 0.0, 6.0, "Fundação"), Pavimento("Tipo", 6.0, 3.0, "Tipo")])
    fund, tipo = ed.pavimentos[0], ed.pavimentos[1]
    pe = _pilar(ed, "P1", 0.0, 0.0, 0.19, 0.40, fund, fund)
    fund = tipo                                      # D-590: o lance fica na planta a que chega
    pe.cobrimento = 0.03
    es = [EsforcoPilar(pe.id, fund.id, est, cota, "C1", N=350.0, Mx=2.0, My=6.0 * s)
          for est, cota, s in (("base", 0.0, -0.5), ("topo", 6.0, 1.0))]
    for i in range(4):
        p = _pilar(ed, f"P{i + 2}", 5.0 * (i + 1), 0.0, 0.25, 0.50, ed.pavimentos[0], ed.pavimentos[0])
        p.cobrimento = 0.03
        es += [EsforcoPilar(p.id, fund.id, est, cota, "C1", N=500.0) for est, cota in (("base", 0.0), ("topo", 6.0))]
    op = OpcoesPilar(porcentagem_lances=0.0)
    ar._AVALIADOS.clear()
    serial = dm.dimensionar_pilares(ed, es, opcoes=op)
    ar._AVALIADOS.clear()
    paralelo = dm.dimensionar_pilares(ed, es, opcoes=op, processos=2)
    assert repr(serial) == repr(paralelo)
    assert serial[(pe.id, fund.id)].escolha.recusados        # o esbelto teve arranjos recusados


def test_lances_mais_esbeltos_vao_antes_aos_processos():
    """G2c: só a ordem de envio muda; depois dos não retangulares (PG.5), o maior ℓ·√12/menor lado primeiro."""
    from types import SimpleNamespace as NS

    from estructo.pilares import dimensionamento as dm
    curto = NS(lance=lambda planta: NS(b=0.25, h=0.50))
    fino = NS(lance=lambda planta: NS(b=0.19, h=0.40))
    es = [NS(cota=0.0), NS(cota=3.0)]
    assert dm._esbeltez_aproximada(fino, "T#2", es) == pytest.approx(3.0 * 12 ** 0.5 / 0.19)
    assert dm._esbeltez_aproximada(fino, "T", es) > dm._esbeltez_aproximada(curto, "T", es)
    assert dm._esbeltez_aproximada(NS(lance=lambda planta: None), "T", es) == 0.0
