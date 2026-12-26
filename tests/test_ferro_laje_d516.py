"""D-516 (pedido do Eng. Rodrigo, 24/11/2026: «faça»): as opções do ferro de laje que só ficavam gravadas passam a
valer, como no TQS (docs.tqs.com.br, critérios de ferros retos do CAD/AGC e editor de lajes):
- fator de alternância: a fração tirada do comprimento (0,15 → barra de 0,85·C), arredondada para cima;
- ferro em nervura: «C/NERV» no lugar do espaçamento e as barras por nervura × nervuras;
- cotar ponta do ferro: a cota da ponta do trecho reto até o ponto de referência, medida na direção do ferro, ligada
  a ele (sai com o Delete do ferro e quando a opção é desmarcada na janela).

Oráculos à mão:
- reto de 3,00 m com fator 0,15: 300 × 0,85 = 255 cm; C = 233 com fator 0,10: 209,7 → 210 cm;
- faixa de 25 nervuras com 2 barras cada: 2 × 25 = 50 barras, «2x25 N1 ø 6.3 C/NERV C=500»;
- ferro de (0; 0) a (3; 0), clique perto de (3; 0), referência (3,4; −0,5): cota de (3; 0) a (3,4; 0) = 0,40 m; a
  linha a 6 mm de papel na escala 1:50 (0,30 m) do lado da referência: meio em (3,2; −0,3).
"""
from __future__ import annotations

import pytest

from estructo.desenho import comandos_documento as cd
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fdo
from estructo.desenho import ferro_desenho as fdz
from estructo.desenho.ferro_desenho import Ferro


def test_alternancia_tira_a_fracao_do_comprimento():
    assert fdz.comprimento_cm(Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], alternancia=0.15)) == 255
    assert fdz.comprimento_cm(Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)])) == 300
    assert fdz.comprimento_cm(Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], comprimento_cm=233, alternancia=0.10)) == 210
    assert "C=255" in fdz.texto_chamada(Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], alternancia=0.15),
                                        formato=fdz.FORMATO_LAJE)
    with pytest.raises(ValueError):
        fdz.com_alternancia(300, 1.0)


def test_alternancia_na_tabela_de_ferros():
    from estructo.desenho import relacao_ferros as rf
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome="L1", escala=50, objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], marca=1, alternancia=0.15))])
    (pos,) = rf.posicoes(doc)
    assert pos.comprimento_cm == 255


def test_ferro_em_nervura_c_nerv_e_contagem():
    f = Ferro(pontos=[(0.0, 0.0), (5.0, 0.0)], bitola=6.3, marca=1, nervura=True, grupos=2,
              faixa=[(1.0, -2.4), (1.0, 2.4), 0.2, 25])
    assert fdz.quantidade_total(f) == 50
    assert fdz.texto_chamada(f, formato=fdz.FORMATO_LAJE) == "2x25 N1 ø 6.3 C/NERV C=500"


def _doc():
    return dd.DocumentoDesenho(tipo="armadura_laje", nome="L1", escala=50, objetos=[
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 0.0), (3.0, 0.0)], marca=1), id="F"),
        dd.ObjetoDesenho(1, ferro=Ferro(pontos=[(0.0, 2.0), (3.0, 2.0)], marca=2), id="G")])


def test_cotar_ponta_da_referencia_e_ligada_ao_ferro():
    doc = _doc()
    f = fdo.nova("Cotar ponta do ferro", nivel=1)
    assert f.clicar(doc, [], (2.9, 0.01)) is None and f.ferro_id == "F"
    cd.aplicar(doc, f.clicar(doc, [], (3.4, -0.5)))
    (cota,) = cd.cotas_da_ponta(doc, "F")
    p1, p2, meio = cota.anotacao.pontos
    assert p1 == pytest.approx((3.0, 0.0)) and p2 == pytest.approx((3.4, 0.0))
    assert meio == pytest.approx((3.2, -0.3))
    assert next(o for o in doc.objetos if o.id == "F").ferro.cotar_ponta
    assert not dd.validar(doc)
    # o Delete do ferro leva a cota; o outro ferro fica
    tirar = cd.apagar_conjunto(doc, ["F"])
    assert {e.id for e in tirar.apagados} == {"F", cota.id}
    # desmarcada na janela: só a cota sai
    cd.aplicar(doc, cd.descotar_ponta(doc, "F"))
    assert cd.cotas_da_ponta(doc, "F") == [] and any(o.id == "F" for o in doc.objetos)


def test_cotar_ponta_recusa_sem_ferro_e_na_ponta():
    doc = _doc()
    f = fdo.nova("Cotar ponta do ferro", nivel=1)
    with pytest.raises(cd.ComandoRecusado):
        f.clicar(doc, [], (10.0, 10.0))
    f.clicar(doc, [], (2.9, 0.0))
    with pytest.raises(cd.ComandoRecusado, match="ponta"):
        f.clicar(doc, [], (3.0, 0.5))
