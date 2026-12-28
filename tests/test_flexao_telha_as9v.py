"""AS.9v: a telha de aço à flexão entre as terças e entre as longarinas (D-4130).

Oráculos: o catálogo da Tuper (TPR 40, 25 e 17) para a seção inteira; a seção efetiva da NBR 14762:2010, 9.2.2, somada em fatias da alma, escrita aqui; os coeficientes de tabela da
viga contínua (1/8, 0,1, 0,08 e 0,0625 de q·L²; 5/384 e 0,006885 de q·L⁴/EI); e o galpão de 12 × 15 m de `test_fechamentos_as9a`, com terças a cada 1,50 m e 10 % de inclinação."""
import copy
import math

import pytest

from estructo.aco import fixadores_telha as ft
from estructo.aco import flexao_telha as fx
from estructo.aco import relatorio as ra
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.modelo import produtos_fechamento as pr
from tests.test_aberturas_cobertura_as9d import _com_vao
from tests.test_calha_na_parede_as9q import _com_parede, _verificador
from tests.test_macros_metalicas_met20d import _por
from tests.test_macros_metalicas_met20e import _vento

COS = 1 / math.hypot(1.0, 0.1)
TP40, TP25, OND = (fx.ONDAS[n] for n in ("Trapezoidal 40/980", "Trapezoidal 25/1020", "Ondulada 17/980"))


@pytest.fixture(scope="module")
def galpao():
    p, e, telha = _com_parede(telha_na_parede=True)
    _vento(e, cobertura=True)
    v = _verificador(p, e)
    return p, e, telha, v._vento_nas_telhas, v.resultado().fatores_da_telha                                          # noqa: SLF001


def _q(z):
    return 0.613 * (35 * 0.86 * (z / 10) ** 0.12) ** 2 / 1000


def _mudar(e, c, **v):
    e, novo = copy.deepcopy(e), copy.deepcopy(c)
    novo.parametros.update(v)
    cm.aplicar(e, cj.lancar(e, novo))
    return e


def _da(e, vento, c):
    return next(r for r in fx.resultados(e, vento) if r.macro_id == c.id)


def _parede(e):
    return next(c for c in e.conjuntos_metalicos if c.tipo == cj.REVESTIR)


# --- a seção --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("onda, e, inercia, modulo, folga", [(TP40, 0.43, 11.13, 4.39, 0.06), (TP40, 0.50, 13.12, 5.18, 0.06), (TP40, 0.65, 17.40, 6.86, 0.06), (TP40, 0.80, 21.68, 8.55, 0.06),
                                                             (TP25, 0.43, 4.01, 2.33, 0.07), (TP25, 0.50, 4.72, 2.74, 0.07), (TP25, 0.65, 6.25, 3.64, 0.07),
                                                             (OND, 0.43, 1.62, 1.86, 0.15), (OND, 0.50, 1.91, 2.20, 0.15), (OND, 0.65, 2.53, 2.92, 0.15)])
def test_a_secao_inteira_e_a_do_catalogo(onda, e, inercia, modulo, folga):
    """cm⁴/m e cm³/m do catálogo. A onda dele tem frisos e cantos redondos; o módulo, que dá a resistência, não passa do dele em mais de 3 %."""
    s = fx.efetiva(onda, e / 1000 - ft.ZINCO, 0.0, True)
    assert s.inercia * 1e8 == pytest.approx(inercia, rel=folga)
    assert modulo * (1 - folga) <= s.modulo * 1e6 <= modulo * 1.03


