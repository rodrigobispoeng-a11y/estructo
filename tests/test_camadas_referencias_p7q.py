"""P.7q: revisão camada a camada das pranchas do edifício-modelo contra as referências do escritório (privado, fora do
repositório).

Oráculo: o levantamento das referências por camada (texto → camada):
- 004 (sapatas): o nome «S15» em TITULOS; «(ESCALA 1:25)» em TEXTARM.
- 005 (blocos): o nome «B11=B16» em TITULOS e, à direita, na mesma altura, «2X» em INDICACAO; «PLANTA»,
  «(ESCALA 1:25)» e «CORTE  A - A» em TEXTARM.
- Prancha de escada: a forma (contorno, degraus, perfil do corte), «Corte A-A», o sentido («Desce») e «14X» em
  INDICACAO; «PLANTA» e a escala em TEXTARM; as barras em FERRO.
"""
import ezdxf
import pytest

from estructo.aplicacoes import escada_lisa as el
from estructo.aplicacoes.indicacoes import N_INDICACAO, marcar_multiplicador
from estructo.desenho import saida_folha as sf


@pytest.mark.parametrize("nome, categoria", [
    ("Forma (indicação)", "indicacao"), ("Indicações", "indicacao"), ("Títulos das vistas", "textos"),
    ("Forma", "textos"), ("Título", "titulos")])
def test_categorias_novas(nome, categoria):
    assert sf.categoria_do_nivel(nome) == categoria


def _modelo():
    from tools.exemplo_3d import projeto_com_pranchas
    return projeto_com_pranchas()


@pytest.fixture(scope="module")
def modelo():
    return _modelo()


def _textos_por_camada(projeto, e, folha):
    dxf = sf.dxf_da_folha(projeto, e, folha)
    saida = {}
    for b in dxf.blocks:
        if b.name.startswith("VISTA"):
            for ent in b:
                if ent.dxftype() == "TEXT":
                    saida.setdefault(ent.dxf.text, set()).add(ent.dxf.layer)
    return dxf, saida


def test_escada_nas_camadas_da_referencia(modelo):
    e = modelo.edificios[0]
    folha = next(f for f in e.folhas if f.conteudo == "Escadas e reservatórios")
    dxf, textos = _textos_por_camada(modelo, e, folha)
    assert textos["E1"] == {"TITULOS"}
    assert textos["6X"] == textos["Corte A-A"] == textos["SOBE"] == {"INDICACAO"}
    assert textos["PLANTA"] == textos["(ESCALA 1:25)"] == {"TEXTARM"}
    linhas = {ent.dxf.layer for b in dxf.blocks if b.name.startswith("VISTA") for ent in b
              if ent.dxftype() in ("LINE", "LWPOLYLINE") and ent.dxf.layer == "INDICACAO"}
    assert linhas == {"INDICACAO"}                    # a forma da escada


def test_blocos_iguais_com_o_multiplicador(modelo):
    e = modelo.edificios[0]
    folha = next(f for f in e.folhas if f.titulo == "Det. armadura dos blocos")
    _dxf, textos = _textos_por_camada(modelo, e, folha)
    # desde o detalhamento padrão (15/11/2026) os blocos do modelo são todos diferentes: nome em TITULOS, sem «1X»
    assert textos["B1"] == textos["B2"] == textos["B3"] == {"TITULOS"}
    assert "1X" not in textos
    # oráculo da 005 com blocos iguais: o B3 trocado por um igual ao B1
    from tests.test_prancha_blocos_p7n import projeto_com_blocos_iguais
    from tools.prancha_fundacoes import montar_blocos
    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.modelo import comandos as cmd
    from estructo.modelo import igualacao as ig
    projeto = projeto_com_blocos_iguais()
    # 21/11/2026: os blocos só saem juntos depois de «Igualar elementos similares»
    e1 = projeto.edificios[0]
    pav = next(p for p in e1.pavimentos if p.blocos)
    cmd.Historico(projeto).executar(ig.igualar(e1, bm.chaves_de_igualacao(e1, pav)))
    e2, folhas, _n, _a = montar_blocos(projeto)
    _dxf, textos = _textos_por_camada(projeto, e2, folhas[0])
    assert textos["B1=B3"] == {"TITULOS"} and textos["2X"] == {"INDICACAO"}
    assert "1X" not in textos


def test_sapatas_escala_em_textarm(modelo):
    e = modelo.edificios[0]
    folha = next(f for f in e.folhas if f.titulo == "Det. arm. sapatas")
    _dxf, textos = _textos_por_camada(modelo, e, folha)
    assert textos["S3"] == {"TITULOS"}
    assert all(textos[t] == {"TEXTARM"} for t in textos if t.startswith("(ESCALA"))


