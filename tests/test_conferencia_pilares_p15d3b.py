"""P.15d3b: conferência da armadura adotada × calculada dos pilares, pelos ferros do desenho.

Caso à mão: P1 30 × 14, C25, CA-50, 4 ø10 (3,142 cm²), dois lances de 3 m, N_Sd = 600 kN centrado em cada um.
- As,mín = máx(0,15·600/43,478; 0,4 %·420) = máx(2,070; 1,68) = 2,070 cm² (17.3.5.3.1); o concreto sozinho leva 0,85·25/1,4·420/10 =
  637,5 kN > 600, então o mínimo governa: As,nec = 2,070 no lance;
- com 4 ø8 = 2,011 < 2,070 não atende; com 3 ø10 = 2,356 a soma fecha, mas o retângulo pede uma barra por vértice (18.4.2.2);
- 6 ø8: s,máx = 12·8 = 96 mm (18.4.3) e ø5 c/12 dá 1,636 < 0,19635/0,096 = 2,045 cm²/m; 4 ø25: φt ≥ 25/4 = 6,25 mm e o ø5 não serve;
- 4 ø16 no lugar das 4 ø10, sem alongar: 40 cm acima do nível para 40·16/10 = 64 cm: 8,042·40/64 = 5,03 cm²;
- estribo ø5 c/12: 0,19635/0,12 = 1,636 cm²/m por ramo; s,máx = mín(200; 140; 12·10) = 120 mm (18.4.3), a taxa pedida é a mesma;
  com c/15, 1,309 < 1,636.
"""
from __future__ import annotations

import copy
import json
import math
from types import SimpleNamespace

import pytest

from estructo.aplicacoes import conferencia_armadura as ca
from estructo.aplicacoes import conferencia_pilar as cp
from estructo.aplicacoes import pilares_do_modelo as pm

from test_pilar_armacao_modelo import _modelo, _resultado


def _calculado(ed_p, esbelto=False, **mais):
    """{(pilar, lance): resultado} dos dois lances; `metodo` em que a 2ª ordem não depende da armadura."""
    _ed, p, fund, ter, _es = ed_p
    r = _resultado([(600.0, 0.0, 0.0)])
    dados = {"escolha": r.escolha, "metodo": "geral" if esbelto else "curvatura", "torcao_no_arranjo": {}, "faixas": (),
             "transversal": SimpleNamespace(phi_t=5.0, s=120.0, minimo=SimpleNamespace(s_max=120.0), combinacoes=(), recusadas=(),
                                            asl_torcao=0.0)}
    return {(p.id, lance.id): SimpleNamespace(**dict(dados, **mais)) for lance in (fund, ter)}


@pytest.fixture(scope="module")
def _base():
    m = _modelo()
    (doc,), _av = pm.documentos(m[0], _calculado(m), m[4])
    return m, doc


@pytest.fixture
def doc(_base):
    return copy.deepcopy(_base[1])


def _linhas(doc):
    return {ln.descricao: ln for ln in ca.conferir_documento(doc)}


def _barra(doc, y0, y1):
    """O objeto da barra longitudinal que vai de y0 a y1 (m)."""
    (o,) = [o for o in doc.objetos if o.ferro is not None and o.ferro.uso == "longitudinal" and o.ferro.faixa is None
            and abs(cp._alturas(o.ferro)[0] - y0) < 0.02 and abs(cp._alturas(o.ferro)[1] - y1) < 0.02]
    return o


TERREO = (0.0, 3.40)


def test_sem_edicao_atende(doc):
    linhas = _linhas(doc)
    assert [k.replace(" (cm²/m por ramo)", "") for k in linhas] == [
        "Lance Térreo, barras", "Lance Térreo, estribos", "Arranque, barras", "Lance Cobertura, barras", "Lance Cobertura, estribos"]
    assert all(ln.atende for ln in linhas.values())
    for nome in ("Lance Térreo, barras", "Arranque, barras", "Lance Cobertura, barras"):
        assert linhas[nome].adotada == pytest.approx(math.pi, abs=1e-3) and linhas[nome].requerida == pytest.approx(2.070, abs=1e-3)
    e = linhas["Lance Térreo, estribos (cm²/m por ramo)"]
    assert e.adotada == pytest.approx(1.636, abs=1e-3) and e.requerida == pytest.approx(1.636, abs=1e-3)


