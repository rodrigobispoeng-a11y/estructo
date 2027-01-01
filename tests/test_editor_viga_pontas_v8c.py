"""V.8c, V.8d e V.8e: pontas das barras, altura útil das camadas desenhadas, viga inclinada e armadura de pele, conferidas a cada
edição do detalhe da viga.

Oráculos à mão (C30, CA-50, c = 3 cm, estribo ø5, pilares de 20 cm; NBR 6118:2023 com a Emenda 1:2026). A(ø16) = 2,0106 cm².
Ancoragem (9.4.2.4, 9.4.2.5): fbd = 3,259 MPa em boa aderência e 0,7 disso em má; ℓb(ø16) = 53,37 cm embaixo e 76,25 em cima.
V1 20 × 50 biapoiada de 5 m com 20 kN/m (`test_juntar_ferros.caso`): força a ancorar embaixo em P1 e P2 = 1,61 cm² e negativo
  mínimo de 1,50 cm² em cima (entradas, do dimensionamento). Trecho reto no apoio: 20 − 3 = 17 cm.
  com o gancho de 19 cm: (17 + 19)/(0,7 · 53,37) = 0,9636; 2 ø16 ancoram 3,875 cm²;
  sem ele: 17/53,37 = 0,3185 → 1,281 cm² < 1,61; em cima 17 cm < ℓb,mín = 0,3 · 76,25 = 22,9 cm → nada.
"""
from __future__ import annotations

import copy
import math

import pytest

from estructo.aplicacoes import conferencia_armadura as ca
from estructo.aplicacoes import conferencia_viga as cv
from estructo.aplicacoes import vigas_do_modelo as vm

A16 = 2.0106


def _documentos(modulo, q):
    from importlib import import_module
    proj, ed, ter = import_module(modulo).caso(q=q)[:3]
    return {d.nome: d for d in vm.documentos(proj, ed, pavimentos=[ter.id], servico=False)[0]}


@pytest.fixture(scope="module")
def _biapoiada():
    return _documentos("test_juntar_ferros", 20.0)["V1"]


@pytest.fixture(scope="module")
def _continua():
    return _documentos("test_fatia_viga_continua", 45.0)


@pytest.fixture
def doc(_biapoiada):
    return copy.deepcopy(_biapoiada)


def _ferros(doc, face, teste=lambda f: True):
    topo = doc.aplicacao["elevacao_topo"]
    return [o.ferro for o in doc.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.faixa is None
            and cv._face(o.ferro, topo) == face and teste(o.ferro)]


def _faltas(doc):
    return [ln for ln in ca.conferir_documento(doc) if ln.atende is False]


def _perna(f, x_da_ponta, cm):
    """A perna da ponta em `x_da_ponta` passa a ter `cm` (0 = sem gancho)."""
    i = 0 if abs(f.pontos[0][0] - x_da_ponta) < 0.01 else -1
    canto = f.pontos[1 if i == 0 else -2]
    if cm == 0:
        del f.pontos[i]
    else:
        sinal = math.copysign(1.0, f.pontos[i][1] - canto[1])
        f.pontos[i] = (canto[0], canto[1] + sinal * cm / 100)


# --- a edição não muda o pedido ----------------------------------------------------------------------------------------------
def test_edicao_gravada_na_viga_nao_baixa_o_pedido():
    """Pelo editor, a barra editada vai para a armação e o detalhe se refaz. O pedido continua o do cálculo: a 3ª ø16 cortada em
    2,75 m deixa 2 ø16 onde o momento decalado pede mais (a conta de `test_editor_viga_reverificacao_v8`)."""
    from estructo.vigas import juncao
    from test_fatia_viga_continua import caso
    proj, ed, ter, v1, _v2 = caso(q=45.0)

    def gerar():
        return next(d for d in vm.documentos(proj, ed, pavimentos=[ter.id], servico=False)[0] if d.nome == "V1")
    antes = gerar()
    (f,) = _ferros(antes, "inferior", lambda f: f.quantidade == 1 and f.bitola == 16.0)
    x0, x1 = cv._intervalo(f)
    v1.edicoes_armadura = [juncao.especificacao_editar("inferior", (x0, x1, 16.0), x0, 2.75, 16.0, 1)]
    depois = gerar()
    assert depois.aplicacao["exigido"]["envoltoria"] == antes.aplicacao["exigido"]["envoltoria"]
    (ln,) = _faltas(depois)
    assert ln.descricao.startswith("Trecho de") and ln.adotada == pytest.approx(2 * A16, abs=0.01)


