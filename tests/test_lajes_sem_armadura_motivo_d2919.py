"""VI.10e6 (D-2919): a laje que fica sem armadura diz o motivo dela, e não o erro interno do processamento.

- patamar de escada em U que só os lances sustentam (caso do BOT.4, D-1428): fora da grelha, sem viga nem pilar;
- laje de nível auxiliar com apoio próprio (o pilar P5 do mesmo caso): está na grelha do nível dela, não na do pavimento;
- laje com mais da metade da área sob RPUs: protendida, não sai armada como laje comum, e sim com a passiva das RPUs (VI.10e9); a treliçada, que
  tem a armadura da vigota de fábrica, sai com aviso.
"""
from __future__ import annotations

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.lajes import dimensionamento as dm
from estructo.lajes import pavplus
from estructo.lajes import processamento as lpr
from estructo.modelo import protensao_lajes as pl
from tests.test_fatia_laje_nervurada import caso as caso_nervurada
from tests.test_patamar_solto_bot4 import _caso as caso_patamar

EM_L = [(0.0, 0.0), (6.0, 0.0), (6.0, 3.0), (4.0, 3.0), (4.0, 5.0), (0.0, 5.0)]


def _erro(proj, ed, pav, nome="L1"):
    return next(lp for lp in lpr.processar_pavimento(proj, ed, pav.id).lajes.values() if lp.nome == nome).erro


def test_patamar_sustentado_so_pelos_lances():
    erro = _erro(*caso_patamar())
    assert "patamar de escada sem viga, pilar nem laje que o apoie no nível auxiliar 1" in erro
    assert "a armadura sai no detalhe da escada" in erro                              # VI.10e8
    assert "nenhuma barra" not in erro
    assert not ld.fora_do_escopo(erro)                    # falta apoio no lançamento, a tarja não muda


def test_laje_de_nivel_auxiliar_com_apoio_proprio():
    erro = _erro(*caso_patamar(pilar_no_patamar=True))
    assert "nível auxiliar 1, fora da grelha do nível do pavimento" in erro and "só os lances" not in erro
    assert not ld.fora_do_escopo(erro)                    # a tarja não muda


def _com_rpus(contorno, rpus):
    proj, ed, cob = caso_nervurada()
    proc = _grelha(proj, ed, cob)
    laje = cob.lajes[0]
    laje.contorno = contorno or laje.contorno
    cob.rpus.extend(pl.RegiaoProtensaoUniforme(pontos=p, largura=b) for p, b in rpus)
    return cob, laje, lpr.processar_pavimento(proj, ed, cob.id, proc=proc).lajes[laje.id]


def test_fracao_sob_as_rpus():
    """Laje de 6 × 5 = 30 m². Duas RPUs em x, de ponta a ponta, eixos em y = 1 e y = 2 e largura 2: cobrem y de 0 a 3, 18 m² (a
    sobreposição de y = 1 a 2 conta uma vez): 0,60. No L (sem x de 4 a 6 e y de 3 a 5: 26 m²), 18/26."""
    dentro = [([(0.0, 1.0), (6.0, 1.0)], 2.0), ([(0.0, 2.0), (6.0, 2.0)], 2.0)]
    cob, laje, _lp = _com_rpus(None, dentro)
    assert pavplus.fracao_sob_rpus(cob, laje) == pytest.approx(0.60)
    cob, laje, _lp = _com_rpus(EM_L, dentro)
    assert pavplus.fracao_sob_rpus(cob, laje) == pytest.approx(18 / 26)


@pytest.mark.parametrize("contorno", [None, EM_L])
def test_protendida_nao_sai_armada_como_laje_comum(contorno):
    """Desde a VI.10e9 ela sai com a passiva das RPUs, não com os momentos da laje comum."""
    _cob, _laje, lp = _com_rpus(contorno, [([(0.0, 2.5), (6.0, 2.5)], 5.0)])
    assert lp.erro is None and lp.passiva_rpus is not None and lp.momentos is None
    assert lp.armacao.posicoes


def test_protendida_sem_esforcos_guarda_o_motivo(monkeypatch):
    from estructo.lajes import passiva_rpus
    monkeypatch.setattr(passiva_rpus, "_calcular", lambda *_a, **_k: 1 / 0)
    _cob, _laje, lp = _com_rpus(None, [([(0.0, 2.5), (6.0, 2.5)], 5.0)])
    assert "laje protendida sem a armadura passiva das RPUs" in lp.erro
    assert lp.armacao is None and lp.dimensionamento is None
    assert ld.fora_do_escopo(lp.erro)                     # tarja «NÃO DETALHADA»


