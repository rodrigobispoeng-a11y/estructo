"""PRE.17c (02/01/2027, D-4545): a planta de montagem dos painéis alveolares por pavimento e etapa.

Oráculo: contas à mão. Duas lajes de 10 × 8 m com vigas de 40 cm: entre as faces sobram 9,60 × 7,60 m. Com painéis de 1,25 m cabem sete (8,75 m) e um
serrado de 0,85 m; cada um tem 7,60 + 2 × 0,10 = 7,80 m. Os dois das bordas são recortados no pilar do canto (só há pilares em y = 0). As etapas são as da PRE.17b: a região A chega aos pisos 2 e 4, a B aos pisos 0 e 2.
"""
import math
from collections import Counter

import pytest

from estructo.aplicacoes import montagem_pecas_desenho as mpd
from estructo.aplicacoes import painel_alveolar_montagem_desenho as pam
from estructo.aplicacoes import peca_pre_moldada_desenho as pd
from estructo.aplicacoes import trelicada_desenho as td
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import montagem_pecas as mp
from estructo.modelo import pecas_alveolares as pal
from tests.test_laje_alveolar_pre8 import FIXA, area_da_secao_na_mao, secao
from tests.test_montagem_lajes_por_etapa_pre17b import ESPERADAS, _textos
from tests.test_montagem_lajes_por_etapa_pre17b import paineis as de_paineis
from tests.test_tabela_alveolar_pre8b import tabela

LARGO = 1.25


def montar(t=None, capa=0.05, etapas=True, **opcoes):
    from estructo.modelo.elementos import ArmacaoPainel
    p, e, pav = de_paineis()
    for laje in pav.lajes:                                      # a laje π volta a maciça para receber os alveolares
        laje.tipo, laje.nervura, laje.espessura = "Maciça", None, 0.12
    if t is None:
        t = tabela(armacoes=[ArmacaoPainel("forte", False, [(8.0, 20.0), (10.0, 9.0)])])
    cm.Historico(p).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(LARGO), capa, 90.0, FIXA, tabela=t or None, **opcoes))
    if not etapas:
        e.pre_moldado.etapas = []
    return p, e, pav


def _quadro(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.nivel == td.N_TABELA_TEXTO]


def test_uma_planta_por_etapa_com_cada_painel_uma_vez():
    _p, e, pav = montar()
    docs = pam.documentos(e)
    assert [d.nome for d in docs] == [f"{pav.nome} - Montagem dos painéis alveolares{x}" for x in ESPERADAS]
    l1, l2 = (x.id for x in pav.lajes)
    assert [d.aplicacao["lajes"] for d in docs] == [[l1], [l2], [l1], [l2]] and [d.aplicacao["de_pe"] for d in docs] == [[], [l1], [], [l1]]
    posicoes = pal.posicoes(e)
    marcas = {x.nome for x in posicoes}
    escritos = sum(len(d.aplicacao["repeticoes"]) * sum(o.nivel == pam.N_MARCA and o.anotacao.texto in marcas for o in d.objetos) for d in docs)
    assert escritos == sum(x.quantidade for x in posicoes) == 2 * 8 * 4             # lajes × painéis × repetições
    assert not [o for o in docs[0].objetos if o.nivel == mpd.N_JA and o.primitiva.tipo == "Polilinha"]
    assert len([o for o in docs[1].objetos if o.nivel == mpd.N_JA and o.primitiva.tipo == "Polilinha"]) == 8       # os da L1, só no contorno
    assert "L1" not in _textos(docs[1]) and "L2" not in _textos(docs[0])
    titulos = {tuple(round(c, 6) for c in o.anotacao.pontos[0]) for d in docs for o in d.objetos if o.anotacao is not None and o.anotacao.texto.startswith("(ESCALA")}
    assert len(titulos) == 1 and len({d.escala for d in docs}) == 1


def test_quadro_na_mao():
    """Peso do inteiro: a seção de 1,20 m do teste da PRE.8 com mais 5 cm de concreto cheio, × 7,80 m × 25 kN/m³."""
    _p, e, pav = montar()
    todas = mp.LajesDaEtapa(None, (1, 2, 3, 4), 4, frozenset(x.id for x in pav.lajes))
    daqui = pam._da_planta(e, pav, pal.posicoes(e), todas)
    # por laje: o da borda recortado no pilar, seis inteiros e o serrado; em duas lajes e quatro repetições
    assert [(len(d.apoios), round(d.posicao.largura, 3)) for d in daqui] == [(8, 1.25), (48, 1.25), (8, 0.85)]
    assert all(a == pytest.approx(0.10) for d in daqui for a in d.apoios)
    _borda, inteiro, _serrado = pam._linhas_do_quadro(daqui, Counter(LA2=6))
    peso = f"{(area_da_secao_na_mao() + 0.05 * 0.20) * 7.80 * 25.0 / 9.80665:.2f}".replace(".", ",")
    assert inteiro == ("LA2", "6", "Teste 20", "780", "125", "20", peso, "forte", "10,0", "8,0", "atende")
    textos = _quadro(pam.documentos(e)[0])
    k = textos.index("Peças")
    assert textos[k + 1:k + 4] == ["1", "6", "1"] and textos.count("atende") == 3


