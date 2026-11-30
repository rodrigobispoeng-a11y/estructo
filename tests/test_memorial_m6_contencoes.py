"""M.6 (28/11/2026): memória de cálculo dos muros de arrimo e das cortinas de estacas passo a passo, pelo resultado do
cálculo (motor do MuroCalc), com o passo que não atende apontado (pedido do Eng. Rodrigo). A memória não calcula:
escreve o que o motor verificou, em tf e com vírgula decimal.

Oráculos à mão (sem o código):
- Muro T1 do `test_muro_p6c8a` com drenagem eficaz: M_estab = 111,525 e M_tomb = 42 kN·m/m → FS tombamento 2,66 ≥ 2,00;
  FS deslizamento = 101,4·tg 20°/37 = 0,997 < 1,50; os momentos e forças da razão em tf (111,525/9,80665 = 11,37 e
  42/9,80665 = 4,28 tf·m/m; ΣEh = 37/9,80665 = 3,77 tf/m) (NÃO ATENDE, passo «Estabilidade externa»); σmáx = 100,3875 kPa =
  100,3875/9,80665 = 10,24 tf/m² ≤ σadm = 200/9,80665 = 20,39 tf/m².
- Fuste: VSd = 43,218 kN/m = 4,41 tf/m e VRd1 = 110,985 kN/m = 11,32 tf/m (os dois lados na mesma unidade).
- Cortina CE1 do `test_cortina_p6h2`: Md = 336,0 kN·m = 34,26 tf·m e MRd = 338,7 kN·m = 34,54 tf·m; o deslocamento do
  topo δ ≈ 140,4 mm > 90,0 mm (3·H/200, H = 6 m) não atende, na seção de geotecnia do trecho.
"""
from __future__ import annotations

import math

import pytest

from estructo import memoria as me

KN_TF = 9.80665


def _verif(m, titulo_inicio, nome):
    sec = next(s for s in m.secoes if s.titulo.startswith(titulo_inicio))
    vs = [b for b in sec.blocos if isinstance(b, me.Verificacao) and b.nome == nome]
    assert vs, (titulo_inicio, nome, [b.nome for b in sec.blocos if isinstance(b, me.Verificacao)])
    return vs[0]


def _br(v, casas=2):
    return f"{v:.{casas}f}".replace(".", ",")


@pytest.fixture(scope="module")
def muro():
    from estructo.fundacoes.muros import central as mc
    from tests.test_muro_p6c8a import _caso
    ed, m = _caso(drenagem_eficaz=True)
    return ed, m, mc.calcular_muro(None, ed, m)


@pytest.fixture(scope="module")
def cortina():
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent))
    from test_cortina_p6h2 import _caso, _gama_na_ficha

    from estructo.fundacoes.cortinas import dimensionamento as dc
    proj, ed, c = _caso()
    _gama_na_ficha(proj, ed)
    return proj, ed, c, dc.dimensionar_cortina(ed, c, proj)


def test_texto_do_motor_em_portugues_para_tf():
    from estructo.fundacoes.muros.memoria_muro import texto_pt
    assert texto_pt("VSd = 43,22 ≤? VRd1 = 110,99 kN/m (y = 0,30 m)", True) == \
        f"VSd = {_br(43.22 / KN_TF)} ≤ VRd1 = {_br(110.99 / KN_TF)} tf/m (y = 0,30 m)"
    assert texto_pt("σmáx = 100,39 kPa <= σadm = 200,00 kPa", True) == \
        f"σmáx = {_br(100.39 / KN_TF)} tf/m² ≤ σadm = {_br(200 / KN_TF)} tf/m²"
    assert texto_pt("Md = 336,0 kN·m ≤? MRd = 338,7 kN·m", False) == \
        f"Md = {_br(336.0 / KN_TF)} tf·m × MRd = {_br(338.7 / KN_TF)} tf·m"
    assert texto_pt("C = 249,2 kN/estaca", True) == f"C = {_br(249.2 / KN_TF)} tf/estaca"
    assert texto_pt("wk = 0,149 ≤? 0,3 mm", True) == "wk = 0,149 ≤ 0,3 mm"          # sem força: fica
    assert texto_pt("Md = 44,57 kN·m/m", True) == f"Md = {_br(44.57 / KN_TF)} tf·m/m"


def test_muro_estabilidade_contra_a_conta_a_mao(muro):
    from estructo.fundacoes.muros import memoria_muro as mm
    ed, m, r = muro
    mem = mm.memoria_do_muro(ed, m, r)
    assert mem.elemento == "Muro M1" and mem.categoria == "Contenções"
    assert mem.secoes[0].titulo.startswith("Dados")
    tomb = _verif(mem, "Estabilidade externa", "FS tombamento")
    # momentos de 111,525 e 42 kN·m/m em tf·m/m, com a unidade escrita (a razão não muda)
    assert tomb.situacao == me.ATENDE
    assert (f"FS = {_br(111.53 / KN_TF)}/{_br(42.0 / KN_TF)} = 2,66 (mín. 2,00; momentos em tf·m/m)"
            in tomb.calculo)
    desl = _verif(mem, "Estabilidade externa", "FS deslizamento")
    fs = 101.4 * math.tan(math.radians(20.0)) / 37.0
    assert desl.situacao == me.NAO_ATENDE and f"= {_br(fs)} (mín. 1,50; forças em tf/m)" in desl.calculo
    assert f"ΣEh {_br(37.0 / KN_TF)}" in desl.calculo                     # ΣEh = 37 kN/m
    sig = _verif(mem, "Estabilidade externa", "Tensão na base σmáx")
    assert f"σmáx = {_br(100.3875 / KN_TF)} tf/m²" in sig.calculo and f"σadm = {_br(200 / KN_TF)} tf/m²" in sig.calculo
    assert "NBR 11682" in desl.referencia
    k_est = 1 + [s.titulo for s in mem.secoes].index(next(s.titulo for s in mem.secoes
                                                          if s.titulo.startswith("Estabilidade externa")))
    falhas = mem.falhas()
    assert [(k, v.nome) for k, _t, v in falhas] == [(k_est, "FS deslizamento")]
    assert mem.situacao == me.NAO_ATENDE


