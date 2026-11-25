"""P.7a: folha com moldura, carimbo e vistas vivas dos documentos do projeto (D-262), com comandos e desfazer.

Oráculos à mão:
- A1 (NBR 10068) 841 × 594 mm; margens dos critérios 25 (esquerda) e 10 mm → moldura (25, 10, 831, 584); carimbo
  180 × 120 mm no canto inferior direito da moldura → (651, 10, 831, 130);
- vista 1:50 com origem (1, 2) m na posição (100, 200) mm: o ponto (3, 4) m cai em 100 + 2 × 20 = 140 e
  200 + 2 × 20 = 240 mm;
- documento de 2 × 1 m a 1:50 ocupa 40 × 20 mm; o primeiro lugar livre é o canto de cima à esquerda da moldura,
  afastado 10 mm dela (critério, pedido de 14/11/2026): (25 + 10, 584 − 10 − 20) = (35, 554); o segundo fica depois
  do primeiro mais o espaçamento de 20 mm: x = 35 + 40 + 20 = 95;
- a 1:25 a mesma vista mede 80 × 40 mm e continua centrada em (55, 564): canto (15, 544).
"""
from __future__ import annotations

import pytest

from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import folha as fl
from estructo.modelo import Obra, Projeto, adicionar_edificio, validar
from estructo.modelo import comandos as cm
from estructo.modelo.emissao import Folha, VistaFolha


def _doc(nome="S1", largura=2.0, altura=1.0):
    linha = dd.ObjetoDesenho(primitiva=dt.Primitiva("Linha", [(0.0, 0.0), (largura, altura)]))
    return dd.DocumentoDesenho(tipo="armadura_fundacao", nome=nome, escala=50, objetos=[linha])


def _projeto():
    from tests.test_elementos_fisicos import _edificio
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = adicionar_edificio(projeto, _edificio())
    # liberada para obra: a tarja «projeto não liberado» (25/11/2026) tem teste próprio e não entra nestas saídas
    ed.folhas.append(Folha("Fundações", "Armação de fundações", "A1", fase="Liberado para obra"))
    return projeto, ed, ed.folhas[0], cm.Historico(projeto)


def _provisorio(**kw):
    from estructo.modelo.pranchas import CriteriosPranchas
    return CriteriosPranchas(modelo_carimbo="Provisório", **kw)


def test_papel_a1_moldura_e_carimbo():
    # P.7m5: oráculo do carimbo provisório (P.7b), que continua como opção nos critérios; o do escritório está em test_carimbo_escritorio_p7m5
    p = fl.papel("A1", _provisorio())
    assert (p.largura, p.altura) == (841.0, 594.0)
    assert p.moldura == (25.0, 10.0, 831.0, 584.0) and p.carimbo == (651.0, 10.0, 831.0, 130.0)
    assert fl.cabe((25.0, 140.0, 300.0, 584.0), p) and not fl.cabe((600.0, 20.0, 700.0, 60.0), p)
    assert not fl.cabe((20.0, 140.0, 300.0, 300.0), p)                     # fora da margem esquerda
    assert fl.papel("A4").largura == 297.0
    with pytest.raises(fl.FolhaInvalida):
        fl.papel("B2")


def test_conversao_documento_papel():
    v = VistaFolha(escala=50, posicao=(100.0, 200.0), origem=(1.0, 2.0))
    assert fl.para_papel(v, (3.0, 4.0)) == pytest.approx((140.0, 240.0))
    assert fl.do_papel(v, (140.0, 240.0)) == pytest.approx((3.0, 4.0))