def test_lado_serrado():
    """A 90° o eixo y dos painéis aponta para −x: o de 0,85 m fica na esquerda da laje, de x = 0,20 a 1,05, e perde a faixa de cima da seção,
    que é a borda da esquerda na planta. A linha corre por dentro dela, a 1 mm do papel."""
    _p, e, _pav = montar(etapas=False)
    doc, = pam.documentos(e)
    assert doc.nome.endswith("Montagem dos painéis alveolares") and "etapa" not in doc.aplicacao
    xs = {round(q[0], 6) for o in doc.objetos if o.nivel == pd.N_AUXILIAR for q in o.primitiva.pontos}
    dentro = 1.0 * doc.escala / 1000
    assert xs == {round(0.20 + dentro, 6), round(10.20 + dentro, 6)}
    assert any("lado serrado" in t for t in _quadro(doc))
    assert any("a planta se repete em 4" in t for t in _quadro(doc))


def test_sem_painel_cortado_nao_ha_linha_nem_nota():
    p, e, pav = montar(etapas=False)
    cm.Historico(p).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(1.20), 0.05, 90.0, FIXA, tabela=tabela()))     # 8 × 1,20 = 9,60: um recortado em cada borda
    doc, = pam.documentos(e)
    assert doc.aplicacao["paineis"] == ["LA1", "LA2", "LA3"] and not [o for o in doc.objetos if o.nivel == pd.N_AUXILIAR]
    assert not any("lado serrado" in t for t in _quadro(doc))


def test_sem_tabela_sai_nao_verificado_com_o_apoio():
    _p, e, _pav = montar(t=False, etapas=False)
    textos = _quadro(pam.documentos(e)[0])
    assert textos.count("NÃO VERIFICADO") == 3 and textos.count("10,0") == 3
    assert [t for t in textos if t.startswith("ATENÇÃO")] == ["ATENÇÃO, L1, L2: NÃO VERIFICADO, sem a tabela do fabricante (vão × sobrecarga)."]


def test_painel_que_nao_atende():
    """A tabela inventada vai até 6 m, e o vão passa de 7 m."""
    _p, e, _pav = montar(t=tabela(), etapas=False)
    textos = _quadro(pam.documentos(e)[0])
    assert textos.count("NÃO ATENDE") == 3 and "atende" not in textos
    assert any(t.startswith("ATENÇÃO, LA1 na L1") and "NÃO ATENDE, vão de" in t for t in textos)


def test_notas_conforme_a_capa():
    com, sem = (" ".join(_quadro(pam.documentos(montar(t=False, capa=c, etapas=False)[1])[0])) for c in (0.05, 0.0))
    assert "Capa de 5,0 cm" in com and "antes da capa" in com and "escora na concretagem" in com
    assert "Capa" not in sem.replace("capa", "") and "sem a capa" not in sem and "encher as juntas entre os painéis, e não" in sem


def test_titulo_do_pilar_livre_das_linhas():
    from shapely.geometry import LineString, box
    _p, e, _pav = montar(etapas=False)
    doc, = pam.documentos(e)
    mm, pilares = doc.escala / 1000, {q.nome for q in e.pilares}
    linhas = [LineString(o.primitiva.pontos) for o in doc.objetos if o.primitiva is not None and len(o.primitiva.pontos) > 1]
    titulos = [o for o in doc.objetos if o.anotacao is not None and o.nivel == pam.ld.N_ROTULO and o.anotacao.texto in pilares]
    assert len(titulos) == len(pilares)
    assert not [o.anotacao.texto for o in titulos if any(x.intersects(box(*td._caixa(o.anotacao, mm))) for x in linhas)]


def test_textos_fora_da_abertura():
    """A abertura no meio do vão, sobre a junta de dois painéis: a marca de cada um e o nome da laje saem de cima dela."""
    from shapely.geometry import box

    from estructo.modelo.elementos import Abertura
    p, e, pav = montar(etapas=False)
    furo = (4.0, 3.0, 6.0, 5.0)
    cm.Historico(p).executar(cm.criar(e, Abertura("S1", laje_id=pav.lajes[0].id, contorno=[(4.0, 3.0), (6.0, 3.0), (6.0, 5.0), (4.0, 5.0)]), pav.id))
    doc, = pam.documentos(e)
    textos = [o for o in doc.objetos if o.nivel in (pam.N_MARCA, pam.ld.N_NOME)]
    assert len(textos) == 2 * sum(len(x.nervura.paineis) for x in pav.lajes) + 2 * len(pav.lajes)
    mm = doc.escala / 1000
    assert not [o.anotacao.texto for o in textos if box(*td._caixa(o.anotacao, mm)).intersects(box(*furo))]


