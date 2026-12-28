"""N.8: catálogos de perfis e treliça de perfis reais (pedido de 24/12/2026).

Oráculos independentes: a área publicada e a massa específica do aço (7.850 kg/m³); nos perfis dobrados, o comprimento da
linha média com raio interno igual à espessura (quatro ou oito meias-dobras); na treliça, o volume à mão das peças retas
e a interseção entre as peças calculada pelo kernel de booleanas."""
from __future__ import annotations

import itertools
import math

import pytest

from estructo.geometria import booleanas, poligonos as pg
from estructo.geometria import volumetria as gv
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import trelicas_cobertura as tc
from estructo.modelo.comandos import aplicar

REAIS = {"geometria": pf.REAIS}
MODELOS = {d.nome: d for d in tc.definicoes()}


# --- catálogo -----------------------------------------------------------------------------------------------------
def test_familias_e_quantidades():
    por_familia = {f: [p for p in pf.catalogo().values() if p.familia == f] for f in pf.FAMILIAS}
    assert {f: len(v) for f, v in por_familia.items()} == {pf.U_DOBRADO: 117, pf.U_LAMINADO: 12, pf.UE_DOBRADO: 85,
                                                           pf.W_HP: 88, pf.CANTONEIRA: 49}
    assert pf.perfil("W 200 × 15,0") == pf.Perfil("W 200 × 15,0", pf.W_HP, "I", 200, 100, 4.3, 5.2, 15.0, area=19.4)
    assert pf.perfil('L 2" × 1/4"').massa == 4.74 and pf.perfil("Ue 150 × 60 × 20 × 3,00").enrijecedor == 20
    with pytest.raises(ValueError, match="fora do catálogo"):
        pf.perfil("W 200 × 16")


@pytest.mark.parametrize("p", [p for p in pf.catalogo().values() if p.area and not p.folga and p.familia != pf.CABO], ids=lambda p: p.nome)
def test_laminados_fecham_com_a_area_e_a_massa_publicadas(p):
    """O contorno sem os raios fica até 6 % abaixo da área publicada; a massa é 0,785 kg/m por cm². O cabo de aço não é maciço (MET.39c)."""
    assert -0.06 < pg.area_assinada(pf.contorno_vivo(p)) * 1e4 / p.area - 1 < 0.03
    assert p.massa == pytest.approx(0.785 * p.area, rel=0.03)


@pytest.mark.parametrize("p", [p for p in pf.catalogo().values() if p.familia in (pf.U_DOBRADO, pf.UE_DOBRADO)], ids=lambda p: p.nome)
def test_dobrados_fecham_com_a_linha_media(p):
    """Cada dobra de 90° com raio interno t troca 2 × 2t de trechos retos pelo arco π/2 × 1,5t."""
    dobras = 4 if p.enrijecedor else 2
    linha = p.h + 2 * p.b + 2 * p.enrijecedor - dobras * (4 - 0.75 * math.pi) * p.tw
    assert p.massa == pytest.approx(linha * p.tw * 0.00785, rel=0.006)


def test_contorno_e_retangulos_sao_a_mesma_secao():
    """A união das chapas, contada numa malha de pontos, dá a área do contorno."""
    for nome in ("U 100 × 50 × 3,00", "Ue 150 × 60 × 20 × 3,00", "W 200 × 15,0", 'L 2" × 1/4"', 'U 6" × 12,20'):
        p = pf.perfil(nome)
        r = pf.retangulos(p)
        soma = sum((b - a) * (d - c) for a, b, c, d in r)
        comum = sum(max(0, min(q[1], s[1]) - max(q[0], s[0])) * max(0, min(q[3], s[3]) - max(q[2], s[2]))
                    for q, s in itertools.combinations(r, 2))
        assert soma - comum == pytest.approx(pg.area_assinada(pf.contorno_vivo(p)), abs=1e-12), nome


