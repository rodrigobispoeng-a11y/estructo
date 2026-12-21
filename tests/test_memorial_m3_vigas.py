"""M.3 (28/11/2026): memória de cálculo da viga seção a seção e vão a vão (estilo das memórias do CYPE 3D), com o
passo que não atende apontado no memorial (pedido do Eng. Rodrigo).

A memória não calcula: escreve o resultado do processamento do pavimento. Os oráculos são contas à mão, sem o código.

Caso A: `test_fatia_viga_grelha.caso(q=20)`, V1 20 × 50 biapoiada em P1 e P2 (20 × 20), L = 5,00 m entre eixos, C30,
CA-50, 20 kN/m.
- Md do vão = 1,4·2·M_MEIO (conferido em test_fatia_viga_grelha).
- 17.3.5.2.4: As,máx = 0,04·Ac = 0,04·20·50 = 40,00 cm².
- 17.4.1.1.1: Asw,mín = 0,2·fctm/fywk·bw; fctm = 0,3·30^(2/3) = 2,896 MPa →
  0,2·2,896/500·20 cm = 0,02317 cm²/cm = 2,32 cm²/m.
- 17.4.2.2: VRd2 = 0,27·(1 − 30/250)·(30/1,4)·bw·d, com o d da seção (o d depende do arranjo; é o do resultado).
- 13.3: ℓef = 4,80 + 2·mín(0,10; 0,15) = 5,00 m; limite ℓ/250 = 2,00 cm.

Caso B: o mesmo com 150 kN/m. VSd ≈ 1,4·150·(5,00/2 − apoio) > VRd2 ≈ 465 kN; Md ≈ 1,4·150·25/8 = 656 kN·m pede
armadura dupla acima de 4 % de Ac. Passos que não atendem: a armadura máxima do vão (seção 2), a biela (seção 5) e a
flecha (seção 6).
"""
from __future__ import annotations

import re

import pytest
from test_fatia_viga_grelha import M_MEIO, caso

from estructo import memoria as me
from estructo.vigas import memoria_viga as mv
from estructo.vigas import processamento as pr

# D-2250/D-2251: oráculos à mão pela norma (wk = a menor; mínimo da T sobre Ac)
pytestmark = pytest.mark.usefixtures("vigas_norma_antes_d2250", "vigas_materiais_classe_antes_d2429")

KN_TF = 9.80665


def _memoria(q):
    proj, ed, ter, v = caso(q=q)
    proc = pr.processar_pavimento(proj, ed, ter.id)
    return proj, ed, ter, proc, mv.memoria_da_viga(proc.vigas[v.id], ter.id, ter.nome)


@pytest.fixture(scope="module")
def caso_a():
    return _memoria(20.0)


def _verif(sec, nome):
    return next(b for b in sec.blocos if isinstance(b, me.Verificacao) and b.nome == nome)


def test_secoes_do_passo_a_passo(caso_a):
    *_, m = caso_a
    assert [s.titulo for s in m.secoes] == [
        "Dados da viga", "Vão 1: flexão (17.2.2 e 17.3.5.2)", "Apoio P1: flexão (17.2.2 e 17.3.5.2)",
        "Apoio P2: flexão (17.2.2 e 17.3.5.2)", "Vão 1: força cortante (17.4 e 18.3.3.2)",
        "Vão 1: flecha (17.3.2.1 e 13.3)", "Abertura de fissuras (17.3.3.2 e 13.4)",
        "Ancoragem nos apoios extremos (9.4.2.5 e 18.3.2.4)"]
    assert m.categoria == "Vigas" and m.elemento == "Viga V1 (Térreo)" and m.situacao == me.ATENDE