def test_bitola_quantidade_e_barra_apagada(doc):
    f = _barra(doc, *TERREO).ferro
    f.bitola = 8.0
    ln = _linhas(doc)["Lance Térreo, barras"]
    assert ln.atende is False and ln.adotada == pytest.approx(2.011, abs=1e-3)
    assert _linhas(doc)["Lance Cobertura, barras"].atende                      # só o lance editado
    f.bitola, f.quantidade = 10.0, 5
    assert _linhas(doc)["Lance Térreo, barras"].atende
    f.quantidade = 2                                                          # 1,571 < 2,070
    assert _linhas(doc)["Lance Térreo, barras"].atende is False
    f.quantidade = 3
    ln = ca.conferir_documento(doc)[0]
    assert ln.atende is False and ln.descricao.endswith("(mínimo de 4)")
    doc.objetos.remove(_barra(doc, *TERREO))
    ln = _linhas(doc)["Lance Térreo, barras"]
    assert ln.atende is False and ln.adotada == 0.0


def test_barra_encurtada_nao_conta(doc):
    """A barra do Térreo cortada no nível perde o traspasse com a de cima; a do arranque cortada, o do pé."""
    f = _barra(doc, *TERREO).ferro
    f.pontos = [(x, min(y, 3.0)) for x, y in f.pontos]
    ln = _linhas(doc)["Lance Térreo, barras"]
    assert ln.atende is False and ln.adotada == 0.0


@pytest.mark.parametrize("em_comum, atende", [(0.40, True), (0.10, False)])
def test_barra_quebrada_vale_com_o_traspasse(doc, em_comum, atende):
    """A do Térreo em duas peças: com 40 cm (o traspasse do lance, 40ø) em comum valem uma barra; com 10 cm, nenhuma."""
    o = _barra(doc, *TERREO)
    nova = copy.deepcopy(o)
    nova.id = "nova"
    x = o.ferro.pontos[0][0]
    o.ferro.pontos = [(x, 0.0), (x, 1.5 + em_comum)]
    nova.ferro.pontos = [(x, 1.5), (x, 3.40)]
    doc.objetos.append(nova)
    ln = _linhas(doc)["Lance Térreo, barras"]
    assert ln.atende is atende and ln.adotada == pytest.approx(math.pi if atende else 0.0, abs=1e-3)


def test_estribos(doc):
    f = next(o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.faixa is not None and o.ferro.faixa[0][1] < 0.1)
    a, b, _s, _n = f.faixa
    f.faixa, f.quantidade = [a, b, 0.15, 20], 20
    ln = _linhas(doc)["Lance Térreo, estribos (cm²/m por ramo)"]
    assert ln.atende is False and ln.adotada == pytest.approx(1.309, abs=1e-3) and ln.requerida == pytest.approx(1.636, abs=1e-3)
    f.faixa, f.quantidade = [a, (b[0], b[1] / 2), 0.12, 13], 13                  # meia altura sem estribo
    assert _linhas(doc)["Lance Térreo, estribos (cm²/m por ramo)"].atende is False
    doc.objetos = [o for o in doc.objetos if o.ferro is not f]
    ln = _linhas(doc)["Lance Térreo, estribos (cm²/m por ramo)"]
    assert ln.atende is False and ln.requerida == pytest.approx(1.636, abs=1e-3)


def test_a_sobra_de_um_ferro_nao_paga_a_falta_do_outro():
    """Dois ferros de 4 ø20 (12,57 cm² cada) para 12,57 no lance: 6,28 cada. O primeiro com 6 e o segundo com 1 somam 21,99, e
    o segundo não fecha: 3,14 < 6,28."""
    def f(n, y0=0.0, y1=3.8):
        return SimpleNamespace(bitola=20.0, quantidade=n, grupos=1, faixa=None, uso="longitudinal", marca=1, pontos=[(0.0, y0), (0.0, y1)])
    pedido = {"req": 6.283, "y0": 0.0, "y1": 3.8, "traspasse_phi": 0.04}
    pedido["bitola"] = 20.0
    ex = {"secoes": [{"rotulo": "Lance 1", "nivel": 3.0, "minimo": 3, "req": 12.566, "ferros": {"a": pedido, "b": pedido}}], "estribos": {}, "outros": []}
    ln = cp._linha_do_lance({"a": f(6), "b": f(1)}, ex, 0, ex["secoes"][0])
    assert ln.atende is False and ln.descricao.endswith("(um grupo)") and ln.adotada == pytest.approx(3.142, abs=1e-3)
    assert cp._linha_do_lance({"a": f(2), "b": f(2)}, ex, 0, ex["secoes"][0]).atende is not False