def _em_fatias(comprida, outra, o, t, fy=230.0, n=4000):
    """A alma em `n` fatias, com as que a 9.2.2.1 e a Tabela 5 tiram; a linha neutra por bisseção. mm; (y, W em mm³/mm)."""
    def larga(b, k, s):
        x = b / t / (0.95 * math.sqrt(k * 2e5 / s))
        return b if x <= 0.673 else b * (1 - 0.22 / x) / x
    h, a = 1000 * o.altura, 1000 * o.alma

    def em(y):
        s = fy * min(1, y / (h - y))
        psi = -(h - y) / y
        be = larga(a, 4 + 2 * (1 - psi) + 2 * (1 - psi) ** 3, s)
        b1 = be / (3 - psi)
        b2 = be / 2 if psi <= -0.236 else be - b1
        fatias = [(0.0, larga(comprida, 4.0, s)), (h, outra)]
        fatias += [(u / a * h, 2 * a / n) for u in ((i + 0.5) / n * a for i in range(n)) if u < b1 or u > a * y / h - b2]
        meio = sum(z * b for z, b in fatias) / sum(b for _z, b in fatias)
        return meio, sum(b * (z - y) ** 2 for z, b in fatias) * t / (1000 * o.passo)
    lo, hi = 0.1 * h, 0.95 * h
    for _ in range(40):
        y = (lo + hi) / 2
        meio, inercia = em(y)
        lo, hi = (y, hi) if meio > y else (lo, y)
    return inercia / max(y, h - y)


@pytest.mark.parametrize("onda", [TP40, TP25])
@pytest.mark.parametrize("e", [0.43, 0.65])
@pytest.mark.parametrize("vale", [True, False])
def test_a_secao_efetiva_em_fatias(onda, e, vale):
    mesas = 1000 * onda.vale, 1000 * onda.crista
    w = _em_fatias(*(mesas if vale else mesas[::-1]), onda, e - 0.04)
    assert fx.efetiva(onda, e / 1000 - ft.ZINCO, fx.FY, vale).modulo * 1e6 == pytest.approx(w, rel=2e-3)
    assert fx.momento(onda, e / 1000 - ft.ZINCO, vale) == pytest.approx(w * 230 / 1.10 / 1000, rel=2e-3)


def test_cortante_e_esmagamento_a_mao():
    """40/980 de 0,50 mm: t = 0,46, alma de √(40² + 30,5²) = 50,30 mm, h/t = 109,3 > 1,4 · √(5 · 200000/230) = 92,3. V = 0,905 · 200000 · 5 · 0,46³/50,30/1,10 = 1592 N por alma,
    · 40/50,30 = 1266 N, com 10,204 almas por metro. Apoio interno com mesa de 75 mm: 19,5 · 0,46² · 230 · 0,7952 · (1 − 0,13·√5) · (1 + 0,13·√163,0) · (1 − 0,04·√109,3)/1,35 = 613 N."""
    t = 0.00046
    assert fx.cortante(TP40, t) == pytest.approx(1.266 * 10.204, rel=2e-3)
    assert fx.esmagamento(TP40, t, 0.075, True) == pytest.approx(0.613 * 10.204, rel=2e-3)
    ponta = 4 * 0.46 ** 2 * 230 * 0.7952 * (1 - 0.25 * 5 ** 0.5) * (1 + 0.68 * 163.0 ** 0.5) * (1 - 0.04 * 109.3 ** 0.5) / 1.35
    assert fx.esmagamento(TP40, t, 0.075, False) == pytest.approx(ponta / 1000 * 10.204, rel=2e-3)


# --- a telha contínua -----------------------------------------------------------------------------------------------
def _telha(n, vao=2.0, a=0.0, b=0.0):
    return fx.Telha(a + n * vao + b, tuple(a + k * vao for k in range(n + 1)), (0.075,) * (n + 1))


def _por_nome(itens, sentido=fx.SOBE):
    return {x.nome: x for x in itens if x.sentido == sentido}


@pytest.mark.parametrize("n, no_vao, no_apoio, k", [(1, 1 / 8, 0.0, 5 / 384), (2, 9 / 128, 1 / 8, 1 / 185), (3, 0.08, 0.1, 0.006885)])
def test_succao_na_viga_continua(n, no_vao, no_apoio, k):
    """Sucção de cálculo de 1,4 kN/m², 1,0 em serviço, telha sem peso, vãos de 2 m. No vão comprime o vale.
    Três vãos: reação de 0,4·q·L na ponta, EI·v = q·L⁴ · (0,025·x − x³/15 + x⁴/24), máximo de 0,006885 em x = 0,446·L."""
    r = _por_nome(fx.verificar(TP40, 0.0005, _telha(n), fx.Cargas(fora=1.4, caso_fora="V"), 120))
    assert r[fx.NO_VAO].solicitante == pytest.approx(no_vao * 1.4 * 4, rel=3e-3) and r[fx.NO_VAO].limite == fx.momento(TP40, 0.00046, True)
    assert (fx.NO_APOIO in r) == (n > 1)
    if n > 1:
        assert r[fx.NO_APOIO].solicitante == pytest.approx(no_apoio * 5.6, rel=3e-3) and r[fx.NO_APOIO].limite == fx.momento(TP40, 0.00046, False)
    m = max(no_vao, no_apoio) * 4.0
    assert r[fx.DEFORMA].solicitante == pytest.approx(1000 * k * 16 / (2e8 * fx.inercia_de_servico(TP40, 0.00046, m)), rel=6e-3)
    assert r[fx.DEFORMA].limite == pytest.approx(2000 / 120) and fx.ALMA not in r               # na sucção a telha não aperta o apoio


