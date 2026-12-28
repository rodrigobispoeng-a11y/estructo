"""MET.9g: terça contínua com transpasse no edifício metálico (D-3320).

Oráculos: a viga de dois vãos com o trecho do transpasse dobrado, pelo método das forças integrado à mão; o peso do perfil somado à mão; e a mesma
linha na calculadora (`terca_continua.calcular`, conferida com o guia do AISI na MET.9b), que resolve os esforços por outro caminho."""
import copy
from dataclasses import replace

import pytest

from estructo import criterios as cr
from estructo.aco import barra_carregada as bc
from estructo.aco import relatorio as rl
from estructo.aco import terca_continua as tc
from estructo.aco import verificacao_edificio as ve
from estructo.aco.materiais import aco
from estructo.analitico import aco as aan
from estructo.analitico import combinacoes as cm
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import validar
from estructo.modelo.arquivo_provisorio import de_dicionario, para_dicionario
from tests.test_macros_metalicas_met20d import _das, _por
from tests.test_macros_metalicas_met20e import _de_aco_cheio
from tests.test_nos_e_barras_met20g import _b, _vazio

UE, UE_ALTO = "Ue 200 × 75 × 25 × 2,65", "Ue 250 × 85 × 25 × 3,00"
CF = "NBR 6649/6650 CF-26"
ALTO = 4.0


def _sobre_postes(vaos, lado=0.6, permanente=0.0, variavel=0.0, perfil=UE, **campos):
    """Uma terça de nível sobre postes finos: apoios quase sem recalque que quase não tiram momento dela."""
    p, e = _vazio()
    xs = [0.0]
    for v in vaos:
        xs.append(xs[-1] + v)
    for x in xs:
        _b(e, (x, 0.0, 0.0), (x, 0.0, ALTO), perfil="TQ 50 × 2,00", funcao=bm.PILAR)
    campos = {"transpasses": tuple((x, lado, lado) for x in xs[1:-1]), **campos}
    t = _b(e, (0.0, 0.0, ALTO), (xs[-1], 0.0, ALTO), perfil=perfil, funcao="Terça", articulada_inicio=True, articulada_fim=True,
           carga_permanente=permanente, carga_variavel=variavel, **campos)
    t.nome = "T1"
    return p, e, t


def _verificar(p, e):
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    return {q.nome: q for q in r.perfis}


def _criterio(p, chave, valor):
    next(c for c in p.criterios if c.chave == chave).valor = valor


def _de(q, nome):
    return next(v for v in q.verificacoes if v.nome == nome)


# --- pórtico --------------------------------------------------------------------------------------------------------
def test_momento_no_apoio_com_o_transpasse_dobrado():
    """Dois vãos de 6 m com q = 1 kN/m e transpasse de 0,90 m de cada lado. Por simetria, a reação da ponta anula a flecha dela na viga engastada no
    meio: R·∫x²/EI = (q/2)·∫x³/EI, com EI até c = 5,10 m e 2EI dali ao apoio."""
    L, c, q = 6.0, 5.1, 1.0
    i2, i3 = c ** 3 / 3 + (L ** 3 - c ** 3) / 6, c ** 4 / 4 + (L ** 4 - c ** 4) / 8
    r = q / 2 * i3 / i2
    p, e, t = _sobre_postes((L, L), 0.9, variavel=q)
    snap, casos, *_ = pdm.portico_resolvido(p, e)
    minhas = [b for b in snap.barras if b.origem and b.origem[0].elemento_id == t.id]
    momentos = [cm.esforcos_na_estacao(snap, casos["Variável"], s)[4] for b in minhas for s in cm.estacoes(snap, b.id, 8)]
    assert max(momentos) == pytest.approx(q * L ** 2 / 2 - r * L, rel=1e-2)            # 5,27 contra 4,50 kN·m do perfil corrido
    assert max(momentos) > 1.05 * q * L ** 2 / 8


def test_peso_dos_dois_perfis():
    """Três vãos de 6 m e quatro abas de 0,60 m: 18 + 2,4 m de perfil, no pórtico, no somatório e na massa da barra."""
    p, e, t = _sobre_postes((6.0, 6.0, 6.0))
    snap, *_ = pdm.portico_resolvido(p, e)
    comp = {b.id: b.origem[0].intervalo[1] - b.origem[0].intervalo[0] for b in snap.barras if b.origem and b.origem[0].elemento_id == t.id}
    cargas = {c.barra_id: -c.q[2] for c in snap.cargas if c.caso == "PP" and c.barra_id in comp}
    w = aan.peso_por_metro(UE)
    assert sum(q * comp[b] for b, q in cargas.items()) == pytest.approx(20.4 * w)
    assert sorted({round(q / w, 6) for q in cargas.values()}) == [1.0, 2.0]
    from estructo.modelo.perfis_metalicos import perfil
    assert bm.massa(t) == pytest.approx(20.4 * perfil(UE).massa)