def test_inserir_mover_escala_e_desfazer():
    projeto, ed, folha, hist = _projeto()
    s1, s2 = _doc("S1"), _doc("S2")
    hist.executar(fl.documento_no_projeto(ed, s1))
    hist.executar(fl.documento_no_projeto(ed, s2))
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    v1 = ed.vistas_folha[0]
    assert (v1.escala, v1.posicao, v1.origem, v1.nome) == (50, pytest.approx((35.0, 554.0)), (0.0, 0.0), "S1 1:50")
    assert fl.caixa_no_papel(v1, s1) == pytest.approx((35.0, 554.0, 75.0, 574.0))
    hist.executar(fl.inserir_vista(ed, folha.id, s2.id))
    assert ed.vistas_folha[1].posicao == pytest.approx((95.0, 554.0))
    hist.executar(fl.alterar_vista(ed, v1.id, escala=25))
    v1 = ed.vistas_folha[0]
    assert (v1.escala, v1.nome) == (25, "S1 1:25") and v1.posicao == pytest.approx((15.0, 544.0))
    assert fl.problemas_da_folha(ed, folha)                                 # agora sai da margem e encosta na S2
    hist.desfazer()
    assert ed.vistas_folha[0].escala == 50 and not fl.problemas_da_folha(ed, folha)
    hist.executar(fl.mover_vista(ed, v1.id, 700.0, -500.0))                 # em cima do carimbo
    assert any("carimbo" in m for m in fl.problemas_da_folha(ed, folha))
    hist.desfazer()
    hist.desfazer()
    assert [v.documento_id for v in ed.vistas_folha] == [s1.id]


def test_documento_com_vista_nao_se_apaga_e_vista_orfa_e_erro():
    projeto, ed, folha, hist = _projeto()
    s1 = _doc()
    hist.executar(fl.documento_no_projeto(ed, s1))
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    with pytest.raises(cm.ComandoRecusado):
        hist.executar(cm.apagar(ed, [s1.id]))
    assert ed.documentos == [s1]
    with pytest.raises(cm.ComandoRecusado):
        fl.documento_no_projeto(ed, s1)                                     # o mesmo documento duas vezes
    ed.vistas_folha.append(VistaFolha("outra", s1.id, 0))
    mensagens = [p.mensagem for p in validar(projeto)]
    assert any("folha que não existe" in m for m in mensagens) and any("escala 1:0" in m for m in mensagens)


def test_nao_cabe_e_recusado():
    projeto, ed, folha, hist = _projeto()
    grande = _doc("Grande", 60.0, 40.0)                                     # 1200 × 800 mm a 1:50
    hist.executar(fl.documento_no_projeto(ed, grande))
    with pytest.raises(cm.ComandoRecusado):
        fl.inserir_vista(ed, folha.id, grande.id)
    hist.executar(fl.inserir_vista(ed, folha.id, grande.id, escala=200))    # 300 × 200 mm cabe


def test_documentos_e_vistas_no_arquivo(tmp_path):
    from estructo.modelo import arquivo
    projeto, ed, folha, hist = _projeto()
    s1 = _doc()
    hist.executar(fl.documento_no_projeto(ed, s1))
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    hist.executar(fl.alterar_vista(ed, ed.vistas_folha[0].id, recorte=(0.0, 0.0, 1.0, 1.0)))
    caminho = arquivo.salvar(projeto, tmp_path / "p.estr")
    e2 = arquivo.abrir(caminho).edificios[0]
    assert [d.id for d in e2.documentos] == [s1.id] and e2.documentos[0].objetos[0].primitiva.pontos == [
        (0.0, 0.0), (2.0, 1.0)]
    v = e2.vistas_folha[0]
    assert (v.posicao, v.origem, v.recorte) == ((35.0, 554.0), (0.0, 0.0), (0.0, 0.0, 1.0, 1.0))
    assert fl.caixa_no_papel(v, e2.documentos[0]) == pytest.approx((35.0, 554.0, 55.0, 574.0))


def test_documentos_fora_da_assinatura():
    from estructo import processamento as prc
    projeto, ed, folha, hist = _projeto()
    antes = prc.assinaturas(ed, projeto.criterios)
    hist.executar(fl.documento_no_projeto(ed, _doc()))
    assert prc.assinaturas(ed, projeto.criterios) == antes


