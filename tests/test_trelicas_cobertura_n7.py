"""N.7: treliças de cobertura paramétricas (Pratt, Howe, Warren, Fink, belga, Polonceau, X, K, arco) em perfil quadrado.

Oráculos independentes do gerador:
- isostática: barras = 2·nós − 3 (Hibbeler, Análise das Estruturas, 8ª ed., seção 3.2), e o equilíbrio dos nós tem
  solução única (posto 2·nós), montado aqui pelo método dos nós; a X tem uma barra a mais por painel;
- sentido das diagonais: resolvendo os nós com carga uniforme no banzo superior, a diagonal da Pratt sai tracionada e a da
  Howe comprimida, na de banzos paralelos e na triangular;
- à mão, Pratt de banzos paralelos com vão 4, altura 1, 3 montantes (2 painéis de 2 m), banzo 0,1 e alma 0,06: cada banzo
  0,1² × (4 + 0,06) = 0,0406; montantes 3 × 0,06² × 1 = 0,0108; diagonais 2 × 0,06² × √5 = 0,0160997;
  soma 0,0812 + 0,0108 + 0,0160997 = 0,1080997 m³;
- à mão, belga com vão 12, cumeeira 3 (tg = 0,5) e 4 painéis: nó (3; 1,5), pé em x = 3 + 1,5·0,5 = 3,75.
"""
import math

import numpy as np
import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import parametricos as pm
from estructo.modelo import trelicas_cobertura as tc
from estructo.modelo import volumetria as vol

DEFINICOES = {d.nome: d for d in tc.definicoes()}
BASE = {"vao": 12.0, "altura_inicial": 1.0, "altura_final": 2.0, "montantes": 7, "paineis": 6, "lado_banzo": 0.1,
        "lado_alma": 0.06}


def _medidas(d, valores=None):
    v = pm.valores_da_definicao(d, valores)
    return d.partes[0].secao, {k: pm.avaliar(x, v) for k, x in d.partes[0].dimensoes.items()}


def _equilibrio(t):
    """Matriz do método dos nós: colunas das barras (tração positiva) e das 3 reações (apoio fixo e apoio móvel)."""
    A = np.zeros((2 * len(t.nos), len(t.barras) + 3))
    for k, (_, a, b) in enumerate(t.barras):
        (xa, za), (xb, zb) = t.nos[a], t.nos[b]
        c = math.hypot(xb - xa, zb - za)
        for no, s in ((a, 1), (b, -1)):
            A[2 * no, k], A[2 * no + 1, k] = s * (xb - xa) / c, s * (zb - za) / c
    esq, dir_ = t.inferior[0], t.inferior[-1]
    A[2 * esq, -3] = A[2 * esq + 1, -2] = A[2 * dir_ + 1, -1] = 1.0
    return A


def _forcas(t):
    """Força de cada barra com carga vertical uniforme para baixo no banzo superior (meia carga nas pontas)."""
    A, F = _equilibrio(t), np.zeros(2 * len(t.nos))
    for a, b in zip(t.superior, t.superior[1:]):
        meia = abs(t.nos[b][0] - t.nos[a][0]) / 2
        F[2 * a + 1] -= meia
        F[2 * b + 1] -= meia
    x = np.linalg.solve(A, -F)
    return [(papel, x[k]) for k, (papel, _, _) in enumerate(t.barras)]


@pytest.mark.parametrize("nome", DEFINICOES)
def test_isostatica_e_estavel(nome):
    tipo, medidas = _medidas(DEFINICOES[nome])
    t = tc.gerar(tipo, medidas)
    a_mais = len([1 for p, *_ in t.barras if p == "Diagonal"]) // 2 if tc.TIPOS[tipo][0] == "X" else 0
    assert len(t.barras) == 2 * len(t.nos) - 3 + a_mais
    assert np.linalg.matrix_rank(_equilibrio(t), tol=1e-6) == 2 * len(t.nos)


