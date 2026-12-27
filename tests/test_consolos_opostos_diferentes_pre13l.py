"""PRE.13l (D-3704): consolos opostos de medidas diferentes, cada um com o seu tirante, como a referência os desenha.

Oráculo: nas pranchas de uma obra processada na referência há pilares com consolos de alturas diferentes nas duas faces, e cada consolo tem o detalhe
dele, com o tirante dobrado na face de trás; o tirante reto só aparece nos pares iguais. O que cabe na largura é contado à mão no próprio teste."""
import itertools
import math
from dataclasses import replace
from types import SimpleNamespace

import pytest

from estructo.aplicacoes import consolos_do_modelo as cm
from estructo.colisao import colocacao as co
from estructo.colisao import consolo_no_pilar as cnp
from estructo.colisao import propostas as pr
from estructo.concreto import consolo as cc
from estructo.concreto import pino_consolo as pn
from estructo.modelo import pecas_pre_moldadas as pc
from tests.test_consolo_global_p12e1c2 import pre_moldado_continuo

DOIS_VAOS = ((0, 0), (1, 180), (1, 0), (2, 180))


def _outra_familia(monkeypatch, cargas, **medidas):
    """O pilar do meio com a família do C3 mudada nas `medidas`; `cargas`: kN de cálculo de C1 a C4."""
    fila = itertools.cycle(cargas)
    monkeypatch.setattr(cm, "reacao_na_barra_rigida", lambda *_: next(fila))
    p, e = pre_moldado_continuo((0.0, 8.0, 16.0), 16.0, DOIS_VAOS)
    e.familias_consolo[0].b = medidas.pop("largura", 0.4)
    e.familias_consolo.append(replace(e.familias_consolo[0], id="outra", nome="CS2", **medidas))
    e.pavimentos[1].consolos[2].familia_id = "outra"
    return p, e


@pytest.mark.parametrize("medidas", ({"h_ponta": 0.26}, {"comprimento": 0.45}, {"b": 0.30}))
def test_cada_um_com_o_seu_detalhe(monkeypatch, medidas):
    p, e = _outra_familia(monkeypatch, (100.0, 100.0, 60.0, 60.0), **medidas)
    docs, avisos = cm.documentos(p, e, {})
    assert "C3" in {d.nome for d in docs} and not [a for a in avisos if "lado a lado" in a]
    _c1, c2, c3, _c4 = cm.calcular(*_outra_familia(monkeypatch, (100.0, 100.0, 60.0, 60.0), **medidas))
    assert c2.par is c3.par is None and not c2.dados.oposto and not c3.dados.oposto
    assert (c2.dados.fg, c3.dados.fg) == pytest.approx((100 / 1.4, 60 / 1.4))           # cada um com a carga dele


def test_o_que_cabe_ao_lado_do_pino():
    """ø12,5 com as nervuras e 1 mm: 15,375 mm; pino ø20: 24 mm. De cada lado do pino, em 111,4 mm de largura: (111,4 − 24 + 1)/2 = 44,2 mm, duas
    barras (30,75) e não três (46,1): cabem 4 barras, e não 5. Sem o pino, 7 (107,6) e não 8 (123,0) em 112,4 mm."""
    assert cm._cabem(0.1114, (2, 12.5), (2, 12.5), 20.0) and not cm._cabem(0.1114, (2, 12.5), (3, 12.5), 20.0)
    assert cm._cabem(0.1114, (3, 12.5), (4, 12.5), 0.0) and not cm._cabem(0.1114, (4, 12.5), (4, 12.5), 0.0)


def test_aviso_quando_os_dois_tirantes_nao_cabem(monkeypatch):
    p, e = _outra_familia(monkeypatch, (150.0, 150.0, 150.0, 150.0), largura=0.20, h_ponta=0.26)
    e.familias_consolo[1].b = 0.20
    docs, avisos = cm.documentos(p, e, {})
    assert len([a for a in avisos if "os tirantes de C2 e C3, em faces opostas do pilar, não cabem lado a lado" in a]) == 1
    for c in e.pavimentos[1].consolos[1:2]:                 # 1,5 m mais baixo, a dobra do de cima não chega nele
        c.rebaixo += 1.5
    itens = [x for x in cm.calcular(p, e, {}) if x.resultado]
    assert not [a for x in itens for a in x.resultado.avisos if "lado a lado" in a]