@pytest.mark.parametrize("mais", [{"esbelto": True}, {"torcao_no_arranjo": {"C1": 1.0}}, {"faixas": (1,)}])
def test_onde_o_continuo_nao_vale_pede_o_arranjo_do_calculo(mais):
    m = _modelo()
    (d,), _av = pm.documentos(m[0], _calculado(m, **mais), m[4])
    ln = _linhas(d)["Lance Térreo, barras"]
    assert ln.atende and ln.requerida == pytest.approx(math.pi, abs=1e-3)
    next(o.ferro for o in d.objetos if o.ferro is not None and o.ferro.uso == "longitudinal"
         and -0.01 < cp._alturas(o.ferro)[0] < 1.0).quantidade = 3
    assert _linhas(d)["Lance Térreo, barras"].atende is False


def test_bitola_longitudinal_trocada_muda_o_estribo_e_o_traspasse(doc):
    f = _barra(doc, *TERREO).ferro
    f.bitola, f.quantidade = 8.0, 6
    e = _linhas(doc)["Lance Térreo, estribos (cm²/m por ramo)"]
    assert _linhas(doc)["Lance Térreo, barras"].atende
    assert e.atende is False and e.requerida == pytest.approx(2.045, abs=1e-3)
    assert _linhas(doc)["Lance Cobertura, estribos (cm²/m por ramo)"].atende                  # as barras de lá não mudaram
    f.bitola, f.quantidade = 25.0, 4
    assert _linhas(doc)["Lance Térreo, estribos (cm²/m por ramo)"].atende is False
    f.bitola = 16.0
    assert _linhas(doc)["Lance Térreo, barras"].adotada == pytest.approx(5.03, abs=0.01)
    f.pontos = [(x, 3.64 if y > 3.0 else y) for x, y in f.pontos]
    a = _barra(doc, -0.40, 0.40).ferro                                       # o arranque também sobe 64 cm
    a.pontos = [(x, 0.64 if y > 0.0 else y) for x, y in a.pontos]
    assert _linhas(doc)["Lance Térreo, barras"].adotada == pytest.approx(8.042, abs=0.01)
    _barra(doc, 3.0, 5.97).ferro.bitola = 16.0                               # no último lance a barra morre no nível
    assert _linhas(doc)["Lance Cobertura, barras"].adotada == pytest.approx(8.042, abs=0.01)


@pytest.mark.parametrize("modelo", ["Prumada inteira", "Lance isolado"])
def test_traspasse_do_pe_com_a_bitola_trocada_em_cima(modelo):
    """ø16 na Cobertura sobre as ø10 do Térreo, que sobem 40 cm: 8,042·40/64 = 5,03. Com elas subindo 64 cm, inteira."""
    m = _modelo()
    docs, _av = pm.documentos(m[0], _calculado(m), m[4], detalhe={"modelo": modelo})
    _barra(docs[-1], 3.0, 5.97).ferro.bitola = 16.0
    assert _linhas(docs[-1])["Lance Cobertura, barras"].adotada == pytest.approx(5.03, abs=0.01)
    if modelo == "Prumada inteira":
        f = _barra(docs[0], *TERREO).ferro
        f.pontos = [(x, 3.64 if y > 3.0 else y) for x, y in f.pontos]
        assert _linhas(docs[0])["Lance Cobertura, barras"].adotada == pytest.approx(8.042, abs=0.01)