def test_laje_comum_ao_lado_da_faixa_protendida_segue_armada():
    """Faixa de 1 m na borda: 6/30 = 20 % da área, como as lajes junto das vigas-faixa protendidas."""
    _cob, _laje, lp = _com_rpus(None, [([(0.0, 0.5), (6.0, 0.5)], 1.0)])
    assert lp.erro is None and lp.armacao.posicoes


def test_vizinha_da_protendida_leva_o_negativo_dela_no_apoio_comum():
    """L1 protendida e L2 comum sobre a mesma viga: sem a L1 na planta não há negativo de continuidade; a L2 leva o dela, com pelo menos o
    momento da grelha no lado comum (x0)."""
    proj, ed, cob = caso_nervurada(lajes=2)
    proc = _grelha(proj, ed, cob)
    cob.rpus.append(pl.RegiaoProtensaoUniforme(pontos=[(0.0, 2.5), (6.0, 2.5)], largura=5.0))
    lajes = {lp.nome: lp for lp in lpr.processar_pavimento(proj, ed, cob.id, proc=proc).lajes.values()}
    assert lajes["L1"].passiva_rpus is not None
    l2 = lajes["L2"]
    m = l2.momentos.negativo["x0"]
    assert l2.erro is None and m > 10.0
    camadas = [c for c in l2.dimensionamento.camadas if c.papel == dm.NEGATIVA_BORDA and c.lado == "x0"]
    assert camadas and max(c.md for c in camadas) >= m - 1e-9
    # a barra vai da face da viga (x = 6,10) até pelo menos 1/4 de 5,00 m = 1,25 m: x = 7,35, como a de continuidade
    pontas = [max(q[0] for q in f.eixo) for p in l2.armacao.posicoes if p.papel == dm.NEGATIVA_BORDA for f in p.faixas if f.lado == "x0"]
    assert pontas and min(pontas) >= 7.35 - 0.005
    assert not any("sem o negativo" in a for a in l2.avisos)


def test_laje_lisa_ao_lado_da_protendida():
    """L1 de 8 × 8 m protendida e L2 lisa de 10 × 8 m com pilar no meio: as faixas de borda da L2 em x = 8 passam pelo menos 8/4 = 2,00 m da
    face da viga (x = 8,10)."""
    from estructo.modelo import elementos as el
    from tests.test_grelha_pavimento import _pilar
    from tests.test_laje_macica_recortada_d2914 import _edificio
    proj, ed, fund, cob = _edificio()
    cantos = [(0.0, 0.0), (8.0, 0.0), (18.0, 0.0), (0.0, 8.0), (8.0, 8.0), (18.0, 8.0), (13.0, 4.0)]
    for k, (x, y) in enumerate(cantos, start=1):
        _pilar(ed, f"P{k}", x, y, fund, fund)
    for k, pts in enumerate(([(0, 0), (18, 0)], [(0, 8), (18, 8)], [(0, 0), (0, 8)], [(8, 0), (8, 8)], [(18, 0), (18, 8)]), start=1):
        cob.vigas.append(el.Viga(f"V{k}", b=0.20, h=0.60, pontos=[tuple(map(float, q)) for q in pts]))
    for nome, x0, x1 in (("L1", 0.0, 8.0), ("L2", 8.0, 18.0)):
        cob.lajes.append(el.Laje(nome, tipo="Maciça", contorno=[(x0, 0.0), (x1, 0.0), (x1, 8.0), (x0, 8.0)], espessura=0.20))
    cob.rpus.append(pl.RegiaoProtensaoUniforme(pontos=[(0.0, 4.0), (8.0, 4.0)], largura=8.0))
    l2 = next(lp for lp in lpr.processar_pavimento(proj, ed, cob.id).lajes.values() if lp.nome == "L2")
    assert l2.erro is None and l2.faixas_pilar
    pontas = [max(q[0] for q in f.eixo) for p in l2.armacao.posicoes if p.papel == dm.NEGATIVA_BORDA for f in p.faixas
              if min(q[0] for q in f.eixo) < 8.1]
    assert pontas and min(pontas) >= 10.10 - 0.005


