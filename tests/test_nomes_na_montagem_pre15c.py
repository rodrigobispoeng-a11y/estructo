"""PRE.15c (01/01/2027, D-4541): o grupo de fôrma e a letra de cada peça na lista de peças.

Oráculo: o pórtico da PRE.4 (três pilares iguais e dois vãos iguais de viga), com os nomes contados à mão.
"""
from types import SimpleNamespace

from test_peca_pre_moldada_pre4 import portico

from estructo import relatorio_pecas as rp
from estructo import relatorios_resultados as rr
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.modelo import pecas_pre_moldadas as pc


def _nomes(e):
    grupos = pc.grupos(pc.pecas(e))
    return {m: [(p.nome, a, b) for p, a, b in pc.nomes_na_montagem(g, m)] for g, m in zip(grupos, pc.marcas(grupos))}


def test_letras_depois_do_z():
    assert [pc.letra(k) for k in (0, 1, 25, 26, 27, 51, 52, 701, 702)] == ["a", "b", "z", "aa", "ab", "az", "ba", "zz", "aaa"]


def test_uma_letra_por_peca_e_a_marca_da_prancha():
    _p, e = portico()
    assert _nomes(e) == {"FP1": [("P1", "FP1-a", "FP1-a"), ("P2", "FP1-b", "FP1-b"), ("P3", "FP1-c", "FP1-c")],
                         "FV1": [("V1-1", "FV1-a", "FV1-a"), ("V1-2", "FV1-b", "FV1-b")]}
    assert [d.aplicacao["marca"] for d in pd.documentos(e)] == ["FP1", "FV1"]


def _das_linhas(ctx):
    grupos = pc.grupos(rp._das_formas(ctx, pc.pecas(ctx.edificio, ctx.projeto.criterios))[0])
    return {linha[1]: linha for linha in rp._na_montagem(ctx.edificio, list(zip(grupos, pc.marcas(grupos))))}


def test_pilar_com_outras_bainhas_tem_a_marca_da_prancha_dele():
    """Vigas com capa engastadas: as barras da capa passam pelo P2 por dentro, e a fôrma dele é outra."""
    from test_ligacoes_do_pilar_pre13b import _engastada

    from estructo.aplicacoes import detalhar
    p, e, *_ = _engastada()
    grelhas: dict = {}
    detalhar.gerar(p, e, ("vigas",), grelhas=grelhas)
    marcas = [d.aplicacao for d in detalhar._pecas(p, e, grelhas)[0]]
    da_prancha = {n: a["marca"] for a in marcas for n in a["pecas"] if a["marca"].startswith("FP")}
    assert da_prancha == {"P1": "FP1", "P3": "FP1", "P2": "FP2"}
    linhas = _das_linhas(SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(vigas=grelhas, diafragmas=[])))
    assert {n: linhas[n][0] for n in da_prancha} == {"P1": "FP1-a", "P3": "FP1-b", "P2": "FP2-a"}
    assert "ainda podem mudar" in rr.pagina("pecas", rr.Contexto(e, None, projeto=p))


def test_repeticao_leva_uma_letra_por_pavimento():
    _p, e = portico(repeticoes=3)
    vigas = [x for m, xs in _nomes(e).items() if m.startswith("FV") for x in xs]
    assert vigas == [("V1-1", "FV1-a", "FV1-c"), ("V1-2", "FV1-d", "FV1-f")]
    linhas = _das_linhas(SimpleNamespace(projeto=_p, edificio=e, resultado=None))
    assert linhas["V1-2"][2] == "Cobertura, repetições 1, 2, 3"


def test_forma_diferente_abre_outro_grupo():
    _p, e = portico(xs=(0.0, 8.0, 15.0), pontos=((0.0, 0.0), (15.0, 0.0)))
    assert [x for x in _nomes(e) if x.startswith("FV")] == ["FV1", "FV2"]


def test_relatorio_com_a_armacao_do_detalhamento():
    p, e = portico()
    viga = e.pavimentos[1].vigas[0]
    html = rr.pagina("pecas", rr.Contexto(e, None, projeto=p))
    assert "Vigas na montagem" in html and "FV1-b" in html and "VP2" not in html
    e.documentos = [SimpleNamespace(tipo="armadura_viga", aplicacao={"peca_pre_moldada": True, "marca": "VP2", "elementos": [[viga.id, viga_pav(e), 2]]}),
                    SimpleNamespace(tipo="armadura_pilar", aplicacao={"peca_pre_moldada": True, "marca": "PP1", "elementos": [e.pilares[0].id]})]
    armacoes = {linha[0]: linha[3] for linha in rp._na_montagem(e, list(zip(pc.grupos(pc.pecas(e)), pc.marcas(pc.grupos(pc.pecas(e))))))}
    assert armacoes == {"FP1-a": "PP1", "FP1-b": "—", "FP1-c": "—", "FV1-a": "—", "FV1-b": "VP2"}


def viga_pav(e):
    return e.pavimentos[1].id