def test_muro_fuste_e_base_em_tf(muro):
    from estructo.fundacoes.muros import memoria_muro as mm
    ed, m, r = muro
    mem = mm.memoria_do_muro(ed, m, r)
    cort = _verif(mem, "Fuste", "Cortante sem armadura transversal")
    assert f"VSd = {_br(43.218 / KN_TF)} ≤ VRd1 = {_br(110.98548 / KN_TF)} tf/m" in cort.calculo
    assert cort.referencia.startswith("NBR 6118:2026") and cort.situacao == me.ATENDE
    flex = _verif(mem, "Fuste", "Flexão — face do aterro")
    assert "As,nec = 7,32 cm²/m" in flex.calculo and "8,18 cm²/m" in flex.calculo
    titulos = [s.titulo for s in mem.secoes]
    for t in ("Base: ponta", "Base: talão", "Armaduras adotadas"):
        assert any(x.startswith(t) for x in titulos), (t, titulos)
    assert "kN" not in " ".join(v.calculo for v in mem.verificacoes())
    # as contas do motor (memória linha a linha) ficam no Completo
    assert any(isinstance(b, me.Paragrafo) and b.completo for s in mem.secoes for b in s.blocos)


def test_muro_com_erro_fica_nao_verificado(muro):
    from estructo.fundacoes.muros import central as mc
    from estructo.fundacoes.muros import dimensionamento as dm
    from estructo.fundacoes.muros import estabilidade as es
    from estructo.fundacoes.muros import memoria_muro as mm
    ed, m, _r = muro
    r = mc.ResultadoMuro(es.ResultadoEstabilidade(erro="falta o solo"), dm.ResultadoDimensionamento(erro="falta o solo"))
    mem = mm.memoria_do_muro(ed, m, r)
    assert mem.situacao == me.NAO_VERIFICADO and any("falta o solo" in p for p in mem.pendencias)


def test_cortina_estaca_e_deslocamento(cortina):
    from estructo.fundacoes.muros import memoria_muro as mm
    _proj, ed, c, r = cortina
    mem = mm.memoria_da_cortina(ed, c, r)
    assert mem.elemento == "Cortina CE1" and mem.categoria == "Contenções"
    flex = _verif(mem, "Trecho T1: estaca", "Flexão — seção circular")
    assert f"Md = {_br(336.0 / KN_TF)} tf·m ≤ MRd = {_br(338.7 / KN_TF)} tf·m" in flex.calculo
    desl = _verif(mem, "Trecho T1: geotecnia", "Deslocamento do topo (estimativa)")
    assert desl.situacao == me.NAO_ATENDE and "140,4 mm" in desl.calculo and "90,0 mm" in desl.calculo
    assert {v.nome for _k, _t, v in mem.falhas()} == {"Deslocamento do topo (estimativa)"}
    assert any(s.titulo.startswith("Trecho T1: viga de coroamento") for s in mem.secoes)
    dados = mem.secoes[0]
    texto = " ".join(str(v) for b in dados.blocos if isinstance(b, me.ChaveValor) for _k, v in b.pares)
    t = r.trechos[0]
    assert f"{_br(t.ficha)} m" in texto and "20 Ø16" in texto and f"{_br(t.Md / KN_TF)} tf·m" in texto


def test_memorial_do_edificio_e_da_selecao(muro, cortina, tmp_path):
    from estructo.aplicacoes import do_modelo as dmo
    from estructo.aplicacoes import memorias as mmo
    from estructo.aplicacoes import muro_desenho as md
    from estructo.desenho import emitir
    from estructo.modelo import Projeto
    ed, m, r = muro
    doc = md.novo(dmo.dados_do_muro(m, r))
    ed.documentos.append(doc)
    try:
        sem, _ = mmo.memorias_do_edificio(ed)
        assert [x.elemento for x in sem] == ["Muro M1"] and sem[0].secoes[0].titulo != "Dados do muro"   # do detalhe
        com, _ = mmo.memorias_do_edificio(ed, processamentos={"muros": {m.id: r}})
        assert [x.elemento for x in com] == ["Muro M1"] and com[0].secoes[0].titulo == "Dados do muro"
        caminho = tmp_path / "sel.pdf"
        avisos = emitir.memorial_da_selecao(Projeto(edificios=[ed]), ed, [doc.id], caminho,
                                            processamentos={"muros": {m.id: r}})
        assert caminho.exists() and not [a for a in avisos if "Nenhum" in a]
    finally:
        ed.documentos.remove(doc)
    _proj, edc, c, rc = cortina
    ms = mmo.memorias_de_contencoes(edc, {"cortinas": {c.id: rc}})
    assert [x.elemento for x in ms] == ["Cortina CE1"]