def test_inercia_de_servico():
    """Entre a inteira, quase sem carga, e a do escoamento."""
    cheia, fy = (fx.efetiva(TP40, 0.00046, s, True).inercia for s in (0.0, 230.0))
    assert fx.inercia_de_servico(TP40, 0.00046, 0.01) == pytest.approx(cheia)
    assert fy < fx.inercia_de_servico(TP40, 0.00046, 0.4) < cheia


def test_a_sobrecarga_so_nos_vaos_que_pioram():
    """Dois vãos: 0,07 do peso e, com a sobrecarga num só, 0,0957 (49/512) dela; no apoio, 1/8 das duas. γ = 1,5."""
    r = _por_nome(fx.verificar(TP40, 0.0005, _telha(2), fx.Cargas(peso=0.05, sobrecarga=0.25), 120, 0.98), fx.DESCE)
    assert r[fx.NO_VAO].solicitante == pytest.approx(1.5 * 4 * (9 / 128 * 0.05 + 49 / 512 * 0.25), rel=1e-2)
    apoio = 1.5 * 4 * 0.30 / 8
    assert r[fx.NO_APOIO].solicitante == pytest.approx(apoio, rel=1e-6)
    reacao = 1.25 * 1.5 * 0.30 * 2
    assert r[fx.ALMA].solicitante == pytest.approx(reacao, rel=1e-6)
    assert r[fx.COM_REACAO].solicitante == pytest.approx(apoio / fx.momento(TP40, 0.00046, True) + reacao / fx.esmagamento(TP40, 0.00046, 0.075, True), rel=1e-6)
    # a pessoa: 1,2 kN na tábua de 0,98 m, no meio de um dos vãos, 13/64 de P·L
    assert r[fx.PISAR].solicitante == pytest.approx(1.5 * (1.2 / 0.98 * 2 * 0.2074 + 0.05 * 4 * 0.07), rel=1e-2)


def test_combinacoes_a_mao():
    c = fx.Cargas(0.05, 0.04, 0.25, 0.7, 1.4, "D", "F")
    assert [(s, pytest.approx(a), pytest.approx(b)) for s, _n, a, b in fx.combinacoes(c, True)] == [
        (fx.DESCE, 0.075, 0.375), (fx.DESCE, 0.775, 0.30), (fx.DESCE, 0.075 + 0.42, 0.375), (fx.SOBE, 1.36, 0.0)]
    assert [(pytest.approx(a), pytest.approx(b)) for _s, _n, a, b in fx.combinacoes(c, False)] == [(0.05, 0.25), (0.55, 0.175), (0.05 + 0.15, 0.25), (0.96, 0.0)]
    assert not fx.combinacoes(fx.Cargas(peso=0.05, peso_menor=0.05, fora=0.04), True)            # o peso segura


def test_balanco():
    """1,2 m além do apoio: q·a²/2 e a flecha medida contra o dobro do balanço."""
    r = _por_nome(fx.verificar(TP40, 0.0005, _telha(2, a=1.2), fx.Cargas(fora=1.4, caso_fora="V"), 180))
    assert r[fx.NO_APOIO].solicitante == pytest.approx(1.4 * 1.44 / 2) and r[fx.NO_APOIO].balanco and r[fx.NO_APOIO].vao == pytest.approx(1.2)
    assert r[fx.DEFORMA].balanco and r[fx.DEFORMA].limite == pytest.approx(2400 / 180)


