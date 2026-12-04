"""Janela de andamento com barra de progresso no que demora (pedido do Eng. Rodrigo, 04/12/2026: «tudo que precisar
ter algum tipo de carregamento antes de apresentar o resultado deve ter uma tela de carregamento com o progresso»).

Contas à mão:
- Gerar detalhamento de fôrmas em 2 pavimentos: 2 passos; os avisos chegam antes de cada passo com feitos 0 e 1 e
  total 2.
- Emitir 2 folhas: avisos (0, 2) e (1, 2).
- A janela com 2 passos ou mais abre no primeiro aviso; com 1 passo só, depois do atraso.
"""
from __future__ import annotations

from PySide6.QtWidgets import QApplication, QProgressDialog

from estructo.desenho import gerar_folhas as gf
from estructo_ui.janelas import andamento_passos as ap
from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo


def test_gerar_avisa_antes_de_cada_passo():
    projeto, ed, _pav, _hist = _edificio()
    pavs = sorted(ed.pavimentos, key=lambda p: -p.cota)[:2]
    avisos = []
    gf.gerar(ed, {gf.FORMAS}, [p.id for p in pavs], projeto.criterios_pranchas,
             planta=lambda pid, escala=None: (_retangulo(10000, 6000), 50),
             corte=lambda pid: _retangulo(30000, 40000, "CORTE"), aviso=lambda *a: avisos.append(a))
    assert [(f, t) for f, t, _ in avisos] == [(0, 2), (1, 2)]
    assert [x[2] for x in avisos] == [f"Planta de fôrmas e corte — {p.nome}" for p in pavs]


def test_janela_abre_no_primeiro_aviso_com_varios_passos(qapp):
    with ap.andamento(None, "Teste", total=3) as a:
        a.avisar(0, 3, "Passo 1")
        j = a.janela
        assert isinstance(j, QProgressDialog) and j.isVisible()
        assert (j.maximum(), j.value(), j.labelText()) == (3, 0, "Passo 1")
        a.avisar(2, 3, "Passo 3")
        assert (j.value(), j.labelText()) == (2, "Passo 3")
    QApplication.processEvents()
    assert a.janela is None


def test_um_passo_so_espera_o_atraso(qapp):
    agora = [0.0]
    a = ap.Andamento(None, "Teste", relogio=lambda: agora[0])
    a.avisar(texto="rápido")
    assert a.janela is None                     # antes do atraso nada aparece (não pisca)
    agora[0] = 0.5
    a.avisar(texto="demorou")
    assert a.janela is not None and a.janela.labelText() == "demorou"
    a.fechar()


def test_emitir_avisa_por_folha(tmp_path):
    from estructo.desenho import emitir as emt
    from estructo.modelo import emissao as em
    projeto, ed, pav, _hist = _edificio()
    f1 = em.Folha("A", "Formas", "A1", pav.id)
    f2 = em.Folha("B", "Formas", "A1", pav.id)
    ed.folhas = [f1, f2]
    avisos = []
    emt.emitir(projeto, ed, [f1.id, f2.id], str(tmp_path), "04/12/2026", ("dxf",), True, projeto.criterios_pranchas,
               lambda pav_id, caminho: 50, aviso=lambda *a: avisos.append(a))
    assert [(f, t) for f, t, _ in avisos] == [(0, 2), (1, 2)]
    assert avisos[1][2] == "Folha 2 de 2: B"