def test_multiplicador_ao_lado_do_nome():
    """«6X» na mesma linha e altura do nome, à direita dele; sem repetição, nada."""
    from tools.exemplo_3d import projeto_exemplo
    ed = projeto_exemplo().edificios[0]
    pav = next(p for p in ed.pavimentos if p.escadas)
    doc = el.documentos(ed, pav)[0][0]
    nome = next(o.anotacao for o in doc.objetos if o.anotacao is not None and o.anotacao.texto == "E1")
    mult = next(o.anotacao for o in doc.objetos if o.nivel == N_INDICACAO and o.anotacao.texto == "6X")
    assert mult.pontos[0][1] == pytest.approx(nome.pontos[0][1]) and mult.altura_texto == nome.altura_texto
    assert mult.pontos[0][0] > nome.pontos[0][0]
    doc.multiplicador = 1
    assert marcar_multiplicador(doc) is False


@pytest.mark.parametrize("nome, tipo", [
    ("Estacas abaixo do bloco (tracejada)", sf.LINHA_TRACEJADA), ("Eixos das estacas (traço-ponto)", "DASHDOT"),
    ("Eixos das estacas", None), ("Forma", None)])
def test_tipo_de_linha_pelo_nome_do_nivel(nome, tipo):
    assert sf.tipo_de_linha_do_nivel(nome) == tipo


def test_tipo_de_linha_no_dxf_da_vista():
    """O nível marcado «(tracejada)» sai tracejado (padrão de papel, D-429) no DXF; o resto fica com o tipo da camada."""
    from estructo.desenho import documento as dd
    from estructo.desenho import dxf_documento as dx
    from estructo.desenho.detalhes_tipicos import Primitiva
    doc = dd.DocumentoDesenho(tipo="armadura_fundacao", nome="X", escala=25,
                              niveis=[dd.NivelDesenho(216, "Forma"), dd.NivelDesenho(231, "Estacas (tracejada)")])
    doc.objetos = [dd.ObjetoDesenho(nivel=216, primitiva=Primitiva("Linha", [(0, 0), (1, 0)])),
                   dd.ObjetoDesenho(nivel=231, primitiva=Primitiva("Linha", [(0, 1), (1, 1)]))]
    origem, _rel = dx.exportar(doc)
    sf._tipos_de_linha(origem, doc)
    tipos = sorted((e.dxf.get("linetype", "BYLAYER")) for e in origem.modelspace().query("LINE LWPOLYLINE"))
    assert tipos == ["BYLAYER", sf.LINHA_TRACEJADA]


def test_multiplicador_depois_do_nome_longo_medido_na_romans():
    """18/12/2026 (OBRA-15): «VPROT209=VPROT210» saía com o «2X» por cima do fim do nome; o multiplicador começa depois
    da largura do nome na Romans, mais a folga."""
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    from estructo.desenho import documento as dd
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.modelo.elementos import DesenhoPlanta
    nome = "VPROT209=VPROT210"
    doc = dd.DocumentoDesenho(nome=nome, escala=50, niveis=[dd.NivelDesenho(5, "Título")])
    doc.objetos.append(dd.ObjetoDesenho(nivel=5, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(0.0, 0.0)], texto=nome,
                                                                       altura_texto=3.5)))
    assert marcar_multiplicador(doc, 2)
    mult = doc.objetos[-1].anotacao
    fim_do_nome = largura_do_texto(nome, 3.5) * 50 / 1000.0
    assert mult.texto == "2X" and mult.pontos[0][0] > fim_do_nome + 3.5 * 50 / 1000.0


def test_multiplicador_empurra_a_secao_do_titulo():
    """18/12/2026 (OBRA-15, «VPROT209=VPROT210 2X0/30»): a seção «50/30» que segue o nome na mesma linha anda para a
    direita do «2X»."""
    from estructo.aplicacoes.indicacoes import marcar_multiplicador
    from estructo.desenho import documento as dd
    from estructo.desenho.fonte_romans import largura_do_texto
    from estructo.modelo.elementos import DesenhoPlanta
    nome = "VPROT209=VPROT210"
    mm = 50 / 1000.0
    x_secao = (largura_do_texto(nome, 3.5) + 3.5) * mm
    doc = dd.DocumentoDesenho(nome=nome, escala=50, niveis=[dd.NivelDesenho(5, "Título")])
    for x, t in ((0.0, nome), (x_secao, "50/30")):
        doc.objetos.append(dd.ObjetoDesenho(nivel=5, anotacao=DesenhoPlanta(tipo="Texto", pontos=[(x, 0.0)], texto=t,
                                                                           altura_texto=3.5)))
    assert marcar_multiplicador(doc, 2)
    mult = doc.objetos[-1].anotacao
    secao = next(o.anotacao for o in doc.objetos if o.anotacao.texto == "50/30")
    assert secao.pontos[0][0] > mult.pontos[0][0] + largura_do_texto("2X", 3.5) * mm