# --- verificação ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("vaos", [(6.0, 6.0), (6.0, 6.0, 6.0), (5.0, 6.0, 6.0, 5.0)])
def test_igual_a_calculadora(vaos):
    """A mesma linha, carga, aço e parafusos: cada verificação a até 2 %, com a variável em vãos alternados."""
    p, e, _t = _sobre_postes(vaos, permanente=0.15, variavel=0.60)
    q = _verificar(p, e)["T1"]
    d = bc.DadosBarra(perfil=UE, aco=CF, esquema=bc.CONTINUA, numero_vaos=len(vaos), vao=max(vaos), vao_extremo=vaos[0], travamentos=0,
                      permanente=bc.Carga(q=0.15), variavel=bc.Carga(q=0.60), transpasses=(0.6, 0.6, 0.6), limite_flecha=250.0,
                      parafuso_diametro=0.0127)
    r = {v.nome: v.aproveitamento for v in tc.calcular(d, bc.secao_da_barra(UE), aco(CF)).verificacoes}
    achado = {v.nome: v.aproveitamento for v in q.verificacoes if v.nome in r}
    assert set(r) == set(achado) and len(r) >= 8
    # o Cb é arredondado para baixo, de 0,05 em 0,05: a flexão fica até 4 % a favor da segurança
    com_cb = {bc.MX}
    assert all(0.99 * r[n] <= achado[n] <= 1.04 * r[n] for n in com_cb)
    assert {n: v for n, v in achado.items() if n not in com_cb} == pytest.approx({n: v for n, v in r.items() if n not in com_cb}, rel=0.02, abs=0.002)
    assert q.comprimento == pytest.approx(sum(vaos)) and q.flambagem == pytest.approx((max(vaos),) * 2)


def test_continua_gasta_menos_que_a_biapoiada():
    p, e, t = _sobre_postes((6.0, 6.0, 6.0), permanente=0.15, variavel=0.60)
    continua = _verificar(p, e)["T1"]
    e.barras_metalicas.remove(t)
    for k in range(3):
        _b(e, (6.0 * k, 0.0, ALTO), (6.0 * k + 6.0, 0.0, ALTO), perfil=UE, funcao="Terça", articulada_inicio=True, articulada_fim=True,
           carga_permanente=0.15, carga_variavel=0.60).nome = f"B{k + 50}"
    r = _verificar(p, e)
    assert _de(continua, "Flecha").aproveitamento < 0.8 * _de(r["B51"], "Flecha").aproveitamento


def test_transpasse_curto_fora_do_apoio_ou_em_perfil_laminado():
    p, e, t = _sobre_postes((6.0, 6.0), 0.2, variavel=0.5)
    assert "1,5 vez a altura" in _verificar(p, e)["T1"].motivo
    t.transpasses = ((4.0, 0.6, 0.6),)
    assert "fora dos apoios" in _verificar(p, e)["T1"].motivo
    t.transpasses, t.perfil = ((6.0, 0.6, 0.6),), "W 200 × 15,0"
    assert "U ou Ue dobrado" in _verificar(p, e)["T1"].motivo


def test_parafusos_pelos_criterios():
    """Um só parafuso no suporte leva o dobro da força de cada um dos dois; sem diâmetro, não há verificação e sai a nota."""
    p, e, _t = _sobre_postes((6.0, 6.0), variavel=0.5)
    dois = _de(_verificar(p, e)["T1"], "Parafusos do suporte").solicitante
    _criterio(p, "metalicas_terca_parafusos_suporte", 1.0)
    assert _de(_verificar(p, e)["T1"], "Parafusos do suporte").solicitante == pytest.approx(2 * dois, rel=1e-6)
    _criterio(p, "metalicas_terca_parafuso", "Não verificar")
    q = _verificar(p, e)["T1"]
    assert not [v for v in q.verificacoes if "arafuso" in v.nome] and any("não estão verificados" in a for a in q.avisos)


def test_parafuso_alem_do_apoio_nao_para_as_outras_pecas():
    """A distância até a ponta igual ao transpasse: a terça sai com o motivo e o resto do edifício continua verificado."""
    p, e, t = _sobre_postes((6.0, 6.0), variavel=0.5)
    t.transpasses = tuple((x, 0.30, 0.30) for x, _a, _b in t.transpasses)
    _criterio(p, "metalicas_terca_parafuso_borda", 300.0)
    r = _verificar(p, e)
    assert "além do apoio" in r["T1"].motivo and any(q.aproveitamento for n, q in r.items() if n != "T1")
    t.transpasses = ((6.0, 0.0, 0.0),)
    assert "1,5 vez a altura" in _verificar(p, e)["T1"].motivo


def test_troca_do_perfil_com_os_mesmos_esforcos():
    """O perfil mais alto na mesma linha: flecha pela razão das inércias e descarte rápido coerente com a conta inteira."""
    p, e, t = _sobre_postes((6.0, 6.0), variavel=0.5, permanente=0.1)
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    k = next(i for i, q in enumerate(v.pecas) if q.elemento.id == t.id)
    antes, depois = v.peca(k), v.peca(k, UE_ALTO)
    razao = ve.secao(UE).ix / ve.secao(UE_ALTO).ix
    assert _de(depois, "Flecha").solicitante == pytest.approx(razao * _de(antes, "Flecha").solicitante, rel=0.03)
    assert depois.perfil == UE_ALTO and depois.aproveitamento < antes.aproveitamento
    assert not v.nao_passa(k, UE_ALTO, 1.0) and v.nao_passa(k, UE, 0.5 * _de(antes, "Flecha").aproveitamento)