# --- V.8c: apoio extremo -------------------------------------------------------------------------------------------------------
def test_sem_edicao_nada_falta(_biapoiada, _continua):
    for d in (_biapoiada, *_continua.values()):
        assert not _faltas(d)


@pytest.mark.parametrize("perna, falta", [(19, False), (0, True), (8, True)])
def test_gancho_do_positivo_no_apoio_extremo(doc, perna, falta):
    """Tirado o gancho, ou encurtado abaixo dos 8φ retos (9.4.2.3: 12,8 cm), a barra ancora só pelo trecho reto."""
    (f,) = _ferros(doc, "inferior", lambda f: f.quantidade == 2)
    _perna(f, -0.07, perna)
    linhas = _faltas(doc)
    assert [ln.descricao for ln in linhas] == (["Ancoragem em P1, embaixo"] if falta else [])
    if falta:
        assert linhas[0].adotada == pytest.approx(2 * A16 * 17 / 53.37, abs=0.005)
        assert linhas[0].requerida == pytest.approx(1.61, abs=0.005)


def test_gancho_do_negativo_no_apoio_extremo(doc):
    (f,) = _ferros(doc, "superior", lambda f: f.bitola == 16.0 and f.pontos[-1][0] > 4.0)
    _perna(f, 5.07, 0)
    (ln,) = _faltas(doc)
    assert ln.descricao == "Ancoragem em P2, em cima" and ln.adotada == 0.0 and ln.requerida == pytest.approx(1.5)


def test_grampo_de_ancoragem_apagado(_continua):
    """V1 contínua em P1: 2,801 cm² a ancorar. As 2 ø16 com gancho ancoram 3,875; sem o gancho ficam 1,281 mais 2 grampos ø6,3
    (4 pernas, 1,247 cm²) = 2,528 cm²; sem gancho e sem os grampos, 1,281."""
    d = copy.deepcopy(_continua["V1"])
    (f,) = _ferros(d, "inferior", lambda f: f.quantidade == 2 and f.bitola == 16.0)
    _perna(f, -0.07, 0)
    (ln,) = _faltas(d)
    assert ln.adotada == pytest.approx(1.281 + 4 * 0.3117, abs=0.005) and ln.requerida == pytest.approx(2.801, abs=0.005)
    d.objetos[:] = [o for o in d.objetos if o.ferro is None or o.ferro.bitola != 6.3 or o.ferro.faixa is not None]
    (ln,) = _faltas(d)
    assert ln.adotada == pytest.approx(1.281, abs=0.005)


