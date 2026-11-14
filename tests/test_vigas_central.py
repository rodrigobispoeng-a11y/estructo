"""Avisos das vigas na Central (P.13): códigos VIG-01 a VIG-06, gravidade ERRO ou AVISO, link e marcador.

Oráculos à mão:
- As,máx = 4 % Ac = 0,04 × 20 × 50 = 40 cm² (17.3.5.2.4);
- VRd2 = 0,27·αv2·fcd·bw·d (17.4.2.2, modelo I), αv2 = 1 − 20/250 = 0,92, fcd = 2,0/1,4 kN/cm², bw = 20, d = 47 cm:
  VRd2 = 333,6 kN; q = 150 kN/m em L = 5 m dá VSd na face = 150 × 2,4 = 360 kN > VRd2, e Md = 150 × 25/8 = 468,75 kN·m
  pede As + As′ > 40 cm² (x/d = 0,45: Mlim ≈ 158 kN·m, As′ ≈ 16,2 e As ≈ 25,7 cm², total ≈ 41,9 cm²); a biapoiada do Bastos (q = 44,8, As = 8,10 cm²) passa;
- marcador no meio do eixo (2,5; 0).
"""
from __future__ import annotations

import pytest

from estructo import avisos as av
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.vigas import central as vc
from estructo.vigas import dimensionamento as dm
from estructo.vigas.esforcos import DIGITADO, EsforcoViga
from estructo.vigas.servico import FlechaVao
from test_vigas_v5_dimensionamento import _biapoiada, _viga


def _modelo():
    ed = Edificio("E", "Residencial", pavimentos=[Pavimento("Tipo", 3.0, 3.0, "Tipo")])
    pav = ed.pavimentos[0]
    v = el.Viga("V1", b=0.20, h=0.50, pontos=[(0.0, 0.0), (5.0, 0.0)])
    pav.vigas.append(v)
    return Projeto(edificios=[ed]), ed, pav, v


def _dimensionada(q):
    par = dm.ParametrosViga(fck=20, cobrimento=0.02, phi_estribo=5.0, phi_long=10.0)
    return dm.dimensionar_viga(_viga([0.0, 5.0]), EsforcoViga("V1", DIGITADO, (_biapoiada(q, 5.0),)), par)


def _flecha(at_ok: bool, avisos=()):
    ai = 0.008 if at_ok else 0.011                      # at = 2ai = 16 ou 22 mm; limite 5/250 = 20 mm
    return FlechaVao(1, False, 5.0, 0.0, 5.0, ai, ai, 2.5, 1.0, 0.68, 0.0, 1.0, 250, 0.020, 0.0, tuple(avisos))


def test_viga_que_passa_nao_gera_erro():
    proj, ed, pav, v = _modelo()
    r = vc.ResultadoVigaEdificio(pav.id, v.id, _dimensionada(44.8), (_flecha(True),))
    lista = vc.avisos_de_vigas(proj, ed, [r])
    assert not [a for a in lista if a.gravidade == av.ERRO]
    assert all(a.origem == av.VIGAS and a.codigo.startswith("VIG-") for a in lista)


def test_taxa_bielas_e_flecha_sao_erros_com_link_e_marcador():
    proj, ed, pav, v = _modelo()
    d = _dimensionada(150.0)
    [vao] = [s for s in d.flexao if s.rotulo == "Vão 1"]
    assert vao.resultado.as_max == pytest.approx(40.0)
    [tr] = d.cortante
    assert tr.vsd == pytest.approx(360.0) and 0.27 * 0.92 * (2.0 / 1.4) * 20 * 47 < 360.0
    r = vc.ResultadoVigaEdificio(pav.id, v.id, d, (_flecha(False, ["Contraflecha maior que ℓ/350."]),))
    lista = vc.avisos_de_vigas(proj, ed, [r])
    codigos = {a.codigo: a for a in lista}
    assert {"VIG-02", "VIG-03", "VIG-05", "VIG-06"} <= set(codigos)
    for c in ("VIG-02", "VIG-03", "VIG-05"):
        assert codigos[c].gravidade == av.ERRO
    assert codigos["VIG-06"].gravidade == av.AVISO and "ℓ/350" in codigos["VIG-06"].mensagem
    assert "4 % Ac" not in codigos["VIG-06"].mensagem and "VRd2" not in codigos["VIG-06"].mensagem   # sem repetir
    a = codigos["VIG-02"]
    assert a.elemento_id == v.id and a.pavimento_id == pav.id and a.ponto == pytest.approx((2.5, 0.0))
    assert a.mensagem.startswith("V1 (Tipo):") and "40,00 cm²" in a.mensagem
    assert "22,0 mm, limite 20,0 mm" in codigos["VIG-05"].mensagem and "vão 1" in codigos["VIG-05"].mensagem


def test_nao_dimensionada_e_registro_troca_a_lista():
    proj, ed, pav, v = _modelo()
    central = av.Central()
    r = vc.ResultadoVigaEdificio(pav.id, v.id, erro="esforços do solver antes do G06")
    [a] = vc.registrar(central, proj, ed, [r])
    assert a.codigo == "VIG-01" and a.gravidade == av.ERRO and "G06" in a.mensagem
    assert not central.bloqueia_processamento() and central.contagem()[av.ERRO] == 1
    vc.registrar(central, proj, ed, [])                 # reprocessar sem erros limpa a origem
    assert central.avisos(origem=av.VIGAS) == []


def test_sem_dimensionamento_e_vig_01_mesmo_com_flechas():
    proj, ed, pav, v = _modelo()
    r = vc.ResultadoVigaEdificio(pav.id, v.id, None, (_flecha(False),))
    assert [a.codigo for a in vc.avisos_de_vigas(proj, ed, [r])] == ["VIG-01", "VIG-05"]
