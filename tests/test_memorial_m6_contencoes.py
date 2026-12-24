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


def test_os_termos_da_conta_vao_a_tf_com_o_resultado():
    """Revisão do código (24/12/2026): o motor escreve a unidade só no fim da conta; os termos ficavam em kN com o resultado
    em tf («1,00·12,45 = 1,27 tf·m/m»). À mão, dividindo por 9,80665: 12,45 → 1,27; 134,66 → 13,73; 107,73 → 10,99 e
    13,73 − 10,99·0,267 = 10,80; 239,01 → 24,37; 670,0 → 68,32; 114,3 → 11,66; 130,4 → 13,30; 101,40 → 10,34 (·tg 20° = 3,76)."""
    from estructo.fundacoes.muros.memoria_muro import texto_pt
    casos = {
        "Md = γn·M = 1,00·12,45 = 12,45 kN·m/m (x)": "Md = γn·M = 1,00·1,27 = 1,27 tf·m/m (x)",
        "V − q·(Ø/2 + d/2) = 134,66 − 107,73·(0,150 + 0,117) = 105,91 kN; na face: 118,50 kN":
            "V − q·(Ø/2 + d/2) = 13,73 − 10,99·(0,150 + 0,117) = 10,80 tf; na face: 12,08 tf",
        "VSd = 239,01 ≤? VRd3 = 445,32 e VRd2 = 1671,00 kN; Asw/s = 12,47 ≥ 11,59 cm²/m":
            "VSd = 24,37 ≤ VRd3 = 45,41 e VRd2 = 170,39 tf; Asw/s = 12,47 ≥ 11,59 cm²/m",
        "d = 42,30 cm → VRd2 = 670,0, Vc = 114,3, Vsw = 130,4, VRd3 = 244,7 kN":
            "d = 42,30 cm → VRd2 = 68,32, Vc = 11,66, Vsw = 13,30, VRd3 = 24,95 tf",
        "N·tg(k1·φ') = 101,40·tg(1,000·20,0°) = 36,91 kN/m": "N·tg(k1·φ') = 10,34·tg(1,000·20,0°) = 3,76 tf/m",
        "qu = 10,00 + 20,00 + 30,00 = 60,00 kPa; FS = qu/σmáx = 60,00/30,00 = 2,00":
            "qu = 1,02 + 2,04 + 3,06 = 6,12 tf/m²; FS = qu/σmáx = 6,12/3,06 = 2,00",
        "VSd = 100,0 kN ≤? VRd3 = Vc0 + Vsw = 80,0 + 40,0 = 120,0 kN":
            "VSd = 10,20 tf ≤ VRd3 = Vc0 + Vsw = 8,16 + 4,08 = 12,24 tf",
        "nh = 2200 kN/m³; EI = 83662 kN·m²/estaca": "nh = 224,34 tf/m³; EI = 8531,15 tf·m²/estaca",
        # uma vez só cada número, e o que não é força fica
        "VSd = 90,00 > VRd2 = 80,00 kN (biela)": "VSd = 9,18 > VRd2 = 8,16 tf (biela)",
        "L = 6,00 + 1,00 = 7,00 m; VRd1 = τRd·k·(1,2 + 40ρ1)·b·d": "L = 6,00 + 1,00 = 7,00 m; VRd1 = τRd·k·(1,2 + 40ρ1)·b·d",
    }
    for motor, memoria in casos.items():
        assert texto_pt(motor, True) == memoria


@pytest.mark.parametrize("estacas", (False, True))
def test_a_conta_do_momento_da_base_fecha_na_memoria(estacas):
    """Em toda linha «Md = γn·M = a·b = c» da memória do muro, a·b dá c (arredondamento de 0,01)."""
    import re

    from estructo.fundacoes.muros import central as mc
    from estructo.fundacoes.muros import memoria_muro as mm
    from estructo.modelo import muros as mu
    from tests.test_muro_p6c8a import _caso
    ed, m = _caso(**({"estacas": mu.EstacasMuro(compressao=300.0, horizontal=60.0)} if estacas else {}))
    mem = mm.memoria_do_muro(ed, m, mc.calcular_muro(None, ed, m))
    texto = " ".join(b.texto for s in mem.secoes for b in s.blocos if isinstance(b, me.Paragrafo))
    achados = re.findall(r"γn·M = ([\d,]+)·([\d,]+) = ([\d,]+) tf·m/m", texto)
    assert len(achados) >= 2
    for a, b, c in achados:
        a, b, c = (float(x.replace(",", ".")) for x in (a, b, c))
        assert a * b == pytest.approx(c, abs=0.011)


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