# --- no edifício ---------------------------------------------------------------------------------------------------
def test_na_cobertura_a_mao(galpao):
    """Sucção de 1,4 · q · (1,4 + 0,2) em quatro vãos de 1,50/cos θ e balanço curto no beiral: perto de 0,107 · q · L² no segundo apoio, com o peso da telha a favor."""
    _p, e, telha, vento, _f = galpao
    r = _da(e, vento, telha)
    peso = fc.paginar(e, telha).peso
    vao, q = 1.5 / COS, 1.4 * _q(6.6) * 1.6 - peso * COS
    por = _por_nome(r.itens)
    assert por[fx.NO_APOIO].solicitante == pytest.approx(0.107 * q * vao ** 2, rel=0.02) and por[fx.NO_APOIO].vao == pytest.approx(vao, abs=1e-3)
    desce = _por_nome(r.itens, fx.DESCE)
    assert desce[fx.ALMA].solicitante == pytest.approx(1.5 * (1.143 * peso * COS + 1.223 * 0.25 * COS ** 2) * vao, rel=0.02)          # 1,223: a sobrecarga nos dois vãos do apoio e no último
    assert r.situacao == ft.ATENDE and not r.sem_verificar and not r.conselho() and r.itens[0].nome == fx.PISAR


def test_na_parede_o_pe_em_balanco(galpao):
    """A telha de 0,43 mm desce 1,20 m abaixo da primeira longarina: 1,4 · q · 1,1 · 1,2²/2. Presa no pé, é um vão de 1,20 m."""
    _p, e, _t, vento, _f = galpao
    c = _parede(e)
    r = _da(e, vento, c)
    por = _por_nome(r.itens)
    assert por[fx.NO_APOIO].solicitante == pytest.approx(1.4 * _q(6.0) * 1.1 * 0.72, rel=3e-3) and fx.PISAR not in {x.nome for x in r.itens}
    assert r.situacao == ft.NAO_ATENDE and r.espessura == "0,65 mm" and "ponha um apoio na ponta" in r.conselho()
    presa = _da(_mudar(e, c, pontas=cj.NO_PE), vento, c)
    assert presa.situacao == ft.ATENDE and _por_nome(presa.itens)[fx.NO_APOIO].solicitante < 0.5 * por[fx.NO_APOIO].solicitante


def test_o_vao_que_passa(galpao):
    """Vento 4 vezes maior: o momento do segundo apoio passa, e o vão aconselhado é o maior múltiplo de 5 cm que atende."""
    _p, e, telha, vento, _f = galpao
    r = _da(e, _forte(vento, 4), telha)
    x = r.itens[0]
    assert r.situacao == ft.NAO_ATENDE and 0 < r.vao < 1.508 and f"{r.vao:.2f} m".replace(".", ",") in r.conselho()
    m = next(y for y in r.itens if (y.nome, y.sentido) == (fx.NO_APOIO, fx.SOBE))
    if x is m:                                                   # governado pela flexão, vale com L²
        assert r.vao <= 1.508 / math.sqrt(m.aproveitamento) < r.vao + 0.05
    assert r.espessura in pr.espessuras("Trapezoidal 40/980")


def test_a_chapa_cortada_no_vao():
    """Vão na cobertura entre a segunda e a quarta terças, com as travessas a 50 cm delas: há chapa que acaba na travessa, e nenhuma fica com menos de dois apoios."""
    p, e, tercas, _c = _com_vao()
    telha = _por(e, cj.COBRIR, base=list(tercas.barras.values())[:1])
    _vento(e, cobertura=True, paredes=False)
    r = _da(e, _verificador(p, e)._vento_nas_telhas, telha)                                      # noqa: SLF001
    assert r.itens and not any("dois apoios" in x for x in r.sem_verificar)


