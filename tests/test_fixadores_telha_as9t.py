"""AS.9t: os parafusos da telha à sucção do vento (D-4050).

Oráculos: a NBR 14762:2010, 10.5.3, à mão; as reações tabeladas da viga contínua de vãos iguais (3/8 e 10/8; 0,4 e 1,1; 11/28, 32/28 e 26/28 de q·L) e, com balanço e vãos
diferentes, a conta de momentos escrita no teste; e a pressão das Tabelas 6 e 7 da NBR 6123:2023 vezes a faixa, no galpão de 12 × 15 m de `test_fechamentos_as9a`, com terças a
cada 1,50 m na horizontal e 10 % de inclinação."""
import copy
import math

import numpy as np
import pytest

from estructo import relatorio_global as rg
from estructo.aco import fixadores_telha as ft
from estructo.aco import relatorio as ra
from estructo.aco import telha_no_giro as tg
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr
from tests.test_aberturas_cobertura_as9d import _com_vao
from tests.test_aberturas_met20h import _parede as _com_vaos_na_parede
from tests.test_calha_na_parede_as9q import _com_parede, _verificador
from tests.test_carga_da_calha_as9p import _galpao
from tests.test_macros_metalicas_met20d import _por
from tests.test_macros_metalicas_met20e import _vento

COS = 1 / math.hypot(1.0, 0.1)


@pytest.fixture(scope="module")
def galpao():
    p, e, telha = _com_parede(telha_na_parede=True)
    _vento(e, cobertura=True)
    v = _verificador(p, e)
    return p, e, telha, v._vento_nas_telhas                                                                          # noqa: SLF001


def _q(z):
    """35 m/s, categoria IV e classe A, a da vedação: S2 = 0,86 · (z/10)^0,12."""
    return 0.613 * (35 * 0.86 * (z / 10) ** 0.12) ** 2 / 1000


def _mudar(e, c, **v):
    e, novo = copy.deepcopy(e), copy.deepcopy(c)
    novo.parametros.update(v)
    cm.aplicar(e, cj.lancar(e, novo))
    return e


def _da(e, vento, c):
    return next(r for r in ft.resultados(e, vento) if r.macro_id == c.id)


# --- um parafuso ----------------------------------------------------------------------------------------------------
def test_resistencias_a_mao():
    """Telha de 0,50 mm em terça de 2,65 mm e 400 MPa, parafuso de 5,5 mm: 0,85 · 2,65 · 5,5 · 400 / 2 = 2478 N; a telha sem o zinco tem 0,46 mm, a arruela efetiva
    é de 7,94 + 2 · 1,27 + 0,46 = 10,94 mm e 1,5 · 0,46 · 10,94 · 310 / 2 = 1170 N. O 12-14 de catálogo, com 12,36 kN, dá 6,18 kN."""
    r = ft.resistencias(0.0005, 0.00265, 400, 0.0055, 12.36)
    assert [x.nome for x in r] == [ft.RASGA, ft.ARRANCA, ft.ROMPE]
    assert [x.rd for x in r] == pytest.approx([1.1700, 2.4778, 6.18], rel=1e-3)
    assert len(ft.resistencias(0.0005, 0.00265, 400, 0.0055)) == 2                               # sem o catálogo, a linha não sai
    assert ft.resistencias(0.0005, 0.00265, 400, 0.0055, ensaio=2.0)[0].rd == pytest.approx(1.0)
    assert [x.nome for x in ft.resistencias(0.0005, 0.00265, 400, 0.0055, ensaio=0.0)] == [ft.ARRANCA]


@pytest.mark.parametrize("quantos, ondas", [(4, 1.5), (5, 1.0), (3, 2.0)])
def test_a_largura_do_parafuso(quantos, ondas):
    """Telha de 980 mm com 5 ondas. Quatro parafusos nas ondas 0, 1, 3 e 4 (ou 0, 1, 2 e 4), com a telha vizinha começando em 5: vãos de 1, 2, 1 e 1."""
    assert ft.largura_por_parafuso(0.98, 5, quantos) == pytest.approx(ondas * 0.196)