def _no(consolos, b=0.40, h=0.40):
    """Um pilar de 8 m, sem barra no meio das faces dos consolos (graus, largura, comprimento, altura, topo em m, kN)."""
    lista, armados = [], {}
    for k, (graus, larg, comp, alt, topo, fg) in enumerate(consolos):
        lista.append((topo, math.radians(graus), 0.0, larg, comp, alt, 0.0))
        xp = comp / 2 + 0.01
        r = cc.calcular(cc.DadosConsolo(f"C{k + 1}", larg, comp, alt, 0.0, xp, b, 0.025, 40.0, fg, 0.0, 0.0, 0.0, almofada=None, cobrimento_no_estribo=True,
                                        pino=pn.DadosPino(20.0, xp, 0.35, 0.01, (comp - 0.05, larg - 0.05), 40.0)))
        armados[f"id{k}"] = (f"C{k + 1}", r)
    n = len(lista)
    peca = pc.Peca(pc.PILAR, "x", "pav", "P1", (pc.TrechoPeca(0.0, 8.0, 0.0, b, 0.0, h, b * h, ((0, 0), (b, 0), (b, h), (0, h))),),
                   consolos=tuple(lista), nomes_consolos=("CS",) * n, pinos=(None,) * n, ids_consolos=tuple(armados))
    d = {"nome": "P1", "b": b, "h": h, "comprimento": 8.0, "cobrimento": 0.025, "arranjo": [3, 2], "bitola": 16.0, "estribo_mm": 6.3, "aco_estribo": "50A",
         "barras": [[1, 0.025, 795]], "faixas": [[0.025, 3.0, 20, None], [3.0, 5.0, 26, None], [5.0, 7.975, 21, None]], "marca_estribo": 2,
         "grampos": [[3, 35.0, 67]], "em_toda_barra": True, "bainhas": [], "consolos": {"x": cnp.dados(peca, armados)}}
    c = co.do_documento(SimpleNamespace(nome="P1", objetos=[], aplicacao={"tipo": "pilar_lance", "modelo_3d": d}))
    itens = pr.SessaoColisao(list(c.barras), list(c.hospedeiros), tuple(c.contatos)).itens
    ocorrencias = [i[0] if isinstance(i, tuple) else i.ocorrencia for i in itens]
    return [tuple(sorted(q.partition("#")[0] for q in o.ids)) for o in ocorrencias if getattr(o, "severidade", "grave") == "grave"]


@pytest.mark.parametrize("consolos", (
    ((0, 0.20, 0.25, 0.34, 4.0, 60.0), (180, 0.20, 0.25, 0.40, 4.0, 60.0)),
    ((0, 0.20, 0.25, 0.34, 3.94, 60.0), (180, 0.20, 0.25, 0.40, 4.0, 60.0)),          # a base na mesma altura, como na obra
    ((0, 0.20, 0.25, 0.34, 4.0, 60.0), (180, 0.20, 0.35, 0.34, 4.0, 40.0)),
    ((0, 0.20, 0.25, 0.34, 4.0, 60.0), (180, 0.40, 0.25, 0.34, 4.0, 60.0))))
def test_tirantes_lado_a_lado_sem_colisao(consolos):
    """Também o laço de cada um, que vai até a face de trás, passa entre as barras construtivas do outro."""
    assert not _no(consolos)


def test_sem_lugar_so_a_barra_que_sobra_colide():
    """2 + 3 ø12,5 e o pino em 20 cm: quatro barras acham lugar, e a quinta fica no detalhe com o aviso (antes, eram seis choques)."""
    assert _no(((0, 0.20, 0.25, 0.34, 4.0, 80.0), (180, 0.20, 0.25, 0.40, 4.0, 120.0))) == [("C1 N1", "C2 N1")]
