"""Q.8b5: tipo dos nós (CCC, CCT, CTT) e eixos x, y, z no 3D do visualizador do bloco. A classe e a taxa vêm da
verificação dos nós (`nos.verificar`, testada com oráculo próprio no Q.5f); aqui se confere que o 3D mostra a mesma
classe em cada nó, um rótulo por pilar com a maior taxa, rótulo nos nós de estaca que não atendem e o triedro."""
from __future__ import annotations

import pytest


def _textos(atores):
    from vtkmodules.vtkRenderingCore import vtkBillboardTextActor3D
    return [a.GetInput() for a in atores if isinstance(a, vtkBillboardTextActor3D)]


@pytest.fixture()
def vis(qtbot):
    from estructo import unidades as un
    from estructo_ui.blocos.visualizador import exemplo
    un.definir_apresentacao(un.PERFIS["TQS"])
    v = exemplo()
    qtbot.addWidget(v)
    yield v
    un.definir_apresentacao()


def test_classes_dos_nos_iguais_a_verificacao(vis):
    esperado = {n.id: (n.classe, n.taxa) for n in vis.verificacao.nos}
    assert vis.vista3d.classes_nos == esperado and esperado
    assert {c for c, _ in esperado.values()} <= {"CCC", "CCT", "CTT"}


def test_rotulos_um_por_pilar_e_so_estacas_que_nao_atendem(vis):
    from estructo import unidades as un
    textos = _textos(vis.vista3d._atores(vis.vista3d.cena))
    nos = vis.verificacao.nos
    pior_p1 = max(n.taxa for n in nos if n.id.startswith("P1."))
    assert sum(t.startswith("P1 ") for t in textos) == 1
    assert f"P1 CCC {un.formatar_numero(pior_p1, 2)}" in textos
    for n in nos:
        if n.tipo != "estaca":
            continue
        rotulado = any(t.startswith(f"{n.id} ") for t in textos)
        assert rotulado == (not n.atende)


def test_esferas_e_triedro_pelas_camadas(vis):
    from vtkmodules.vtkRenderingAnnotation import vtkAxesActor
    v3 = vis.vista3d
    atores = v3._atores(v3.cena)
    assert any(isinstance(a, vtkAxesActor) for a in atores)
    n_com = len(atores)
    vis.camadas["tipo_nos"].setChecked(False)
    vis.camadas["triedro"].setChecked(False)
    atores = v3._atores(v3.cena)
    assert not any(isinstance(a, vtkAxesActor) for a in atores)
    rotulos_nos = sum(1 for t in _textos(atores) if t.startswith("P1 "))
    assert rotulos_nos == 0
    assert n_com - len(atores) >= len(vis.verificacao.nos) + 1      # uma esfera por nó + o triedro