@pytest.mark.parametrize("vaos, esperado", [(1, [1, 1]), (2, [1, 1.25, 1]), (3, [1, 1.1, 1.1, 1]), (4, [1, 8 / 7, 1, 8 / 7, 1])])
def test_reacao_em_vaos_iguais(vaos, esperado):
    """Vezes a faixa de 2 m, ou de 1 m nas pontas."""
    faixas = [1.0, *[2.0] * (vaos - 1), 1.0]
    assert ft.reacao_da_telha(0.0, 2.0 * vaos, [2.0 * k for k in range(vaos + 1)], 12.0, 0.2) == pytest.approx([x * y for x, y in zip(esperado, faixas)])


def test_reacao_com_balanco_e_vaos_diferentes():
    """Apoios em 0, 2 e 5, balanço de 0,5 antes: M0 = −0,125; 2 · M1 · (2 + 3) = −(8 + 27)/4 + 2 · 0,125, ou M1 = −0,85."""
    m0, m1 = -0.125, -0.85
    r = [0.5 + 1 + (m1 - m0) / 2, 1 - (m1 - m0) / 2 + 1.5 - m1 / 3, 1.5 + m1 / 3]
    assert sum(r) == pytest.approx(5.5)
    assert ft.reacao_da_telha(-0.5, 5.0, [0.0, 2.0, 5.0], 12.0, 0.2) == pytest.approx([max(1.5, r[0]), r[1], max(1.5, r[2])])


def test_reacao_na_emenda():
    """Quatro vãos de 2 m com telhas de até 5 m: duas de dois vãos, com a emenda no apoio do meio, que soma 3/8 + 3/8 e não chega à faixa; os outros internos, 1,25."""
    r = ft.reacao_da_telha(0.0, 8.0, [0.0, 2.0, 4.0, 6.0, 8.0], 5.0, 0.0)
    assert r == pytest.approx([1, 2.5, 2, 2.5, 1], abs=0.05)


def test_forca_avulsa():
    """1,2 kN/m² em terças a cada 1,8 m com 4 parafusos na telha de 980 mm, segundo apoio de dois vãos; a pressão para dentro não puxa o parafuso."""
    assert ft.no_parafuso(1.2, 1.25 * 1.8, 0.294) == pytest.approx(0.7938) and ft.no_parafuso(-1.0, 1.0, 0.294) == 0.0


# --- no edifício ----------------------------------------------------------------------------------------------------
def test_na_cobertura_a_mao(galpao):
    """Faixa da borda, cpe médio de −1,4 (Tabela 7, até 10° e h/b até 1/2) e cpi de +0,2, com γ = 1,4. As terças distam 1,50/cos θ na água."""
    _p, e, telha, vento = galpao
    r = _da(e, vento, telha)
    q, vao = 1.4 * _q(6.6) * (1.4 + 0.2), 1.5 / COS
    assert [x.pressao for x in r.apoios] == pytest.approx([q] * 10, rel=2e-3)                    # também na cumeeira, que serve às duas águas
    por = {x.ordem: x for x in r.apoios if x.face == "Água 1"}
    assert sorted(por) == [1, 2, 3, 4, 5] and r.apoios[0].ordem == 4
    assert por[4].reacao == pytest.approx(8 / 7 * vao, rel=5e-3)                                 # quatro vãos e um balanço curto no beiral
    assert por[4].forca == pytest.approx(q * por[4].reacao * 0.294, rel=2e-3)
    f = fc.paginar(e, telha).faces[0]
    assert por[1].reacao == pytest.approx(vao / 2 - f.regiao.bounds[1], rel=1e-6) and por[5].reacao == pytest.approx(vao / 2, rel=1e-6)
    assert r.situacao == ft.INCOMPLETA and r.pedem == 4 and not r.conselho()


def test_o_balanco_do_beiral_vai_ao_parafuso():
    """A telha passa 1,0 m da terça do beiral, e o vento da terça não conta esse trecho. Equilíbrio da ponta: R1 = 1,0 + L/2 + (M2 − M1)/L, com M1 = −1,0²/2
    e M2 dos três momentos em quatro vãos iguais de L: M(k−1) + 4 · M(k) + M(k+1) = −L²/2."""
    p, e, telha = _galpao(calha=cj.SEM_CALHA)
    telha.parametros["inferior"] = 1.0
    _vento(e, cobertura=True, paredes=False)
    r = _da(e, _verificador(p, e)._vento_nas_telhas, telha)                                      # noqa: SLF001
    L, m1 = 1.5 / COS, -0.5
    m2 = np.linalg.solve([[4, 1, 0], [1, 4, 1], [0, 1, 4]], [-L * L / 2 - m1, -L * L / 2, -L * L / 2])[0]
    primeira = next(x for x in r.apoios if x.ordem == 1)
    assert primeira.reacao == pytest.approx(max(1.0 + L / 2, 1.0 + L / 2 + (m2 - m1) / L), rel=1e-3)
    assert primeira.forca == pytest.approx(1.4 * _q(6.6) * 1.6 * primeira.reacao * 0.294, rel=2e-3)