@pytest.mark.parametrize("tipo, h0", [(t, h) for t in tc.TIPOS for h in (0.0, 0.6) if h or tc.TIPOS[t][1] != tc.PARALELOS])
@pytest.mark.parametrize("n", [6, 8, 10])
def test_isostatica_com_outras_quantidades(tipo, h0, n):
    pontas = 0 if h0 == 0.0 else 2
    if tc.TIPOS[tipo][1] == tc.UMA_AGUA:
        pontas = max(pontas, 1)
    t = tc.gerar(tipo, {**BASE, "altura_inicial": h0, "montantes": n - 1 + pontas, "paineis": n})
    a_mais = n if tipo.startswith("X ") else 0
    assert len(t.barras) == 2 * len(t.nos) - 3 + a_mais
    assert np.linalg.matrix_rank(_equilibrio(t), tol=1e-6) == 2 * len(t.nos)


@pytest.mark.parametrize("tipo, h0, h1, montantes", [
    ("banzos paralelos", 1.0, 1.0, 9), ("duas águas", 0.0, 2.0, 7), ("uma água", 0.0, 2.0, 8), ("uma água", 0.5, 2.0, 9)])
def test_pratt_tracionada_e_howe_comprimida(tipo, h0, h1, montantes):
    m = {**BASE, "altura_inicial": h0, "altura_final": h1, "montantes": montantes}
    pratt = [f for p, f in _forcas(tc.gerar(f"Pratt {tipo}", m)) if p == "Diagonal"]
    howe = [f for p, f in _forcas(tc.gerar(f"Howe {tipo}", m)) if p == "Diagonal"]
    assert pratt and min(pratt) > -1e-9 and max(pratt) > 0.1
    assert howe and max(howe) < 1e-9 and min(howe) < -0.1


@pytest.mark.parametrize("h0, h1, desce", [(0.5, 1.8, True), (0.3, 4.0, False)])
def test_trapezoidal_segue_o_sentido_que_predomina(h0, h1, desce):
    """O sinal muda dentro da metade: vale a soma das componentes horizontais depois do primeiro painel."""
    m = {**BASE, "altura_inicial": h0, "altura_final": h1, "montantes": 9}
    for tipo, sinal in (("Pratt duas águas", 1), ("Howe duas águas", -1)):
        t = tc.gerar(tipo, m)
        soma = 0.0
        for (papel, a, b), (_, f) in zip(t.barras, _forcas(t)):
            (xa, za), (xb, zb) = sorted((t.nos[a], t.nos[b]))
            if papel == "Diagonal" and 1.5 - 1e-9 <= xa and xb <= 6 + 1e-9:
                soma += f * (xb - xa) / math.hypot(xb - xa, zb - za)
                assert (zb < za) == (desce if sinal > 0 else not desce)
        assert sinal * soma > 0


@pytest.mark.parametrize("nome", [n for n, d in DEFINICOES.items() if tc.TIPOS[d.partes[0].secao][0] in tc.COM_MONTANTES])
def test_a_quantidade_de_montantes_e_a_do_desenho(nome):
    d = DEFINICOES[nome]
    for quantas in (5, 7, 11):
        tipo, medidas = _medidas(d, {"montantes": quantas})
        t = tc.gerar(tipo, medidas)
        xs = {round(t.nos[a][0], 6) for p, a, _ in t.barras if p == "Montante"}      # na K o montante tem dois trechos
        assert len(xs) == quantas


def test_altura_inicial_e_final():
    t = tc.gerar("Pratt uma água", BASE)
    assert t.nos[t.superior[0]] == pytest.approx((0, 1)) and t.nos[t.superior[-1]] == pytest.approx((12, 2))
    t = tc.gerar("Pratt duas águas", BASE)
    assert t.nos[t.superior[3]] == pytest.approx((6, 2)) and t.nos[t.superior[-1]] == pytest.approx((12, 1))
    assert tc.inclinacao("Pratt uma água", BASE) == pytest.approx(1 / 12)
    assert tc.inclinacao("Pratt duas águas", BASE) == pytest.approx(1 / 6)
    assert tc.inclinacao("Pratt arco", BASE) is None


def test_arco_passa_pelos_apoios_e_pela_flecha():
    """Três pontos de uma circunferência: vão 12, flecha 1, raio (6² + 1²)/2 = 18,5; centro em z = 2 − 18,5."""
    t = tc.gerar("Pratt arco", BASE)
    for k in t.superior:
        x, z = t.nos[k]
        assert math.hypot(x - 6, z - (2 - 18.5)) == pytest.approx(18.5)