def test_traspasse_do_pe_do_terreo_e_o_do_arranque(doc):
    """ø16 no Térreo, alongada para 64 cm em cima: o arranque ø10 segue com 40 cm acima da base, 5,03."""
    f = _barra(doc, *TERREO).ferro
    f.bitola, f.pontos = 16.0, [(x, 3.64 if y > 3.0 else y) for x, y in f.pontos]
    assert _linhas(doc)["Lance Térreo, barras"].adotada == pytest.approx(5.03, abs=0.01)


@pytest.mark.parametrize("canto", ["Canto 1", "Canto 2", "Canto 3", "Canto 4"])
def test_pilar_em_l_tem_a_tabela(canto):
    """L 60 × 60 com 10 ø12,5 (12,27 cm²): sem o método guardado, o pedido é o arranjo; um estribo por retângulo."""
    from test_pilar_armacao_modelo import _modelo_em_l, _resultado_em_l
    ed, p, fund, es = _modelo_em_l(canto)
    (d,), _av = pm.documentos(ed, {(p.id, fund.id): _resultado_em_l()}, es)
    linhas = _linhas(d)
    assert linhas["Lance Cobertura, barras"].requerida == pytest.approx(12.27, abs=0.01)
    assert sum("estribos" in k for k in linhas) == 2 and all(ln.atende for ln in linhas.values())
    alvo = next(o for o in d.objetos if o.ferro is not None and o.ferro.faixa is not None and o.ferro.tipo == "estribo")
    d.objetos.remove(alvo)
    assert [ln.atende for ln in _linhas(d).values()].count(False) == 1


def test_pilar_circular_tem_a_tabela():
    """D = 30 com 6 ø10 (4,71 cm²)."""
    from estructo.concreto.secao.geometria import Concreto, SecaoConcreto
    from estructo.pilares.arranjo_poligonal import ArranjoCircular
    from test_pilar_armacao_modelo import _Esc, _Pil, _Res, _Sec, _Tr, _Ver
    ed, p, fund, ter, es = _modelo()
    p.forma = "Circular"
    arr = ArranjoCircular(10.0, 6, 0.30)
    sec = SecaoConcreto.circular(Concreto(fck=25.0), 0.30, arr.barras(None, cobrimento=0.025, estribo_mm=5.0))
    r = _Pil(_Esc(arr, sec, _Res((_Ver(_Sec(600.0, 0.0, 0.0)),))), _Tr(5.0, 120.0))
    (d,), _av = pm.documentos(ed, {(p.id, fund.id): r, (p.id, ter.id): r}, es)
    linhas = _linhas(d)
    assert len(linhas) == 5 and all(ln.atende for ln in linhas.values())
    assert linhas["Lance Térreo, barras"].requerida == pytest.approx(4.71, abs=0.01)


def test_de_partida_do_tqs_e_inclinado_ficam_sem_a_conferencia():
    m = _modelo()
    (partida,), _av = pm.documentos(m[0])
    assert ca.conferir_documento(partida) == []
    ed, p = m[0], m[1]
    (d,), _av = pm.documentos(ed, _calculado(m), m[4])
    guardado = d.aplicacao.pop("exigido")
    assert guardado
    p.armadura_tqs = {"x": 1}
    pm._guardar_exigido([d], [], None, [p], {})
    assert "exigido" not in d.aplicacao
    pm._guardar_exigido([d], [], None, [SimpleNamespace(id=p.id, inclinado=True)], {})
    assert "exigido" not in d.aplicacao


def test_gravar_reabrir_e_gerar_de_novo_e_o_mesmo_calculo(_base, doc):
    from estructo.aplicacoes import detalhar
    from estructo.desenho import documento as dd
    m, _d = _base
    volta = dd.de_dict(json.loads(json.dumps(dd.para_dict(doc))))
    assert ca.conferir_documento(volta) == ca.conferir_documento(doc)
    (outro,), _av = pm.documentos(m[0], _calculado(m), m[4])
    assert detalhar.mesmo_calculo(doc, outro)


def test_central_aponta_o_pilar(_base, doc):
    m, _d = _base
    _barra(doc, *TERREO).ferro.quantidade = 2
    ed = m[0]
    antes = ed.documentos
    ed.documentos = [doc]
    try:
        (a,) = ca.avisos_de_detalhes(None, ed)
    finally:
        ed.documentos = antes
    assert a.codigo == "ARM-01" and "Lance Térreo, barras" in str(vars(a)) and m[1].id in vars(a).values()


