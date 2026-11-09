"""J.3c (pedido do Eng. Rodrigo, 09/11/2026 22h21/22h22): apagar uma viga do contorno deixa a laje só com o título
(vermelho), sem geometria na planta nem no 3D; uma viga ou um fechamento de bordo que feche o painel a traz de volta.

Exemplo (tools/exemplo_3d, pavimento Tipo): vigas V1 (y = 0), V2 (y = 5), V3 (y = 10,5), V4 (x = 0), V5 (x = 4,5),
V6 (x = 9,5), V7 (x = 14). Lajes L1 [0; 4,5]×[0; 5], L6 [4,5; 9,5]×[0; 5], L4 [9,5; 14]×[0; 5] encostam em V1.
Oráculos à mão: centroide de L1 = (2,25; 2,5); área de L1 = 4,5 × 5 = 22,5 m²."""
from __future__ import annotations

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import solidos_da_laje
from estructo.modelo import AVISO, ERRO, FechamentoBordo, Obra, Projeto, Viga, validar
from estructo.modelo import comandos as cm
from estructo.modelo.contorno_lajes import ajustar_lajes, contorno_coberto
from tests.test_vista_planta import _pav
from tools.exemplo_3d import edificio_exemplo


def _modelo():
    ed = edificio_exemplo()
    projeto = Projeto(obra=Obra("X", autores=["A"]), edificios=[ed])
    return projeto, ed, _pav(ed, "Tipo"), cm.Historico(projeto)


def _laje(tipo, nome):
    return next(lj for lj in tipo.lajes if lj.nome == nome)


def _viga(tipo, nome):
    return next(v for v in tipo.vigas if v.nome == nome)


def test_lado_coberto_por_trechos_e_falha_com_lacuna():
    quadrado = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
    eixos = [[(0.0, 0.0), (2.0, 0.0)], [(2.0, 0.0), (5.0, 0.0)], [(4.0, -1.0), (4.0, 3.0)],
             [(4.0, 3.0), (0.0, 3.0), (0.0, 0.0)]]
    assert contorno_coberto(quadrado, eixos)
    eixos[0] = [(0.0, 0.0), (1.9, 0.0)]                  # lacuna de 1,9 a 2,0 no lado de baixo
    assert not contorno_coberto(quadrado, eixos)


def test_apagar_viga_do_contorno_deixa_so_o_titulo():
    projeto, ed, tipo, hist = _modelo()
    v1 = _viga(tipo, "V1")
    hist.executar(ajustar_lajes(ed, cm.apagar(ed, [v1.id], propagar=True)))
    for nome in ("L1", "L6", "L4"):
        assert _laje(tipo, nome).sem_contorno
        assert solidos_da_laje(ed, _laje(tipo, nome), tipo.id) == []        # some do 3D
    assert _laje(tipo, "L1").ponto_titulo == pytest.approx((2.25, 2.5))
    for nome in ("L2", "L3", "L5", "L7"):
        assert not _laje(tipo, nome).sem_contorno
    avisos = [p for p in validar(projeto) if p.severidade == AVISO and "sem contorno fechado" in p.mensagem]
    assert len(avisos) == 3
    assert not [p for p in validar(projeto) if p.severidade == ERRO]
    hist.desfazer()                                       # um Ctrl+Z traz a viga e as três lajes
    assert not _laje(tipo, "L1").sem_contorno and len(tipo.vigas) == 8


def test_fechamento_de_bordo_fecha_o_painel_de_novo():
    projeto, ed, tipo, hist = _modelo()
    hist.executar(ajustar_lajes(ed, cm.apagar(ed, [_viga(tipo, "V1").id], propagar=True)))
    bordo = FechamentoBordo(nome="B1", pontos=[(0.0, 0.0), (14.0, 0.0)])
    hist.executar(ajustar_lajes(ed, cm.criar(ed, bordo, tipo.id)))
    l1 = _laje(tipo, "L1")
    assert not l1.sem_contorno and l1.ponto_titulo is None
    assert abs(pg.area_assinada(l1.contorno)) == pytest.approx(22.5)
    assert bordo.id in l1.vigas_contorno
    assert all(not _laje(tipo, n).sem_contorno for n in ("L6", "L4"))