def test_volume_a_mao_pratt_banzos_paralelos():
    objs = pm.instanciar(DEFINICOES["Treliça Pratt, banzos paralelos"],
                         {"vao": 4, "altura": 1, "montantes": 3, "banzo": 0.1, "alma": 0.06})
    assert [o.nome for o in objs].count("Montante") == 3 and len(objs) == 7
    assert sum(gv.volume(o) for o in objs) == pytest.approx(0.0812 + 0.0108 + 2 * 0.0036 * math.sqrt(5), rel=1e-9)
    x0, y0, z0, x1, y1, z1 = np.array([gv.caixa_envolvente(o) for o in objs]).T
    assert (min(x0), max(x1)) == pytest.approx((-0.03, 4.03)) and (min(y0), max(y1)) == pytest.approx((-0.05, 0.05))
    assert (min(z0), max(z1)) == pytest.approx((0.0, 1.1))           # 1 m entre eixos mais meio banzo de cada lado


def test_belga_a_mao():
    t = tc.gerar("Belga", {**BASE, "altura_inicial": 0.0, "altura_final": 3.0, "paineis": 4})
    assert t.nos[t.inferior[1]] == pytest.approx((3.75, 0.0))
    (a, b), = [(a, b) for p, a, b in t.barras if p == "Montante" and t.nos[a][0] < 6]
    assert t.nos[a] == pytest.approx((3.0, 1.5)) and t.nos[b] == pytest.approx((3.75, 0.0))


@pytest.mark.parametrize("nome", DEFINICOES)
def test_solidos_fecham_e_ficam_simetricos(nome):
    """Todo sólido é malha fechada com o volume da fórmula; a treliça simétrica tem o centro no meio do vão."""
    d = DEFINICOES[nome]
    objs = pm.instanciar(d)
    momento = total = 0.0
    for o in objs:
        vert, faces = gv.malha(o)
        assert gv.volume_da_malha(vert, faces) == pytest.approx(gv.volume(o), rel=1e-6)
        xs = [v[0] for v in vert]
        momento += gv.volume(o) * (min(xs) + max(xs)) / 2
        total += gv.volume(o)
    if tc.TIPOS[d.partes[0].secao][1] != tc.UMA_AGUA:
        assert momento / total == pytest.approx(7.5, abs=1e-6)


def test_varias_trelicas_giradas_no_ponto():
    d = DEFINICOES["Treliça Fink"]
    objs = pm.instanciar(d, {"quantidade": 3, "espacamento": 6}, origem=(10.0, 5.0), angulo=math.pi / 2, cota_base=4.0)
    assert len(objs) == 3 * 6 and all(o.cota_base == 4.0 for o in objs)
    # girada 90°: o vão corre em +y, e a repetição (o y local) em −x
    assert sorted({round(o.origem[0], 6) for o in objs}) == [-2.0, 4.0, 10.0]
    caixas = np.array([gv.caixa_envolvente(o) for o in objs])
    assert caixas[:, 1].min() == pytest.approx(5.0) and caixas[:, 4].max() == pytest.approx(20.0)


@pytest.mark.parametrize("tipo, mudar, trecho", [
    ("Pratt duas águas", {"montantes": 8}, "ímpar"), ("Pratt duas águas", {"montantes": 7.5}, "inteiro"),
    ("Pratt duas águas", {"montantes": 2}, "mínima de montantes"), ("Warren duas águas", {"paineis": 7}, "par"),
    ("Pratt duas águas", {"lado_alma": 0.2}, "não pode ser maior"), ("Pratt duas águas", {"altura_final": -1}, "negativas"),
    ("Pratt duas águas", {"altura_inferior": 2.5}, "maior que a subida"), ("Pratt uma água", {"altura_inferior": 0.3}, "só vale"),
    ("Belga", {"altura_inicial": 0.0, "altura_final": 6.0}, "inclinação é alta"),
    ("Polonceau", {"altura_inicial": 0.0, "altura_final": 0.5, "altura_inferior": 0.4}, "passa do nó"),
    ("Fink", {"altura_inicial": 0.0, "altura_final": 0.05}, "se encostam"),
    ("Warren duas águas", {"altura_inicial": 0.0, "altura_final": 0.1, "paineis": 10}, "se encostam"),
    ("Pratt uma água", {"altura_inicial": 0.0, "montantes": 1}, "mínima de montantes com estas alturas é 2"), ("Fink", {"altura_final": 1.0}, "maior que a inicial"),
    ("Pratt arco", {"altura_final": 8.0}, "flecha"), ("Pratt duas águas", {"montantes": 59, "lado_banzo": 0.3}, "mais perto"),
    ("Outra", {}, "desconhecido"), ("Pratt duas águas", {"vao": 0}, "vão")])