def test_termoacustica_e_translucida_pedem_o_catalogo(galpao):
    _p, e, telha, vento, _f = galpao
    produto = pr.PRODUTOS["Isotelha trapezoidal 1000"]
    termica = _mudar(e, telha, linha=pr.TERMICA, produto=produto.nome, espessura=produto.variantes[0].nome)
    r = _da(termica, vento, telha)
    assert r.situacao == ft.INCOMPLETA and not r.itens and "termoacústica" in r.sem_verificar[0]
    c = next(c for c in termica.conjuntos_metalicos if c.id == telha.id)
    r = _da(_mudar(termica, c, telha_carga=0.5), vento, telha)
    peso = fc.paginar(termica, c).peso
    assert r.itens[0].solicitante == pytest.approx(_q(6.6) * 1.6 - peso * COS, rel=5e-3) and r.situacao == ft.NAO_ATENDE
    assert _da(_mudar(termica, c, telha_carga=1.5), vento, telha).situacao == ft.ATENDE
    luz = _mudar(e, telha, translucida=cj.COM_TRANSLUCIDA)
    r = _da(luz, vento, telha)
    assert r.situacao == ft.INCOMPLETA and r.itens and "translúcida" in r.sem_verificar[0]
    r = _da(_mudar(luz, next(c for c in luz.conjuntos_metalicos if c.id == telha.id), telha_carga=0.3), vento, telha)
    assert r.itens[0].nome == fx.CATALOGO and r.situacao == ft.NAO_ATENDE and "use uma telha translúcida que aguente mais" in r.conselho()


def test_o_balanco_da_termoacustica(galpao):
    """Pé 1,20 m abaixo da primeira longarina, vãos de 1,467 m: vale por 3 · 1,20 = 3,60 m, e a carga do catálogo cai para (1,467/3,60)³ = 0,068 dela."""
    _p, e, _t, vento, _f = galpao
    produto = pr.PRODUTOS["Isotelha trapezoidal 1000"]
    c = _parede(e)
    novo = _mudar(e, c, linha=pr.TERMICA, produto=produto.nome, espessura=produto.variantes[0].nome, telha_carga=1.0)
    r = _da(novo, vento, c)
    x = r.itens[0]
    assert x.balanco and x.vao == pytest.approx(1.2) and x.limite == pytest.approx((1.46667 / 3.6) ** 3, rel=2e-3) and x.solicitante == pytest.approx(1.1 * _q(6.0), rel=3e-3)
    assert r.situacao == ft.NAO_ATENDE and r.conselho().startswith("diminua o balanço")
    presa = _da(_mudar(novo, _parede(novo), pontas=cj.NO_PE), vento, c)
    assert presa.situacao == ft.ATENDE and presa.itens[0].limite == 1.0


@pytest.mark.parametrize("n, k", [(1, 5 / 384), (2, 1 / 185), (3, 0.006885), (4, 0.006465)])
@pytest.mark.parametrize("a", [0.8, 1.2, 1.6, 2.0])
def test_o_balanco_pelo_catalogo_cobre_a_flecha(n, k, a):
    """Vãos de 2 m, catálogo limitado pela flecha k·q·L⁴/EI = L/180. A carga aceita com um balanço `a` não deixa a ponta passar de 2a/180, com o giro do apoio."""
    from estructo.aco import laje_mista as lm
    livre = _telha(n, a=a)
    aceita = fx._pelo_catalogo("", fx.Cargas(fora=1.4, caso_fora="V"), [livre], 1 / (180 * k * 8)).limite                 # noqa: SLF001
    v = lm._continua(livre.comprimento, livre.apoios, 1.0)                                                               # noqa: SLF001
    assert abs(v.flechas.sum(axis=1)[0]) * aceita <= 2 * a / 180


def _forte(vento, k):
    return {i: ft.NaBarra(n.aco, tuple((c, tuple(k * x for x in q), o) for c, q, o in n.trechos)) for i, n in vento.items()}


@pytest.mark.parametrize("k", [2, 3, 5])
def test_o_conselho_atende(galpao, k):
    """Cada saída da frase, refeita pela conta: a espessura na macro e o vão na telha. Com pontas presas que ainda não passam, a frase pede também os apoios mais perto."""
    _p, e, telha, vento, _f = galpao
    for c in (telha, _parede(e)):
        r = _da(e, _forte(vento, k), c)
        if r.situacao == ft.ATENDE:
            continue
        assert r.conselho()
        if r.espessura:
            assert _da(_mudar(e, c, espessura=r.espessura), _forte(vento, k), c).situacao == ft.ATENDE
        if c is not telha:
            presa = _da(_mudar(e, c, pontas=cj.PE_E_ALTO), _forte(vento, k), c)
            assert (presa.situacao == ft.ATENDE) == r.sem_balanco
            assert r.sem_balanco or r.vao or not r.vao_sem_balanco or "apoio na ponta da telha e aproxime os apoios" in r.conselho()


