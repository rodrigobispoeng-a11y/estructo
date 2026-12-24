"""M.4 (28/11/2026): memória de cálculo das sapatas e dos blocos passo a passo pelo processamento, com o passo que não
atende apontado (pedido do Eng. Rodrigo). A memória não calcula: escreve o resultado do processamento.

Oráculos à mão (sem o código), dos casos das fatias (`test_fatia_sapata`, `test_fatia_bloco`):
- Sapata S1 1,20 × 1,20 × 0,60, Df = 0,60, σadm = 200 kPa = 200/9,80665 = 20,39 tf/m²; Nk = 165 kN, peso próprio
  21,6 kN; momento no fundo My + h·Vx; σmáx = N/A·(1 + 6·e/B) (NBR 6122:2022, 7.6.2), em tf/m² (÷ 9,80665).
- As,mín = 0,0015·120·60 = 10,80 cm² por direção (17.3.5.2.1, Tabela 17.3); 9 Ø12,5: As,ef = 9·π·1,25²/4 = 11,04 cm².
- Bloco B1 de 2 estacas Ø40, e = 1,20 m, Radm = 400 kN = 40,79 tf; R = (N + PP)/2 ± M/e com PP = 19,95 kN.
- Tirante: As,nec = T/fyd, fyd = 50/1,15 kN/cm²; faixa de 4 ø10 = 3,14 cm².
- Ancoragem disponível: raio da estaca + eixo à face − c = 0,20 + 0,35 − 0,03 = 0,52 m = 52,0 cm.
"""
from __future__ import annotations

import math
import re
from dataclasses import replace

import pytest

from estructo import memoria as me

# D-2238: oráculos à mão com a carga da viga também no trecho rígido (comportamento anterior)
pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430", "fundacoes_materiais_classe_antes_d2430", "carga_viga_no_rigido_antes_d2238")

KN_TF = 9.80665


def _verif(m, titulo_inicio, nome):
    sec = next(s for s in m.secoes if s.titulo.startswith(titulo_inicio))
    return next(b for b in sec.blocos if isinstance(b, me.Verificacao) and b.nome == nome)


@pytest.fixture(scope="module")
def sapatas():
    from test_fatia_sapata import _caso

    from estructo.fundacoes.sapatas import processamento as ps
    proj, ed = _caso()
    return proj, ed, ps.processar(proj, ed)


@pytest.fixture(scope="module")
def blocos():
    from test_fatia_bloco import _caso

    from estructo.fundacoes.blocos import processamento as pb
    proj, ed = _caso()
    return proj, ed, pb.processar(proj, ed)


def test_texto_do_motor_em_tf_e_virgula():
    from estructo.fundacoes.sapatas.memoria_sapata import referencias, texto_do_motor
    t = texto_do_motor("T = 98.0665 kN ≤? As·fyd = 196.133 kN; M = 9.80665 kN·m; σ = 0.333 MPa (22.3.1 e 22.3.2)",
                       True)
    assert t == "T = 10,00 tf ≤ As·fyd = 20,00 tf; M = 1,00 tf·m; σ = 0,333 MPa (22.3.1 e 22.3.2)"
    assert "×" in texto_do_motor("a ≤? b", False)
    assert texto_do_motor("NBR 6118:2026, 17.2 e 14.6", True) == "NBR 6118:2026, 17.2 e 14.6"
    assert referencias("NBR 6118:2026, 22.3.1 (0,57 ≤ tg θ) e 22.3.2 (…); 22.6.3; tirante (Bastos, 2019, 1.6.5.1)") \
        == "NBR 6118:2026, 22.3.1, 22.3.2, 22.6.3"


def test_sapata_solo_e_flexao_contra_a_conta_a_mao(sapatas):
    from test_fatia_sapata import B_SAP, H_SAP, NK, PP_SAPATA, SIGMA_ADM

    from estructo.fundacoes.sapatas import memoria_sapata as ms
    _p, ed, proc = sapatas
    sp = proc.ordenadas()[0]
    m = ms.memoria_da_sapata(ed, sp)
    assert m.elemento == "Sapata S1" and m.categoria == "Fundações"
    car = next(r for r in sp.resultado.solo if r.combinacao.nome == "CAR1")
    (e,) = car.combinacao.esforcos.values()
    n = NK + PP_SAPATA
    ecc = abs(e.My + H_SAP * e.Vx) / n
    sigma = n / B_SAP ** 2 * (1 + 6 * ecc / B_SAP)
    v = _verif(m, "Solo", "Pressão de borda no solo")
    assert v.solicitante == pytest.approx(sigma / KN_TF, rel=1e-6)
    assert v.resistente == pytest.approx(SIGMA_ADM / KN_TF) and v.unidade == "tf/m²" and v.situacao == me.ATENDE
    assert f"σadm = {SIGMA_ADM / KN_TF:.2f}".replace(".", ",") in v.calculo
    area = _verif(m, "Solo", "Área comprimida mínima")
    assert area.resistente == pytest.approx(1.0) and area.solicitante == pytest.approx(2 / 3)
    for direcao in ("x", "y"):
        a = _verif(m, "Flexão", f"Armadura inferior em {direcao}")
        assert a.solicitante == pytest.approx(0.0015 * 120 * 60, abs=1e-6)
        assert a.resistente == pytest.approx(9 * math.pi * 1.25 ** 2 / 4, rel=1e-6)
        assert "9 Ø12,5" in a.calculo and a.situacao == me.ATENDE
    # D-2499: o Md listado é o verdadeiro; a memória avisa que a As,calc sai dele a 10 kN/tf
    flexao = next(x for x in m.secoes if x.titulo.startswith("Flexão"))
    assert any("10 kN/tf" in b.texto for b in flexao.blocos if isinstance(b, me.Paragrafo))