# --- parâmetros de lista ------------------------------------------------------------------------------------------
def test_parametro_de_lista():
    viga = bp.procurar(bp.exemplos(), "Viga de perfil do catálogo")
    o, = pm.instanciar(viga, {"perfil": "W 310 × 38,7", "comprimento": 6})
    # a área publicada, 49,7 cm², já com os raios entre a alma e a mesa; × 6 m
    assert gv.volume(o) == pytest.approx(49.7e-4 * 6, rel=0.002) and gv.cotas(o) == pytest.approx((0, 0.31))
    assert o.atributos == {"Perfil": "W 310 × 38,7", "Massa (kg)": "232,20"} and pm.massa_de_aco([o]) == 232.2
    pilar, = pm.instanciar(bp.procurar(bp.exemplos(), "Pilar de perfil do catálogo"), {"perfil": "U 100 × 50 × 3,00"})
    # duas dobras com raio de dentro t e de fora 2t: cada uma tira (1 − π/4)·(4 − 1)·t² do canto vivo
    assert gv.volume(pilar) == pytest.approx((100 * 50 - 94 * 47 - 2 * (1 - math.pi / 4) * 27) * 1e-6 * 3, rel=0.002)
    with pytest.raises(ValueError, match="não está na lista"):
        pm.instanciar(viga, {"perfil": "W 1"})
    with pytest.raises(ValueError, match="escolha da lista"):
        pm.avaliar("perfil * 2", {"perfil": "W 200 × 15,0"})
    assert pm.de_json(pm.para_json(viga)) == viga


def test_definicao_antiga_sem_perfis_continua_quadrada():
    dados = pm.para_json(MODELOS["Treliça Fink"])
    dados["parametros"] = [{k: v for k, v in p.items() if k != "lista"} for p in dados["parametros"] if not p["lista"]]
    dims = dados["partes"][0]["dimensoes"]
    for k in [k for k in dims if k == "geometria" or k.startswith("perfil_")]:
        del dims[k]
    assert [o.secao for o in pm.instanciar(pm.de_json(dados))] == \
           [o.secao for o in pm.instanciar(MODELOS["Treliça Fink"])]


# --- treliça de perfis reais --------------------------------------------------------------------------------------
def test_pratt_paralela_a_mao():
    """Vão 6 m, altura 1 m, 3 montantes; banzos U 100 × 50 × 3 (alma a 25 mm do eixo e raio de dentro de 3 mm, MET.33b): o montante vai de
    raio a raio, 1000 + 2 × (25 − 3 − 3) = 1038 mm; banzo = 6000 + 2 × 37,5 (o montante do apoio tem 75 mm). Cada quina que vira arco de
    raio r troca (1 − π/4)·r² de área: o dobrado perde 4t² − t² em cada dobra, a cantoneira ganha r² na junção e perde r₂² em cada ponta."""
    objs = pm.instanciar(MODELOS["Treliça Pratt, banzos paralelos"], {**REAIS, "vao": 6, "altura": 1, "montantes": 3})
    q = 1 - math.pi / 4
    area_u, area_l = 100 * 50 - 94 * 47 - 2 * q * 27, 38.1 ** 2 - (38.1 - 3.18) ** 2 + q * (6 ** 2 - 2 * 2.862 ** 2)
    area_ue = 75 * 40 - (75 - 5.3) * (40 - 2.65) - 2 * q * 3 * 2.65 ** 2
    volumes = {}
    for o in objs:
        volumes.setdefault(o.atributos["Peça"], []).append(gv.volume(o) * 1e9)
    assert volumes["Banzo inferior"] == pytest.approx([area_u * 6075], rel=0.002) == volumes["Banzo superior"]
    assert sorted(volumes["Montante"]) == pytest.approx(sorted([2 * area_l * 1038, 2 * area_ue * 1038, 2 * area_ue * 1038]), rel=0.002)
    assert [o.atributos["Perfil"] for o in objs if o.atributos["Peça"] == "Montante"] == \
           ["2 U 75 × 40 × 2,65", '2 L 1.1/2" × 1/8"', "2 U 75 × 40 × 2,65"]
    banzo = next(o for o in objs if o.atributos["Peça"] == "Banzo inferior")
    assert float(banzo.atributos["Massa (kg)"].replace(",", ".")) == pytest.approx(6.075 * 4.48, abs=0.005)
    assert min(gv.cotas(o)[0] for o in objs) == pytest.approx(0) and max(gv.cotas(o)[1] for o in objs) == pytest.approx(1.05)


def _dentro(o, x, y, z) -> bool:
    """O cubinho de 0,1 mm em volta do ponto fica todo no sólido."""
    from estructo.modelo.volumetria import ObjetoVolumetria
    a = 1e-4
    cubo = ObjetoVolumetria(tipo="Caixa", origem=(x, y), cota_base=z - a / 2, largura=a, profundidade=a, altura=a)
    dentro = booleanas._solido(*gv.malha(o)) ^ booleanas._solido(*gv.malha(cubo))
    return dentro.volume() > 0.99 * a ** 3


