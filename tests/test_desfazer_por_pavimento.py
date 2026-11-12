"""J.22 (pedido do Eng. Rodrigo, 11/11/2026 22h31): desfazer só as ações do pavimento ativo (D-85).

Oráculo: as listas de nomes esperadas em cada planta, escritas à mão a partir da sequência de ações do pedido; e, nas
recusas, o projeto igual, campo a campo, à cópia profunda tirada antes da tentativa."""
import copy

import pytest

from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    return proj, e, cmd.Historico(proj)


def _vigas(e, nome):
    return [v.nome for v in _pav(e, nome).vigas]


def test_sequencia_do_pedido(ctx):
    """Na Cobertura cria a V3; no Tipo cria o P3 e a V4. Desfazer no Tipo: V4, depois P3; a V3 fica. Voltando à
    Cobertura, desfazer tira a V3."""
    _, e, h = ctx
    tipo, cob = _pav(e, "Tipo"), _pav(e, "Cobertura")
    h.executar(cmd.criar(e, el.Viga("V3", pontos=[(0.0, 9.0), (3.0, 9.0)]), cob.id), chave=cob.id)
    p3 = el.Pilar("P3", x=9.0, y=9.0, nasce_pavimento_id=_pav(e, "Fundação").id, morre_pavimento_id=tipo.id)
    h.executar(cmd.criar(e, p3), chave=tipo.id)
    h.executar(cmd.criar(e, el.Viga("V4", pontos=[(0.0, 7.0), (3.0, 7.0)]), tipo.id), chave=tipo.id)
    h.desfazer(tipo.id)
    assert _vigas(e, "Tipo") == ["V1", "V2"] and "P3" in [p.nome for p in e.pilares]
    h.desfazer(tipo.id)
    assert "P3" not in [p.nome for p in e.pilares] and _vigas(e, "Cobertura") == ["V3"]
    with pytest.raises(cmd.ComandoRecusado):
        h.desfazer(tipo.id)                       # nada mais do Tipo
    h.desfazer(cob.id)
    assert _vigas(e, "Cobertura") == []
    h.refazer(tipo.id)                            # refaz o P3 (o último desfeito do Tipo é ele)
    assert "P3" in [p.nome for p in e.pilares] and _vigas(e, "Tipo") == ["V1", "V2"]


def test_acao_nova_so_descarta_o_refazer_do_mesmo_pavimento(ctx):
    _, e, h = ctx
    tipo, cob = _pav(e, "Tipo"), _pav(e, "Cobertura")
    h.executar(cmd.criar(e, el.Viga("V4", pontos=[(0.0, 7.0), (3.0, 7.0)]), tipo.id), chave=tipo.id)
    h.desfazer(tipo.id)
    h.executar(cmd.criar(e, el.Viga("V3", pontos=[(0.0, 9.0), (3.0, 9.0)]), cob.id), chave=cob.id)
    h.refazer(tipo.id)                            # o refazer do Tipo continua
    assert _vigas(e, "Tipo") == ["V1", "V2", "V4"]
    h.desfazer(tipo.id)
    h.executar(cmd.criar(e, el.Viga("V5", pontos=[(0.0, 8.0), (3.0, 8.0)]), tipo.id), chave=tipo.id)
    with pytest.raises(cmd.ComandoRecusado):
        h.refazer(tipo.id)                        # a ação nova no Tipo descartou o V4


def test_elemento_alterado_depois_em_outro_pavimento_recusa(ctx):
    """O P1 (comum às plantas) muda no Tipo e depois na Cobertura: desfazer no Tipo restauraria um P1 velho por cima da
    mudança da Cobertura; recusa sem mexer em nada."""
    _, e, h = ctx
    tipo, cob = _pav(e, "Tipo"), _pav(e, "Cobertura")
    p1 = next(p for p in e.pilares if p.nome == "P1")
    h.executar(cmd.alterar(e, p1.id, nome="P1a"), chave=tipo.id)
    h.executar(cmd.alterar(e, p1.id, nome="P1b"), chave=cob.id)
    antes = copy.deepcopy(e)
    motivo = h.motivo_para_nao_mover(tipo.id)
    assert "desfaça lá primeiro" in motivo
    assert e == antes                             # a simulação não muda nada
    with pytest.raises(cmd.ComandoRecusado, match="desfaça lá primeiro"):
        h.desfazer(tipo.id)
    assert e == antes and len(h.desfazer_pilha) == 2
    h.desfazer(cob.id)
    assert p1.nome == "P1a"
    assert h.motivo_para_nao_mover(tipo.id) == ""
    h.desfazer(tipo.id)
    assert p1.nome == "P1"


