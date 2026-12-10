"""BR.3 (D-1404, D-1405): estaca broca verificada pela reação, com a carga admissível pela sondagem (motor do FundaCalc,
estaca escavada sem fluido).

Modelo do `test_estaca_broca` (OBRA-3 R02 em miniatura): broca ø25 com a base em −1,00 m e o topo no fundo do
baldrame, 0,70 m (L = 1,70 m). Sondagem SP-01 com a boca em 0,70 m: o topo fica na boca (profundidade 0) e a ponta a
1,70 m de profundidade.

Oráculos à mão (independentes do motor):

1. Atrito lateral por Aoki e Velloso (1975), na forma de Cintra e Aoki, «Fundações por estacas: projeto geotécnico»,
   Oficina de Textos, 2010, cap. 4: rl = α·K·N/F2, com K e α da argila arenosa (K = 0,35 MPa = 350 kPa, α = 2,4 %) e
   F2 = 6,0 da estaca escavada (F1 = 3,0). NSPT 4 de 0 a 1 m e 6 de 1 a 2 m (a leitura a z m vale no metro acima dela):
   rl1 = 0,024·350·4/6 = 5,6 kPa (ΔL = 1,0 m); rl2 = 0,024·350·6/6 = 8,4 kPa (ΔL = 0,7 m);
   U = π·0,25 = 0,785398 m; Rl = U·Σ rl·ΔL = 0,785398·(5,6 + 5,88) = 9,0164 kN.
   Ponta: escavada sem a limpeza do fundo garantida, Rp = 0 (padrão do FundaCalc). R = 9,0164 kN;
   Padm = R/FS = 9,0164/2 = 4,5082 kN (NBR 6122:2022, 6.2.1.2.1, FS = 2 nos métodos semiempíricos).
2. Carga estrutural (NBR 6122:2022, tabela 4, escavada sem fluido: fck ≤ 25 MPa, γc = 3,1, γf = 1,4, sem armadura):
   Ac = π·0,25²/4 = 0,0490874 m²; Nd = 0,85·25 000·0,0490874/3,1 = 336,49 kN; Padm = Nd/1,4 = 240,35 kN.
"""
import math

import pytest

from estructo.fundacoes.estacas import broca
from estructo.fundacoes.estacas import broca_carga as bc
from estructo.modelo.sondagens import CamadaSolo, Sondagem
from tests.test_estaca_broca import _importar, _pilar

RL_AOKI = math.pi * 0.25 * (0.024 * 350 * 4 / 6 * 1.0 + 0.024 * 350 * 6 / 6 * 0.7)
PADM_AOKI = RL_AOKI / 2
PADM_ESTRUTURAL = 0.85 * 25000 * (math.pi * 0.25 ** 2 / 4) / 3.1 / 1.4


def _com_sondagem(cota_boca=0.70, camadas=None, nspt=None, nivel_agua=None):
    e, _ = _importar()
    pav = next(p for p in e.pavimentos if p.nome == "00-TOPO-FUND")
    pav.sondagens = [Sondagem("SP-01", x=2.5, y=0.0, cota_boca=cota_boca,
                              nspt=nspt or [(1.0, 4.0), (2.0, 6.0), (3.0, 8.0), (4.0, 10.0)],
                              camadas=camadas or [CamadaSolo(0.0, 5.0, "argila arenosa", "Argila arenosa")],
                              nivel_agua=nivel_agua)]
    return e


def test_oraculo_aoki_velloso_e_estrutural_a_mao():
    assert RL_AOKI == pytest.approx(9.0164, abs=1e-4)
    assert PADM_AOKI == pytest.approx(4.5082, abs=1e-4)
    assert PADM_ESTRUTURAL == pytest.approx(240.35, abs=0.01)


def test_capacidade_pela_sondagem_mais_proxima():
    e = _com_sondagem()
    v = bc.capacidade(e, _pilar(e, "P904"))
    assert v.sondagem == "SP-01" and v.distancia == pytest.approx(0.5)
    assert v.topo == pytest.approx(0.0) and v.ponta == pytest.approx(1.70)
    r = v.resultado
    assert r.aoki.Rl == pytest.approx(RL_AOKI, rel=1e-6)
    assert r.aoki.padm == pytest.approx(PADM_AOKI, rel=1e-6)
    assert v.padm_estrutural == pytest.approx(PADM_ESTRUTURAL, rel=1e-6)
    # a admissível da broca é a menor entre a geotécnica (menor dos métodos, critério do FundaCalc) e a estrutural
    assert v.padm_geotecnica == pytest.approx(min(m.padm for m in (r.aoki, r.decourt, r.teixeira) if m), rel=1e-9)
    assert v.padm == pytest.approx(min(v.padm_geotecnica, v.padm_estrutural))
    # L = 1,70 m < 2 m, o mínimo do FundaCalc para a escavada sem fluido: calcula e avisa (D-1405)
    assert v.curta


