"""N.5 (ADR-0020): união, diferença e interseção dos sólidos de volumetria.

Oráculos à mão (m³), independentes do kernel:
- Caixas A = 4 × 2 × 3 em (0, 0) e B = 2 × 2 × 3 em (2, 1). Em x, A vai de −2 a 2 e B de 1 a 3 (1 em comum); em y, A de
  −1 a 1 e B de 0 a 2 (1 em comum); em z, os 3 m. A∩B = 1·1·3 = 3; A∪B = 24 + 12 − 3 = 33; A−B = 24 − 3 = 21; B−A = 9.
- Laje 4 × 4 × 0,2 com furo passante de raio 0,5: 3,2 − π·0,25·0,2. Com furo só até o meio: 3,2 − π·0,25·0,1.
- Caixa 2 × 2 × 1 menos o cone de raio 1 e altura 1 de mesma base: 4 − π/3.
- Paredes de caixa d'água: caixa 2 × 2 × 1 menos a caixa 1,6 × 1,6 × 1 com o fundo 0,2 acima: 4 − 1,6²·0,8 = 1,952.
Mover, girar e espelhar o composto e depois separar tem de dar o mesmo que fazer isso em cada sólido (os
comandos dos sólidos simples já têm oráculo próprio, N.3). A escala tem oráculo à mão.
"""
from __future__ import annotations

import copy
import dataclasses
import math

import pytest

from estructo.geometria import booleanas
from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import volumetria as vol
from estructo.modelo.arquivo_provisorio import abrir, salvar
from tests.test_elementos_fisicos import _modelo, _pav

A = dict(tipo="Caixa", largura=4.0, profundidade=2.0, altura=3.0)
B = dict(tipo="Caixa", origem=(2.0, 1.0), largura=2.0, profundidade=2.0, altura=3.0)
LAJE = dict(tipo="Caixa", largura=4.0, profundidade=4.0, altura=0.2)
CAIXA = dict(tipo="Caixa", largura=2.0, profundidade=2.0, altura=1.0)


@pytest.fixture
def ctx():
    projeto = Projeto(obra=Obra())
    e = _modelo()
    adicionar_edificio(projeto, e)
    return projeto, e, cmd.Historico(projeto), _pav(e, "Tipo")


def _criar(ctx, *campos):
    _, e, h, tipo = ctx
    ids = []
    for c in campos:
        h.executar(vol.criar_volumetria(e, tipo.id, **c))
        ids.append(tipo.volumetria[-1].id)
    return ids


def _combinar(ctx, operacao, *campos, **extra):
    _, e, h, tipo = ctx
    ids = _criar(ctx, *campos)
    h.executar(vol.combinar_volumetria(e, ids, operacao, **extra))
    return tipo.volumetria[-1]


def _fechada(vert, faces) -> bool:
    """Toda aresta aparece duas vezes, uma em cada sentido."""
    lados = [(f[i], f[(i + 1) % 3]) for f in faces for i in range(3)]
    return len(set(lados)) == len(lados) and all((b, a) in set(lados) for a, b in lados)