# --- macro, arquivo e relatório -------------------------------------------------------------------------------------
def _galpao_continuo(**valores):
    p, e, base, _tr = _de_aco_cheio()
    antiga = e.conjuntos_metalicos[0]
    valores = {**antiga.parametros, "apoio": cj.COM_TRANSPASSE, **valores}
    from estructo.modelo import comandos as cmd
    cmd.aplicar(e, cj.lancar(e, replace(antiga, parametros=valores)))
    return p, e, base, next(c for c in e.conjuntos_metalicos if c.id == antiga.id)


def test_macro_lanca_a_linha_com_os_transpasses():
    """Quatro pórticos a cada 5 m com balanço de 0,40 m: apoios internos a 5,40 e 10,40 m da ponta."""
    _p, e, _base, tr = _galpao_continuo(balanco=0.4, transpasse=0.5, transpasse_extremo=0.7)
    b = _das(e, tr)["2"]
    assert b.comprimento == pytest.approx(15.8) and b.articulada_inicio and b.articulada_fim
    assert b.transpasses == ((5.4, 0.7, 0.7), (10.4, 0.7, 0.7))
    assert validar(_p) is not None and de_dicionario(para_dicionario(_p)).edificios[0].barras_metalicas == e.barras_metalicas


@pytest.mark.parametrize("valores, motivo", [(dict(transpasse=0.2), "1,5 vez a altura"), (dict(transpasse=2.4), "não cabem"),
                                             (dict(perfil="W 200 × 15,0"), "U ou Ue dobrado")])
def test_macro_recusa_com_motivo(valores, motivo):
    from estructo.modelo.comandos import ComandoRecusado
    with pytest.raises(ComandoRecusado, match=motivo):
        _galpao_continuo(**valores)


def test_galpao_com_balanco_e_correntes():
    """Vão de 5 m com uma linha de corrente: KL de 5,00 e 2,50 m. O balanço de 0,40 m flamba com 2,1 vezes e não tem transpasse."""
    p, e, _base, tr = _galpao_continuo(balanco=0.4)
    _por(e, cj.CORRENTES, base=tr.barras.values())
    v = ve.Verificador(p, e, pdm.portico_resolvido(p, e))
    r = {q.nome: q for q in v.resultado().perfis}
    tercas = {n: q for n, q in r.items() if q.tipo == "Terça"}
    assert len(tercas) == len(tr.barras) and all(q.verificado for q in tercas.values()), {n: q.motivo for n, q in tercas.items()}
    assert tercas["TR1-2"].flambagem == pytest.approx((5.0, 2.5)) and tercas["TR1-2"].destravado == pytest.approx(2.5)
    c = next(q for q in v.pecas if q.rotulo == "TR1-2").continua
    assert c.apoios == pytest.approx((0.4, 5.4, 10.4, 15.4)) and c.travados == pytest.approx((2.9, 7.9, 12.9))
    assert c.linha().balancos == (0, 4) and [c.linha().transpassa(k) for k in range(6)] == [False, False, True, True, False, False]


def test_vento_com_succao_local_entra_na_linha():
    """A sucção do vento inverte a terça: o suporte e a flecha passam a ser do vento, com a sucção local das bordas (D-3110)."""
    p, e, _base, _tr = _galpao_continuo()
    e.vento.v0, e.vento.cobertura, e.vento.paredes = 45.0, True, True
    q = _verificar(p, e)["TR1-2"]
    assert "sucção local" in _de(q, bc.MX).combinacao or "Vento" in _de(q, bc.MX).combinacao
    assert _de(q, "Parafusos do suporte").solicitante > 0


def test_relatorio_mostra_a_linha():
    p, e, t = _sobre_postes((6.0, 6.0), variavel=0.5)
    r = ve.verificar(p, e, pdm.portico_resolvido(p, e))
    from types import SimpleNamespace
    texto = rl.pagina_do_elemento(SimpleNamespace(edificio=e, resultado=SimpleNamespace(metalicas=r)), t.id)
    assert "Linha contínua com vãos de 6,00 + 6,00 m e transpasse de 0,60 m" in texto and "Alma no transpasse" in texto


def test_criterios_e_validacao():
    for chave in ("metalicas_terca_parafuso", "metalicas_terca_parafuso_classe", "metalicas_terca_parafusos_ponta",
                  "metalicas_terca_parafusos_suporte", "metalicas_terca_parafuso_borda"):
        assert chave in cr.POR_CHAVE
    p, _e, t = _sobre_postes((6.0, 6.0))
    assert not [x for x in validar(p) if "transpasse" in x.mensagem]
    ruim = copy.deepcopy(t)
    ruim.transpasses = ((6.0, -0.6, 0.6),)
    assert any("transpasse" in x.mensagem for x in bm.validar_barra(ruim, "x"))