def test_u_abre_para_dentro_e_as_cantoneiras_ficam_no_u():
    objs = pm.instanciar(MODELOS["Treliça Pratt, banzos paralelos"], {**REAIS, "vao": 6, "altura": 1, "montantes": 3})
    inferior, superior = objs[:2]
    assert _dentro(inferior, 2, 0, 0.0015) and not _dentro(inferior, 2, 0, 0.0485)        # alma embaixo, boca em cima
    assert _dentro(superior, 2, 0, 1.0485) and not _dentro(superior, 2, 0, 1.0015)        # alma em cima, boca embaixo
    assert _dentro(inferior, 2, 0.0485, 0.03) and _dentro(inferior, 2, -0.0485, 0.03)     # as duas mesas
    meio = next(o for o in objs if o.atributos["Peça"] == "Montante" and "L" in o.atributos["Perfil"])
    ys = [v[1] for v in gv.malha(meio)[0]]
    assert (min(ys), max(ys)) == pytest.approx((-0.047, 0.047))                           # encostadas nas mesas, por dentro
    apoio = next(o for o in objs if o.atributos["Peça"] == "Montante" and "U" in o.atributos["Perfil"])
    assert _dentro(apoio, 0, 0.046, 0.5) and _dentro(apoio, 0, -0.046, 0.5) and not _dentro(apoio, 0, 0, 0.5)


@pytest.mark.parametrize("banzo", ["U 100 × 50 × 3,00", 'U 4" × 8,04', "Ue 150 × 60 × 20 × 3,00", "W 200 × 15,0"])
def test_as_pecas_nao_se_atravessam(banzo):
    """Só se cruzam os dois banzos no apoio de altura zero e as diagonais no meio do painel em X (D-2711)."""
    for nome, d in MODELOS.items():
        objs = pm.instanciar(d, {**REAIS, "perfil_banzo": banzo})
        solidos = [booleanas._solido(*gv.malha(o, 0.0, 12)) for o in objs]
        for (i, a), (j, b) in itertools.combinations(enumerate(solidos), 2):
            pecas = {objs[i].atributos["Peça"], objs[j].atributos["Peça"]}
            if pecas == {"Banzo inferior", "Banzo superior"} or (pecas == {"Diagonal"} and "em X" in nome):
                continue
            assert (a ^ b).volume() < 5e-7, (nome, objs[i].nome, objs[j].nome)


@pytest.mark.parametrize("banzo", ["U 100 × 50 × 3,00", 'U 4" × 8,04', "W 200 × 15,0"])
def test_a_secao_do_banzo_e_a_real(banzo):
    """MET.33b: o corte do banzo pelo meio do painel tem a área publicada, com os raios, e o do par também."""
    objs = pm.instanciar(MODELOS["Treliça Pratt, duas águas"], {**REAIS, "perfil_banzo": banzo})
    for o in (next(o for o in objs if o.atributos["Peça"] == papel) for papel in ("Banzo inferior", "Montante")):
        s = booleanas._solido(*gv.malha(o))
        xs, zs = ([v[k] for v in gv.malha(o)[0]] for k in (0, 2))
        if o.atributos["Peça"] == "Montante":                                # corte na horizontal, no meio da altura
            corte = s.slice((min(zs) + max(zs)) / 2).area()
        else:                                                                # corte na vertical: gira o banzo para o x ficar em pé
            corte = s.rotate((0.0, -90.0, 0.0)).slice(min(xs) + 1.0).area()
        nome = o.atributos["Perfil"]
        n, p = (2, pf.perfil(nome[2:])) if nome.startswith("2 ") else (1, pf.perfil(nome))
        assert corte == pytest.approx(n * pg.area_assinada(pf.contorno(p)), rel=1e-6), nome
        assert corte * 1e4 == pytest.approx(n * p.massa / 0.785, rel=0.035), nome      # a massa publicada, 7.850 kg/m³


