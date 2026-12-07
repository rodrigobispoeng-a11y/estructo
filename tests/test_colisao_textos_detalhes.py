"""Textos afastados das linhas e uns dos outros nos detalhes de vigas, blocos e sapatas (07/12/2026; regra do Eng.
Rodrigo de 22/11/2026: textos de chamada afastados das linhas de ferro e de cota em todos os detalhes). Estende aos três
tipos o teste de colisão criado para os pilares (`test_pilar_l_u_chamadas`, PRs #1088 e #1091).

Oráculo geométrico, independente dos geradores (`estructo/desenho/colisao_textos.py`): cada texto vira o seu retângulo
e cada linha desenhada os seus segmentos; nenhum retângulo de texto pode cruzar outro nem um segmento. Duas medidas da
largura: a letra média (0,8 da altura) e a dos traços da Romans (`fonte_romans.largura_do_texto`), que é maior nos
algarismos. Casos: todos os detalhes do edifício-modelo (`tools.exemplo_3d.projeto_exemplo`: vigas dos pavimentos,
blocos B1–B3, sapatas S1–S8) e as calculadoras de viga, sapata e bloco.

O que o teste achou e foi corrigido (antes → depois): vigas do modelo, 0 a 31 choques por viga → 0 (cota da ponta
solta sobre a chamada da barra vizinha; Det. F1 do furo com os estribos cortando as chamadas e o «15»); bloco B3 com o
«2 N1 C/25» do corte B-B nas setas da faixa; sapata S3 com «P10»/«P11» sobre a face da plataforma (e «0» na cadeia de cotas lateral); seção 25/70 de 4
ramos da calculadora com o «13» cortado pela segunda forma do estribo."""
import pytest

from estructo.desenho import colisao_textos as ct
from estructo.desenho import documento as dd
from estructo.desenho.detalhes_tipicos import Primitiva
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.modelo.elementos import DesenhoPlanta

LARGURAS = {"letra média": None, "Romans": largura_do_texto}


# ------------------------------------------------------------------------------------------- o oráculo, à mão
def _doc(*objetos, escala=50):
    return dd.DocumentoDesenho(tipo="armadura_viga", nome="t", escala=escala, objetos=list(objetos))


def _texto(t, p, altura=2.0):
    return dd.ObjetoDesenho(anotacao=DesenhoPlanta(tipo="Texto", pontos=[p], texto=t, altura_texto=altura))


def _linha(a, b):
    return dd.ObjetoDesenho(primitiva=Primitiva("Linha", [a, b]))


def test_oraculo_pega_texto_na_linha_e_solta_o_afastado():
    """«N1» de 2 mm a 1:50: altura 2 × 50 / 1000 = 0,10 m, largura 2 letras × 0,8 × 0,10 = 0,16 m, do canto (0, 0).
    Uma linha a y = 0,05 corta o texto; a y = 0,15 (1 mm de papel acima do topo) e a x = 0,20 (0,8 mm à direita) não."""
    assert ct.colisoes(_doc(_texto("N1", (0.0, 0.0)), _linha((-1.0, 0.05), (1.0, 0.05)))) == [
        "«N1» × linha (-1.0, 0.05)–(1.0, 0.05)"]
    assert ct.colisoes(_doc(_texto("N1", (0.0, 0.0)), _linha((-1.0, 0.15), (1.0, 0.15)))) == []
    assert ct.colisoes(_doc(_texto("N1", (0.0, 0.0)), _linha((0.20, -1.0), (0.20, 1.0)))) == []
    # texto × texto: «C=93» começando 0,10 m à direita do «N1» (dentro dele) bate; a 0,20 m não
    assert ct.colisoes(_doc(_texto("N1", (0.0, 0.0)), _texto("C=93", (0.10, 0.0)))) == ["«N1» × «C=93»"]
    assert ct.colisoes(_doc(_texto("N1", (0.0, 0.0)), _texto("C=93", (0.20, 0.0)))) == []
    # a 0,2 mm de tolerância: a linha 0,1 mm (0,005 m) dentro do topo não conta
    assert ct.colisoes(_doc(_texto("N1", (0.0, 0.0)), _linha((-1.0, 0.095), (1.0, 0.095)))) == []


