"""AS.9q: o suporte da calha escorado também na longarina do alto da parede (D-3901).

Oráculo: a estática da barra como corpo livre, à mão, no galpão de 12 × 15 m de `test_carga_da_calha_as9p`: gira no parafuso da terça, encosta na longarina e leva a calha
cheia no meio dela. As reações e os momentos são refeitos aqui a partir das peças desenhadas, sem usar as contas do módulo."""
import math

import numpy as np
import pytest

from estructo.aco import torcao_da_calha as tdc
from estructo.aco.secoes import secao
from estructo.aplicacoes import pilares_do_modelo as pdm
from estructo.cargas import somatorios as som
from estructo.modelo import arremates_fechamento as ar
from estructo.modelo import calhas
from estructo.modelo import cargas_da_calha as cc
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import fechamentos as fc
from estructo.processamento import assinaturas
from tests.test_carga_da_calha_as9p import AGUA, UE, _galpao, _verificador
from tests.test_macros_metalicas_met20d import _por
from tests.test_prancha_telhamento_as9b import _docs, _textos

ALTO = 5.6                   # m, da longarina do alto; a terça do beiral está em 6,00


def _com_parede(alto=ALTO, apoio=cj.NA_TERCA_E_NA_PAREDE, encosto=cj.NO_EIXO, telha_na_parede=False, corrente=False, perfil=UE, **v):
    p, e, telha = _galpao(perfil=perfil)
    for x in (0.0, 12.0):
        f = _por(e, cj.FECHAMENTO, [(x, 0.0, 0.0), (x, 15.0, 0.0), (x, 15.0, alto), (x, 0.0, alto)], u=(0.0, 1.0, 0.0), normal=(1.0, 0.0, 0.0),
                 topo=True, oitao=False, encosto=encosto)
        if telha_na_parede:
            _por(e, cj.REVESTIR, base=list(f.barras.values())[:1], beiral=False)
    if corrente:
        tercas = next(c for c in e.conjuntos_metalicos if c.tipo == cj.TERCAS)
        _por(e, cj.CORRENTES, base=[next(iter(tercas.barras.values()))])
    telha.parametros.update(apoio=apoio, **v)
    return p, e, telha


def _calha(e, telha):
    return fc.paginar(e, telha).faces[0].calha


def _maior(v, e, nome):
    ids = {c.barra.id for c in cc.do_edificio(e)[0]}
    return max(x.aproveitamento for k, p in enumerate(v.pecas) if p.elemento.id in ids for x in v.peca(k).verificacoes if x.nome == nome)


# --- estática da barra ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("encosto", [cj.NO_EIXO, cj.POR_FORA_DO_PILAR])
def test_a_barra_fica_em_equilibrio(encosto):
    """Peso na linha do meio da calha, reações no parafuso da terça e na longarina: soma das forças e dos momentos igual a zero."""
    _p, e, telha = _com_parede(encosto=encosto)
    calha = _calha(e, telha)
    cargas, empuxos, falhas = cc.nas_barras(e)
    assert not falhas and len(cargas) == len(empuxos) == 2 * len(calha.posicoes_dos_suportes(*calha.beiral.faixas[0]))
    for c, q in zip(cargas, empuxos):
        meio = 6.0 + math.copysign(6.0 + calha.beiral.dentro + 0.125, c.ponto[0] - 6.0)
        peso, fora = c.permanente + c.variavel, c.fora[0]
        na_terca, na_longarina = np.array([c.empuxo * peso * fora, 0.0, -peso]), np.array([(q.permanente + q.variavel) * q.sentido[0], 0.0, 0.0])
        assert na_terca + na_longarina == pytest.approx([0.0, 0.0, -peso])
        ate = np.array([meio, c.ponto[1], c.ponto[2]])
        momento = np.cross(np.array(c.ponto) - ate, na_terca) + np.cross(np.array(q.ponto) - ate, na_longarina)
        assert momento == pytest.approx([0.0, 0.0, 0.0], abs=1e-9)
        assert q.ponto[2] == pytest.approx(ALTO) and na_longarina[0] * fora < 0 < na_terca[0] * fora
    # o peso todo desce na terça, com a escora
    assert sum(c.variavel for c in cargas) == pytest.approx(2 * 15.2 * AGUA, rel=1e-6)
    comprimentos = [sum(math.dist(a, b) for a, b in zip(x, x[1:])) for x in (calha.caminho_do_suporte(), calha.caminho_da_escora())]
    chapa = 7850 * 9.81e-3 * 0.00065 * calha.desenvolvimento
    assert sum(c.permanente for c in cargas) == pytest.approx(2 * 15.2 * chapa + len(cargas) * 77 * calha.barra[1] * calha.barra[2] * sum(comprimentos), rel=1e-6)


