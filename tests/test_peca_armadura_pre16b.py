"""PRE.16b (24/12/2026, D-2820): a prancha de armadura do pilar pré-moldado por peça inteira.

Contas à mão com o pórtico da PRE.4a (pilar 40 × 40, 25 kN/m³) e cobrimento de 2,5 cm:
- peça de 4,60 m: barra = 460 − 2 × 2,5 = 455 cm; estribos c/12 em 4,55 m: 4,55 / 0,12 = 37,9 → 38 vãos, 39 estribos;
- peça de 14,80 m: 1480 − 5 = 1475 cm não cabe na barra de 12 m: 1200 + (275 + traspasse);
- alça a 0,20 × 4,60 = 0,92 → 0,90 m; furo a 0,17 × 4,60 = 0,78 → mínimo 0,90 m, junto da alça → 0,90 + 0,20 = 1,10 m.
"""
import pytest
from test_peca_pre_moldada_pre4 import portico

from estructo.aplicacoes import detalhar
from estructo.aplicacoes import peca_pre_moldada_armadura as pa
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import pilar_detalhe as pdt
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import relacao_prancha as rp
from estructo.modelo import Criterio
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.pilares import peca_unica as pu
from estructo.pilares.arranjos import ArranjoRetangular


def _edificio(altura=4.0, embutido=0.60, b=0.40, h=0.40):
    p, e = portico(embutido=embutido)
    e.pavimentos[1].cota = altura
    for x in e.pavimentos:
        x.pe_direito = altura
    for q in e.pilares:
        for lc in q.lances:
            lc.b, lc.h = b, h
    return p, e


def _pecas(e):
    return [x for x in pc.pecas(e) if x.elemento == "pilar"]


def _documento(e, arranjo, faixas, phi=8.0, criterios=()):
    pecas = _pecas(e)
    d = pa.dados_da_peca(e, pecas[0])
    trechos = [(a, d.comprimento if b is None else b, s) for a, b, s in faixas]
    return pa.documento(e, [pa._montar(e, x, d, 40.0, arranjo, phi, trechos, "CA-50") for x in pecas], criterios)


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Texto"]


def _corrido(doc):
    return " ".join(_textos(doc))


def _ferros(doc):
    return [o.ferro for o in doc.objetos if o.ferro is not None and o.ferro.quantidade]


@pytest.fixture(scope="module")
def processado():
    p, e = _edificio()
    res, esf, _av = pm.dimensionar(p, e)
    return p, e, res, esf


def test_alcas_e_furo_de_5_em_5_e_afastados():
    _p, e = _edificio()
    assert pc.pontos_do_pilar(e, 4.60) == pytest.approx((0.90, 1.10))
    assert pc.pontos_do_pilar(e, 14.80) == pytest.approx((2.95, 2.45))      # 2,96 e 0,1667 × 14,80 = 2,467 (D-2974)
    assert pc.pontos_do_pilar(e, 30.0)[1] == pytest.approx(3.50)            # o máximo do critério


def test_barra_inteira_e_um_espacamento():
    _p, e = _edificio()
    doc = _documento(e, ArranjoRetangular(3, 3, 16.0), [(0.0, None, 12.0)])
    textos = _corrido(doc)
    assert "C=455" in textos and "traspasse" not in textos
    assert {(f.marca, f.comprimento_cm) for f in _ferros(doc) if f.marca == 1} == {(1, 455)}
    assert pdt.sobreposicoes(doc) == []


def test_barra_emendada_e_faixas_diferentes():
    _p, e = _edificio(14.0, 0.80)
    doc = _documento(e, ArranjoRetangular(4, 3, 20.0), [(0.0, 5.0, 20.0), (5.0, 9.0, 10.0), (9.0, None, 20.0)])
    textos = _corrido(doc)
    traspasse = next(int(t.rsplit(" ", 2)[1]) for t in _textos(doc) if "traspasse de" in t)
    assert "C=1200" in textos and f"C={1475 + traspasse - 1200}" in textos
    assert "C/10" in textos and "C/20" in textos and "(400)" in textos
    assert pdt.sobreposicoes(doc) == []


def test_faixa_curta_no_pe_nao_encosta_nos_textos():
    _p, e = _edificio(13.15, 0.75, 0.40, 0.45)
    doc = _documento(e, ArranjoRetangular(5, 4, 25.0), [(0.0, 0.75, 10.0), (0.75, None, 15.0)])
    alto = {(o.anotacao.texto, round(o.anotacao.pontos[0][0], 3)) for o in doc.objetos if o.anotacao is not None
            and o.anotacao.tipo == "Texto" and o.anotacao.pontos[0][1] < 1.0 and o.anotacao.angulo > 0.1}
    xs = sorted(x for t, x in alto if t in ("C/10", "(72)", "1:50"))
    assert len(xs) == 3 and xs[1] - xs[0] >= 0.1 and xs[2] - xs[1] >= 0.1        # letra de 2 mm em 1:50
    assert pdt.sobreposicoes(doc) == []


