"""FR.1b (05/12/2026): conferência automática das lajes pelo checklist de desenho de referência (procedimento França
9501, D-1060). Só leitura do modelo e das plantas de armadura; o oráculo é a geometria da fôrma do edifício-exemplo.

Edifício-exemplo com as plantas de lajes geradas por `laje_desenho.documentos` (Térreo, Tipo, Cobertura e
Reservatório). No Tipo, L2 (Md não cabe em h = 12 cm), L5 e L7 ficam fora das plantas; o resto é maciça (e uma
nervurada no Tipo). L6 (com furo) entra nas plantas desde a L.7c4 (furo na maciça, D-508).
"""
from __future__ import annotations

import copy
from itertools import pairwise

import pytest

from estructo import conferencia as cf
from estructo.conferencia import lajes as cl
from estructo.modelo import arquivo

# D-2239: oráculos com a ponta plastificada de 0,01 cm (leitura da D-377)
pytestmark = pytest.mark.usefixtures("lajes_materiais_classe_antes_d2430", "fundacoes_materiais_classe_antes_d2430", "celulas_antes_d2414_modulo", "plastificado_antes_d2239")  # D-2414: sem as células


@pytest.fixture(scope="module")
def _com_plantas(padroes_antes_da_d2240_modulo):   # D-2240: com a faixa da malha do TQS, a L6 do Tipo (furo)
    # fica sem detalhe (Md junto do furo 43 kN·m/m em h = 12 cm); os oráculos são da faixa antiga
    from estructo.aplicacoes import laje_desenho as ld
    p = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    docs, _ = ld.documentos(p, p.edificios[0])
    p.edificios[0].documentos += docs
    return p


@pytest.fixture
def projeto(_com_plantas):
    return copy.deepcopy(_com_plantas)


def _itens(projeto):
    return {it.codigo: it for it in cl.conferir(projeto, projeto.edificios[0])}


def _pav(e, nome):
    return next(p for p in e.pavimentos if p.nome == nome)


def _planta(e, pav, face):
    return cl.plantas_de_lajes(e)[pav.id][face]


def test_sem_plantas_nada_e_verificavel():
    p = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    itens = _itens(p)
    assert list(itens) == [f"FR-LAJ-{k:02d}" for k in range(1, 18)]     # FR-LAJ-11: FR.4b; 12 a 17: FR.5a
    assert all(it.situacao == cf.NAO_VERIFICAVEL for it in itens.values())


def test_exemplo(projeto):
    itens = _itens(projeto)
    oc = itens["FR-LAJ-01"].ocorrencias
    assert sorted(o.elemento for o in oc) == ["L2 (Tipo)", "L5 (Tipo)", "L7 (Tipo)"]   # L6: furo armado (L.7c4)
    assert all(o.mensagem == "laje sem armadura positiva e negativa na planta do pavimento" for o in oc)
    for c in ("FR-LAJ-02", "FR-LAJ-03", "FR-LAJ-04"):
        assert itens[c].situacao == cf.OK, (c, itens[c].ocorrencias)
    assert itens["FR-LAJ-04"].observacao.endswith("continuidades com negativo")
    for k in range(5, 11):                 # FR-LAJ-09 (FR.5a): sem casa de máquinas no exemplo, segue à mão
        assert itens[f"FR-LAJ-{k:02d}"].situacao == cf.NAO_VERIFICAVEL


def test_positivo_numa_direcao_so(projeto):
    """Tirando da planta positiva do Térreo as barras em y (trecho reto mais longo vertical) que ficam dentro da L1,
    a L1 fica sem positivo em y."""
    e = projeto.edificios[0]
    ter = _pav(e, "Térreo")
    doc = _planta(e, ter, cl.INFERIOR)
    l1 = next(la for la in ter.lajes if la.nome == "L1")
    r = cl._lajes_do_doc(doc)[l1.id]
    doc.objetos = [o for o in doc.objetos if not (o.ferro is not None and cl._direcao(o.ferro) == "y"
                                                  and cl._dentro(o.ferro, r))]
    oc = _itens(projeto)["FR-LAJ-02"].ocorrencias
    assert [(o.elemento, o.mensagem) for o in oc] == [("L1 (Térreo)", "positivo sem barras na direção y")]


def test_barra_acima_de_12_m(projeto):
    e = projeto.edificios[0]
    doc = _planta(e, _pav(e, "Cobertura"), cl.SUPERIOR)
    f = next(o.ferro for o in doc.objetos if o.ferro is not None)
    f.comprimento_cm = 1250
    oc = _itens(projeto)["FR-LAJ-03"].ocorrencias
    assert len(oc) == 1 and oc[0].mensagem == "barra de 1250 cm, acima de 1200 cm: prever a emenda"


def test_continuidade_sem_negativo(projeto):
    """Na planta negativa do Térreo, sem nenhuma barra que atravesse a viga comum da L1 com a vizinha do lado x1,
    o par aparece; as outras continuidades continuam com negativo."""
    from estructo.lajes import painel as pn
    e = projeto.edificios[0]
    ter = _pav(e, "Térreo")
    l1 = next(la for la in ter.lajes if la.nome == "L1")
    p = pn.painel(e, ter, l1, lambda _v: 0.0)
    lado, ap = next((ld, a) for ld, a in p.apoios.items() if a.vizinha_id and ld in ("x0", "x1"))
    x = getattr(p, lado)
    doc = _planta(e, ter, cl.SUPERIOR)

    def atravessa(f):                    # conta à mão: um trecho do eixo com uma ponta de cada lado de x
        pts = f.pontos
        return any((a[0] - x) * (b[0] - x) < 0 for a, b in pairwise(pts))
    doc.objetos = [o for o in doc.objetos if not (o.ferro is not None and atravessa(o.ferro))]
    oc = _itens(projeto)["FR-LAJ-04"].ocorrencias
    assert any(o.mensagem == f"sem negativo sobre a {ap.viga} (continuidade com {ap.vizinha})" for o in oc)
    assert all("Térreo" in o.elemento for o in oc)


def test_pavimento_importado_do_tqs_fica_de_fora(projeto):
    e = projeto.edificios[0]
    _pav(e, "Tipo").armadura_lajes_tqs = {"inferior": {}}
    assert not _itens(projeto)["FR-LAJ-01"].ocorrencias


def test_conferencia_do_edificio_junta_pilares_e_lajes(projeto):
    codigos = [it.codigo for it in cf.conferir(projeto, projeto.edificios[0])]
    assert codigos[:10] == [f"FR-PIL-{k:02d}" for k in range(1, 11)]
    assert codigos[10:20] == [f"FR-LAJ-{k:02d}" for k in range(1, 11)]