def test_viga_do_meio_apagada_junta_dois_titulos_e_nao_fecha():
    projeto, ed, tipo, hist = _modelo()
    v2 = _viga(tipo, "V2")
    hist.executar(ajustar_lajes(ed, cm.apagar(ed, [v2.id], propagar=True)))
    abertas = {lj.nome for lj in tipo.lajes if lj.sem_contorno}
    assert abertas == {"L1", "L2", "L3", "L4", "L5", "L6"}      # o painel junto tem dois títulos: fica aberto
    nova = Viga(nome="V9", pontos=[(0.0, 5.0), (14.0, 5.0)], b=0.15)
    hist.executar(ajustar_lajes(ed, cm.criar(ed, nova, tipo.id)))
    assert not any(lj.sem_contorno for lj in tipo.lajes)
    assert abs(pg.area_assinada(_laje(tipo, "L2").contorno)) == pytest.approx(4.5 * 5.5)


def test_laje_sem_contorno_salva_e_aberta(tmp_path):
    from estructo.modelo import arquivo
    projeto, ed, tipo, hist = _modelo()
    hist.executar(ajustar_lajes(ed, cm.apagar(ed, [_viga(tipo, "V1").id], propagar=True)))
    caminho = arquivo.salvar(projeto, tmp_path / "p.estr")
    l1 = next(lj for lj in _pav(arquivo.abrir(caminho).edificios[0], "Tipo").lajes if lj.nome == "L1")
    assert l1.sem_contorno and l1.ponto_titulo == pytest.approx((2.25, 2.5))


def test_planta_mostra_so_o_titulo_vermelho_e_o_bordo_fecha(qtbot):
    from PySide6.QtGui import QColor
    from estructo_ui.tema import CORES
    from tests.test_cortes_edicao import _janela, _pixel
    janela, planta, ed, tipo = _janela(qtbot)
    janela._selecionar_do_3d(frozenset({_viga(tipo, "V1").id}))
    assert janela.apagar_selecao()
    l1 = _laje(tipo, "L1")
    assert l1.sem_contorno
    (f,) = [f for f in planta.figuras if f.elemento_id == l1.id]
    assert f.sem_contorno and f.contornos == () and f.posicao_rotulo == pytest.approx((2.25, 2.5))
    titulo = planta.rotulos[l1.id]
    assert titulo.brush().color() == QColor(CORES.vermelho)
    assert not any(c for c in planta.vazios if pg.ponto_no_poligono((2.25, 2.5), c) != pg.FORA)   # sem X
    assert planta.elemento_em(_pixel(planta, *titulo.sceneBoundingRect().center().toTuple())) == l1.id
    # fechamento de bordo no lugar da viga: a laje volta com o contorno
    assert janela.iniciar_bordo()
    planta.ponto_escolhido((0.0, 0.0))
    planta.ponto_escolhido((14.0, 0.0))
    assert planta.concluir_viga()
    assert not _laje(tipo, "L1").sem_contorno
    janela.pilha_desfazer.undo()                          # Ctrl+Z tira o bordo e a laje volta a ficar aberta
    assert _laje(tipo, "L1").sem_contorno
    if janela.vista_principal.vista3d is not None:
        janela.vista_principal.vista3d.fechar()


def test_mover_viga_com_painel_fechado_ajusta_as_lajes():
    """Revisor M1: V5 de x = 4,5 para 4,6; os painéis seguem fechados: L1 fica [0; 4,6]×[0; 5] (23,0 m² à mão) e L6
    [4,6; 9,5]×[0; 5] (24,5 m²); nenhuma fica sem contorno."""
    projeto, ed, tipo, hist = _modelo()
    hist.executar(ajustar_lajes(ed, cm.mover(ed, [_viga(tipo, "V5").id], 0.1, 0.0)))
    assert not any(lj.sem_contorno for lj in tipo.lajes)
    assert abs(pg.area_assinada(_laje(tipo, "L1").contorno)) == pytest.approx(23.0)
    assert abs(pg.area_assinada(_laje(tipo, "L6").contorno)) == pytest.approx(24.5)


def test_mover_so_a_laje_nao_apaga_a_geometria():
    """Revisor M2: a laje movida sozinha fica onde o comando a pôs (passa a ser como a desenhada à mão)."""
    projeto, ed, tipo, hist = _modelo()
    hist.executar(ajustar_lajes(ed, cm.mover(ed, [_laje(tipo, "L1").id], 0.5, 0.0)))
    l1 = _laje(tipo, "L1")
    assert not l1.sem_contorno and l1.contorno[0] == pytest.approx((0.5, 0.0))