# --- V.8c: positivo que chega aos apoios (18.3.2.4 c) ----------------------------------------------------------------------------
@pytest.mark.parametrize("fim, falta", [(4.56, False), (4.45, True)])
def test_positivo_no_apoio_interno(_continua, fim, falta):
    """Vão 1 com 5,825 cm² e |M| do apoio = 96,9 > 0,5 · 104,1: chega 1/4, 1,456 cm². A face do apoio V2 está em 4,375 m e 10φ = 16 cm:
    cortada em 4,56 a barra passa 18,5 cm; em 4,45, só 7,5 cm e não conta."""
    d = copy.deepcopy(_continua["V1"])
    (o,) = [o for o in d.objetos if o.ferro is not None and not o.ferro.vinculo and o.ferro.faixa is None and o.ferro.bitola == 16.0
            and o.ferro.quantidade == 2 and max(x for x, _y in o.ferro.pontos) > 9.0 and min(x for x, _y in o.ferro.pontos) < 0.0]
    outra = copy.deepcopy(o)                                  # a barra corrida quebrada no apoio
    outra.id = "outra"
    x1 = max(x for x, _y in o.ferro.pontos)
    o.ferro.pontos = [(fim if abs(x - x1) < 1e-6 else x, y) for x, y in o.ferro.pontos]
    y = o.ferro.pontos[-1][1]
    outra.ferro.pontos = [(4.40, y), (x1, y)]
    d.objetos.append(outra)
    nomes = {ln.descricao: ln for ln in _faltas(d)}
    assert ("Positivo do vão 1 que chega a V2, embaixo" in nomes) is falta
    if falta:
        ln = nomes["Positivo do vão 1 que chega a V2, embaixo"]
        assert ln.adotada == 0.0 and ln.requerida == pytest.approx(5.825 / 4, abs=0.002)


# --- V.8d: altura útil com as camadas do desenho ---------------------------------------------------------------------------------
def test_muitas_barras_finas_em_camadas(doc):
    """22 ø5 = 4,320 cm² no lugar de 3 ø16: a área passa dos 4,174 pedidos com d = 50 − 4,6 = 45,4 cm, mas não cabem numa camada.
    Largura livre 20 − 2 · 3,5 = 13 cm, ah,mín = 1,2 · 1,9 = 2,28: (13 + 2,28)/(0,5 + 2,28) = 5 por camada, camadas de 5, 5, 5, 5 e
    2 a cada 2,5 cm; CG a 3,75 + (5 · 15 + 2 · 10)/22 = 8,068 cm, 3,468 a mais. Com a = 4,320 · 43,478/(1,8214 · 20) = 5,156 cm:
    r = 1 − 3,468/(45,4 − 5,156) = 0,9138 → valem 3,947 cm² < 4,174."""
    corridas, curta = (_ferros(doc, "inferior", lambda f, n=n: f.quantidade == n)[0] for n in (2, 1))
    corridas.bitola = curta.bitola = 5.0
    corridas.aco = curta.aco = "60A"
    corridas.quantidade, curta.quantidade = 14, 8
    ln = next(ln for ln in _faltas(doc) if ln.descricao == "Vão 1, embaixo")
    assert ln.adotada == pytest.approx(3.947, abs=0.005) and ln.requerida == pytest.approx(4.174, abs=0.002)
    assert "altura útil" in ln.combinacao


def test_uma_camada_nao_perde_altura(doc):
    """4 ø12,5 (4,909 cm²) cabem numa camada, (13 + 2,28)/(1,25 + 2,28) = 4,3: CG a 4,125 cm, d maior que o do cálculo; vale a área toda."""
    corridas, curta = (_ferros(doc, "inferior", lambda f, n=n: f.quantidade == n)[0] for n in (2, 1))
    corridas.bitola = curta.bitola = 12.5
    curta.quantidade = 2
    ln = next(ln for ln in ca.conferir_documento(doc) if ln.descricao == "Vão 1, embaixo")
    assert ln.atende and ln.adotada == pytest.approx(4 * 1.2272, abs=0.001)


# --- V.8d: viga inclinada ----------------------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def _rampa():
    """A rampa de `test_vigas_inclinada` e a mesma viga, em verdadeira grandeza, desenhada na horizontal."""
    from dataclasses import replace

    from estructo.aplicacoes import viga_desenho as vd
    from estructo.vigas import armacao as am
    from estructo.vigas import dimensionamento as dm
    from estructo.vigas import entrada as en
    from estructo.vigas.esforcos import DIGITADO, EsforcoViga
    from tests.test_vigas_inclinada import ALFA, K
    from tests.test_vigas_v6_armacao import _biapoiada as diagrama
    from tests.test_vigas_v6_armacao import _par, _viga
    docs = []
    inclinada = en.em_verdadeira_grandeza(_viga([0.0, 5.0]), ALFA)
    for ent in (inclinada, replace(inclinada, inclinacao=0.0)):
        res = dm.dimensionar_viga(ent, EsforcoViga("V1", DIGITADO, (diagrama(20.0, 5.0 * K),)), _par())
        arm = am.armar_viga(res)
        d = vd.documento(res, arm)
        d.aplicacao["exigido"] = cv.exigencias(d, res, arm, am.ParametrosArmacao())
        docs.append(d)
    return docs