def test_medidas_que_nao_montam(tipo, mudar, trecho):
    with pytest.raises(ValueError, match=trecho):
        tc.pecas(tipo, {**BASE, **mudar})


def test_faltando_medida():
    d = pm.de_json(pm.para_json(DEFINICOES["Treliça Fink"]))
    del d.partes[0].dimensoes["vao"]
    assert "vao" in bp.problemas_definicao(d)[0]


def test_na_biblioteca_no_json_e_no_comando():
    bib = bp.exemplos()
    assert len(bp.da_categoria(bib, bp.CATEGORIA_TRELICAS)) == len(DEFINICOES) == 21
    d = bp.procurar(bib, "Treliça K, banzos paralelos")
    assert pm.de_json(pm.para_json(d)) == d
    e = Edificio("Galpão", pavimentos=[Pavimento("Cobertura", 0, 5.0)])
    dif = pm.inserir_parametrico(e, e.pavimentos[0].id, pm.para_json(d), (0.0, 0.0))
    objs = [x.objeto for x in dif.criados]
    assert len({o.grupo for o in objs}) == 1 and {o.objeto_parametrico for o in objs} == {d.nome}
    assert all(o.classe_ifc == "IfcBuildingElementProxy" for o in objs)


def test_no_ifc_com_a_peca_e_o_lugar(tmp_path):
    import ifcopenshell.validate

    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.bim.leitura_ifc import ler_ifc
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.comandos import Historico
    e = Edificio("Galpão", pavimentos=[Pavimento("Cobertura", 0.0, 5.0)])
    projeto = Projeto(obra=Obra("X"), edificios=[e])
    d = DEFINICOES["Treliça Pratt, banzos paralelos"]
    Historico(projeto).executar(pm.inserir_parametrico(e, e.pavimentos[0].id, pm.para_json(d), (0.0, 0.0), 0.0, 4.0, {
        "vao": 4, "altura": 1, "montantes": 3, "banzo": 0.1, "alma": 0.06}))
    exportar_edificio(e, tmp_path / "t.ifc")
    f = ifcopenshell.open(str(tmp_path / "t.ifc"))
    pecas = [p.NominalValue.wrappedValue for p in f.by_type("IfcPropertySingleValue") if p.Name == "Peça"]
    assert sorted(pecas) == ["Banzo inferior", "Banzo superior", "Diagonal", "Diagonal", "Montante", "Montante", "Montante"]
    v = np.vstack([np.asarray(m.vertices) for m in ler_ifc(str(tmp_path / "t.ifc"))])
    assert v.min(axis=0) == pytest.approx((-0.03, -0.05, 4.0)) and v.max(axis=0) == pytest.approx((4.03, 0.05, 5.1))
    registro = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f, registro, express_rules=True)
    assert not registro.statements


@pytest.mark.parametrize("nome", [*DEFINICOES, "Mesa"])
def test_escalar_o_grupo_nao_desmonta(nome):
    """Homotetia de razão 2 em volta do ponto base e do fundo do grupo: cada vértice p vira 2p − (0; 0; 4)."""
    from estructo.modelo import comandos as cmd
    e = Edificio("Galpão", pavimentos=[Pavimento("Cobertura", 0.0, 5.0)])
    d = bp.procurar(bp.exemplos(), nome)
    dif = pm.inserir_parametrico(e, e.pavimentos[0].id, pm.para_json(d), (1.0, 2.0), 0.3, 4.0)
    antes = [x.objeto for x in dif.criados]
    e.pavimentos[0].volumetria.extend(antes)
    depois = [x.depois for x in cmd.escalar(e, [o.id for o in antes], (0.0, 0.0), 2.0).alterados]
    for a, b in zip(antes, depois):
        assert np.array(gv.malha(b)[0]) == pytest.approx(2 * np.array(gv.malha(a)[0]) - (0, 0, 4.0), abs=1e-9)