def test_na_parede_a_mao(galpao):
    """Lado de 15 m paralelo ao vento a 90°: −0,9 junto ao canto (cpe médio da Tabela 6, h/b até 1/2) e cpi de +0,2, em toda a altura. A longarina de baixo segura a telha até
    o pé da parede, 1,20 m abaixo dela, embora o vento lhe dê só a metade disso."""
    _p, e, _t, vento = galpao
    c = next(x for x in e.conjuntos_metalicos if x.tipo == cj.REVESTIR)
    r, f = _da(e, vento, c), fc.paginar(e, c).faces[0]
    por = {x.ordem: x for x in r.apoios}
    assert [por[k].pressao for k in (1, 2, 3)] == pytest.approx([1.4 * _q(6.0) * (0.9 + 0.2)] * 3, rel=2e-3)
    assert por[4].pressao >= por[1].pressao                                                      # no alto a carga vai até a terça, e a telha não
    assert f.apoios[0] == pytest.approx(1.2) and por[1].reacao >= 1.2 + (f.apoios[1] - 1.2) / 2 and r.apoios[0].ordem == 1


def test_cumeeira_de_uma_terca_com_vaos_diferentes():
    """Sem a quarta terça da água 2, a da cumeeira segura 1,5 m de um lado e 0,75 do outro (vezes 1/cos θ), com a mesma pressão."""
    p, e, telha = _galpao(calha=cj.SEM_CALHA)
    fora = {b.id for b in e.barras_metalicas if b.nome.startswith("TR1-4.")}
    e.barras_metalicas = [b for b in e.barras_metalicas if b.id not in fora]
    for c in e.conjuntos_metalicos:
        c.barras = {k: i for k, i in c.barras.items() if i not in fora}
    _vento(e, cobertura=True, paredes=False)
    na_cumeeira = {x.face: x for x in _da(e, _verificador(p, e)._vento_nas_telhas, telha).apoios if x.barra.startswith("TR1-5")}      # noqa: SLF001
    q = 1.4 * _q(6.6) * 1.6
    assert (na_cumeeira["Água 1"].reacao, na_cumeeira["Água 2"].reacao) == pytest.approx((0.75 / COS, 1.5 / COS), rel=1e-3)
    assert [x.pressao for x in na_cumeeira.values()] == pytest.approx([q, q], rel=2e-3)


def test_as_bordas_dos_vaos_entram():
    """Na cobertura, as travessas do vão, a 0,50 m das terças vizinhas: seguram 0,25 m de telha. Na parede, a verga e o peitoril, com a folha contada na carga deles."""
    p, e, tercas, _c = _com_vao()
    telha = _por(e, cj.COBRIR, base=list(tercas.barras.values())[:1])
    _vento(e, cobertura=True, paredes=False)
    r = _da(e, _verificador(p, e)._vento_nas_telhas, telha)                                      # noqa: SLF001
    travessas = [x for x in r.apoios if x.barra.startswith("AC1-T")]
    assert len(travessas) == 2 and [x.reacao for x in travessas] == pytest.approx([0.25 / COS] * 2, rel=1e-3)
    # à mão, no meio do pano da água a sotavento ou paralela ao vento: nunca mais que a da faixa da borda
    assert all(0 < x.pressao < 1.4 * _q(6.6) * 1.6 for x in travessas)
    p, e, f = _com_vaos_na_parede(janela={}, portao={})
    telha = _por(e, cj.REVESTIR, base=[f.barras["L1.1"]], beiral=False)
    _vento(e)
    r = _da(e, _verificador(p, e)._vento_nas_telhas, telha)                                      # noqa: SLF001
    da_janela = {x.barra: x for x in r.apoios if x.barra.startswith("AB")}
    # peitoril a 1,60, 0,40 acima da longarina; vergas a 0,20 e a 0,40 das de cima
    assert {k: x.reacao for k, x in da_janela.items()} == pytest.approx({"AB1-P": 0.2, "AB1-V": 0.1, "AB2-V": 0.2}, abs=1e-3)
    assert da_janela["AB1-P"].pressao == pytest.approx(next(x for x in r.apoios if x.ordem == 1).pressao, rel=1e-2)