def _iguais(a, b):
    assert [x.descricao for x in a] == [x.descricao for x in b]
    for x, y in zip(a, b):
        assert x.adotada == pytest.approx(y.adotada, abs=2e-3) and x.requerida == pytest.approx(y.requerida, abs=2e-3)


def test_viga_inclinada_confere_como_a_horizontal(_rampa):
    rampa, reta = copy.deepcopy(_rampa)
    assert rampa.aplicacao["exigido"] and not _faltas(rampa)
    _iguais(ca.conferir_documento(rampa), ca.conferir_documento(reta))
    for d in (rampa, reta):                                    # a barra encurtada 2 m no desenho, ao longo dela mesma
        f = max(_ferros(d, "inferior"), key=lambda f: (f.quantidade, cv._intervalo(f)[1] - cv._intervalo(f)[0]))
        k = max(range(len(f.pontos) - 1), key=lambda i: math.dist(f.pontos[i], f.pontos[i + 1]))
        (xa, ya), (xb, yb) = f.pontos[k], f.pontos[k + 1]
        c = math.dist((xa, ya), (xb, yb))
        f.pontos = [*f.pontos[:k + 1], (xb - 2.0 * (xb - xa) / c, yb - 2.0 * (yb - ya) / c)]
    assert _faltas(rampa)
    _iguais(ca.conferir_documento(rampa), ca.conferir_documento(reta))


def test_rampa_gravada_antes_nao_fica_desatualizada(_rampa):
    from estructo.aplicacoes import detalhar as dtl
    nova = _rampa[0]
    antiga = copy.deepcopy(nova)
    del antiga.aplicacao["exigido"]
    assert dtl.mesmo_calculo(antiga, nova)


# --- V.8e: armadura de pele ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("phi, n_face, adotada, requerida", [
    (8.0, 4, None, None),                                      # a do cálculo
    (8.0, 3, 1.508, 2.0),                                      # 0,10 % · 25 · 80 = 2,0 cm² por face (17.3.5.2.3)
    (6.3, 4, 1.247, 2.0),
    (10.0, 3, None, None),                                     # 2,356 cm² c/ 70/4 = 17,5 cm
    (12.5, 3, 0.0, 2.0)])           # nos 17 cm do apoio ela não tem o ℓb,mín: 0,3 · 59,6 = 17,9 cm (9.4.2.5)
def test_pele_trocada(_continua, phi, n_face, adotada, requerida):
    """V2 25 × 80: as barras ficam entre as camadas extremas, em 80 − 2 · 3 − 4 = 70 cm."""
    d = copy.deepcopy(_continua["V2"])
    (f,) = _ferros(d, "inferior", lambda f: f.bitola == 8.0)
    f.bitola, f.quantidade = phi, 2 * n_face
    linhas = _faltas(d)
    assert [ln.descricao for ln in linhas] == (["Vão 1, pele (cm² por face)"] if requerida else [])
    if requerida:
        assert linhas[0].adotada == pytest.approx(adotada, abs=0.001) and linhas[0].requerida == pytest.approx(requerida, abs=0.002)


