"""FR.4b (procedimento França 9504, D-1165): FR-LAJ-11, taxa do negativo que atravessa a viga entre duas lajes de
níveis diferentes. ρ = As/(b·d), com d = h − c − φ/2 da laje mais fina (NBR 6118:2023, 17.2.4.1); até 1,0 % OK, até
1,2 % consultar o responsável, acima rever o trecho.

Caso: edifício-exemplo com as plantas de lajes geradas; no Térreo as lajes maciças têm h = 10 cm e c = 2,5 cm (CAA do
exemplo). A L1 é rebaixada 10 cm depois de gerar as plantas: as vigas de desnível são a V2 (com a L2) e a V5 (com a
L3).

Oráculos à mão (b = 1 m):
- φ12,5 c/7: As = π·1,25²/4 / 0,07 = 1,2272 / 0,07 = 17,531 cm²/m; d = 10 − 2,5 − 0,625 = 6,875 cm;
  ρ = 17,531 / (100 · 6,875) = 2,550 % → rever;
- φ8 c/7: As = π·0,8²/4 / 0,07 = 0,50265 / 0,07 = 7,1808 cm²/m; d = 10 − 2,5 − 0,4 = 7,1 cm;
  ρ = 7,1808 / 710 = 1,0114 % → consultar;
- φ8 c/7 com h = 12 cm na L1 e na L2: d = 9,1 cm, ρ = 7,1808 / 910 = 0,789 % → OK.
"""
from __future__ import annotations

import copy

import pytest

from estructo import conferencia as cf
from estructo.conferencia import lajes as cl
from estructo.lajes import painel as pn
from estructo.modelo import Criterio, arquivo

# D-2239: oráculos com a ponta plastificada de 0,01 cm (leitura da D-377)
pytestmark = pytest.mark.usefixtures("plastificado_antes_d2239")


@pytest.fixture(scope="module")
def _com_plantas():
    from estructo.aplicacoes import laje_desenho as ld
    p = arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)
    docs, _ = ld.documentos(p, p.edificios[0])
    p.edificios[0].documentos += docs
    return p


@pytest.fixture
def projeto(_com_plantas):
    return copy.deepcopy(_com_plantas)


def _ter(p):
    e = p.edificios[0]
    return e, next(x for x in e.pavimentos if x.nome == "Térreo")


def _laje(pav, nome):
    return next(la for la in pav.lajes if la.nome == nome)


def _item(p):
    return next(it for it in cl.conferir(p, p.edificios[0]) if it.codigo == "FR-LAJ-11")


def _so_um_negativo_na_v2(p, bitola, espacamento):
    """Na planta negativa do Térreo, as barras que atravessam a V2 entre L1 e L2 viram uma só, com a bitola e o
    espaçamento dados (as que atravessam a V5 saem, para o caso ter um negativo só)."""
    e, ter = _ter(p)
    doc = cl.plantas_de_lajes(e)[ter.id][cl.SUPERIOR]
    l1 = _laje(ter, "L1")
    pl = pn.painel(e, ter, l1, lambda _v: 0.0)
    a, b = pl.x0, pl.x1
    cruzam = [o for o in doc.objetos if getattr(o, "ferro", None) is not None
              and (cl._cruza(o.ferro, "y", pl.y1, a, b) or cl._cruza(o.ferro, "x", pl.x1, pl.y0, pl.y1))]
    modelo = next(o for o in cruzam if cl._cruza(o.ferro, "y", pl.y1, a, b))
    doc.objetos = [o for o in doc.objetos if all(o is not c for c in cruzam)]
    novo = copy.deepcopy(modelo)
    novo.ferro.bitola = bitola
    novo.ferro.faixa = [novo.ferro.faixa[0], novo.ferro.faixa[1], espacamento, *novo.ferro.faixa[3:]]
    doc.objetos.append(novo)


def test_formula_a_mao():
    from estructo.desenho.ferro_desenho import Ferro
    f = Ferro(pontos=[(0, 0), (1, 0)], bitola=12.5, faixa=[(0, 0), (0, 1), 0.07])
    assert cl.taxa_do_negativo(f, 0.10, 0.025) == pytest.approx(0.02550, abs=5e-6)
    f.bitola = 8.0
    assert cl.taxa_do_negativo(f, 0.10, 0.025) == pytest.approx(0.010114, abs=5e-6)
    assert cl.taxa_do_negativo(Ferro(pontos=[(0, 0), (1, 0)]), 0.10, 0.025) is None      # sem faixa