# --- janela ---------------------------------------------------------------------------------------------------------
def test_janela_mostra_o_desenho_e_a_inclinacao(qtbot, tmp_path):
    from estructo_ui import volumetria_parametricos as vp
    j = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO)
    qtbot.addWidget(j)
    assert j.selecionar("Treliça Pratt, uma água")
    valor = {j.tabela.item(r, 0).text(): j.tabela.item(r, 1) for r in range(j.tabela.rowCount())}
    assert {"montantes", "altura_inicial", "altura_final"} <= set(valor)
    valor["vao"].setText("10")
    valor["altura_final"].setText("1,5")                               # (1,5 − 0,5)/10 = 10 %
    assert "inclinação 10 %" in j.resumo.text() and j.botao_inserir.isEnabled()
    faces = len(j.previa.faces)
    valor["montantes"].setText("5")
    assert 0 < len(j.previa.faces) < faces
    j.show()
    assert not j.previa.grab().isNull()
    antes = list(j.previa.faces)
    valor["montantes"].setText("1")
    assert "Não monta" in j.resumo.text() and not j.botao_inserir.isEnabled() and j.previa.faces == antes
    assert j.selecionar("Mesa") and "inclinação" not in j.resumo.text() and not j.previa.arestas


def test_altura_acima_do_piso_vai_ate_a_insercao(qtbot, tmp_path):
    """Pavimento na cota 3, altura 4,5 m: a base da treliça fica em 7,5 m."""
    from estructo_ui import volumetria_parametricos as vp
    j = vp.JanelaParametricos(tmp_path / vp.NOME_ARQUIVO)
    qtbot.addWidget(j)
    assert j.selecionar("Treliça Fink")
    j.altura_base.setText("abc")
    assert not j.botao_inserir.isEnabled()
    j.altura_base.setText("4,5")
    assert j.inserir() and j.escolhido.cota_base == pytest.approx(4.5)
    e = Edificio("Galpão", pavimentos=[Pavimento("Cobertura", 3.0, 5.0)])
    pm.definir_insercao(j.escolhido)
    try:
        previa = pm.objetos_da_insercao((1.0, 2.0))
        criados = [x.objeto for x in pm.inserir_no_ponto(e, e.pavimentos[0].id, (1.0, 2.0)).criados]
        no_topo = [x.objeto for x in vol.criar_pelo_3d(e, vol.PARAMETRICO, [(1.0, 2.0, 5.0)]).criados]
    finally:
        pm.definir_insercao(None)
    for objs in (previa, criados):
        assert min(gv.cotas(o, 3.0)[0] for o in objs) == pytest.approx(7.5)
    assert min(gv.cotas(o, 3.0)[0] for o in no_topo) == pytest.approx(9.5)      # clique no 3D na cota 5: 5 + 4,5


def test_previa_de_frente_mostra_todas_as_partes(qtbot):
    """De frente, só o que coincide some: a caixa de 4 m atrás da de 1 m, na mesma abscissa, aparece."""
    from estructo_ui.volumetria_previa import PreviaParametrico
    caixa = lambda h, y: pm.ParteParametrica("C", "Caixa", dimensoes={"largura": "1", "profundidade": "1",      # noqa: E731
                                                                       "altura": h}, posicao=("0", y, "0"))
    previa = PreviaParametrico()
    qtbot.addWidget(previa)
    previa.mostrar(pm.instanciar(pm.DefinicaoParametrica("X", partes=[caixa("1", "0"), caixa("4", "5")])), True)
    assert max(z for _, _, f in previa.faces for _, z in f) == pytest.approx(4.0)


def test_editor_abre_e_grava_a_trelica(qtbot):
    from estructo_ui import volumetria_editor as ve
    d = DEFINICOES["Treliça Howe, duas águas"]
    ed = ve.EditorDefinicao(d, "Treliças de cobertura", ["Treliças de cobertura"])
    qtbot.addWidget(ed)
    assert ed.aceitar() and ed.resultado[0] == d