def test_pele_espacada_demais(_continua):
    """2 ø12,5 por face, 2,454 cm², ancoradas (pontas 2 cm além das do cálculo): a cada 70/3 = 23,33 cm, mais que os 20 cm de
    17.3.5.2.3; a área pedida sobe a 2,454 · 23,33/20 = 2,863."""
    d = copy.deepcopy(_continua["V2"])
    (f,) = _ferros(d, "inferior", lambda f: f.bitola == 8.0)
    x0, x1 = cv._intervalo(f)
    f.bitola, f.quantidade = 12.5, 4
    f.pontos = [(x0 - 0.02, f.pontos[0][1]), (x1 + 0.02, f.pontos[0][1])]
    (ln,) = _faltas(d)
    assert ln.adotada == pytest.approx(2.454, abs=0.001) and ln.requerida == pytest.approx(2.863, abs=0.002)


@pytest.mark.parametrize("fim, falta", [(6.04, False), (4.0, True), (None, True)])
def test_pele_encurtada_ou_apagada(_continua, fim, falta):
    """A 6,04 m a barra entra 14 cm no apoio (face em 5,90): mais que o ℓb,mín de 0,3 · 38,1 = 11,4 cm (ø8 em má aderência)."""
    d = copy.deepcopy(_continua["V2"])
    (f,) = _ferros(d, "inferior", lambda f: f.bitola == 8.0)
    if fim is None:
        d.objetos[:] = [o for o in d.objetos if o.ferro is not f]
    else:
        x1 = max(x for x, _y in f.pontos)
        f.pontos = [(fim if abs(x - x1) < 1e-6 else x, y) for x, y in f.pontos]
    linhas = _faltas(d)
    assert [ln.adotada for ln in linhas] == ([0.0] if falta else [])


def test_pele_de_torcao():
    """`test_vigas_torcao_detalhe`: 20 × 50 com 10 kN·m, ΔAsl lateral = 0,02110 · 42,75 = 0,902 cm² por face; 2 ø8 por face (1,005)
    atendem e 1 ø8 (0,503), não."""
    from estructo.aplicacoes import viga_desenho as vd
    from estructo.vigas import armacao as am
    from test_vigas_torcao_detalhe import _caso
    res, arm = _caso()
    d = vd.documento(res, arm, "V")
    d.aplicacao["exigido"] = cv.exigencias(d, res, arm, am.ParametrosArmacao())
    assert not _faltas(d)
    (f,) = _ferros(d, "inferior", lambda f: f.bitola == 8.0 and f.quantidade == 4)
    f.quantidade = 2
    (ln,) = _faltas(d)
    assert ln.descricao == "Vão 1, pele (cm² por face)"
    assert ln.adotada == pytest.approx(0.503, abs=0.001) and ln.requerida == pytest.approx(0.902, abs=0.002)


def test_detalhe_gravado_antes_nao_fica_desatualizado(_continua):
    from estructo.aplicacoes import detalhar as dtl
    novo = _continua["V2"]
    antigo = copy.deepcopy(novo)
    ex = antigo.aplicacao["exigido"]
    for chave in ("apoios", "pele", "concreto"):
        del ex[chave]
    for sec in ex["secoes"]:
        sec.pop("d", None), sec.pop("k", None)
    ex["envoltoria"] = {face: [p[:2] for p in pts] for face, pts in ex["envoltoria"].items()}
    assert not _faltas(antigo) and dtl.mesmo_calculo(antigo, novo)
    ex["secoes"][0]["req"] += 0.5
    assert not dtl.mesmo_calculo(antigo, novo)


@pytest.mark.parametrize("descricao, na_tabela", [
    ("Ancoragem em P1, embaixo", "âncora P1, embaixo"), ("Positivo do vão 1 que chega a V2, embaixo", "vão 1 até V2, embaixo"),
    ("Vão 1, pele (cm² por face)", "Vão 1, pele por face"), ("Apoio P1, em cima", "P1, em cima"),
    ("Trecho de 2,71 a 5,07 m, embaixo", "2,71 a 5,07 m, embaixo")])
def test_nome_curto_na_barra_lateral(descricao, na_tabela):
    """Na coluna estreita do editor a face tem de aparecer; o texto inteiro fica na dica."""
    from estructo_ui.janelas.conferencia_armadura import posicao_curta
    assert posicao_curta(descricao) == na_tabela