def test_sapata_verificacoes_do_motor_e_pendencia(sapatas):
    from estructo.fundacoes.sapatas import memoria_sapata as ms
    _p, ed, proc = sapatas
    m = ms.memoria_da_sapata(ed, proc.ordenadas()[0])
    titulos = [s.titulo for s in m.secoes]
    for t in ("Punção: contorno C", "Bielas e tirantes", "Pressão de contato do pilar", "Ancoragem das armaduras",
              "Arranque dos pilares"):
        assert t in titulos, t
    pun = _verif(m, "Punção: contorno C", "Punção: contorno C")
    assert re.search(r"τSd = 0,\d+ MPa ≤ τRd2", pun.calculo) and "ELU1" in pun.combinacao
    assert "kN" not in " ".join(v.calculo for v in m.verificacoes())
    # o motor não recebeu o Ø dos pilares: o arranque fica NÃO VERIFICADO, com a pendência escrita
    assert _verif(m, "Arranque", "Arranque dos pilares").situacao == me.NAO_VERIFICADO
    assert m.situacao == me.NAO_VERIFICADO and m.pendencias


def test_bloco_estacas_tirante_e_ancoragem_contra_a_conta_a_mao(blocos):
    from test_fatia_bloco import ADM, H_BLOCO, NK, PP_BLOCO, E

    from estructo.fundacoes.blocos import memoria_bloco as mb
    _p, ed, proc = blocos
    item = proc.ordenados()[0]
    m = mb.memoria_do_bloco(ed, item)
    assert m.elemento == "Bloco B1" and m.situacao == me.ATENDE and not m.falhas()
    car = next(c for c in item.combinacoes if c.nome == "CAR1")
    (e,) = car.carregamento.esforcos.values()
    r_max = (NK + PP_BLOCO) / 2 + abs(e.My + e.Vx * (H_BLOCO - 0.05)) / E
    comp = [b for b in m.secoes[1].blocos if isinstance(b, me.Verificacao) and b.nome.startswith("Compressão")]
    pior = max(comp, key=lambda v: v.solicitante)
    assert pior.solicitante == pytest.approx(r_max / KN_TF, rel=1e-6)
    assert pior.resistente == pytest.approx(ADM / KN_TF) and not pior.detalhe
    assert all(v.detalhe for v in comp if v is not pior)          # no Intermediário, só a estaca mais carregada
    tir = _verif(m, "Bielas", "Tirante em x")
    t_max = max(r.forca for c in item.resultado.combinacoes for r in c.trelica.barras
                if r.barra.tipo == "tirante" and r.forca > 0)
    assert tir.solicitante == pytest.approx(t_max / (500 / 1.15 / 10), rel=1e-9)
    assert tir.resistente == pytest.approx(4 * math.pi * 1.0 ** 2 / 4, rel=1e-9)
    anc = _verif(m, "Nós", "Ancoragem do tirante")
    assert anc.resistente == pytest.approx((0.20 + 0.35 - 0.03) * 100) and anc.unidade == "cm"


def test_bloco_que_nao_atende_aponta_o_passo():
    """Radm = 50 kN < R,k: a compressão nas duas estacas e o efeito de grupo não atendem, no passo 2 da memória."""
    from test_fatia_bloco import _caso

    from estructo.fundacoes.blocos import memoria_bloco as mb
    from estructo.fundacoes.blocos import processamento as pb
    proj, ed = _caso()
    for b in ed.pavimentos[0].blocos:
        b.estacas = [replace(e, adm_compressao=50.0) for e in b.estacas]
    item = pb.processar(proj, ed).ordenados()[0]
    m = mb.memoria_do_bloco(ed, item)
    falhas = m.falhas()
    assert falhas and {k for k, _t, _v in falhas} == {2}
    assert sorted(v.nome for _k, _t, v in falhas) == ["Compressão na estaca E1", "Compressão na estaca E2",
                                                      "Efeito de grupo"]          # ΣR,k > η·ΣRadm também
    assert all(f"Radm = {50 / KN_TF:.2f}".replace(".", ",") in v.calculo for _k, _t, v in falhas
               if v.nome.startswith("Compressão"))


def test_memorial_do_edificio_troca_o_detalhe_pelo_processamento(sapatas, blocos, tmp_path):
    from estructo.aplicacoes import memorias as mm
    from estructo.desenho import memorial_pdf as mp
    from estructo.modelo import emissao as em
    from tests.test_saida_folha_p7f import _conteudo_pdf
    proj, ed, proc = sapatas
    ms, _ = mm.memorias_do_edificio(ed, processamentos={"sapatas": proc}, projeto=proj)
    assert [m.elemento for m in ms] == ["Sapata S1", "Sapata S2"]
    assert mm.memorias_de_fundacoes(ed, {"sapatas": proc}, nomes=["S2"])[0].elemento == "Sapata S2"
    projb, edb, procb = blocos
    mb_ = mm.memorias_de_fundacoes(edb, {"blocos": procb})
    assert [m.elemento for m in mb_] == ["Bloco B1", "Bloco B2"]
    caminho = tmp_path / "f.pdf"
    mp.gerar_pdf(projb, edb, em.Folha("Memorial", em.CONTEUDO_MEMORIAL, "A4"), mb_, caminho, mp.INTERMEDIARIO)
    texto = re.sub(rb"\\([0-7]{3})", lambda x: bytes([int(x.group(1), 8)]), _conteudo_pdf(caminho)).decode(
        "cp1252", errors="replace")
    for trecho in ("Cargas nas estacas", "Bloco B1", "Tirante em x"):
        assert trecho in texto, trecho