@pytest.mark.parametrize("folha", [cj.FOLHA_EM_PE, cj.FOLHA_NOS_LADOS])
def test_janelas_de_pilar_a_pilar(folha):
    """Janelas de 1,60 a 2,60 m nos três vãos: a carga das longarinas de 1,20 e 2,80 m fica menor em toda a parede, mas a pressão é a mesma, 1,4 · q · (0,9 + 0,2)."""
    p, e, f = _com_vaos_na_parede()
    for y in (0.0, 5.0, 10.0):
        _por(e, cj.ABERTURA, [(0.0, y, 1.6), (0.0, y + 5.0, 1.6), (0.0, y + 5.0, 2.6), (0.0, y, 2.6)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0), folha=folha)
    telha = _por(e, cj.REVESTIR, base=[f.barras["L1.1"]], beiral=False)
    _vento(e)
    r = _da(e, _verificador(p, e)._vento_nas_telhas, telha)                                      # noqa: SLF001
    por = {x.ordem: x.pressao for x in r.apoios if x.ordem}
    assert (por[1], por[2]) == pytest.approx([1.4 * _q(6.0) * 1.1] * 2, rel=5e-3)


def test_verga_acima_da_ultima_longarina():
    """Portão até 5,0 m, com a última longarina a 4,40 m: a verga segura a telha dali ao alto."""
    p, e, f = _com_vaos_na_parede(portao={"altura": 5.0})
    telha = _por(e, cj.REVESTIR, base=[f.barras["L1.1"]], beiral=False)
    _vento(e)
    r = _da(e, _verificador(p, e)._vento_nas_telhas, telha)                                      # noqa: SLF001
    verga = next(x for x in r.apoios if x.barra.startswith("AB"))
    assert verga.reacao == pytest.approx(fc.paginar(e, telha).faces[0].regiao.bounds[3] - 5.0, abs=1e-3)


def test_passa_ou_nao_e_quantos_bastam(galpao):
    """Com o vento 3 vezes maior, o parafuso passa do limite com 4 por telha: 0,569 · 3 = 1,71 contra 1,17 kN. Cinco levam 1 onda cada um, 1,14 kN."""
    _p, e, telha, vento = galpao
    forte = {i: ft.NaBarra(n.aco, tuple((c, tuple(3.0 * x for x in q), o) for c, q, o in n.trechos)) for i, n in vento.items()}
    r = _da(e, forte, telha)
    assert r.situacao == ft.NAO_ATENDE and r.pedem == 5 and r.conselho() == "passe para 5 parafusos por telha"
    com5 = _da(_mudar(e, telha, parafusos=5, parafuso_tracao=12.36), forte, telha)
    assert com5.situacao == ft.ATENDE and com5.apoios[0].forca == pytest.approx(r.apoios[0].forca / 1.5)
    muito = {i: ft.NaBarra(n.aco, tuple((c, tuple(9 * x for x in q), o) for c, q, o in n.trechos)) for i, n in vento.items()}
    assert _da(e, muito, telha).pedem is None and "telha mais grossa" in _da(e, muito, telha).conselho()


def test_sem_dado_nao_inventa(galpao):
    _p, e, telha, vento = galpao
    produto = pr.PRODUTOS["Isotelha trapezoidal 1000"]
    termica = _mudar(e, telha, linha=pr.TERMICA, produto=produto.nome, espessura=produto.variantes[0].nome)
    r = _da(termica, vento, telha)
    assert r.situacao == ft.INCOMPLETA and any("termoacústica" in x for x in r.sem_verificar) and all(x.resistencias[0].nome == ft.ARRANCA for x in r.apoios)
    ensaio = _da(_mudar(termica, next(c for c in termica.conjuntos_metalicos if c.id == telha.id), telha_ensaio=2.0, parafuso_tracao=12.0), vento, telha)
    assert ensaio.situacao == ft.ATENDE and ensaio.apoios[0].resistencias[0].rd == pytest.approx(1.0)
    assert any("sem vento" in x for x in _da(e, {}, telha).sem_verificar)