def test_o_parafuso_esta_na_face_da_alma():
    """Ue 200 × 75 com a alma para fora: a face da alma a 37,5 mm do meio da caixa, na perpendicular dela, no meio da aba de 60 mm."""
    _p, e, telha = _com_parede()
    calha = _calha(e, telha)
    c = next(c for c in cc.do_edificio(e)[0] if c.ponto[0] < 1)
    a, b = calha.caminho_do_suporte()[:2]                    # a aba, pelo meio da espessura
    cos = 1 / math.sqrt(1.01)
    assert (-c.ponto[0], c.ponto[2] - 6.0) == pytest.approx(((a[0] + b[0]) / 2 - calha.barra[2] / 2 / cos, (a[1] + b[1]) / 2), abs=1e-6)
    assert -c.ponto[0] == pytest.approx(0.0375 / cos + 0.1 * (c.ponto[2] - 6.0), abs=1e-6)


def test_momento_na_barra_a_mao():
    """Diagrama da barra de corpo livre: nas duas quinas e no pé da escora. Majorado por 1,5, no suporte com a maior faixa."""
    _p, e, telha = _com_parede()
    calha = _calha(e, telha)
    b, t = calha.beiral, calha.barra
    faixa = max(m for _t, m in calha.faixas_dos_suportes())
    x, z = calha.no_parafuso
    meio, perna = b.dentro + 0.125, b.dentro - t[2] / 2
    braco = calha.perfil[0][1] - 0.01
    peso = 1.5 * (calha.peso_cheia * faixa + 77 * t[1] * t[2] * (braco + 0.4 + 2 * (meio - x)))
    empuxo = peso * (meio - x) / (z + 0.4)
    fundo = calha.perfil[1][1]
    por_cima = peso * (perna - x) + empuxo * (braco - z)
    por_baixo = peso * (meio - perna) - empuxo * (braco + 0.4)                               # o mesmo ponto, visto do outro lado
    assert por_cima == pytest.approx(-por_baixo, rel=1e-9)
    assert calha.momento == pytest.approx(max(por_cima, peso * (meio - perna), empuxo * (fundo + 0.4)), rel=1e-9)
    assert calha.momento <= calha.resistente


# --- na análise e na verificação --------------------------------------------------------------------------------------
def test_no_portico_o_par_faz_o_mesmo_momento_do_peso():
    """As forças e os momentos que chegam às barras, somados num ponto: o peso da calha no meio dela, sem sobra na horizontal."""
    p, e, telha = _com_parede()
    cargas, empuxos, _f = cc.nas_barras(e)
    assert {c.barra.funcao for c in cargas} == {"Terça"} and {c.barra.funcao for c in empuxos} == {"Longarina"}
    snap = pdm.portico_resolvido(p, e)[0]
    nos, barras = {n.id: np.array([n.x, n.y, n.z]) for n in snap.nos}, {b.id: b for b in snap.barras}
    meio, forca, momento = _calha(e, telha).beiral.dentro + 0.125, np.zeros(3), np.zeros(3)
    for c in snap.cargas_concentradas:
        if c.origem[0].motivo == "carga_da_calha":
            a, b = nos[barras[c.barra_id].no_i], nos[barras[c.barra_id].no_j]
            if (onde := a + (b - a) * c.posicao / math.dist(a, b))[0] > 6.0:              # só a água da esquerda
                continue
            forca += c.forca
            momento += np.cross(onde, c.forca) + c.momento
    peso = sum(c.permanente + c.variavel for c in cargas if c.ponto[0] < 6.0)
    assert forca == pytest.approx([0.0, 0.0, -peso], rel=1e-3, abs=1e-3)
    assert momento[1] == pytest.approx(-meio * peso, rel=5e-3)                             # y da origem: -(x·Fz) com x = -meio e Fz = -peso


def test_a_torcao_da_terca_quase_some_com_a_corrente():
    p, e, telha = _com_parede(corrente=True, apoio=cj.SO_NA_TERCA)
    so_na_terca = _maior(_verificador(p, e), e, tdc.NOME)
    telha.parametros["apoio"] = cj.NA_TERCA_E_NA_PAREDE
    na_parede = _maior(_verificador(p, e), e, tdc.NOME)
    assert so_na_terca > 1.0 > na_parede and na_parede < so_na_terca / 4