def test_o_par_encosta_na_mesa_inclinada_onde_acaba_o_raio():
    """U 4" × 8,04 (tf 7,52; tw 4,67; b 40,2; alma mais fina da altura 4,67): raio 4,67 + 2,54 = 7,21 mm; a mesa ali tem
    7,52 + (17,765 − 7,21)/6 = 9,279 mm, e sobram 101,6 − 2 × 9,279 = 83,04 mm entre as mesas."""
    p = pf.perfil('U 4" × 8,04')
    assert tc._mesa_no_raio(p) == pytest.approx(p.tf + ((p.b - p.tw) / 2 - (p.tw + 2.54)) / 6)
    objs = pm.instanciar(MODELOS["Treliça Pratt, banzos paralelos"], {**REAIS, "perfil_banzo": p.nome})
    meio = next(o for o in objs if o.atributos["Peça"] == "Montante" and "L" in o.atributos["Perfil"])
    ys = [v[1] for v in gv.malha(meio)[0]]
    assert (min(ys), max(ys)) == pytest.approx((-(p.h / 2 - tc._mesa_no_raio(p)) / 1000, (p.h / 2 - tc._mesa_no_raio(p)) / 1000))


def test_cada_peca_da_alma_encosta_nos_dois_banzos():
    for nome, d in MODELOS.items():
        t = tc.pecas_reais(d.partes[0].secao, {k: pm.medida(v, pm.valores_da_definicao(d, REAIS))
                                              for k, v in d.partes[0].dimensoes.items()})
        assert all(p.massa > 0 and len(p.secoes) == (1 if p.papel.startswith("Banzo") else 2) for p in t), nome
        assert not [p for p in t if p.papel == "Montante" and not p.perfil.startswith("2 ")]


def test_perfis_que_nao_servem_dizem_o_motivo():
    d = MODELOS["Treliça Pratt, duas águas"]
    with pytest.raises(ValueError, match="ocupa 152 mm e o banzo só tem 94 mm"):
        pm.instanciar(d, {**REAIS, "perfil_diagonal": 'L 3" × 1/4"'})
    with pytest.raises(ValueError, match="se encostam"):
        pm.instanciar(d, {**REAIS, "perfil_banzo": "W 610 × 155,0", "altura_inicial": 0.1, "altura_final": 0.4})


def test_insere_no_edificio_e_vai_ao_ifc(tmp_path):
    ed = Edificio(nome="E", pavimentos=[Pavimento(nome="Cobertura", cota=0.0)])
    pav = ed.pavimentos[0]
    dif = pm.inserir_parametrico(ed, pav.id, pm.para_json(MODELOS["Treliça K, banzos paralelos"]), (0, 0), 0.3, 5.0, REAIS)
    aplicar(ed, dif)
    objs = pav.volumetria
    # K com 9 montantes: inteiros, 9 montantes + 16 diagonais + 2 banzos
    assert len(objs) == 27 and [o.atributos["Peça"] for o in objs].count("Montante") == 9
    import ifcopenshell
    import ifcopenshell.util.element as ue
    from estructo.bim.exportar_ifc import exportar_edificio
    assert exportar_edificio(ed, tmp_path / "t.ifc") == 27
    arquivo = ifcopenshell.open(str(tmp_path / "t.ifc"))
    lidos = arquivo.by_type("IfcProduct")
    perfis = [v["Perfil"] for p in lidos for v in ue.get_psets(p).values() if "Perfil" in v]
    assert len(perfis) == 27 and perfis.count("U 100 × 50 × 3,00") == 2


# --- tela ---------------------------------------------------------------------------------------------------------
def test_janela_escolhe_na_lista(qtbot, tmp_path):
    from PySide6.QtWidgets import QComboBox
    from estructo_ui import volumetria_parametricos as vp
    d = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO)
    qtbot.addWidget(d)
    assert d.selecionar("Treliça Pratt, duas águas")
    linhas = {d.tabela.item(r, 0).text(): r for r in range(d.tabela.rowCount())}
    assert d.tabela.isRowHidden(linhas["perfil_banzo"]) and not d.tabela.isRowHidden(linhas["banzo"])
    assert d.previa.cortes == []
    d.findChild(QComboBox, "lista_geometria").setCurrentText(pf.REAIS)
    assert d.tabela.isRowHidden(linhas["banzo"]) and not d.tabela.isRowHidden(linhas["perfil_banzo"])
    assert [c[0] for c in d.previa.cortes] == ["Banzo", "Diagonal", "Montante", "Montante do apoio"]
    banzo = d.findChild(QComboBox, "lista_perfil_banzo")
    banzo.setEditText("U 150 × 50 × 3,00")
    banzo.lineEdit().editingFinished.emit()
    assert d.valores()["perfil_banzo"] == "U 150 × 50 × 3,00"
    banzo.setEditText("qualquer")
    banzo.lineEdit().editingFinished.emit()
    assert banzo.currentText() == "U 150 × 50 × 3,00"
    assert d.valores()["perfil_banzo"] == "U 150 × 50 × 3,00" and " kg" in d.resumo.text()
    d.tabela.item(linhas["perfil_diagonal"], 1).setText('L 2" × 1/8"')
    assert d.findChild(QComboBox, "lista_perfil_diagonal").currentText() == 'L 2" × 1/8"'
    d.resize(1000, 800)
    d.grab()
    assert d.inserir() and d.escolhido.valores["perfil_diagonal"] == 'L 2" × 1/8"'