def test_sem_negativo_de_borda_o_lado_sai_com_aviso():
    from estructo.modelo import Criterio
    proj, ed, cob = caso_nervurada(lajes=2)
    proj.criterios.append(Criterio("lajes_negativo_de_borda", False, "edifício", ed.id))
    cob.rpus.append(pl.RegiaoProtensaoUniforme(pontos=[(0.0, 2.5), (6.0, 2.5)], largura=5.0))
    l2 = next(lp for lp in lpr.processar_pavimento(proj, ed, cob.id).lajes.values() if lp.nome == "L2")
    assert any("x0: continuidade com L1 sem o negativo" in a for a in l2.avisos)


def test_recortada_vizinha_da_protendida():
    """A maciça em trapézio com a protendida do outro lado da viga de x = 0."""
    from estructo.modelo import elementos as el
    from tests.test_laje_macica_recortada_d2914 import TRAPEZIO, _caso
    proj, ed, cob = _caso(TRAPEZIO)
    cob.lajes.append(el.Laje("L9", tipo="Maciça", contorno=[(-3.0, 0.0), (0.0, 0.0), (0.0, 2.0), (-3.0, 2.0)], espessura=0.12))
    proc = _grelha(proj, ed, cob)

    def l1():
        return next(lp for lp in lpr.processar_pavimento(proj, ed, cob.id, proc=proc).lajes.values() if lp.nome == "L1")

    def vizinhas(lp):
        return {q.trecho.apoio.vizinha for q in lp.partes if q.trecho is not None}
    assert "L9" in vizinhas(l1())
    cob.rpus.append(pl.RegiaoProtensaoUniforme(pontos=[(-3.0, 1.0), (0.0, 1.0)], largura=2.0))
    assert "L9" not in vizinhas(l1()) and l1().erro is None and not any("sem o negativo" in a for a in l1().avisos)


def test_recortada_sem_protensao_guarda_o_motivo():
    _cob, _laje, lp = _com_rpus(EM_L, [])
    assert "só a laje retangular alinhada aos eixos" in lp.erro


def test_trelicada_protendida_sai_com_aviso():
    from tests.test_grelha_trelicada_s5a import _caso
    proj, ed, cob, laje = _caso(lx=4.0, ly=3.0)
    proc = _grelha(proj, ed, cob)
    cob.rpus.append(pl.RegiaoProtensaoUniforme(pontos=[(0.0, 1.5), (4.0, 1.5)], largura=3.0))
    lp = lpr.processar_pavimento(proj, ed, cob.id, proc=proc).lajes[laje.id]
    assert lp.erro is None and any("calculada sem a protensão" in a for a in lp.avisos)


def test_detalhes_abaixo_tambem_das_lajes_nao_armadas():
    """A laje não armada de y = −4 a 0 abaixo da armada: o detalhe da borda livre sai abaixo dela, não em cima."""
    from estructo.modelo import elementos as el
    from tests.test_laje_macica_recortada_d2914 import TRAPEZIO, _caso
    proj, ed, cob = _caso(TRAPEZIO, com_viga=[0, 2])
    lp = next(iter(lpr.processar_pavimento(proj, ed, cob.id).lajes.values()))
    cob.lajes.append(el.Laje("L9", tipo="Maciça", contorno=[(0.0, -4.0), (4.0, -4.0), (4.0, 0.0), (0.0, 0.0)], espessura=0.12))
    doc = ld.documento(ed, cob, [lp], "superior")
    titulo = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == ld.TITULO_BORDA_LIVRE)
    assert titulo.pontos[0][1] + titulo.altura_texto * doc.escala / 1000.0 < -4.0


def test_so_protendidas_com_armacao_importada_sai_nas_duas_faces(monkeypatch):
    from estructo.tqs import armadura_lajes
    monkeypatch.setattr(armadura_lajes, "ferros_da_planta", lambda *_a, **_k: [])
    proj, ed, cob = caso_nervurada()
    proc = _grelha(proj, ed, cob)
    cob.rpus.append(pl.RegiaoProtensaoUniforme(pontos=[(0.0, 2.5), (6.0, 2.5)], largura=5.0))
    cob.armadura_lajes_tqs = {f: {"ferros": [{"n": 1}]} for f in (dm.INFERIOR, dm.SUPERIOR)}
    docs, _avisos = ld.documentos(proj, ed, {cob.id: proc}, {cob.id})
    assert [d.aplicacao["face"] for d in docs if "face" in (d.aplicacao or {})] == [dm.INFERIOR, dm.SUPERIOR]


def _grelha(proj, ed, pav):
    from estructo.vigas import processamento as vp
    return vp.resolver_grelha(proj, ed, pav.id)