def test_torque_da_terca_a_mao():
    """Em torno do centro de torção, que no Ue 200 × 75 × 25 × 2,65 fica 70,8 mm do meio da caixa, do lado da alma: peso × (parafuso - centro) + empuxo × altura."""
    p, e, _telha = _com_parede()
    v = _verificador(p, e)
    s = secao(UE)
    cs = s.b / 2 - s.xg - s.x0
    assert 1000 * cs == pytest.approx(70.8, abs=0.1)
    c = next(c for c in cc.do_edificio(e)[0] if c.ponto[0] < 1)
    cos, sen = 1 / math.sqrt(1.01), 0.1 / math.sqrt(1.01)
    # a largura do perfil acompanha a telha: para fora e para baixo
    longe, acima = -c.ponto[0] - cs * cos, c.ponto[2] - 6.0 + cs * sen
    comeco = np.array(c.barra.inicio)
    rumo = (np.array(c.barra.fim) - comeco) / math.dist(c.barra.inicio, c.barra.fim)
    torques = v._calha._torques(c.barra.id, s, comeco, rumo)  # noqa: SLF001
    x = float((np.array(c.ponto) - comeco) @ rumo)
    assert min(torques, key=lambda q: abs(q[0] - x))[1][1] == pytest.approx(c.variavel * (longe + c.empuxo * acima), rel=1e-6)


def test_terca_aberta_para_fora_e_projeto_sem_a_escolha():
    """Com a alma para dentro, o parafuso vai à face de dentro da alma, a 37,5 - 2,65 mm do meio da caixa, do outro lado. Sem o parâmetro gravado, só na terça."""
    _p, e, telha = _com_parede()
    for b in e.barras_metalicas:
        if b.funcao == "Terça" and min(b.inicio[0], 12 - b.inicio[0]) < 0.01:
            b.inicio, b.fim, b.angulo = b.fim, b.inicio, -b.angulo
    c = next(c for c in cc.do_edificio(e)[0] if c.ponto[0] < 1)
    assert -c.ponto[0] == pytest.approx(-(0.0375 - 0.00265) * math.sqrt(1.01) + 0.1 * (c.ponto[2] - 6.0), abs=1e-6)
    com = cc.nas_barras(e)
    del telha.parametros["apoio"]
    cargas, empuxos, _f = cc.nas_barras(e)
    assert com[1] and not empuxos and all(c.empuxo == 0.0 for c in cargas)


def test_somatorio_so_tem_o_peso():
    p, e, _telha = _com_parede()
    parcelas = [x for i in e.instancias() for x in som.somar(p, e, i.pavimento_id, i.indice).parcelas if x.parte.startswith("calha:")]
    assert sum(x.total for x in parcelas) == pytest.approx(sum(c.permanente + c.variavel for c in cc.do_edificio(e)[0]))


def test_o_apoio_e_a_longarina_mudam_a_assinatura():
    _p, e, telha = _com_parede(apoio=cj.SO_NA_TERCA)
    antes, do_edificio = cc.assinatura(e), assinaturas(e)
    telha.parametros["apoio"] = cj.NA_TERCA_E_NA_PAREDE
    depois = cc.assinatura(e)
    assert antes != depois and do_edificio != assinaturas(e)
    longarina = cc.nas_barras(e)[1][0].barra
    longarina.inicio, longarina.fim = ((*q[:2], q[2] - 0.05) for q in (longarina.inicio, longarina.fim))
    assert cc.assinatura(e) != depois


# --- sem longarina ao alcance -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("alto", [5.0, 5.99])
def test_longarina_longe_ou_atras_da_terca_nao_conta(alto):
    _p, e, telha = _com_parede(alto=alto)
    pag = fc.paginar(e, telha)
    calha = pag.faces[0].calha
    assert calha.z_da_longarina is None and calha.empuxo == 0.0 and not calha.caminho_da_escora()
    assert any("Nenhuma longarina serve" in a for a in pag.avisos)
    _q, e2, t2 = _com_parede(alto=alto, apoio=cj.SO_NA_TERCA)
    assert calha.momento == pytest.approx(_calha(e2, t2).momento) and not any("Nenhuma longarina serve" in a for a in fc.paginar(e2, t2).avisos)
    assert not cc.nas_barras(e)[1]


def test_longarina_interrompida_nao_conta():
    """Falta a do vão do meio: a água toda volta a ficar só na terça."""
    _p, e, telha = _com_parede()
    do_meio = next(b for b in e.barras_metalicas if b.funcao == "Longarina" and abs(b.inicio[2] - ALTO) < 1e-6 and b.inicio[0] < 1 and 4.9 < min(b.inicio[1], b.fim[1]) < 5.1)
    e.barras_metalicas.remove(do_meio)
    faces = fc.paginar(e, telha).faces
    assert sorted(f.calha.z_da_longarina is None for f in faces) == [False, True]


