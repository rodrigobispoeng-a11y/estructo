"""EO.4 (Eng. Rodrigo, 07/12/2026, cartão das lajes depois da comparação da emissão da OBRA-3: «Sim, como a entrega
real»): o pavimento com lajes treliçadas sai em duas folhas de lajes, como as 027 (positiva) e 028 (negativa) da
entrega real (material privado, fora do repositório).

Referência de desenho (não é cálculo; o oráculo é a disposição das folhas reais):
- 027 «ARMADURA POSITIVA»: uma planta só, com as vigotas das treliçadas e os ferros positivos das maciças, o projeto de
  fabricação das vigotas e a tabela de vigotas treliçadas;
- 028 «ARMADURA NEGATIVA»: a planta negativa, a tabela de aço das vigotas (VT…, treliça e adicional) e a relação de
  blocos de enchimento com a estimativa de consumo; o detalhe da tela soldada só com o critério ligado (a entrega
  real não o tem);
- detalhe de parede sobre laje pelo critério do pavimento (a Superior só na positiva 017; a Cobertura nas duas, 027/028);
- assunto do carimbo em três linhas: pavimento / ARMADURA DAS LAJES / ARM. POSITIVA (ou NEGATIVA).
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from estructo.aplicacoes import laje_desenho as ld
from estructo.aplicacoes import trelicada_desenho as td
from estructo.lajes import dimensionamento as dm
from estructo.modelo import elementos as el

from test_fatia_laje_trelicada import _duas

pytestmark = pytest.mark.usefixtures("plastifica_face_ao_eixo")


def _trelicada_e_macica(blocos: bool = True):
    """L1 treliçada (com blocos distribuídos) e L2 maciça h = 12 cm, lado a lado (do `_duas`)."""
    from estructo.modelo import comandos as cmd
    from estructo.modelo import enchimentos as en
    proj, ed, tipo = _duas()
    l1, l2 = tipo.lajes
    l2.tipo, l2.nervura, l2.espessura = "Maciça", None, 0.12
    if blocos:
        item = en.item_proprio("H12/30/100", "EPS", "Treliçada", 0.12, 1.00, 1.00, 0.30, 0.30, 0.0, 0.42)
        cmd.Historico(proj).executar(en.distribuir_nas_lajes(ed, [l1.id], item, 0.04, 0.0,
                                                             en.CriteriosDistribuicao(alinhamento=en.ALINHAMENTOS[1])))
    return proj, ed, tipo


def test_documentos_na_ordem_das_folhas_027_e_028():
    proj, ed, tipo = _trelicada_e_macica()
    docs, _avisos = ld.documentos(proj, ed)
    assert [d.nome for d in docs] == [
        "Tipo - Armadura positiva", "Tipo - Projeto de fabricação de vigotas treliçadas",
        "Tipo - Armadura negativa", "Tipo - Aço das vigotas treliçadas"]
    folhas = [(d.aplicacao[td.FOLHA_LAJES], d.aplicacao[td.ORDEM_NA_FOLHA]) for d in docs]
    assert folhas == [("positiva", 0), ("positiva", 1), ("negativa", 0), ("negativa", 1)]


def _com_criterio(proj, tipo, chave, valor):
    from estructo.modelo import Criterio
    proj.criterios.append(Criterio(chave, valor, "pavimento", tipo.id))


def test_detalhe_da_tela_na_negativa_so_com_o_criterio_ligado():
    """A 028 da entrega real não tem o detalhe da tela: por padrão fica fora; o critério do pavimento o devolve."""
    proj, ed, tipo = _trelicada_e_macica()
    _com_criterio(proj, tipo, "lajes_trelicada_detalhe_tela_folha", True)
    docs, _avisos = ld.documentos(proj, ed)
    assert docs[-1].nome == "Tipo - Tela soldada das lajes treliçadas"
    assert docs[-1].aplicacao[td.FOLHA_LAJES] == "negativa" and docs[-1].aplicacao[td.ORDEM_NA_FOLHA] == 2


def test_tabela_de_vigotas_embaixo_da_fabricacao_e_blocos_embaixo_do_aco():
    """027: a tabela de vigotas abaixo do projeto de fabricação; 028: a relação de blocos abaixo do aço das vigotas.
    Uma coluna cada, alinhada à esquerda, 10 mm de papel entre os quadros, sem sobrepor."""
    from estructo.desenho import folha as fl
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _trelicada_e_macica()
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    trel = [lp for lp in res.lajes.values() if lp.trelicada is not None]
    for cima, baixo in ((td.documento_fabricacao(tipo, trel), td.documento_tabela_vigotas(tipo, trel)),
                        (td.documento_aco_vigotas(tipo, trel), td.documento_blocos(tipo, trel))):
        a, b = fl.caixa_ocupada(cima), fl.caixa_ocupada(baixo)
        n = len(cima.objetos)
        td.empilhar(cima, baixo, 50)
        movidos = cima.objetos[n:]
        c = fl.caixa_ocupada(type(cima)(tipo=cima.tipo, nome="", escala=50, niveis=cima.niveis, objetos=movidos))
        assert c[0] == pytest.approx(a[0], abs=1e-9)
        assert c[3] == pytest.approx(a[1] - 0.010 * 50, abs=1e-9)
        assert c[2] - c[0] == pytest.approx(b[2] - b[0], abs=1e-9)
        assert cima.aplicacao["objetos"] == [o.id for o in cima.objetos]


def test_uma_planta_positiva_com_as_vigotas_e_os_ferros_das_macicas():
    """A planta positiva das maciças entra na de montagem: os ferros dela uma vez só, os nomes das duas lajes uma vez
    só, e a laje maciça nos dados da planta (editor, 3D)."""
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _trelicada_e_macica()
    docs, _avisos = ld.documentos(proj, ed)
    pos = docs[0]
    assert pos.aplicacao["formato"] == "montagem"
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    macicas = [lp for lp in res.lajes.values() if lp.trelicada is None]
    so_macica = ld.documento(ed, tipo, macicas, dm.INFERIOR)
    esperados = sorted((f.marca, f.quantidade, f.comprimento_cm) for f in
                       (o.ferro for o in so_macica.objetos if o.ferro is not None))
    assert esperados                                          # a maciça tem positivos
    ferros = [(f.marca, f.quantidade, f.comprimento_cm) for f in
              (o.ferro for o in pos.objetos if o.ferro is not None)]
    for f in esperados:
        assert ferros.count(f) >= 1
    nomes = [o.anotacao.texto for o in pos.objetos if o.nivel == ld.N_NOME and o.anotacao is not None]
    assert nomes.count("L1") == 1 and nomes.count("L2") == 1
    l1, l2 = tipo.lajes
    assert {l1.id, l2.id} <= set(map(str, pos.aplicacao["lajes"]))
    assert {l3["id"] for l3 in pos.aplicacao["lajes_3d"]} >= {l1.id, l2.id}
    assert pos.aplicacao["objetos"] == [o.id for o in pos.objetos]
    # o título e a escala continuam os últimos (por cima de tudo) e só uma vez
    titulos = [o for o in pos.objetos if o.nivel == ld.N_TITULO]
    assert len(titulos) == 1 and pos.objetos[-1].nivel == ld.N_TITULO


def test_tqs_a_armacao_importada_nao_se_conta_duas_vezes():
    """Com a positiva do TQS (T.10f), a montagem já traz os ferros dela; da planta das maciças vêm só nomes/tarjas."""
    proj, ed, tipo = _trelicada_e_macica()
    tipo.armadura_lajes_tqs = {"inferior": {"ferros": [
        {"n": 2, "qtd": 55, "mult": 1, "phi": 8.0, "reto": 141.4, "dobra_ini": 12.0, "dobra_fim": 12.0, "x": 10.0,
         "y": 10.0, "angulo": 0.0, "esp": 12.5, "faixas": [[50.0, 10.0, 50.0, 285.0]]}]}}
    docs, _avisos = ld.documentos(proj, ed)
    pos = docs[0]
    ferros = [(o.ferro.marca, o.ferro.quantidade) for o in pos.objetos if o.ferro is not None]
    assert ferros.count((2, 55)) == 1


def test_gerar_detalhamento_em_duas_folhas():
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo import comandos as cm
    from estructo.modelo.emissao import VistaFolha
    from estructo.modelo.pranchas import CriteriosPranchas
    proj, ed, tipo = _trelicada_e_macica()
    docs, _avisos = ld.documentos(proj, ed)
    ed.documentos.extend(docs)
    r = gf.gerar(ed, {"lajes"}, [tipo.id], CriteriosPranchas(), escritorio=True)
    titulos = [f.titulo for f in r.novas]
    assert titulos[:2] == ["Det. armadura das lajes - arm. positiva", "Det. armadura das lajes - arm. negativa"]
    for f in r.novas:
        ed.folhas.append(f)
    cm.aplicar(ed, r.diferenca)
    por_folha: dict = {}
    nomes = {d.id: d.nome for d in docs}
    for v in ed.vistas_folha:
        if isinstance(v, VistaFolha) and v.documento_id in nomes:
            por_folha.setdefault(v.folha_id, []).append(nomes[v.documento_id])
    pos = [n for f in r.novas if "positiva" in f.titulo for n in por_folha.get(f.id, [])]
    neg = [n for f in r.novas if "negativa" in f.titulo for n in por_folha.get(f.id, [])]
    assert pos == ["Tipo - Armadura positiva", "Tipo - Projeto de fabricação de vigotas treliçadas"]
    assert neg == ["Tipo - Armadura negativa", "Tipo - Aço das vigotas treliçadas"]


def test_pavimento_sem_trelicada_tambem_em_duas_folhas():
    """D-1548 (Eng. Rodrigo, 10/12/2026 12h04 UTC) substitui a regra de antes (maciças numa folha): positiva e
    negativa sempre em folhas separadas, a não ser na laje muito pequena."""
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.pranchas import CriteriosPranchas
    proj, ed, tipo = _trelicada_e_macica(blocos=False)
    for laje in tipo.lajes:
        laje.tipo, laje.nervura, laje.espessura = "Maciça", None, 0.12
    docs, _avisos = ld.documentos(proj, ed)
    assert {(d.aplicacao or {}).get(td.FOLHA_LAJES) for d in docs} == {td.POSITIVA, td.NEGATIVA}
    ed.documentos.extend(docs)
    r = gf.gerar(ed, {"lajes"}, [tipo.id], CriteriosPranchas(), escritorio=True)
    assert [f.titulo for f in r.novas] == ["Det. armadura das lajes - arm. positiva",
                                           "Det. armadura das lajes - arm. negativa"]


def test_assunto_do_carimbo_em_tres_linhas():
    from estructo.desenho import carimbo as cb
    from estructo.modelo.emissao import Folha
    from estructo.modelo.pranchas import CriteriosPranchas
    proj, ed, tipo = _trelicada_e_macica(blocos=False)
    c = CriteriosPranchas()
    c.modelo_carimbo = "Escritório"
    f = Folha("Det. armadura das lajes - arm. positiva", "Armação de lajes", "A1", tipo.id)
    ed.folhas.append(f)
    dados = cb.dados_do_carimbo(proj, ed, f, c)
    assert dados["titulo"] == ["Tipo", "Det. armadura das lajes", "arm. positiva"]
    textos = [e.texto for e in cb.desenhar_escritorio(_papel(f, c), dados, c) if e.tipo == "texto"]
    assert "ARM. POSITIVA" in textos and "DET. ARMADURA DAS LAJES" in textos


def _papel(f, c):
    from estructo.desenho import folha as fl
    return fl.papel_da_folha(f, c)


def _biblioteca_com_parede():
    from estructo.desenho import detalhes_tipicos as dt
    from estructo.desenho.detalhes_tipicos import Primitiva
    d = dt.DetalheTipico(nome=td.TIPICO_PAREDE_SOBRE_LAJE, categoria="Lajes",
                         primitivas=[Primitiva("Linha", [(0.0, 0.0), (1.0, 0.0)])])
    return dt.BibliotecaDetalhes(detalhes=[d])


def _docs_com_parede(tmp_path, valor=None):
    from estructo.desenho import detalhes_tipicos as dt
    caminho = tmp_path / ("detalhes-tipicos" + dt.EXTENSAO)
    dt.gravar(_biblioteca_com_parede(), caminho)
    dt.definir_biblioteca_do_escritorio(caminho)
    try:
        proj, ed, tipo = _trelicada_e_macica()
        if valor is not None:
            _com_criterio(proj, tipo, "lajes_trelicada_parede_sobre_laje", valor)
        docs, _avisos = ld.documentos(proj, ed)
    finally:
        dt.definir_biblioteca_do_escritorio(None)
    assert len(docs) == 4
    return [q for q in docs[1].aplicacao.get("quadros", []) if "parede" in q], \
        [q for q in docs[3].aplicacao.get("quadros", []) if "parede" in q]


POS = "Tipo - Detalhe de parede sobre laje (positiva)"
NEG = "Tipo - Detalhe de parede sobre laje (negativa)"


def test_detalhe_de_parede_sobre_laje_pelo_criterio_do_pavimento(tmp_path):
    """Entrega real da OBRA-3: a Superior tem o detalhe só na positiva (017; a 018 não tem); a Cobertura nas duas (027/028). O modelo não diz onde há parede apoiada na laje, então o critério do
    pavimento escolhe; padrão «Só na positiva». Sem a biblioteca, nenhum (e nenhum erro)."""
    from estructo.desenho import detalhes_tipicos as dt
    assert td.documentos_parede_sobre_laje(SimpleNamespace(nome="Tipo"), dt.BibliotecaDetalhes()) == []
    assert _docs_com_parede(tmp_path) == ([POS], [])                              # sob a fabricação
    assert _docs_com_parede(tmp_path, "Positiva e negativa") == ([POS], [NEG])    # e sob o aço/blocos
    assert _docs_com_parede(tmp_path, "Só na negativa") == ([], [NEG])
    assert _docs_com_parede(tmp_path, "Nenhuma") == ([], [])


def test_fabricacao_em_dois_pares_como_a_027():
    """027: o projeto de fabricação em 2 pares de colunas (26 + 74 mm cada) por linha, numa coluna estreita que cabe
    entre a planta e as notas do carimbo; a prancha 015 tinha 3."""
    from estructo.desenho import documento as dd
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _trelicada_e_macica()
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    trel = [lp for lp in res.lajes.values() if lp.trelicada is not None]
    for pares, largura in ((2, 200.0), (3, 300.0)):
        c = dd.caixa(td.documento_fabricacao(tipo, trel, 50, pares))
        assert (c[2] - c[0]) * 1000 / 50 == pytest.approx(largura, abs=0.01)


def test_fabricacao_preenche_por_coluna_como_a_027():
    """027: a fabricação enche a coluna da esquerda de cima a baixo (11 tipos) e só depois passa à da direita (4).
    Com `linhas` = 1: um par por tipo, na mesma linha; com `linhas` = 5: um par só."""
    from estructo.desenho import documento as dd
    from estructo.lajes import processamento as lpr
    proj, ed, tipo = _duas()                       # duas treliçadas: um tipo de vigota em cada
    res = lpr.processar_pavimento(proj, ed, tipo.id)
    trel = [lp for lp in res.lajes.values() if lp.trelicada is not None]
    n = sum(len(lp.trelicada.tipos) for lp in trel)
    assert n >= 2
    larguras = {}
    for linhas in (1, 5):
        c = dd.caixa(td.documento_fabricacao(tipo, trel, 50, linhas=linhas))
        larguras[linhas] = ((c[2] - c[0]) * 1000 / 50, (c[3] - c[1]) * 1000 / 50)
    assert larguras[5][0] == pytest.approx(100.0, abs=0.01)                    # um par
    assert larguras[1][0] == pytest.approx(100.0 * n, abs=0.01)                # um par por tipo, lado a lado
    assert larguras[1][1] < larguras[5][1]                                      # e uma linha só


def test_nome_do_enchimento_importado_soma_as_lajes():
    """028 da entrega real: «EPS Unidirecional H12/40/100» numa linha só para todas as lajes com esse bloco. A fôrma
    importada do TQS vem como «LDF L302 H12/40/100» com o fabricante «EPS Unidirecional» (T.1b)."""
    from estructo.modelo.formas_nervura import FormaNervura
    importada = FormaNervura("LDF L302 H12/40/100", "EPS Unidirecional", "unidirecional", 0.12, 0.40, 0.40, 1.0)
    outra = FormaNervura("LDF L305 H12/40/100", "EPS Unidirecional", "unidirecional", 0.12, 0.40, 0.40, 1.0)
    assert td.nome_do_enchimento(importada) == td.nome_do_enchimento(outra) == "EPS Unidirecional H12/40/100"
    propria = FormaNervura("H12/30/100", "EPS", "unidirecional", 0.12, 0.30, 0.30, 1.0)
    assert td.nome_do_enchimento(propria) == "EPS Unidirecional H12/30/100"
    assert td.nome_do_enchimento(None) == "Enchimento"


def test_x_de_face_a_face_no_vazio_sem_laje():
    """027/028 da entrega real (Eng. Rodrigo, 07/12/2026: «falta os X nos vazios»): o painel fechado por vigas e sem
    laje leva o X nas plantas de lajes, de canto a canto das faces (fora das vigas e dos pilares), como na fôrma do TQS.
    Oráculo: vazio de eixos 8..10 × 0..3 com vigas de 20 cm, faces em 8,1..9,9 × 0,1..2,9."""
    import math
    proj, ed, tipo = _trelicada_e_macica()
    for nome, pts in (("V6", [(8.0, 0.0), (10.0, 0.0)]), ("V7", [(8.0, 3.0), (10.0, 3.0)]),
                      ("V8", [(10.0, 0.0), (10.0, 3.0)])):
        tipo.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    docs, _avisos = ld.documentos(proj, ed)
    for doc in (docs[0], docs[2]):              # planta positiva (montagem) e negativa
        x = [o.primitiva.pontos for o in doc.objetos
             if o.primitiva is not None and o.primitiva.tipo == "Linha"
             and all(8.05 <= p[0] <= 9.95 and 0.05 <= p[1] <= 2.95 for p in o.primitiva.pontos)
             and abs(o.primitiva.pontos[0][0] - o.primitiva.pontos[1][0]) > 1.0
             and abs(o.primitiva.pontos[0][1] - o.primitiva.pontos[1][1]) > 1.0]
        assert len(x) == 2, doc.nome
        for a, b in x:
            assert math.dist(a, b) == pytest.approx(math.hypot(1.8, 2.8), abs=0.05)
