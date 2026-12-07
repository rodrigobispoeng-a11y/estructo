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


def test_mover_so_a_laje_recusa():
    """Revisor M2 trocado pela regra do Eng. Rodrigo de 07/12/2026 17h48 Cuiabá («a única forma de manipular o formato
    da laje é movendo vigas, pilares e fechamento de borda»): a laje apoiada nas vigas não anda sozinha, mesmo sem a
    lista `vigas_contorno`; o modelo não muda."""
    projeto, ed, tipo, hist = _modelo()
    antes = list(_laje(tipo, "L1").contorno)
    with pytest.raises(cm.ComandoRecusado, match="L1: o contorno vem das vigas"):
        cm.mover(ed, [_laje(tipo, "L1").id], 0.5, 0.0)
    assert _laje(tipo, "L1").contorno == antes


# --- correção de 10/11/2026 (Rodrigo: "mesmo deletando vigas, as lajes ainda continuam existindo") -----------------
# Oráculos à mão. V1 do exemplo: eixo y = 0 de x = 0 a 14, b = 0,15, alinhamento "Eixo" → faixa de y = −0,075 a
# +0,075; com a folga de 0,02 m, um lado paralelo em y ≤ 0,095 conta como apoiado em V1.

def _trocar_contorno(laje, contorno, vigas_contorno=None):
    laje.contorno = [tuple(p) for p in contorno]
    laje.vigas_contorno = [] if vigas_contorno is None else list(vigas_contorno)


def test_laje_pelas_faces_das_vigas_abre_ao_apagar_a_viga():
    """L1 desenhada pelas faces internas das vigas (recuo de 0,075 m dos eixos), sem vigas_contorno: o lado de baixo
    (y = 0,075) fica dentro da faixa de V1; apagar V1 tira 4,35 m de apoio (de 0,075 a 4,425) e a laje abre."""
    from estructo.modelo.contorno_lajes import comprimento_apoiado, _faixas_laterais
    projeto, ed, tipo, hist = _modelo()
    l1, v1 = _laje(tipo, "L1"), _viga(tipo, "V1")
    assert v1.b == pytest.approx(0.15)
    _trocar_contorno(l1, [(0.075, 0.075), (4.425, 0.075), (4.425, 4.925), (0.075, 4.925)])
    # perímetro inteiro apoiado (V1, V5, V2, V4): 2 × 4,35 + 2 × 4,85 = 18,4 m; sem V1: 18,4 − 4,35 = 14,05 m
    assert comprimento_apoiado(l1.contorno, _faixas_laterais(tipo.vigas, tipo.bordos)) == pytest.approx(18.4)
    sem_v1 = [v for v in tipo.vigas if v.id != v1.id]
    assert comprimento_apoiado(l1.contorno, _faixas_laterais(sem_v1, tipo.bordos)) == pytest.approx(14.05)
    hist.executar(ajustar_lajes(ed, cm.apagar(ed, [v1.id], propagar=True)))
    assert _laje(tipo, "L1").sem_contorno
    assert solidos_da_laje(ed, _laje(tipo, "L1"), tipo.id) == []


def test_laje_com_vertices_imprecisos_abre_ao_apagar_a_viga():
    """Vértices 0,4 mm fora dos eixos (lançamento sem snap): a regra exata (1e-6 m) não via; a faixa vê."""
    projeto, ed, tipo, hist = _modelo()
    l1 = _laje(tipo, "L1")
    _trocar_contorno(l1, [(0.0004, -0.0004), (4.5004, 0.0003), (4.4996, 5.0004), (-0.0003, 4.9996)])
    hist.executar(ajustar_lajes(ed, cm.apagar(ed, [_viga(tipo, "V1").id], propagar=True)))
    assert _laje(tipo, "L1").sem_contorno


def test_viga_da_lista_do_contorno_apagada_abre_a_laje_mesmo_longe_da_faixa():
    """L1 recuada 0,30 m dos eixos (fora da faixa), mas com V1 em vigas_contorno: apagar V1 abre a laje."""
    projeto, ed, tipo, hist = _modelo()
    l1, v1 = _laje(tipo, "L1"), _viga(tipo, "V1")
    _trocar_contorno(l1, [(0.3, 0.3), (4.2, 0.3), (4.2, 4.7), (0.3, 4.7)], vigas_contorno=[v1.id])
    hist.executar(ajustar_lajes(ed, cm.apagar(ed, [v1.id], propagar=True)))
    assert _laje(tipo, "L1").sem_contorno


def test_laje_solta_sem_apoio_continua_ao_apagar_a_viga():
    """L1 recuada 0,30 m dos eixos e sem vigas_contorno: nenhum lado apoiado (comprimento 0); fica como está."""
    from estructo.modelo.contorno_lajes import comprimento_apoiado, _faixas_laterais
    projeto, ed, tipo, hist = _modelo()
    l1 = _laje(tipo, "L1")
    _trocar_contorno(l1, [(0.3, 0.3), (4.2, 0.3), (4.2, 4.7), (0.3, 4.7)])
    assert comprimento_apoiado(l1.contorno, _faixas_laterais(tipo.vigas, tipo.bordos)) == 0.0
    hist.executar(ajustar_lajes(ed, cm.apagar(ed, [_viga(tipo, "V1").id], propagar=True)))
    l1 = _laje(tipo, "L1")
    assert not l1.sem_contorno and l1.contorno[0] == pytest.approx((0.3, 0.3))


