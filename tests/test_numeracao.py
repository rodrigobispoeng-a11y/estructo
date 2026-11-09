"""J.1o (PLA-45): renumerar pelo CG. Oráculos montados à mão numa malha conhecida."""
import pytest

from estructo.modelo import comandos as cm
from estructo.modelo import numeracao as nu


def test_leitura_da_esquerda_para_a_direita_e_de_cima_para_baixo():
    # malha 3 × 2 embaralhada; a linha de cima (y = 4) tem um CG 5 cm fora (dentro da tolerância de 10 cm)
    itens = [("b2", (5.0, 0.0)), ("a3", (10.0, 4.0)), ("a1", (0.0, 4.05)), ("b1", (0.0, 0.0)),
             ("a2", (5.0, 3.98)), ("b3", (10.0, 0.0))]
    assert nu.ordem_de_leitura(itens) == ["a1", "a2", "a3", "b1", "b2", "b3"]
    # fora da tolerância a linha se separa: o de y = 4,30 vem antes, sozinho
    assert nu.ordem_de_leitura([("x", (9.0, 4.30)), ("y", (0.0, 4.0))]) == ["x", "y"]


def test_vigas_horizontais_depois_verticais_de_baixo_para_cima():
    # manual: horizontais em y = 8, 4 e 0 (de cima para baixo); verticais em x = 0 (dois trechos: o de baixo antes)
    # e x = 10
    itens = [("hv0", (5.0, 0.0), True), ("v10", (10.0, 4.0), False), ("h8", (5.0, 8.0), True),
             ("v0_cima", (0.0, 6.0), False), ("h4", (5.0, 4.0), True), ("v0_baixo", (0.0, 2.0), False)]
    assert nu.ordem_das_vigas(itens) == ["h8", "h4", "hv0", "v0_baixo", "v0_cima", "v10"]
    assert nu.viga_horizontal([(0, 0), (10, 1)]) and not nu.viga_horizontal([(0, 0), (1, 10)])
    # CG da polilinha em L: trechos (0;0)-(4;0) e (4;0)-(4;2) → ((4·2 + 2·4)/6; (4·0 + 2·1)/6) = (2,667; 0,333)
    assert nu.cg_da_polilinha([(0, 0), (4, 0), (4, 2)]) == pytest.approx((8 / 3, 1 / 3))


def test_renumerar_no_edificio_sem_repetir_e_com_desfazer():
    from tools.exemplo_3d import edificio_exemplo
    e = edificio_exemplo()
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    for p in e.pilares:                                   # bagunça os títulos
        p.nome = "P99" if p is e.pilares[0] else f"P{len(p.id) % 7 + 1}"
    dif = nu.renumerar(e, "Pilar")
    cm.aplicar(e, dif)
    nomes = [p.nome for p in e.pilares]
    assert sorted(nomes, key=lambda n: int(n[1:])) == [f"P{k}" for k in range(1, len(e.pilares) + 1)]
    # o P1 é o de cima à esquerda (maior y, menor x entre eles)
    p1 = next(p for p in e.pilares if p.nome == "P1")
    cgs = {p.id: nu.cg_do_pilar(p) for p in e.pilares}
    topo = max(c[1] for c in cgs.values())
    assert cgs[p1.id] == pytest.approx(min((c for c in cgs.values() if abs(c[1] - topo) <= 0.1), key=lambda c: c[0]))
    cm.reverter(e, dif)
    assert e.pilares[0].nome == "P99"
    for tipo_el, lista in (("Viga", tipo.vigas), ("Laje", tipo.lajes)):
        cm.aplicar(e, nu.renumerar(e, tipo_el, tipo.id))
        assert len({x.nome for x in lista}) == len(lista)
    assert nu.renumerar(e, "Laje", tipo.id).vazia            # já numeradas: nada muda
    with pytest.raises(cm.ComandoRecusado):
        nu.renumerar(e, "Viga", "")


def test_renumerar_pela_janela_com_desfazer(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from tools.exemplo_3d import edificio_exemplo
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    e = edificio_exemplo()
    janela.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    e.pilares[0].nome, e.pilares[1].nome = e.pilares[1].nome, e.pilares[0].nome
    antes = [p.nome for p in e.pilares]
    janela.registro.executar("pilares.renumerar")
    assert [p.nome for p in e.pilares] != antes and len({p.nome for p in e.pilares}) == len(e.pilares)
    janela.pilha_desfazer.undo()
    assert [p.nome for p in e.pilares] == antes
    textos = [a.text() for a in janela.menu_renumerar().actions()]
    assert textos == ["Pilares do edifício pelo CG", "Vigas do pavimento pelo CG", "Lajes do pavimento pelo CG"]