# --- geometria ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("encosto", [cj.NO_EIXO, cj.POR_FORA_DO_PILAR])
def test_a_escora_passa_por_fora_da_parede_e_chega_a_longarina(encosto):
    _p, e, telha = _com_parede(encosto=encosto, telha_na_parede=True)
    pag = fc.paginar(e, telha)
    calha = pag.faces[0].calha
    pecas = [x for x in pag.pecas if x.tipo == ar.ESCORA]
    assert len(pecas) == len([x for x in pag.pecas if x.tipo == ar.SUPORTE]) == len(cc.do_edificio(e)[0])
    face = max(x for _z, x in calha.beiral.longarinas)
    for x in pecas:
        zs = [q[2] for aba in x.abas for q in aba]
        assert min(zs) == pytest.approx(ALTO - calhas.ABAIXO_DA_LONGARINA) and max(zs) == pytest.approx(6.0 + calha.perfil[1][1] - 0.00065 / 2 - calha.barra[2])
        fora = min(max(-q[0], q[0] - 12.0) for aba in x.abas for q in aba) - calha.barra[2] / 2
        assert fora >= calha.beiral.parede + 0.004 and calha.beiral.parede >= face + 0.039           # a telha 40/980 entre as duas
        assert x.massa == pytest.approx(7850 * calha.barra[1] * calha.barra[2] * x.comprimento)
        assert x.chapa == "barra chata"


def test_longarina_por_fora_afasta_a_calha_sem_a_telha_da_parede():
    """O Ue 200 por fora do pilar passa mais que o pilar: a barra não pode atravessar a longarina."""
    _p, e, telha = _com_parede(encosto=cj.POR_FORA_DO_PILAR)
    calha = _calha(e, telha)
    longarina = next(b for b in e.barras_metalicas if b.funcao == "Longarina" and b.inicio[0] < 1)
    a = fc.bm.eixo_montado(longarina)[0]
    assert calha.beiral.parede == pytest.approx(-a[0] + 0.10) and calha.caminho_da_escora()[0][0] > calha.beiral.parede


def test_longarina_so_num_vao_tambem_afasta_a_calha():
    """Não serve de apoio, mas a calha e o condutor passam por fora dela."""
    _p, e, telha = _com_parede(encosto=cj.POR_FORA_DO_PILAR)
    inteira = _calha(e, telha)
    e.barras_metalicas = [b for b in e.barras_metalicas if b.funcao != "Longarina" or min(b.inicio[1], b.fim[1]) < 1.0]
    calha = _calha(e, telha)
    assert calha.z_da_longarina is None and calha.beiral.parede == pytest.approx(inteira.beiral.parede)


def test_longarina_atras_da_calha_dispensa_a_escora():
    """A 25 cm da terça: a própria barra do suporte encosta nela."""
    _p, e, telha = _com_parede(alto=5.92, calha_a=0.30)
    calha = _calha(e, telha)
    assert calha.z_da_longarina is None                       # a 8 cm do parafuso o braço é curto demais
    _p, e, telha = _com_parede(alto=5.80, calha_a=0.30)
    calha = _calha(e, telha)
    assert calha.z_da_longarina == pytest.approx(-0.20) and not calha.caminho_da_escora() and calha.empuxo > 0
    assert not [x for x in fc.paginar(e, telha).pecas if x.tipo == ar.ESCORA]


@pytest.mark.parametrize("tipo", [cj.RETANGULAR, cj.INCLINADA])
def test_prancha_com_a_escora(tipo):
    p, e, telha = _com_parede(telha_na_parede=True, encosto=cj.POR_FORA_DO_PILAR, calha=tipo)
    docs = _docs(p, e)
    detalhes = _textos(next(d for n, d in docs.items() if n.startswith("Detalhes do telhamento") and n.endswith(telha.nome)))
    calha = _calha(e, telha)
    livre = 1000 * (calha.perfil[1][1] - calha.barra[2] + 0.4)
    assert f"{livre:.0f}" in detalhes and "PARAFUSO EM FURO OBLONGO NA VERTICAL" in detalhes
    assert any("ESCORA DO SUPORTE" in t for t in detalhes)
    planta = _textos(next(d for n, d in docs.items() if n.startswith("Planta de telhamento") and n.endswith(telha.nome)))
    assert any(t.startswith("Escora do suporte ") for t in planta) and any("oblongo" in t for t in planta)


def test_a_escada_marinheiro_continua_na_parede():
    """A opção da calha tem nome próprio: com o da escada, a fixação dela passava a «Na terça e na parede»."""
    [fixacao] = [q for q in cj.PARAMETROS[cj.MARINHEIRO] if q.chave == "fixacao"]
    assert fixacao.opcoes == ("Na parede", "No perfil") and fixacao.padrao == "Na parede"