def test_translucida_pede_o_ensaio(galpao):
    _p, e, telha, vento = galpao
    luz = _mudar(e, telha, translucida=cj.COM_TRANSLUCIDA)
    assert any("translúcida" in x for x in _da(luz, vento, telha).sem_verificar)
    c = next(c for c in luz.conjuntos_metalicos if c.id == telha.id)
    fraca = _da(_mudar(luz, c, telha_ensaio=0.8), vento, telha)
    assert fraca.apoios[0].resistencias[0].nome == ft.NA_LUZ and fraca.situacao == ft.NAO_ATENDE


def test_arquivo_antigo_fica_com_quatro(galpao):
    _p, e, telha, _v = galpao
    velho = {k: v for k, v in telha.parametros.items() if k not in ("parafusos", "parafuso_tracao", "telha_ensaio")}
    v = cj.conferir(cj.COBRIR, velho)
    assert (v["parafusos"], v["parafuso_tracao"], v["telha_ensaio"]) == (4, 0.0, 0.0)
    assert pr.nas_ondas(5) == pr.nas_ondas(5, 4) and len(pr.nas_ondas(5, 13)) == 5
    com5 = {**telha.parametros, "parafusos": 5}
    assert tg.da_macro(com5) != tg.da_macro(telha.parametros)                                    # a trava ao giro usa os mesmos parafusos


# --- onde sai -------------------------------------------------------------------------------------------------------
class _Ctx:
    def __init__(self, projeto, edificio, metalicas):
        self.projeto, self.edificio, self.resultado = projeto, edificio, type("R", (), {"metalicas": metalicas})()


def test_relatorio_e_central(galpao):
    from estructo.aco.verificacao_edificio import ResultadoMetalicas
    p, e, telha, vento = galpao
    r = ResultadoMetalicas(vento_nas_telhas=vento)
    html = ra.pagina(_Ctx(p, e, r))
    assert "Fixação das telhas à sucção do vento" in html and "Incompleta" in html and "TQS" not in html
    avisos = ra.avisos_dos_perfis(p, e, r)
    assert {a.codigo for a in avisos} == {ra.FIXADOR_SEM_DADO} and len(avisos) == 3
    forte = ResultadoMetalicas(vento_nas_telhas={i: ft.NaBarra(n.aco, tuple((c, tuple(3.0 * x for x in q), o) for c, q, o in n.trechos)) for i, n in vento.items()})
    a = next(a for a in ra.avisos_dos_perfis(p, e, forte) if a.codigo == ra.FIXADOR)
    assert "Para atender, passe para 5 parafusos por telha." in a.mensagem and a.elemento_id in vento
    # sem vento, nada; e o resultado gravado antes não tem o campo
    velho = ResultadoMetalicas([], [])
    del velho.__dict__["vento_nas_telhas"]
    assert not ra.avisos_dos_perfis(p, e, velho) and "Fixação das telhas" not in ra.pagina(_Ctx(p, e, velho))


def test_na_prancha(galpao):
    from estructo.aplicacoes import metalica_telha_detalhes as mtd
    _p, e, telha, _v = galpao
    d = type("D", (), {})()
    for n, texto in ((4, "04"), (5, "05"), (13, "05")):
        d.macro = copy.deepcopy(telha)
        d.macro.parametros.update(parafusos=n, parafuso_tracao=12.4)
        d.p = fc.paginar(e, telha)
        assert f"{mtd.por_telha(d):02d}" == texto
    assert any("à tração de 12,40 kN ou mais." in x for x in mtd.notas(d))


def test_no_corte_saem_os_parafusos_da_conta(monkeypatch):
    """Com um em cada onda baixa, o da junta com a telha vizinha também é desenhado: 196 mm entre todos."""
    from tests.test_prancha_telhamento_as9b import _nos_cortes, _produto
    from tests.test_prancha_telhamento_as9b import _parede as _com_telha
    p, e, _f, telha = _com_telha(produto=_produto("Trapezoidal 40/980", "0,50 mm"))
    for n, maior in ((4, 392.0), (5, 196.0)):
        telha.parametros["parafusos"] = n
        _c, _tudo, feitos = _nos_cortes(monkeypatch, p, e, "TP1")("CANTO")
        xs = sorted(float(q[0]) for q, _n, compr in feitos if compr == 19.0)
        assert len(xs) > 1 and max(np.diff(xs)) <= maior + 1.0
