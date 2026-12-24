"""SE.5e (D-2850, D-2851): o radier estaqueado sintético (12 × 7 m × 60 cm, seis pilares, seis estacas ø40 de 10 m) processado no SISEs do TQS
V26.08.042 em 24/12/2026 e agregado ao pórtico (EST-RADIER-SOND, FOR0001.POR/.RSX, caso 1: peso próprio, permanente e variável), sem efeito de
grupo, que o SISEs não calcula com radier. As molas pela sondagem são comparadas em `tools/bench/placar_sises_radier.py`."""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.analitico import combinacoes as cm
from estructo.analitico import contrato as ct
from estructo.analitico import grelha as gr
from estructo.analitico import mola_laje
from estructo.analitico import transferencia as tr
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.fundacoes import radier_estacas as re
from estructo.modelo import Criterio
from estructo.modelo.elementos import EstacaRadier
from tests.test_radier_estaqueado_se5 import _com_sondagem
from tools.obra_padrao_radier_tqs import TF, projeto_radier

K = 19129.0 * TF                                   # kN/m: a mola da cabeça no TQS, carga ÷ recalque
PESO = 126.0 * TF                                  # kN, o radier
ESTACAS = {"E1": (3.43, 1.07, 24.476), "E2": (3.43, 3.57, 21.917), "E3": (3.43, 6.07, 24.565),
           "E4": (8.57, 1.07, 24.581), "E5": (8.57, 3.57, 22.014), "E6": (8.57, 6.07, 24.638)}       # x, y (m) e carga (tf)


def test_cargas_das_estacas_com_a_placa_do_sises():
    """O SISEs dá ao radier a inércia bruta e a torção ÷ 4, e põe o peso próprio dele nas cabeças das estacas (21 tf em cada). Com essas três
    hipóteses na nossa malha, as cargas ficam a 2 % nas estacas junto dos pilares e a 5 % nas do meio: lá os pilares chegam por barras rígidas
    a 4 ou 7 nós, e aqui não. Uma grelha à parte com essas barras (`placar_sises_radier.py`) dá as seis a 0,1 %."""
    proj = projeto_radier(kv=2200.0 * TF)
    ed = proj.edificios[0]
    pav = ed.pavimentos[0]
    laje = pav.lajes[0]
    laje.estacas = [EstacaRadier(n, x=x, y=y, comprimento=10.0, mola_vertical=K) for n, (x, y, _q) in ESTACAS.items()]
    snap, _res, combs = pm.portico_resolvido(proj, ed, "radier")[:3]
    placa = {b.id for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == laje.id}
    barras = tuple(replace(b, modificadores=tuple((n, (1.0, 1.0, 1.0, 0.25)) for n, _m in b.modificadores)) if b.id in placa else b
                   for b in snap.barras)
    cargas = tuple(c for c in snap.cargas if not (c.caso == "PP" and c.barra_id in placa))
    assert len(cargas) < len(snap.cargas)
    base = [n for n in snap.nos if abs(n.z) < 1.0]
    cabecas = [min(base, key=lambda n: (n.x - x) ** 2 + (n.y - y) ** 2) for x, y, _q in ESTACAS.values()]
    peso = tuple(ct.CargaNodal(f"peso{i}", "PP", n.id, (0.0, 0.0, -PESO / 6.0), (0.0, 0.0, 0.0), ()) for i, n in enumerate(cabecas))
    snap = ct.com_hash(replace(snap, barras=barras, cargas=cargas, cargas_nodais=snap.cargas_nodais + peso))
    proc = SimpleNamespace(snapshot=snap, resultados=cm.resolver_casos(snap), combinacoes=combs)
    lidas = {e.nome: e.cargas["CAR1"] / TF for e in re.ler(proc, laje, re.do_radier(proj, ed, pav, laje, pav.cota))}
    for nome, (_x, _y, q) in ESTACAS.items():
        assert lidas[nome] == pytest.approx(q, rel=0.05 if nome in ("E2", "E5") else 0.02), nome