def test_relacao_da_prancha_conta_as_pecas_iguais():
    """3 pilares iguais: 3 × 8 = 24 barras de 455 cm e 3 × 39 = 117 estribos; a fôrma ao lado não soma aço."""
    _p, e = _edificio()
    doc = _documento(e, ArranjoRetangular(3, 3, 16.0), [(0.0, None, 12.0)])
    assert doc.multiplicador == 3
    por_marca = {}
    for f in _ferros(doc):
        por_marca[f.marca] = por_marca.get(f.marca, 0) + f.quantidade * getattr(f, "grupos", 1)
    assert por_marca == {1: 8, 2: 39}


def test_forma_ao_lado_e_opcao():
    _p, e = _edificio()
    arr, faixa = ArranjoRetangular(3, 3, 16.0), [(0.0, None, 12.0)]
    assert "Vista 1" in _corrido(_documento(e, arr, faixa))
    crit = [Criterio("pre_moldados_forma_com_armadura", False, "edifício", e.id)]
    sem = _documento(e, arr, faixa, criterios=crit)
    assert "Vista 1" not in _corrido(sem) and "Concreto: fck" in _corrido(sem)


def test_niveis_sem_repetir_e_calice_fora_do_nivel_da_secao():
    _p, e = _edificio()
    doc = _documento(e, ArranjoRetangular(3, 3, 16.0), [(0.0, None, 12.0)])
    numeros = [n.numero for n in doc.niveis]
    assert len(numeros) == len(set(numeros))
    assert {o.nivel for o in doc.objetos} <= set(numeros)
    titulos = {n.numero: n.nome for n in doc.niveis}
    assert any(o.nivel == pa.N_CALICE for o in doc.objetos) and titulos[pa.N_CALICE] == "Trecho no cálice"
    assert titulos[pd.N_CALICE] == dict(pdt.NIVEIS)[pd.N_CALICE]            # na armadura, o 231 é da seção do pilar


def test_quadro_da_altura_da_peca_na_escala_da_forma():
    """4,60 m em 1:50 = 9,2 cm de papel; a fôrma ao lado na mesma altura, sem outro título."""
    _p, e = _edificio()
    doc = _documento(e, ArranjoRetangular(3, 3, 16.0), [(0.0, None, 12.0)])
    textos = _textos(doc)
    assert doc.escala == 50 and {"PP1", "3X", "P1-P2-P3", "1:50", "1:25"} <= set(textos) and textos.count("P1-P2-P3") == 1
    alturas = [max(y for _x, y in o.primitiva.pontos) for o in doc.objetos
               if o.primitiva is not None and o.nivel in (pd.N_SECAO, pdt.N_INDICACAO) and len(o.primitiva.pontos) >= 4]
    assert sum(abs(a - 4.60) < 1e-6 for a in alturas) >= 3               # o quadro e as duas vistas


def test_secao_na_posicao_da_planta():
    """40 × 60: a largura 40 em cima e a altura 60 em pé, como no corte da fôrma."""
    _p, e = _edificio(b=0.40, h=0.60)
    doc = _documento(e, ArranjoRetangular(3, 4, 16.0), [(0.0, None, 12.0)], criterios=[
        Criterio("pre_moldados_forma_com_armadura", False, "edifício", e.id)])
    contorno = next(o.primitiva.pontos for o in doc.objetos if o.primitiva is not None and o.nivel == pdt.N_PILAR)
    xs, ys = zip(*contorno)
    assert (max(xs) - min(xs), max(ys) - min(ys)) == (pytest.approx(0.80), pytest.approx(1.20))        # 1:25 em 1:50


def test_folha_nao_repete_a_forma(processado):
    p, e, res, esf = processado
    proc = type("Proc", (), {"resultados": res, "esforcos": esf})()
    docs = detalhar._pilares(p, e, proc)[0] + pd.documentos(e)
    guardados, e.documentos = e.documentos, docs
    try:
        livres = [d.nome for x in gf._livres(e, gf.PRE_MOLDADOS, None).values() for d in x]
        assert livres == ["P1=P2=P3", "V1-1"]
        titulos = [rp._marca(d) for d in docs]
        assert titulos == ["PP1", "", ""]
    finally:
        e.documentos = guardados