def test_a_busca_com_as_mais_solicitadas_da_o_mesmo_as_necessario(monkeypatch):
    """`as_necessario` com 2 seções na bisseção ou com todas: o mesmo resultado, também quando a que governa com menos aço
    não está entre as mais solicitadas do arranjo cheio."""
    from estructo.pilares import as_necessario as an
    r = _resultado([(300.0, 0.0, 6.0), (640.0, 0.0, 1.0), (100.0, 0.0, 7.0), (450.0, 8.0, 2.0), (690.0, 0.0, 0.0), (0.0, 0.0, 6.0)])
    achados = set()
    for n in (1, 2, 100):
        monkeypatch.setattr(an, "SECOES_NA_BUSCA", n)
        achados.add(an.as_necessario(r.escolha).as_calc)
    assert len(achados) == 1


def test_lance_isolado_confere_cada_detalhe(_base):
    m, _d = _base
    docs, _av = pm.documentos(m[0], _calculado(m), m[4], detalhe={"modelo": "Lance isolado"})
    assert [next(iter(_linhas(d))) for d in docs] == ["Lance Térreo, barras", "Lance Cobertura, barras"]
    assert all(ln.atende for d in docs for ln in _linhas(d).values())
    assert ca._elemento_do_detalhe(m[0], docs[1])[0] == m[1].id


def test_bitola_trocada_sob_as_esperas():
    """60 × 60 sobre 60 × 60 sobre 40 × 40, 8 ø10 em cima e no meio: na redução as ø10 do meio param no nível e as de cima
    descem como esperas. Com 4 ø16 no meio, o traspasse feito para ø10 vale 10/16: 8,042·10/16 = 5,03 < 6,28 do arranjo."""
    from estructo.modelo import Pavimento
    from estructo.pilares.arranjos import ArranjoRetangular
    from estructo.pilares.contrato import EsforcoPilar
    from test_pilar_armacao_modelo import _Esc, _Pil, _Res, _Sec, _Tr, _Ver, Concreto, SecaoConcreto
    from tests.test_portico_espacial import _pilar, _projeto
    _p, ed = _projeto([Pavimento("Fundação", 0.0, 3.0, "Fundação"), Pavimento("T1", 3.0, 3.0, "Tipo"),
                       Pavimento("T2", 6.0, 3.0, "Tipo"), Pavimento("Cobertura", 9.0, 3.0, "Cobertura")])
    pav = ed.pavimentos
    p = _pilar(ed, "P1", 0.0, 0.0, 0.6, 0.6, pav[0], pav[2])
    p.cobrimento, p.fck = 0.025, 25.0
    res, es = {}, []
    for i, (lance, lado, phi) in enumerate(zip(p.lances, (0.6, 0.6, 0.4), (16.0, 10.0, 10.0))):
        lance.b = lance.h = lado
        arr = ArranjoRetangular(4, 2, phi)
        sec = SecaoConcreto.retangular(Concreto(fck=25.0), lado, lado, arr.barras(lado, lado, cobrimento=0.025, estribo_mm=5.0))
        res[p.id, pav[i + 1].id] = _Pil(_Esc(arr, sec, _Res((_Ver(_Sec(600.0, 0.0, 0.0)),))), _Tr(5.0, 120.0))
        es += [EsforcoPilar(p.id, pav[i + 1].id, est, 3.0 * i + dz, "C1", "ELU", "Estructo", N=600.0)
               for est, dz in (("base", 0.0), ("topo", 3.0))]
    (d,), _av = pm.documentos(ed, res, es)
    assert all(ln.atende for ln in _linhas(d).values())
    f = next(o.ferro for o in d.objetos if o.ferro is not None and o.ferro.uso == "longitudinal"
             and abs(cp._alturas(o.ferro)[0] - 3.0) < 0.05)
    f.bitola, f.quantidade = 16.0, 4
    ln = _linhas(d)["Lance T2, barras"]
    assert ln.atende is False and ln.adotada == pytest.approx(5.03, abs=0.01) and ln.requerida == pytest.approx(6.28, abs=0.01)