def test_marca_e_peso_numa_linha_no_painel_estreito():
    """Painel de 40 cm em 1:75 tem 5,3 mm de papel."""
    from estructo.aplicacoes import sapata_desenho as sd
    _p, e, pav = montar()
    laje, posicao = pav.lajes[0], pal.posicoes(e)[0]
    q = type(laje.nervura.paineis[0])([(0, 0), (0.4, 0), (0.4, 7.8), (0, 7.8)], [], 0.0, 0.4)
    f = sd._Folha(75)
    assert pam._painel(f, laje, q, posicao)
    texto, = (o.anotacao for o in f.objetos if o.nivel == pam.N_MARCA)
    assert texto.texto.startswith(posicao.nome) and texto.texto.endswith(" tf") and texto.angulo == pytest.approx(math.pi / 2)


def test_laje_sem_paineis_numa_repeticao():
    from estructo.modelo import pavimento_tipo as pt
    _p, e, pav = montar()
    pav.lajes[1].excecoes = {pt.chave(pav.id, 3): {"tipo": "Maciça", "nervura": None}}
    achadas: dict[str, list] = {}
    for d in pam.documentos(e):
        achadas.setdefault(d.aplicacao["etapa"], []).append(d.aplicacao["repeticoes"])
    assert {k: sorted(v) for k, v in achadas.items()} == {"Etapa 1": [[1, 2]], "Etapa 2": [[1, 2], [3, 4]], "Depois da Etapa 2": [[4]]}


@pytest.mark.parametrize("muda", ["lado", "capa"])
@pytest.mark.parametrize("etapas", [False, True])
def test_repeticao_com_painel_em_outro_lugar_ou_outra_capa(muda, etapas):
    """Com pilares que não recortam os painéis, trocar o lado do serrado na 2ª repetição dá as mesmas marcas e quantidades; a capa também não muda a marca."""
    from copy import deepcopy
    from dataclasses import replace

    from estructo.modelo import pavimento_tipo as pt
    p, e, pav = montar(etapas=etapas)
    for q in e.pilares:
        for lance in q.lances:
            lance.b = lance.h = 0.20
    laje = pav.lajes[0]

    def distribuir(crit, capa=0.05):
        cm.Historico(p).executar(al.distribuir_nas_lajes(e, [laje.id], secao(LARGO), capa, 90.0, crit, tabela=pav.lajes[1].nervura.tabela))
        atual = next(x for x in pav.lajes if x.id == laje.id)
        return deepcopy(atual.nervura), atual.espessura
    outra, h = distribuir(replace(FIXA, lado=al.INICIO)) if muda == "lado" else distribuir(FIXA, 0.10)
    distribuir(FIXA)
    laje = next(x for x in pav.lajes if x.id == laje.id)
    laje.excecoes = {pt.chave(pav.id, 2): {"nervura": outra, "espessura": h}}
    docs = [d for d in pam.documentos(e) if laje.id in d.aplicacao["lajes"]]
    titulos = [d.nome.split("alveolares")[1] for d in docs]
    assert titulos == ([", Etapa 1 (repetição 1)", ", Etapa 1 (repetição 2)", ", Etapa 2 (repetições 3 e 4)"] if etapas else [" (repetições 1, 3 e 4)", " (repetição 2)"])
    primeira, segunda = docs[:2]
    if muda == "capa":
        assert any("Capa de 5,0 cm" in t for t in _quadro(primeira)) and any(t.startswith("Capa de 10,0 ") for t in _quadro(segunda)) and "h=30" in _textos(segunda)
        return

    def serrado(doc) -> float:
        return min(q[0] for o in doc.objetos if o.nivel == pd.N_AUXILIAR for q in o.primitiva.pontos if q[0] < 10.0)
    dentro = primeira.escala / 1000                             # o serrado vai da borda da esquerda (0,20) para a da direita (9,80)
    assert serrado(primeira) == pytest.approx(0.20 + dentro) and serrado(segunda) == pytest.approx(9.80 - dentro)


def test_no_gerar_detalhamento_e_ao_trocar_as_etapas():
    """A planta sai com as fôrmas das peças; a do pavimento inteiro sai do projeto quando as das etapas entram."""
    from types import SimpleNamespace

    from estructo.aplicacoes import detalhar as dt
    from estructo.modelo import invalidacao as iv
    p, e, pav = montar()
    guardadas, e.pre_moldado.etapas = e.pre_moldado.etapas, []
    docs, _avisos = dt.gerar(p, e, ("pecas",))
    velha, = (d for d in docs if d.aplicacao.get("tipo") == pam.APLICACAO)
    e.pre_moldado.etapas = guardadas
    e.documentos[:] = [velha]
    novas = pam.documentos(e)
    r = dt.detalhar(p, e, ("pecas",), docs=novas, avisos=[])
    assert len(r.diferenca.criados) == 4 and [x.id for x in r.diferenca.apagados] == [velha.id]
    for laje, quais in zip(pav.lajes, ([True] * 4, [False, True, False, True]), strict=True):
        assert [iv._detalha(d, SimpleNamespace(id=laje.id, tipo="Laje", pavimento_id=pav.id), laje.nome) for d in novas] == quais