def test_areas_reservadas_notas_corte_e_detalhes_tipicos():
    """Pedido de 14/11/2026 (croqui sobre a folha A1). Oráculos à mão, A1 com moldura (25, 10, 831, 584) e carimbo
    (651, 10, 831, 130): notas 180 mm de largura acima do carimbo até o topo → (651, 130, 831, 584); corte
    90 × 150 à esquerda do carimbo → (651 − 90, 10, 651, 10 + 150) = (561, 10, 651, 160); detalhes típicos com 100
    mm de altura, da margem esquerda até o corte → (25, 10, 561, 110)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    # P.7m5: oráculo do carimbo provisório (P.7b), que continua como opção nos critérios; o do escritório está em test_carimbo_escritorio_p7m5
    p = fl.papel("A1", _provisorio())
    assert p.reservas == {"notas": (651.0, 130.0, 831.0, 584.0), "corte": (561.0, 10.0, 651.0, 160.0),
                          "detalhes_tipicos": (25.0, 10.0, 561.0, 110.0)}
    assert not fl.cabe((700.0, 300.0, 750.0, 350.0), p)                    # nas notas
    assert fl.onde_cai((540.0, 100.0, 580.0, 150.0), p) == ["corte esquemático", "detalhes típicos"]
    assert fl.cabe((25.0, 111.0, 560.0, 300.0), p)
    # sem o corte, os detalhes típicos vão até o carimbo; sem as reservas, a área livre é a de antes
    c = _provisorio(reservar_corte=False, largura_notas=100.0)
    p2 = fl.papel("A1", c)
    assert p2.reservas == {"notas": (731.0, 130.0, 831.0, 584.0), "detalhes_tipicos": (25.0, 10.0, 651.0, 110.0)}
    assert fl.papel("A1", _provisorio(reservar_notas=False, reservar_corte=False,
                                      reservar_detalhes_tipicos=False)).reservas == {}
    # a inserção automática não cai nas reservas e a vista movida para cima delas vira aviso
    projeto, ed, folha, hist = _projeto()
    s1 = _doc("S1", 30.0, 10.0)                                            # 600 × 200 mm a 1:50
    hist.executar(fl.documento_no_projeto(ed, s1))
    hist.executar(fl.inserir_vista(ed, folha.id, s1.id))
    assert fl.caixa_no_papel(ed.vistas_folha[0], s1) == pytest.approx((35.0, 374.0, 635.0, 574.0))
    # a folha do teste é de armadura («Armação de fundações»). Pedido de 15/11/2026 01h34 Cuiabá (croqui com os
    # detalhes até o pé da folha; «a quantidade de notas em pranchas de armaduras é menor»): sem corte, sem detalhes
    # típicos e notas com 60 mm acima do carimbo → (651, 130, 831, 130 + 60) (D-346). Antes eram os detalhes típicos
    # de 65 mm (pedido de 14/11 04h15 UTC), regra substituída por ele. A vista descida 320 mm (y 64…264, x 35…635)
    # não cai mais em reserva nenhuma.
    assert fl.papel_da_folha(folha, _provisorio()).reservas == {"notas": (651.0, 130.0, 831.0, 190.0)}
    # P.7m5, carimbo do escritório (padrão): 175 × 196,4 mm → (656, 10, 831, 206,4); o quadro de observações da
    # referência 006 vai de 206,4 a 206,4 + 64,6 = 271,0, na largura do carimbo
    assert fl.papel_da_folha(folha).reservas == {"notas": (656.0, 206.4, 831.0, pytest.approx(271.0))}
    hist.executar(fl.mover_vista(ed, ed.vistas_folha[0].id, 0.0, -320.0))
    assert fl.problemas_da_folha(ed, folha) == []
    # numa folha de fôrmas o corte continua reservado
    folha.conteudo = "Formas"
    assert any("detalhes típicos" in m and "corte esquemático" in m for m in fl.problemas_da_folha(ed, folha))


def test_afastamento_minimo_da_moldura():
    """Pedido de 14/11/2026 04h27 UTC: o título do primeiro detalhe encostava na margem. Oráculo à mão: A1 com moldura
    (25, 10, 831, 584); documento 2 × 1 m a 1:50 = 40 × 20 mm; com afastamento a, o primeiro lugar livre é
    (25 + a, 584 − a − 20): a = 0 → (25, 564); a = 10 (padrão) → (35, 554); a = 30 → (55, 534)."""
    from estructo.modelo.pranchas import CriteriosPranchas
    projeto, ed, folha, hist = _projeto()
    assert CriteriosPranchas().afastamento_moldura == 10.0
    for a, esperado in ((0.0, (25.0, 564.0)), (10.0, (35.0, 554.0)), (30.0, (55.0, 534.0))):
        assert fl.lugar_livre(ed, folha, 40.0, 20.0, CriteriosPranchas(afastamento_moldura=a)) == pytest.approx(esperado)