def test_sem_desnivel_nao_ha_viga_de_desnivel(projeto):
    it = _item(projeto)
    assert it.situacao == cf.OK and it.observacao == "nenhuma viga entre lajes maciças de níveis diferentes"


def test_exemplo_com_l1_rebaixada_fica_ok(projeto):
    _e, ter = _ter(projeto)
    _laje(ter, "L1").rebaixo = 0.10
    it = _item(projeto)
    assert it.situacao == cf.OK and it.observacao.startswith("2 vigas de desnível")


def test_taxa_acima_de_1_2_rever(projeto):
    _e, ter = _ter(projeto)
    _laje(ter, "L1").rebaixo = 0.10
    _so_um_negativo_na_v2(projeto, 12.5, 0.07)
    it = _item(projeto)
    assert it.situacao == cf.ALERTA
    (o,) = it.ocorrencias
    assert o.elemento == "L1 (Térreo)"
    assert o.mensagem == "negativo sobre a V2 (desnível de 10 cm com L2) com taxa 2,55 %: rever o trecho"


def test_taxa_entre_1_0_e_1_2_consultar(projeto):
    _e, ter = _ter(projeto)
    _laje(ter, "L1").rebaixo = 0.10
    _so_um_negativo_na_v2(projeto, 8.0, 0.07)
    (o,) = _item(projeto).ocorrencias
    assert o.mensagem.endswith("taxa 1,01 %: consultar o responsável")


def test_d_da_laje_mais_fina_e_limite_do_criterio(projeto):
    e, ter = _ter(projeto)
    l1, l2 = _laje(ter, "L1"), _laje(ter, "L2")
    l1.rebaixo = 0.10
    l1.espessura = l2.espessura = 0.12
    _so_um_negativo_na_v2(projeto, 8.0, 0.07)
    assert _item(projeto).situacao == cf.OK                   # ρ = 0,789 %
    l2.espessura = 0.10                                        # a mais fina manda: ρ = 1,011 %
    assert _item(projeto).situacao == cf.ALERTA
    projeto.criterios.append(Criterio("lajes_desnivel_taxa_consultar", 1.1, "edifício", e.id))
    assert _item(projeto).situacao == cf.OK


def test_barra_sem_faixa_nao_passa_calada(projeto):
    """Revisor (RV FR.4b): barra que cruza a viga de desnível sem faixa (sem espaçamento) não dá taxa: vira ocorrência
    «conferir à mão», nunca OK."""
    _e, ter = _ter(projeto)
    _laje(ter, "L1").rebaixo = 0.10
    _so_um_negativo_na_v2(projeto, 16.0, 0.07)
    e, ter = _ter(projeto)
    doc = cl.plantas_de_lajes(e)[ter.id][cl.SUPERIOR]
    doc.objetos[-1].ferro.faixa = None
    doc.objetos[-1].ferro.quantidade = 60
    it = _item(projeto)
    assert it.situacao == cf.ALERTA
    (o,) = it.ocorrencias
    assert o.mensagem.endswith("com barra sem faixa de distribuição: taxa não determinada, conferir à mão")


def test_grupos_multiplicam_a_area(projeto):
    from estructo.desenho.ferro_desenho import Ferro
    f = Ferro(pontos=[(0, 0), (1, 0)], bitola=8.0, faixa=[(0, 0), (0, 1), 0.07], grupos=2)
    assert cl.taxa_do_negativo(f, 0.10, 0.025) == pytest.approx(2 * 0.010114, abs=1e-5)


def test_laje_fora_do_painel_fica_registrada(projeto, monkeypatch):
    """Revisor (RV FR.4b): laje fora do painel retangular (ErroPainel) com desnível não some calada."""
    _e, ter = _ter(projeto)
    l1 = _laje(ter, "L1")
    l1.rebaixo = 0.10
    original = pn.painel

    def falso(ed, pav, laje, *a, **k):
        if laje.id == l1.id:
            raise pn.ErroPainel("contorno não retangular")
        return original(ed, pav, laje, *a, **k)
    monkeypatch.setattr(pn, "painel", falso)
    it = _item(projeto)
    assert it.situacao == cf.OK        # V2 e V5 conferidas pelo lado da L2 e da L3
    assert it.observacao.endswith("; 1 laje com desnível fora do painel retangular (conferir pelo lado dela à mão)")
    monkeypatch.setattr(pn, "painel", lambda *a, **k: (_ for _ in ()).throw(pn.ErroPainel("x")))
    it = _item(projeto)
    assert it.situacao == cf.NAO_VERIFICAVEL
    assert it.observacao == "1 laje com desnível fora do painel retangular (não retangular ou viga inclinada)"