def test_topo_abaixo_da_boca_e_comprimento_normal():
    e = _com_sondagem(cota_boca=1.00)          # boca 0,30 m acima do fundo do baldrame
    p = _pilar(e, "P904")
    p.rebaixo_base = 1.30                      # base em −1,30: L = 2,00 m
    v = bc.capacidade(e, p)
    assert v.topo == pytest.approx(0.30) and v.ponta == pytest.approx(2.30)
    assert not v.curta


def test_verificacao_pela_reacao_caracteristica():
    e = _com_sondagem()
    p = _pilar(e, "P904")
    ok = bc.verificar(e, p, 3.0, "ELS rara 1")
    assert ok.atende is True and ok.taxa == pytest.approx(3.0 / ok.padm)
    ruim = bc.verificar(e, p, 10.0, "ELS rara 1")
    assert ruim.atende is False
    codigos = {a.codigo: a.gravidade for a in bc.avisos_da_verificacao(ruim)}
    assert codigos["BR-01"] == "erro" and codigos["BR-03"] == "aviso"


def test_sem_sondagem_so_a_estrutural():
    e, _ = _importar()
    p = _pilar(e, "P904")
    v = bc.verificar(e, p, 50.0, "ELS rara 1")
    assert v.sondagem is None and v.padm_geotecnica is None
    assert v.padm == pytest.approx(PADM_ESTRUTURAL, rel=1e-6) and v.atende is True
    assert {a.codigo for a in bc.avisos_da_verificacao(v)} == {"BR-02", "BR-03"}   # L = 1,70 m


def test_ponta_abaixo_do_na_recusa_a_escavada_seca():
    e = _com_sondagem(nivel_agua=1.0)
    v = bc.verificar(e, _pilar(e, "P904"), 3.0, "ELS rara 1")
    assert v.erro and "nível d'água" in v.erro and v.atende is False
    assert "BR-04" in {a.codigo for a in bc.avisos_da_verificacao(v)}


def test_processar_pela_reacao_do_portico():
    """A reação de compressão na base de cada broca, na pior combinação característica do pórtico."""
    from estructo.modelo import Obra, Projeto
    e = _com_sondagem()
    proj = Projeto(obra=Obra(nome="BR3"), edificios=[e])
    proc = bc.processar(proj, e)
    assert set(proc.brocas) == {_pilar(e, "P904").id, _pilar(e, "P905").id}
    v = proc.brocas[_pilar(e, "P904").id]
    assert v.nk is not None and v.nk > 0 and v.combinacao
    assert v.padm == pytest.approx(min(v.padm_geotecnica, v.padm_estrutural))
    # mesma broca, mesmo resultado pela função direta
    assert bc.verificar(e, _pilar(e, "P904"), v.nk, v.combinacao).padm == pytest.approx(v.padm)
    assert broca.e_broca(_pilar(e, "P904"))


def test_global_verifica_as_brocas_e_a_central_recebe():
    from estructo import avisos as av
    from estructo import execucao_global as eg
    from estructo.modelo import Obra, Projeto
    e = _com_sondagem()
    proj = Projeto(obra=Obra(nome="BR3"), edificios=[e])
    assert eg.BROCAS in eg.passos_do_plano(e, ("fundacoes",))
    r = eg.executar(proj, e, ("fundacoes",))
    assert eg.BROCAS not in r.erros and r.brocas is not None
    assert {v.nome for v in r.brocas.ordenadas()} == {"PB4", "PB5"}
    central = av.montar_central(proj, e, {av.BROCAS: r.brocas.brocas})
    da_broca = [a for a in central.avisos() if a.origem == bc.ORIGEM]
    assert {a.codigo for a in da_broca} == {"BR-03"}          # L = 1,70 m < 2 m; carga atende