def test_flexao_do_vao(caso_a):
    *_, m = caso_a
    sec = m.secoes[1]
    pares = dict(next(b for b in sec.blocos if isinstance(b, me.ChaveValor)).pares)
    md = 1.4 * 2 * M_MEIO / KN_TF
    assert pares["Md"].startswith(f"{md:.2f}".replace(".", ",") + " tf·m")
    vmax = _verif(sec, "Armadura longitudinal máxima")
    assert vmax.resistente == pytest.approx(0.04 * 20 * 50) and "As,máx = 40,00 cm²" in vmax.calculo
    assert vmax.expressao == "As + As′ ≤ As,máx = 0,04·Ac" and vmax.situacao == me.ATENDE


def test_cortante_17_4(caso_a):
    _p, _e, _t, proc, m = caso_a
    sec = m.secoes[4]
    d = next(iter(proc.vigas.values())).dimensionamento.cortante[0].cortante.d          # cm
    vrd2 = 0.27 * (1 - 30 / 250) * (30 / 1.4 / 10) * 20 * d                              # kN
    v = _verif(sec, "Compressão da biela")
    assert v.resistente == pytest.approx(vrd2 / KN_TF, rel=1e-6) and v.unidade == "tf"
    assert f"VRd2 = {vrd2 / KN_TF:.2f}".replace(".", ",") in v.calculo
    fctm = 0.3 * 30 ** (2 / 3)
    asw_min = 0.2 * fctm / 500 * 20 * 100                                                  # cm²/m
    assert asw_min == pytest.approx(2.317, abs=1e-3)
    pares = dict(next(b for b in sec.blocos if isinstance(b, me.ChaveValor)).pares)
    assert f"Asw,mín = 0,2·fctm/fywk·bw = {asw_min:.2f}".replace(".", ",") in pares["Armadura transversal"]
    est = _verif(sec, "Estribos adotados")
    assert est.resistente >= est.solicitante >= asw_min - 1e-6 and est.calculo.startswith("2 ramos Ø5")


def test_flecha_13_3(caso_a):
    *_, m = caso_a
    v = _verif(m.secoes[5], "Flecha (aceitabilidade sensorial)")
    assert v.resistente == pytest.approx(5.00 / 250 * 100) and v.expressao == "a ≤ ℓ/250"
    assert "ℓ/250 = 2,00 cm" in v.calculo and v.combinacao == "quase permanente"


def test_passos_que_nao_atendem():
    *_, m = _memoria(150.0)
    assert m.situacao == me.NAO_ATENDE
    falhas = {k: v.nome for k, _t, v in m.falhas()}
    assert falhas == {2: "Armadura longitudinal máxima", 5: "Compressão da biela", 6: "Flecha (aceitabilidade sensorial)"}
    assert me.sintese([m]).linhas[0][2] == "Armadura longitudinal máxima"          # o primeiro passo que falha


def test_memorial_do_edificio_e_pdf(tmp_path):
    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import emissao as em
    from tests.test_saida_folha_p7f import _conteudo_pdf
    proj, ed, ter, proc, _m = _memoria(150.0)
    ms, _ = mm.memorias_do_edificio(ed, processamentos={"vigas": {ter.id: proc}}, projeto=proj)
    assert [m.elemento for m in ms] == ["Viga V1 (Térreo)"]
    assert mm.memorias_do_edificio(ed, "outro", processamentos={"vigas": {ter.id: proc}})[0] == []
    caminho = tmp_path / "m.pdf"
    mp.gerar_pdf(proj, ed, em.Folha("Memorial", em.CONTEUDO_MEMORIAL, "A4"), ms, caminho, mp.DETALHADO)
    conteudo = re.sub(rb"\\([0-7]{3})", lambda x: bytes([int(x.group(1), 8)]), _conteudo_pdf(caminho))
    texto = conteudo.decode("cp1252", errors="replace")
    for trecho in ("Passos que não atendem", "item 4.1.5", "Compressão da biela", "4.1.6 Vão 1: flecha"):
        assert trecho in texto, trecho


def test_viga_sem_dimensionamento():
    vp = pr.VigaProcessada("v", "V9", erro="sem esforços")
    m = mv.memoria_da_viga(vp)
    assert m.situacao == me.NAO_VERIFICADO and any("sem esforços" in p for p in m.pendencias)
