"""Sapata corrida sob parede, cálculo por metro (sapatas especiais, fatia 3, 27/11/2026). Oráculo manual, passo a passo
(sem o código), com as regras citadas em `fundacoes.sapatas.corrida`.

Caso: parede bw = 20 cm, q = 200 kN/m (característica); σadm = 200 kPa; Df = 1,00 m; sapata reta h = 40 cm;
c = 3 cm; C25, CA-50; ø 10; γc = 25, γsolo = 18 kN/m³; γf = 1,4.
- Largura: B·200 ≥ 200 + 25·0,40·B + 18·(B − 0,20)·0,60 → B·(200 − 10 − 10,8) ≥ 200 − 2,16 → B ≥ 197,84/179,2
  = 1,104 m → B = 1,15 m. σ = (200 + 11,5 + 10,8·0,95)/1,15 = 221,76/1,15 = 192,83 kPa ≤ 200.
- Rigidez (22.6.1): (1,15 − 0,20)/3 = 0,317 ≤ 0,40 → rígida.
- Flexão (CEB-70): balanço 0,475; x = 0,475 + 0,15·0,20 = 0,505 m; p = 1,4·200/1,15 = 243,478 kPa;
  M = 243,478·0,505²/2 = 31,047 kN·m/m; d = 0,40 − 0,03 − 0,005 = 0,365 m; fcd = 17 857 kPa; bloco 0,85/0,8:
  0,365² − 2·31,047/(0,85·17 857) = 0,133225 − 0,004091 = 0,129134 → √ = 0,359352; λx = 0,005648;
  As = 31,047/(434 783·(0,365 − 0,002824)) = 1,972 cm²/m; As,mín = 0,15 %·100·40 = 6,00 cm²/m (governa).
  ø 10 (0,7854 cm²): s = 0,7854/6,00 = 13,09 cm → 13,0 cm (de 0,5 em 0,5 para baixo; ≤ 20 cm).
- Cortante (rígida, 19.5.3.1): VSd = 243,478·0,475 = 115,65 kN/m; VRd2 = 0,27·0,9·17 857·0,365 = 1583,8 kN/m.
- Distribuição (Tabela 19.1): máx(6,00/5 = 1,20; 0,9; 0,5·0,15 %·40·100 = 3,00) = 3,00 cm²/m; na largura 1,15 m:
  3,00·1,15/0,7854 = 4,39 → 5 barras; por espaçamento: (115 − 6 − 1) = 108 cm / 33 = 3,27 → 4 vãos → 5; s = 27 cm.
"""
import pytest

from estructo.fundacoes.sapatas import corrida as cr

CASO = cr.DadosCorrida(q=200.0, bw=0.20, h=0.40, sigma_adm=200.0, profundidade=1.0)


def test_largura_e_pressao():
    r = cr.calcular(CASO)
    assert r.B == pytest.approx(1.15)
    assert r.sigma == pytest.approx(192.83, abs=0.01)
    assert r.rigida is True


def test_flexao_cortante_e_distribuicao():
    r = cr.calcular(CASO)
    assert r.x_secao == pytest.approx(0.505)
    assert r.p == pytest.approx(243.478, abs=1e-3)
    assert r.Md == pytest.approx(31.047, abs=1e-3)
    assert r.As_calc == pytest.approx(1.972e-4, rel=2e-3)
    assert r.As == pytest.approx(6.0e-4)
    assert r.s_principal == pytest.approx(0.13)
    assert r.VSd == pytest.approx(115.65, abs=0.01)
    assert r.VRd == pytest.approx(1583.8, abs=0.5)
    assert r.As_dist == pytest.approx(3.0e-4)
    assert (r.n_dist, r.s_dist) == (5, pytest.approx(0.27))
    assert r.ok


def test_largura_dada_insuficiente_falha():
    r = cr.calcular(cr.DadosCorrida(q=200.0, bw=0.20, h=0.40, sigma_adm=200.0, profundidade=1.0, B=1.00))
    assert not r.ok and "σadm" in r.falhas[0]


def test_flexivel_usa_cortante_de_laje():
    # h = 25 cm com B = 1,15: (1,15 − 0,20)/3 = 0,317 > 0,25 → flexível; VSd a d da face
    r = cr.calcular(cr.DadosCorrida(q=200.0, bw=0.20, h=0.25, sigma_adm=200.0, profundidade=1.0, B=1.15))
    assert r.rigida is False
    d = 0.25 - 0.03 - 0.005
    assert r.VSd == pytest.approx(1.4 * 200 / 1.15 * (0.475 - d))


def test_detalhe_da_corrida_sem_arranques():
    """Trecho de 4,00 m: principal ø 10 c/13 → (400 − 6 − 1) = 393 cm / 13 = 30,2 → 31 vãos → 32 barras (c/12,7);
    distribuição: as 5 do cálculo. A parede não tem arranques nem «PREVER ARRANQUES»; volta igual pelo dicionário."""
    from estructo.aplicacoes import sapata as sp
    from estructo.aplicacoes import sapata_desenho as sd
    d = sp.dados_da_corrida("SC1", cr.calcular(CASO), 4.0, 0.20, 0.40, 0.03, 25.0, 10.0)
    arm = sp.detalhar(d)
    assert [(p.direcao, p.quantidade) for p in arm.posicoes] == [("x", 32), ("y", 5)]
    doc = sd.documento(arm)
    textos = [o.anotacao.texto for o in doc.objetos if getattr(o, "anotacao", None) is not None]
    assert "PREVER ARRANQUES" not in textos
    assert not [o for o in doc.objetos if o.nivel == sd.N_ARRANQUE]
    assert sp.de_dict(sp.para_dict(d)) == d