def test_desfazer_que_deixaria_erro_recusa(ctx):
    """P3 criado no Tipo; na Cobertura, a V5 apoiada nele. Desfazer o P3 no Tipo deixaria a V5 com apoio inexistente:
    erro novo na validação, recusa."""
    _, e, h = ctx
    tipo, cob = _pav(e, "Tipo"), _pav(e, "Cobertura")
    p3 = el.Pilar("P3", x=9.0, y=9.0, nasce_pavimento_id=_pav(e, "Fundação").id, morre_pavimento_id=cob.id)
    h.executar(cmd.criar(e, p3), chave=tipo.id)
    h.executar(cmd.criar(e, el.Viga("V5", pontos=[(9.0, 9.0), (9.0, 12.0)], apoios=[p3.id]), cob.id), chave=cob.id)
    antes = copy.deepcopy(e)
    assert h.motivo_para_nao_mover(tipo.id) != ""
    with pytest.raises(cmd.ComandoRecusado):
        h.desfazer(tipo.id)
    assert e == antes


def test_sem_chave_continua_em_ordem(ctx):
    _, e, h = ctx
    tipo, cob = _pav(e, "Tipo"), _pav(e, "Cobertura")
    h.executar(cmd.criar(e, el.Viga("V3", pontos=[(0.0, 9.0), (3.0, 9.0)]), cob.id), chave=cob.id)
    h.executar(cmd.criar(e, el.Viga("V4", pontos=[(0.0, 7.0), (3.0, 7.0)]), tipo.id), chave=tipo.id)
    h.desfazer()
    assert _vigas(e, "Tipo") == ["V1", "V2"] and _vigas(e, "Cobertura") == ["V3"]


def test_refazer_depois_de_acao_em_outro_pavimento_recusa(ctx):
    """Revisão do J.22: no Tipo, P1 vai +0,10 em x e é desfeito; na Cobertura, P1 vai +0,50 em y. Refazer no Tipo
    poria P1 em (0,10; 0) e apagaria o movimento da Cobertura: recusa; P1 fica em (0; 0,50)."""
    _, e, h = ctx
    tipo, cob = _pav(e, "Tipo"), _pav(e, "Cobertura")
    p1 = next(p for p in e.pilares if p.nome == "P1")
    h.executar(cmd.alterar(e, p1.id, x=p1.x + 0.10), chave=tipo.id)
    h.desfazer(tipo.id)
    h.executar(cmd.alterar(e, p1.id, y=p1.y + 0.50), chave=cob.id)
    assert "desfaça lá primeiro" in h.motivo_para_nao_mover(tipo.id, desfazendo=False)
    with pytest.raises(cmd.ComandoRecusado):
        h.refazer(tipo.id)
    assert (p1.x, p1.y) == pytest.approx((0.0, 0.5))
    h.desfazer(cob.id)                           # tirando o da Cobertura, o refazer do Tipo volta a valer
    h.refazer(tipo.id)
    assert (p1.x, p1.y) == pytest.approx((0.1, 0.0))


def test_refazer_depois_de_refazer_fora_de_ordem_recusa(ctx):
    """Revisão do J.22 (rodada 2): Cobertura move P1 +0,50 em y e desfaz; Tipo move P1 +0,10 em x e desfaz; refazer na
    Cobertura (fora de ordem, vale: P1 em (0; 0,50)); refazer no Tipo apagaria o y da Cobertura: recusa."""
    _, e, h = ctx
    tipo, cob = _pav(e, "Tipo"), _pav(e, "Cobertura")
    p1 = next(p for p in e.pilares if p.nome == "P1")
    h.executar(cmd.alterar(e, p1.id, y=p1.y + 0.50), chave=cob.id)
    h.desfazer(cob.id)
    h.executar(cmd.alterar(e, p1.id, x=p1.x + 0.10), chave=tipo.id)
    h.desfazer(tipo.id)
    h.refazer(cob.id)
    assert (p1.x, p1.y) == pytest.approx((0.0, 0.5))
    assert h.motivo_para_nao_mover(tipo.id, desfazendo=False) != ""
    with pytest.raises(cmd.ComandoRecusado):
        h.refazer(tipo.id)
    assert (p1.x, p1.y) == pytest.approx((0.0, 0.5))


def test_refazer_em_sequencia_no_mesmo_pavimento(ctx):
    """Desfazer duas e refazer duas no mesmo pavimento continua valendo (a segunda passa pela conferência)."""
    _, e, h = ctx
    tipo = _pav(e, "Tipo")
    p1 = next(p for p in e.pilares if p.nome == "P1")
    h.executar(cmd.alterar(e, p1.id, x=p1.x + 0.10), chave=tipo.id)
    h.executar(cmd.alterar(e, p1.id, y=p1.y + 0.20), chave=tipo.id)
    h.desfazer(tipo.id)
    h.desfazer(tipo.id)
    h.refazer(tipo.id)
    h.refazer(tipo.id)
    assert (p1.x, p1.y) == pytest.approx((0.1, 0.2))