# ------------------------------------------------------------------------------------------- edifício-modelo
@pytest.fixture(scope="module")
def modelo():
    from estructo.aplicacoes import blocos_do_modelo as bm
    from estructo.aplicacoes import do_modelo as dm
    from estructo.aplicacoes import sapata_desenho as sd
    from estructo.aplicacoes import vigas_do_modelo as vm
    from estructo_ui.janelas.sapata import dados_iniciais
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    docs = {"blocos": [], "sapatas": []}
    for pav in e.pavimentos:
        if pav.blocos:
            docs["blocos"] += bm.documentos(e, pav)[0]
        for s in getattr(pav, "sapatas", None) or []:
            docs["sapatas"].append(sd.novo(dm.dados_da_sapata(e, pav.id, s, dados_iniciais())))
    docs["vigas"] = vm.documentos(projeto, e)[0]
    return docs


@pytest.mark.parametrize("largura", LARGURAS)
@pytest.mark.parametrize("tipo, minimo", [("vigas", 20), ("blocos", 3), ("sapatas", 8)])
def test_detalhes_do_edificio_modelo_sem_texto_encostado(modelo, tipo, minimo, largura):
    docs = modelo[tipo]
    assert len(docs) >= minimo               # nenhum detalhe sumiu da conferência
    achados = {d.nome: c for d in docs if (c := ct.colisoes(d, largura=LARGURAS[largura]))}
    assert achados == {}


def test_cadeia_de_cotas_da_sapata_sem_trecho_zero(modelo):
    """A S3 (dois pilares alinhados em y) tinha «0» na cadeia lateral: as faces iguais a menos do arredondamento
    contavam duas vezes. Nenhuma cota de sapata do modelo mede 0."""
    cotas = [(d.nome, o.anotacao.texto) for d in modelo["sapatas"] for o in d.objetos
             if o.anotacao is not None and o.anotacao.tipo.startswith("Cota")]
    assert cotas and not [c for c in cotas if c[1] == "0"]


def test_det_f1_do_furo_entra_na_conferencia(modelo):
    """O detalhe do furo (Det. F1 da V1 do 1º pavimento) e a cota da ponta solta estão nos documentos conferidos."""
    textos = [o.anotacao.texto for d in modelo["vigas"] for o in d.objetos if o.anotacao is not None]
    assert "Det. F1" in textos


# ------------------------------------------------------------------------------------------- calculadoras
@pytest.mark.parametrize("kw", [dict(bw=0.20, h=0.60, fck=25, md=180, vd=150),
                                dict(bw=0.25, h=0.70, fck=25, md=-300, vd=300, td=20, ramos=4),
                                dict(bw=0.20, h=0.50, fck=25, md=200, vd=100, bf=0.80, hf=0.10),
                                dict(bw=0.14, h=0.40, fck=30, md=60, vd=60),
                                dict(bw=0.30, h=0.90, fck=30, md=900, vd=600, td=40)])
def test_calculadora_de_viga_sem_texto_encostado(kw):
    from estructo.aplicacoes import calculadoras_detalhe as cdet
    from estructo.vigas import calculadora as calc
    doc = cdet.documento_viga(calc.calcular(calc.DadosSecao(**kw)))
    for largura in LARGURAS.values():
        assert ct.colisoes(doc, largura=largura) == []


def test_calculadoras_de_sapata_e_bloco_sem_texto_encostado(qtbot):
    from estructo.fundacoes.blocos.contrato import Esforcos
    from estructo_ui.blocos.calculadora import CalculadoraBloco
    from estructo_ui.sapatas.calculadora import CalculadoraSapata
    docs = []
    for n in (600.0, 2400.0):
        s = CalculadoraSapata(esforcos={"G": Esforcos(N=n), "Q": Esforcos(N=n / 3)})
        qtbot.addWidget(s)
        assert s.calcular()
        docs += s.documentos_do_detalhe()
    b = CalculadoraBloco()
    qtbot.addWidget(b)
    for r in range(b.tabela.rowCount()):                          # só N: sem arranque tracionado (Q.5d3)
        for c in range(1, b.tabela.columnCount()):
            b.tabela.item(r, c).setText("0")
    b.calcular()
    docs += b.documentos_do_detalhe()
    assert len(docs) == 3
    for doc in docs:
        for largura in LARGURAS.values():
            assert ct.colisoes(doc, largura=largura) == [], doc.nome
