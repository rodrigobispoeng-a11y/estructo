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