@pytest.mark.parametrize("mola, valor, esperado", [(0.0, None, 1.0), (0.0, 0.5, 0.5), (50000.0, None, 0.3)])
def test_inercia_do_radier_no_portico(mola, valor, esperado):
    """SE.5f (D-2851): inércia bruta com as molas pela sondagem, o valor do critério quando mudado, e 0,30 (NBR 6118, 15.7.3) com as digitadas.
    No serviço, sempre a bruta."""
    proj, ed = _com_sondagem([(-2.4, 0.0), (2.4, 0.0)], mola_vertical=mola)
    if valor:
        proj.criterios.append(Criterio("portico_radier_estacas_inercia", valor, "edifício", ed.id))
    radier = ed.pavimentos[0].lajes[0]
    snap = pm.portico_resolvido(proj, ed, "radier")[0]
    placa = [dict(b.modificadores) for b in snap.barras if b.tipo == "grelha_laje" and b.origem[0].elemento_id == radier.id]
    assert placa and max(m["ELS"][1] for m in placa) == 1.0                    # as pontas plastificadas têm menos, em todos os conjuntos
    for conjunto in ("ELU_vertical", "ELU_horizontal"):
        assert [m[conjunto][1] for m in placa] == pytest.approx([esperado * m["ELS"][1] for m in placa])
    grelha = gr.gerar(proj, ed, ed.pavimentos[0].id, 1)
    base = mola_laje.reduzida(grelha, 0.3, 0.4, re.inercias(proj, ed, ed.pavimentos[0].id, 1))
    antes = {b.id: dict(b.modificadores)["grelha"] for b in grelha.barras}
    fatores = [dict(b.modificadores)["grelha"][1] / antes[b.id][1] for b in base.barras if b.tipo == "grelha_laje"]
    assert fatores == pytest.approx([esperado] * len(fatores))


def test_inercia_do_radier_na_base_dos_pilares_do_modelo_iv(monkeypatch):
    """A mola da laje na base do pilar (IP.2) e o giro que a laje carregada impõe a ela (IP.2e) saem da grelha com a inércia do critério: com 0,30
    nele, a mola é a da redução comum das lajes; com o padrão, a do radier com a inércia bruta; com molas digitadas, ele não muda nada."""
    def base(valor, mola=0.0, lajes=None):
        proj, ed = _com_sondagem([(-2.4, 0.0), (2.4, 0.0)], mola_vertical=mola)
        ed.modelo_estrutural = "IV"
        for chave, v in (("portico_radier_estacas_inercia", valor), ("inercia_lajes", lajes)):
            if v:
                proj.criterios.append(Criterio(chave, v, "edifício", ed.id))
        pilar = ed.pilares[0]
        return proj, ed, mola_laje.molas_no_ponto(proj, ed, ed.pavimentos[0].id, 1, (pilar.x, pilar.y), raio=0.3)[:3]
    _p, _e, bruta = base(None)
    assert bruta == pytest.approx(base(1.0, lajes=1.0)[2]) and bruta == pytest.approx(base(1.0, lajes=0.1)[2])
    assert base(0.3)[2] != pytest.approx(bruta, rel=0.05)
    assert base(None, mola=50000.0)[2] == pytest.approx(base(0.3, mola=50000.0)[2])

    pedidos = []
    original = mola_laje.reduzida

    def reduzida(snap, f_laje, f_viga, por_laje=None):
        pedidos.append(por_laje)
        return original(snap, f_laje, f_viga, por_laje)
    monkeypatch.setattr(mola_laje, "reduzida", reduzida)
    proj, ed, _k = base(0.7)
    pedidos.clear()
    giros = []
    original_giros = tr._giros_da_laje

    def giros_da_laje(*a):
        antes = len(pedidos)
        cargas = original_giros(*a)
        giros.append((len(cargas), pedidos[antes:]))
        return cargas
    monkeypatch.setattr(tr, "_giros_da_laje", giros_da_laje)
    pm.portico_resolvido(proj, ed, "radier")
    radier = ed.pavimentos[0].lajes[0].id
    assert giros and all(n and p and all(x == {radier: 0.7} for x in p) for n, p in giros)