def test_do_modelo_agrupa_e_atende_as_fases(processado):
    _p, e, _res, esf = processado
    docs, avisos, feitos = pa.documentos(e, esf)
    assert [d.nome for d in docs] == ["P1=P2=P3"] and avisos == []
    assert feitos == {q.id for q in e.pilares}
    for v in docs[0].aplicacao["icamento"]:
        assert v["msd"] <= v["mrd"] and v["sigma"] <= v["limite"]


def test_detalhar_troca_os_lances_pela_peca(processado):
    p, e, res, esf = processado
    proc = type("Proc", (), {"resultados": res, "esforcos": esf})()
    docs, _av = detalhar._pilares(p, e, proc)
    assert [(d.nome, d.aplicacao.get("peca_pre_moldada")) for d in docs] == [("P1=P2=P3", True)]
    um, _av = detalhar._pilares(p, e, proc, so_do_detalhe="P1=P2=P3")
    assert [d.nome for d in um] == ["P1=P2=P3"]


def test_moldado_no_local_nao_muda(processado):
    _p, _e, _res, esf = processado
    _q, outro = portico(tipo="Convencional")
    assert pa.documentos(outro, esf) == ([], [], set())


def test_secao_nao_coberta_sai_por_lance_com_aviso(processado, monkeypatch):
    p, e, res, esf = processado
    original = pa.dados_da_peca

    def so_p1(edificio, peca, criterios=()):
        if peca.nome == "P1":
            raise pu.PecaNaoCoberta("seção de teste")
        return original(edificio, peca, criterios)
    monkeypatch.setattr(pa, "dados_da_peca", so_p1)
    proc = type("Proc", (), {"resultados": res, "esforcos": esf})()
    docs, avisos = detalhar._pilares(p, e, proc)
    assert sorted((d.nome, bool(d.aplicacao.get("peca_pre_moldada"))) for d in docs) == [("P1", False), ("P2=P3", True)]
    assert any("P1: sem a armadura única" in a for a in avisos)


def test_pilar_que_nao_atende_nunca_sai_armado(processado):
    """Vx = 1500 kN no 40 × 40 esmaga a biela: VRd2 = 0,27·(1 − 40/250)·(40000/1,4)·0,40·0,35 = 907 kN."""
    import copy

    from estructo.pilares.dimensionamento import dimensionar_lance_do_modelo
    p, e, _res, esf = processado
    fortes = [copy.replace(x, Vx=1500.0) for x in esf]
    docs, avisos, feitos = pa.documentos(e, fortes)
    assert (docs, feitos) == ([], set()) and len(avisos) == 3 and all("não atende" in a for a in avisos)
    ruins = {}
    for q in e.pilares:
        for lance in {x.lance for x in fortes if x.pilar == q.id}:
            ruins[(q.id, lance)] = dimensionar_lance_do_modelo(e, q, lance, [x for x in fortes if x.pilar == q.id
                                                                            and x.lance == lance])
    proc = type("Proc", (), {"resultados": ruins, "esforcos": fortes})()
    docs, _av = detalhar._pilares(p, e, proc)
    assert docs and all(d.aplicacao.get("tipo") == "impossivel_dimensionar" for d in docs)
    # a Central recusa e a peça passaria: vale a Central
    assert pa.documentos(e, esf, resultados=ruins)[2] == set()


def test_falta_de_um_lance_nos_esforcos_nao_deixa_vao_sem_estribo(processado):
    """Lances de 0 a 4 e de 8 a 12 m: sem o do meio, a peça não sai armada."""
    import copy
    _p, e, _res, esf = processado
    p1 = e.pilares[0]
    meus = [x for x in esf if x.pilar == p1.id]
    altos = [copy.replace(x, lance=x.lance + "#3", cota=x.cota + 8.0) for x in meus]
    docs, avisos, feitos = pa.documentos(e, meus + altos)
    assert (docs, feitos) == ([], set()) and any("P1" in a and "falta o esforço" in a for a in avisos)


def test_pavimento_isolado_so_traz_as_pecas_dos_pilares_dele(processado):
    """G.9: no detalhamento de uma planta, a peça pré-moldada sai se algum pilar do grupo passa por ela."""
    p, e, res, esf = processado
    proc = type("Proc", (), {"resultados": res, "esforcos": esf})()
    todas = [d.nome for d in detalhar._pilares(p, e, proc)[0] if d.aplicacao.get("peca_pre_moldada")]
    do_pilar = {e.pilares[0].lances[0].pavimento_id}
    assert todas and [d.nome for d in detalhar._pilares(p, e, proc, pavimentos=do_pilar)[0]
                      if d.aplicacao.get("peca_pre_moldada")] == todas
    assert [d for d in detalhar._pilares(p, e, proc, pavimentos={"outra"})[0]] == []
