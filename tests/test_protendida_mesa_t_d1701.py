"""D-1701 (OBRA-9 R02, VPROT203): a viga protendida calculada em T com a mesa da grelha, como o TQS, e o número de
cordoalhas que não passa do ato.

Achado: com a seção 40 × 50 retangular a VPROT203 pedia 16 cordoalhas (compressão no topo na quase permanente) e
24 cm² de passiva com armadura dupla; o TQS calcula a mesma viga em T (VGESFS: «B COLAB.S» 2,98 m, capa de 4 cm, igual
à mesa da grelha do Estructo) e usa 12 (cabo C3, 4 × 3). Em T, 12 passam no serviço, no ato e no ELU; a estimativa
pela carga balanceada (16) já falhava no ato (excesso de protensão) e era aceita por passar no serviço.

Oráculos:
- mesa (`test_vigas_secao_t_vt1`, item 5, à mão pela 14.6.2.2): V1 de 7,00 m, laje de um lado até a V3 a 3,00 m:
  aba = mín(0,10·7,00; 0,5·(3,00 − 0,20)) = 0,70 m, hf = 0,10 m → bf = 0,20 + 0,70 = 0,90 m;
- número de cordoalhas: a regra de parada é verificada contra o próprio motor rodado com n fixo (a menor quantidade
  que passa no serviço; uma a menos não passa), com a estimativa da carga balanceada acima dela e reprovada no ato.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from estructo.protensao import processamento as pp
from estructo.protensao.vigacalc import esforcos as ef
from estructo.protensao.vigacalc import protensao_calculo as pc


def _protendida(criterio_t: bool = True):
    from test_fatia_laje import caso
    from estructo.modelo import Criterio
    from estructo.vigas import processamento as vp
    proj, ed, ter, _laje = caso()
    v1 = next(v for v in ter.vigas if v.nome == "V1")
    v1.protensao = "Viga protendida"
    if not criterio_t:
        proj.criterios.append(Criterio("vigas_secao_t", 0.0, "edifício", ed.id))
    proc = vp.resolver_grelha(proj, ed, ter.id)
    pp.processar_protendidas(proj, ed, proc)
    return proc.vigas[v1.id]


def test_protendida_em_t_com_a_mesa_da_grelha():
    vp = _protendida()
    assert vp.erro is None, vp.erro
    sec = vp.protensao.secao
    assert (sec.bw, sec.bf, sec.hf) == pytest.approx((20.0, 90.0, 10.0))
    assert vp.entrada.mesas == ()          # a passiva continua pelo M_eq da seção retangular (mesma área do VigaCalc)


def test_criterio_desligado_volta_a_retangular():
    vp = _protendida(criterio_t=False)
    assert vp.erro is None, vp.erro
    sec = vp.protensao.secao
    assert (sec.bf, sec.hf) == pytest.approx((sec.bw, 0.0))


def test_recalculo_dos_diagramas_mantem_a_secao():
    """O recálculo com o cabo editado (Diagramas, W.8) usa a seção T do processamento, não a retangular."""
    from estructo.modelo import elementos as el  # noqa: F401
    vp = _protendida()
    novo = pp.dimensionar(vp.entrada, vp.protensao.esforco_natureza, _Ed(), None, None,
                          parametros=vp.protensao.parametros, secao=vp.protensao.secao)
    assert (novo.secao.bf, novo.secao.hf) == pytest.approx((90.0, 10.0))


class _Ed:
    def fck_protendido(self, _pav):
        return 35.0


def test_estimativa_que_reprova_o_ato_desce_ao_menor_que_passa(monkeypatch):
    """Balanço de 0,68 m com 20 tf na ponta + vão de 12,34 m, g = 30 e q = 5 kN/m, T 40 × 50 com mesa de 298 × 4 cm
    (a VPROT203 em números redondos)."""
    mod = ef.Modelo([ef.Tramo(0.68, 3.0, 0.5), ef.Tramo(12.34, 3.0, 0.5)], (ef.LIVRE, ef.SIMPLES),
                    [ef.Pontual(0.05, 20.0, ef.G)], [])
    sec = pc.fx.Secao(40.0, 50.0, 298.0, 4.0)
    par = pc.Parametros(reto_ancoragem=(0.30, 0.33))
    tentados = []
    orig = pc._calcular

    def espiao(cg, sp, fck, par_, tr, n, agr, elu=True):
        tentados.append(n)
        return orig(cg, sp, fck, par_, tr, n, agr, elu=elu)
    monkeypatch.setattr(pc, "_calcular", espiao)
    d = pc.dimensionar(mod, sec, 30.0, par)
    monkeypatch.setattr(pc, "_calcular", orig)
    estimado = tentados[0]
    fixo = {n: pc.dimensionar(mod, sec, 30.0, replace(par, n_fixo=n)) for n in (d.n - 1, d.n, estimado)}
    assert estimado > d.n
    assert fixo[estimado].ok_servico and not fixo[estimado].ok_ato
    assert d.ok_servico and d.ok_ato and d.ok_elu
    assert not fixo[d.n - 1].ok_servico