def test_o_conselho_nao_esquece_a_translucida(galpao):
    _p, e, telha, vento, _f = galpao
    luz = _mudar(e, telha, translucida=cj.COM_TRANSLUCIDA, telha_carga=1.5)
    r = _da(luz, _forte(vento, 5), telha)
    assert {x.nome for x in r.itens if x.aproveitamento > 1} >= {fx.CATALOGO, fx.NO_APOIO} and "; e aproxime os apoios ou use uma telha translúcida que aguente mais" in r.conselho()


def test_longarina_que_falta_num_tramo(galpao):
    """Sem a segunda longarina no tramo do meio, a telha dali vence 2,93 m; antes o apoio contava sem a barra."""
    _p, e, _t, vento, _f = galpao
    e = copy.deepcopy(e)
    e.barras_metalicas = [b for b in e.barras_metalicas if b.nome != "FE1-L2.2"]
    c = _mudar(e, _parede(e), pontas=cj.NO_PE)
    assert max(x.vao for x in _da(c, vento, _parede(c)).itens) == pytest.approx(2.933, abs=2e-3)


def test_apoio_na_propria_ponta():
    """A longarina a 5 mm da ponta presa é um apoio só."""
    class F:
        regiao = type("R", (), {"bounds": (0.0, 0.0, 1.0, 4.0)})
    linhas = [ft.Linha(s, n + 1, 1.0, None, (0.0, 1.0)) for n, s in enumerate((0.005, 2.0, 3.995))]
    chapa = type("C", (), {"contorno": ((0.0, 0.0), (1.0, 0.0), (1.0, 4.0), (0.0, 4.0))})
    assert fx._chapa(chapa, linhas, F, cj.PE_E_ALTO).apoios == (0.0, 2.0, 4.0)                       # noqa: SLF001


def test_vaos_menores_com_o_mesmo_balanco():
    t = _telha(2, a=0.5, b=0.1).vezes(0.5)
    assert t.apoios == (0.5, 1.5, 2.5) and t.comprimento == pytest.approx(2.6)


def test_arquivo_antigo(galpao):
    _p, e, telha, _v, _f = galpao
    velho = {k: v for k, v in _parede(e).parametros.items() if k not in ("telha_carga", "pontas")}
    v = cj.conferir(cj.REVESTIR, velho)
    assert (v["telha_carga"], v["pontas"]) == (0.0, cj.PONTAS_LIVRES)


# --- onde sai ------------------------------------------------------------------------------------------------------
class _Ctx:
    def __init__(self, projeto, edificio, metalicas):
        self.projeto, self.edificio, self.resultado = projeto, edificio, type("R", (), {"metalicas": metalicas})()


def test_relatorio_e_central(galpao):
    from estructo.aco.verificacao_edificio import ResultadoMetalicas
    p, e, _t, vento, fatores = galpao
    assert fatores == fx.Fatores(1.5, 1.5)
    r = ResultadoMetalicas(vento_nas_telhas=vento, fatores_da_telha=fatores)
    html = ra.pagina(_Ctx(p, e, r))
    assert "Telhas entre os apoios" in html and "em balanço" in html and "Para atender, passe para a telha de 0,65 mm" in html and "TQS" not in html
    a = [a for a in ra.avisos_dos_perfis(p, e, r) if a.codigo == ra.TELHA]
    assert len(a) == 2 and "balanço de 1,20 m" in a[0].mensagem
    # processado sem vento, a telha ainda é verificada ao peso, com o aviso; o gravado antes não tem os fatores
    sem = ra.avisos_dos_perfis(p, e, ResultadoMetalicas(fatores_da_telha=fatores))
    assert {a.codigo for a in sem} == {ra.TELHA_SEM_DADO} and "sem vento no último processamento" in sem[0].mensagem
    velho = ResultadoMetalicas([], [])
    assert not ra.avisos_dos_perfis(p, e, velho) and "Telhas entre os apoios" not in ra.pagina(_Ctx(p, e, velho))