def test_editor_preserva_a_lista(qtbot):
    from estructo_ui import volumetria_editor as ve
    d = MODELOS["Treliça Fink"]
    e = ve.EditorDefinicao(d, "Gerais", ["Gerais"])
    qtbot.addWidget(e)
    assert e.definicao() == d and e.botao_ok.isEnabled()


@pytest.mark.parametrize("valores", [{}, REAIS])
def test_uma_agua_o_banzo_cobre_o_montante_de_cada_apoio(valores):
    """Altura zero no primeiro apoio: ali não há montante e o banzo acaba no eixo; no outro ele passa meia largura do
    montante (0,03 m no quadrado; 0,0375 m no U de 75 mm)."""
    objs = pm.instanciar(MODELOS["Treliça Pratt, uma água"], {**valores, "altura_inicial": 0})
    xs = {}
    for o in objs:
        vert, _ = gv.malha(o, 0.0, 12)
        xs.setdefault(o.atributos["Peça"], []).extend(v[0] for v in vert)
    assert min(xs["Banzo inferior"]) == pytest.approx(0) and max(xs["Banzo inferior"]) == pytest.approx(
        15.0375 if valores else 15.03)
    assert max(xs["Montante"]) == pytest.approx(max(xs["Banzo inferior"]))


def test_escalar_tira_o_perfil_e_a_massa():
    from estructo.modelo.comandos import escalar
    ed = Edificio(nome="E", pavimentos=[Pavimento(nome="Cobertura", cota=0.0)])
    pav = ed.pavimentos[0]
    aplicar(ed, pm.inserir_parametrico(ed, pav.id, pm.para_json(MODELOS["Treliça Fink"]), (0, 0), valores=REAIS))
    assert pm.massa_de_aco(pav.volumetria) > 0
    aplicar(ed, escalar(ed, [o.id for o in pav.volumetria], (0.0, 0.0), 2.0))
    assert all(set(o.atributos) == {"Peça"} for o in pav.volumetria)


def test_janela_desenha_de_frente_em_qualquer_direcao_e_guarda_as_escolhas(qtbot, tmp_path):
    from PySide6.QtWidgets import QComboBox
    from estructo_ui import volumetria_parametricos as vp
    pm.lembrar_trelica(None)
    d = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO, pontos=((0.0, 0.0), (0.0, 12.0)))
    qtbot.addWidget(d)
    xs = [q[0] for _, _, f in d.previa.faces for q in f]
    assert max(xs) - min(xs) == pytest.approx(12.06)
    linha = next(r for r in range(d.tabela.rowCount()) if d.tabela.item(r, 0).text() == "banzo")
    d.tabela.item(linha, 1).setText("5")
    assert not d.botao_inserir.isEnabled()
    d.findChild(QComboBox, "lista_geometria").setCurrentText(pf.REAIS)
    assert d.botao_inserir.isEnabled()                              # o lado do quadrado não vale nos perfis reais
    d.findChild(QComboBox, "lista_perfil_banzo").setCurrentIndex(pf.opcoes("perfis dos banzos").index("U 150 × 50 × 3,00"))
    assert d.selecionar("Treliça Fink")
    assert (d.valores()["geometria"], d.valores()["perfil_banzo"]) == (pf.REAIS, "U 150 × 50 × 3,00")
    assert d.inserir() and d.escolhido.angulo == pytest.approx(math.pi / 2)