def test_comprimento_apoiado_na_viga_de_face():
    """Viga de 0,20 m com alinhamento "Face superior" no eixo y = 0 de x = 0 a 4 (sentido +x): a faixa fica à direita,
    de y = −0,20 a 0. Um lado em y = −0,10 de x = 1 a 3 está na faixa (2,0 m); em y = +0,05 fica fora (folga 0,02)."""
    from estructo.modelo.contorno_lajes import comprimento_apoiado, _faixas_laterais
    viga = Viga(nome="V", pontos=[(0.0, 0.0), (4.0, 0.0)], b=0.20, alinhamento="Face superior")
    faixas = _faixas_laterais([viga], [])
    dentro = [(1.0, -0.10), (3.0, -0.10), (3.0, -2.0), (1.0, -2.0)]
    fora = [(1.0, 0.05), (3.0, 0.05), (3.0, 2.0), (1.0, 2.0)]
    assert comprimento_apoiado(dentro, faixas) == pytest.approx(2.0)
    assert comprimento_apoiado(fora, faixas) == 0.0


# --- D-510 (pedido do Eng. Rodrigo, 22/11/2026 19h57 Cuiabá): viga que cruza a laje a divide em duas lajes ---------
# Oráculo à mão: L1 = [0; 4,5] × [0; 5] (22,5 m², título no centroide (2,25; 2,5)); a viga nova em y = 2,5 de x = 0 a
# x = 4,5 deixa dois painéis de 4,5 × 2,5 = 11,25 m². O título cai sobre a viga, logo na primeira parte achada; a outra
# vira laje nova com o próximo título livre do pavimento (L1..L7 em uso → L8) e as mesmas propriedades.
def _nova_viga(ed, tipo, pontos):
    return Viga(nome="V99", b=0.14, h=0.40, pontos=pontos)


def test_viga_que_cruza_a_laje_a_divide_em_duas_lajes():
    projeto, ed, tipo, hist = _modelo()
    l1 = _laje(tipo, "L1")
    l1.espessura, l1.rebaixo = 0.14, 0.02
    hist.executar(ajustar_lajes(ed, cm.criar(ed, _nova_viga(ed, tipo, [(0.0, 2.5), (4.5, 2.5)]), tipo.id)))
    l8 = _laje(tipo, "L8")
    assert abs(pg.area(_laje(tipo, "L1").contorno)) == pytest.approx(11.25)
    assert abs(pg.area(l8.contorno)) == pytest.approx(11.25)
    assert (l8.espessura, l8.rebaixo, l8.tipo) == (0.14, 0.02, l1.tipo) and l8.id != l1.id
    from estructo.geometria.encontros import area_em_comum
    assert area_em_comum(_laje(tipo, "L1").contorno, l8.contorno) == pytest.approx(0.0, abs=1e-9)
    hist.desfazer()                                       # um Ctrl+Z: viga sai e a laje volta inteira
    assert [lj.nome for lj in tipo.lajes if lj.nome == "L8"] == []
    assert abs(pg.area(_laje(tipo, "L1").contorno)) == pytest.approx(22.5)


def test_laje_que_ja_cruzava_uma_viga_nao_se_divide_por_outra_viga():
    """A laje única lançada sobre uma viga que já existia (a da cobertura do exemplo base) fica como está quando
    outra viga entra fora dela."""
    projeto, ed, tipo, hist = _modelo()
    cobertura = _pav(ed, "Cobertura")
    antes = {lj.id: list(lj.contorno) for lj in cobertura.lajes}
    hist.executar(ajustar_lajes(ed, cm.criar(ed, _nova_viga(ed, cobertura, [(0.0, 1.0), (1.0, 1.0)]), cobertura.id)))
    assert {lj.id: list(lj.contorno) for lj in cobertura.lajes} == antes


def test_abertura_vai_para_a_parte_que_a_contem():
    from estructo.modelo import Abertura
    projeto, ed, tipo, hist = _modelo()
    l1 = _laje(tipo, "L1")
    ab = Abertura("A9", laje_id=l1.id, contorno=[(1.0, 3.5), (2.0, 3.5), (2.0, 4.5), (1.0, 4.5)])
    tipo.aberturas.append(ab)
    hist.executar(ajustar_lajes(ed, cm.criar(ed, _nova_viga(ed, tipo, [(0.0, 2.5), (4.5, 2.5)]), tipo.id)))
    dona = next(lj for lj in tipo.lajes if lj.id == ab.laje_id)
    assert pg.contido_estritamente(ab.contorno, dona.contorno) and dona.nome != "L1"


def test_viga_que_corta_o_furo_nao_divide_a_laje():
    """L6 = [4,5; 9,5] × [0; 5] tem o furo [6,5; 7,5] × [2,0; 3,2]: a viga em y = 2,5 passa dentro dele, então a laje
    fica inteira (hipótese conservadora da D-510) e a L1, sem furo, se divide."""
    projeto, ed, tipo, hist = _modelo()
    antes = list(_laje(tipo, "L6").contorno)
    hist.executar(ajustar_lajes(ed, cm.criar(ed, _nova_viga(ed, tipo, [(0.0, 2.5), (9.5, 2.5)]), tipo.id)))
    assert list(_laje(tipo, "L6").contorno) == antes and _laje(tipo, "L6").furos
    assert abs(pg.area(_laje(tipo, "L1").contorno)) == pytest.approx(11.25)