@pytest.mark.parametrize("operacao, a, b, volume, caixa", [
    ("União", A, B, 33.0, (-2, -1, 0, 3, 2, 3)),
    ("Diferença", A, B, 21.0, (-2, -1, 0, 2, 1, 3)),
    ("Diferença", B, A, 9.0, (1, 0, 0, 3, 2, 3)),
    ("Interseção", A, B, 3.0, (1, 0, 0, 2, 1, 3)),
    ("Diferença", LAJE, dict(tipo="Cilindro", raio=0.5, altura=1.0, cota_base=-0.5), 3.2 - math.pi * 0.05,
     (-2, -2, 0, 2, 2, 0.2)),
    ("Diferença", LAJE, dict(tipo="Cilindro", raio=0.5, altura=1.0, cota_base=0.1), 3.2 - math.pi * 0.025,
     (-2, -2, 0, 2, 2, 0.2)),
    ("Diferença", CAIXA, dict(tipo="Cone", raio=1.0, altura=1.0), 4 - math.pi / 3, (-1, -1, 0, 1, 1, 1)),
    ("Diferença", CAIXA, dict(tipo="Caixa", largura=1.6, profundidade=1.6, altura=1.0, cota_base=0.2), 1.952,
     (-1, -1, 0, 1, 1, 1)),
    # o cone é o corpo de revolução do perfil que toca o eixo: o mesmo resultado
    ("Interseção", CAIXA, dict(tipo="Revolução", perfil=[(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]), math.pi / 3,
     (-1, -1, 0, 1, 1, 1)),
    # varredura de 4 m, seção 0,2 × 0,2, dentro da laje: 0,04 · 4
    ("Interseção", LAJE, dict(tipo="Varredura", caminho=[(-3.0, 0.0), (3.0, 0.0)],
                              secao=[(-0.1, 0.0), (0.1, 0.0), (0.1, 0.2), (-0.1, 0.2)]), 0.16,
     (-2, -0.1, 0, 2, 0.1, 0.2)),
])
def test_volume_e_caixa_a_mao(ctx, operacao, a, b, volume, caixa):
    obj = _combinar(ctx, operacao, a, b)
    curvo = b["tipo"] in ("Cilindro", "Cone", "Revolução")
    assert gv.volume(obj) == pytest.approx(volume, rel=1e-4 if curvo else 1e-9)
    assert gv.caixa_envolvente(obj) == pytest.approx(caixa, abs=1e-9)
    assert gv.cotas(obj, 10.0) == pytest.approx((10.0 + caixa[2], 10.0 + caixa[5]))
    vert, faces = gv.malha(obj, 10.0)
    assert _fechada(vert, faces) and gv.volume_da_malha(vert, faces) > 0


def test_diferenca_de_tres_e_uniao_encostada(ctx):
    # laje menos dois furos quadrados de 1 × 1; e duas caixas que só encostam numa face: sem parede interna
    furo = dict(tipo="Caixa", largura=1.0, profundidade=1.0, altura=1.0, cota_base=-0.5)
    obj = _combinar(ctx, "Diferença", LAJE, dict(furo, origem=(-1.0, 0.0)), dict(furo, origem=(1.0, 0.0)))
    assert gv.volume(obj) == pytest.approx(3.2 - 2 * 0.2)
    aneis = gv.projecao_planta(obj)
    assert len(aneis) == 3 and max(abs(x) for x, _ in aneis[0]) == pytest.approx(2.0)   # o contorno de fora primeiro
    par = _combinar(ctx, "União", CAIXA, dict(CAIXA, origem=(2.0, 0.0)))
    vert, faces = gv.malha(par)
    assert gv.volume(par) == pytest.approx(8.0)
    assert not [f for f in faces if all(vert[i][0] == pytest.approx(1.0) for i in f)]


def test_inclusao_exclusao_com_solidos_girados(ctx):
    """V(A∪B) = V(A) + V(B) − V(A∩B) e V(A−B) = V(A) − V(A∩B), com a mesma discretização."""
    a = dict(tipo="Cone", raio=1.0, raio_topo=0.4, altura=2.0, origem=(0.3, 0.1), angulo=0.3)
    b = dict(tipo="Extrusão", contorno=[(0.0, 0.0), (3.0, 0.0), (0.5, 1.5)], altura=1.3, cota_base=0.4, angulo=0.7)
    v = {op: gv.volume(_combinar(ctx, op, a, b)) for op in vol.OPERACOES}
    va, vb = 2 * math.pi / 3 * (1 + 0.4 + 0.16), 2.25 * 1.3
    assert v["União"] == pytest.approx(va + vb - v["Interseção"], rel=1e-4)
    assert v["Diferença"] == pytest.approx(va - v["Interseção"], rel=1e-4)


def test_combinar_separar_e_desfazer(ctx):
    _, e, h, tipo = ctx
    ids = _criar(ctx, dict(A, nome="Bloco", material="Concreto", atributos={"Código": "7"}), B,
                 dict(CAIXA, origem=(50.0, 50.0)))
    antes = copy.deepcopy(tipo.volumetria)
    h.executar(vol.combinar_volumetria(e, ids[:2], "Diferença"))
    assert len(tipo.volumetria) == 2
    comp = tipo.volumetria[-1]
    assert (comp.tipo, comp.nome, comp.material, comp.atributos) == ("Composto", "Bloco", "Concreto", {"Código": "7"})
    assert comp.descricao() == "Diferença de 2 sólidos"
    h.desfazer()
    assert tipo.volumetria == antes
    h.refazer()
    h.executar(vol.separar_volumetria(e, [comp.id]))
    sem_revisao = lambda lista: {o.id: dataclasses.replace(o, revisao=0) for o in lista}   # noqa: E731
    assert sem_revisao(tipo.volumetria) == sem_revisao(antes)      # os mesmos sólidos, no mesmo lugar


@pytest.mark.parametrize("acao", [
    lambda e, ids: cmd.mover(e, ids, 3.0, -2.0),
    lambda e, ids: cmd.girar(e, ids, (1.0, 1.0), math.radians(37.0)),
    lambda e, ids: cmd.espelhar(e, ids, (0.0, 3.0), (5.0, 1.0), apagar_originais=True),
], ids=["mover", "girar", "espelhar"])
def test_editar_o_composto_e_editar_cada_solido(ctx, acao):
    _, e, h, tipo = ctx
    campos = (dict(LAJE, origem=(1.0, 0.5), angulo=0.4),
              dict(tipo="Revolução", origem=(1.5, 0.5), angulo=0.2, angulo_revolucao=2.0,
                   perfil=[(0.2, 0.1), (1.0, 0.1), (0.6, 0.4)]),
              dict(tipo="Varredura", origem=(0.0, 0.0), angulo=0.1, caminho=[(0.0, 0.0), (2.0, 0.0), (2.0, 1.0)],
                   secao=[(0.0, 0.05), (0.3, 0.05), (0.3, 0.15)]),
              dict(tipo="Extrusão", contorno=[(0.0, 0.0), (1.0, 0.0), (0.0, 2.0)], altura=0.2))
    ids = _criar(ctx, *campos)
    h.executar(vol.combinar_volumetria(e, ids[:2], "União"))
    h.executar(vol.combinar_volumetria(e, [tipo.volumetria[-1].id, *ids[2:]], "União"))    # composto de composto
    comp = tipo.volumetria[-1]
    v0 = gv.volume(comp)
    h.executar(acao(e, [comp.id]))
    assert gv.volume(tipo.volumetria[-1]) == pytest.approx(v0, rel=1e-9)
    h.executar(vol.separar_volumetria(e, [comp.id]))
    h.executar(vol.separar_volumetria(e, [o.id for o in tipo.volumetria if o.tipo == "Composto"]))
    juntos = {o.id: copy.deepcopy(o) for o in tipo.volumetria}
    assert set(juntos) == set(ids)
    for _ in range(5):                              # volta aos sólidos soltos e edita um por um
        h.desfazer()
    h.executar(acao(e, ids))
    assert {o.id for o in tipo.volumetria} == set(ids)
    for o in tipo.volumetria:
        (va, fa), (vb, fb) = gv.malha(o), gv.malha(juntos[o.id])
        assert [c for v in va for c in v] == pytest.approx([c for v in vb for c in v], abs=1e-9) and fa == fb


def test_escala_dentro_do_composto_e_homotetia(ctx):
    """Tudo o que está dentro cresce em volta da base do composto: o vão entre as peças também (à mão: laje de 0,2 com
    caixa apoiada em 0,2 → 0,5 e 0,5 na escala 2,5; revolução com fundo em 0,1 → 0,25)."""
    _, e, h, tipo = ctx
    comp = _combinar(ctx, "União", LAJE, dict(CAIXA, cota_base=0.2),
                     dict(tipo="Revolução", origem=(5.0, 0.0), perfil=[(0.0, 0.1), (1.0, 0.1), (0.0, 0.4)]))
    h.executar(cmd.escalar(e, [comp.id], (0.0, 0.0), 2.5))
    h.executar(vol.separar_volumetria(e, [comp.id]))
    laje, caixa, rev = tipo.volumetria
    assert gv.cotas(laje) == pytest.approx((0.0, 0.5)) and gv.cotas(caixa) == pytest.approx((0.5, 3.0))
    assert gv.cotas(rev) == pytest.approx((0.25, 1.0)) and rev.origem == pytest.approx((12.5, 0.0))


def test_escala_mantem_o_fundo_do_composto(ctx):
    """Composto de −1 a 3 (a peça de baixo é outro composto, de −1 a 0): na escala 2, de −1 a 7, volume × 8."""
    _, e, h, tipo = ctx
    baixo = _combinar(ctx, "União", dict(CAIXA, nome="X"), dict(CAIXA, cota_base=-1.0))
    a, = _criar(ctx, A)
    h.executar(vol.combinar_volumetria(e, [a, baixo.id], "União"))
    comp = tipo.volumetria[-1]
    v0 = gv.volume(comp)
    assert gv.cotas(comp) == pytest.approx((-1.0, 3.0))
    h.executar(cmd.escalar(e, [comp.id], (0.0, 0.0), 2.0))
    comp = tipo.volumetria[-1]
    assert gv.cotas(comp) == pytest.approx((-1.0, 7.0)) and gv.volume(comp) == pytest.approx(8 * v0)


def test_partes_soltas_entram_na_caixa_do_3d(ctx):
    _, e, h, tipo = ctx
    comp = _combinar(ctx, "União", CAIXA, dict(CAIXA, origem=(10.0, 0.0)))
    s = gv.solidos_volumetria_do_elemento(e, comp.id)[0]
    assert (s.caixa[0], s.caixa[3], s.centroide[0]) == pytest.approx((-1.0, 11.0, 5.0))


def test_copia_de_composto_nao_volta_ao_grupo_original(ctx):
    _, e, h, tipo = ctx
    comp = _combinar(ctx, "União", dict(A, grupo="G1"), dict(B, grupo="G1"))
    h.executar(cmd.copiar(e, [comp.id], 30.0, 0.0))
    h.executar(vol.separar_volumetria(e, [o.id for o in tipo.volumetria]))
    assert [len(vol.ids_do_grupo(e, [o.id])) for o in tipo.volumetria] == [2, 2, 2, 2]


def test_sem_o_modulo_fica_sem_desenho_e_a_consistencia_acusa(ctx, monkeypatch):
    import sys
    _, e, h, tipo = ctx
    comp = _combinar(ctx, "União", A, B)
    booleanas._memoria.clear()
    monkeypatch.setitem(sys.modules, "manifold3d", None)
    assert gv.solidos_volumetria_do_elemento(e, comp.id) == []
    assert any("manifold3d" in m for _, m in vol.problemas_volumetria(comp))


def test_copia_separada_ganha_ids_e_nomes_novos(ctx):
    _, e, h, tipo = ctx
    comp = _combinar(ctx, "União", A, B)
    h.executar(cmd.copiar(e, [comp.id], 20.0, 0.0))
    h.executar(vol.separar_volumetria(e, [o.id for o in tipo.volumetria]))
    assert len(tipo.volumetria) == 4
    assert len({o.id for o in tipo.volumetria}) == 4 and len({o.nome for o in tipo.volumetria}) == 4


def test_recusas(ctx):
    _, e, h, tipo = ctx
    a, b, longe = _criar(ctx, A, B, dict(CAIXA, origem=(50.0, 50.0)))
    for ids, op, trecho in (([a], "União", "dois sólidos"), ([a, b], "Soma", "operação desconhecida"),
                            ([a, longe], "Interseção", "não deixa nenhum"), ([a, longe], "Diferença", "nenhum dos"),
                            ([a, e.pilares[0].id], "União", "não é objeto de volumetria")):
        with pytest.raises(cmd.ComandoRecusado, match=trecho):
            vol.combinar_volumetria(e, ids, op)
    outra = next(p for p in e.pavimentos if p.id != tipo.id)
    h.executar(vol.criar_volumetria(e, outra.id, **CAIXA))
    with pytest.raises(cmd.ComandoRecusado, match="mesma planta"):
        vol.combinar_volumetria(e, [a, outra.volumetria[-1].id], "União")
    with pytest.raises(cmd.ComandoRecusado, match="nenhum sólido composto"):
        vol.separar_volumetria(e, [a])
    with pytest.raises(cmd.ComandoRecusado, match="dois sólidos"):       # composto não nasce do zero
        vol.criar_volumetria(e, tipo.id, "Composto", operacao="União")
    # a caixa inteira dentro da que corta: não sobra nada
    grande = _criar(ctx, dict(tipo="Caixa", largura=9.0, profundidade=9.0, altura=9.0, cota_base=-1.0))[0]
    with pytest.raises(cmd.ComandoRecusado, match="não deixa nenhum"):
        vol.combinar_volumetria(e, [a, grande], "Diferença")


def test_trocar_a_operacao_do_composto(ctx):
    _, e, h, tipo = ctx
    comp = _combinar(ctx, "União", A, B)
    h.executar(vol.alterar_volumetria(e, comp.id, operacao="Interseção"))
    assert gv.volume(tipo.volumetria[-1]) == pytest.approx(3.0)


def test_grava_e_abre(ctx, tmp_path):
    projeto, e, h, tipo = ctx
    comp = _combinar(ctx, "União", A, B)
    h.executar(vol.combinar_volumetria(e, [comp.id, *_criar(ctx, dict(CAIXA, cota_base=2.5))], "Diferença"))
    salvar(projeto, tmp_path / "p.estr")
    lido = _pav(abrir(tmp_path / "p.estr").edificios[0], "Tipo").volumetria
    assert lido == tipo.volumetria and gv.volume(lido[-1]) == pytest.approx(gv.volume(tipo.volumetria[-1]))
    # à mão: a caixa 2 × 2 × 1 entra 0,5 m no topo de A∪B e cobre x, y de −1 a 1: 33 − 2·2·0,5
    assert gv.volume(lido[-1]) == pytest.approx(31.0)


def test_mover_nao_refaz_a_conta(ctx, monkeypatch):
    _, e, h, tipo = ctx
    comp = _combinar(ctx, "União", A, B)
    monkeypatch.setattr(booleanas, "_resultado", lambda *a: pytest.fail("refez a operação"))
    h.executar(cmd.mover(e, [comp.id], 5.0, 0.0))
    assert gv.caixa_envolvente(tipo.volumetria[-1])[0] == pytest.approx(3.0)


def test_enchimento_de_piscina_nao_entra(ctx):
    from types import SimpleNamespace
    _, e, h, tipo = ctx
    comp = _combinar(ctx, "União", dict(A, nome="X"), dict(B, nome="Y"))
    a, b = _criar(ctx, A, B)
    tipo.piscinas.append(SimpleNamespace(nome="PIS1", enchimentos=[b]))
    with pytest.raises(cmd.ComandoRecusado, match="PIS1"):
        vol.combinar_volumetria(e, [a, b], "União")
    tipo.piscinas[-1].enchimentos = [comp.id]
    with pytest.raises(cmd.ComandoRecusado, match="PIS1"):
        vol.separar_volumetria(e, [comp.id])


def test_composto_no_ifc(tmp_path):
    ifcopenshell = pytest.importorskip("ifcopenshell")
    from estructo.modelo.volumetria import ObjetoVolumetria
    from tests.test_volumetria_ifc import _exportar, _psets
    from estructo.bim.leitura_ifc import ler_ifc
    # base do composto em 0,5; a peça de baixo desce 0,2: z de 3,3 (3 + 0,5 − 0,2) a 6,5
    comp = ObjetoVolumetria(nome="Peça", tipo="Composto", operacao="União", origem=(10.0, 20.0), cota_base=0.5,
                            operandos=[ObjetoVolumetria(nome="A", **A), ObjetoVolumetria(nome="B", **dict(B, cota_base=-0.2))])
    caminho, f = _exportar(tmp_path, comp)
    assert ifcopenshell and len(f.by_type("IfcTriangulatedFaceSet")) == 1
    m, = ler_ifc(str(caminho))
    zs, xs = [v[2] for v in m.vertices], [v[0] for v in m.vertices]
    assert (min(zs), max(zs), min(xs), max(xs)) == pytest.approx((3.3, 6.5, 8.0, 13.0))
    el, = f.by_type("IfcBuildingElementProxy")
    p = _psets(el)["Estructo"]
    # V = 24 + 12 − 1·1·2,8 (A de 0 a 3 e B de −0,2 a 2,8)
    assert el.ObjectType == "União" and p["Operação"] == "União: A, B" and p["Volume"] == pytest.approx(33.2)


def test_pela_ia(ctx):
    from estructo.mcp import sessao as ss
    from tests.test_mcp_m2c import _executar
    projeto, e, h, tipo = ctx
    a, b = _criar(ctx, A, B)
    sessao = ss.Sessao(projeto, nivel=ss.NIVEL_EXECUCAO, historico=h)
    _executar(sessao, "combinar_volumetria", {"ids": [a, b], "operacao": "Diferença", "nome": "Peça"})
    comp, = tipo.volumetria
    assert comp.nome == "Peça" and gv.volume(comp) == pytest.approx(21.0)
    from estructo.mcp.previa import _prismas
    s, = _prismas(e, frozenset({comp.id}))           # a prévia no 3D é o sólido com o recorte, não a silhueta cheia
    assert s.volume == pytest.approx(21.0) and s.vertices
    _executar(sessao, "separar_volumetria", {"ids": [comp.id]})
    assert {o.id for o in tipo.volumetria} == {a, b}


# --- tela -----------------------------------------------------------------------------------------------------------
def test_operacoes_pela_janela(qtbot, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    from tests.test_cortes_edicao import _janela
    janela, planta, ed, tipo = _janela(qtbot)
    n = len(tipo.volumetria)
    for c in (B, A):
        janela._executar_dominio(vol.criar_volumetria(ed, tipo.id, **c))
    b, a = tipo.volumetria[n:]
    janela.registro.executar("volumetria.uniao")                       # sem dois sólidos: avisa e não muda
    assert len(tipo.volumetria) == n + 2
    vistos = []
    monkeypatch.setattr(QInputDialog, "getItem", lambda *x: (vistos.append(x[3]) or x[3][0], True))
    janela._selecionar_do_3d(frozenset({a.id, b.id}))
    janela.registro.executar("volumetria.diferenca")
    comp, = tipo.volumetria[n:]
    assert vistos == [[f"{a.nome}: Caixa 400×200×300", f"{b.nome}: Caixa 200×200×300"]]    # o maior primeiro
    assert gv.volume(comp) == pytest.approx(21.0) and set(janela._selecao_3d) == {comp.id}
    from estructo_ui import volumetria as ui
    chaves = {p.chave for p in ui.descricao_para([comp]).propriedades}
    assert {"operacao", "solidos"} <= chaves and not {"largura", "raio", "contorno_texto"} & chaves
    assert "operacao" not in {p.chave for p in ui.descricao_para([a]).propriedades}
    painel = ui.AtributosVolumetria(comp, tipo)
    assert painel.get("solidos") == f"{a.nome} − {b.nome}" and painel.get("volume") == "21,000 m³"
    janela.registro.executar("volumetria.separar")
    assert set(janela._selecao_3d) == {a.id, b.id} == {o.id for o in tipo.volumetria[n:]}
    janela.pilha_desfazer.undo()
    assert [o.id for o in tipo.volumetria[n:]] == [comp.id]
