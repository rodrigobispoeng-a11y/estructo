"""IU.F98 (14/12/2026, cortar os tempos do modelador): os grupos de carga iguais ficam na cena no redesenho por partes.

Antes, todo comando tirava da cena os ~160 grupos de carga do OBRA-7 TÉRREO (iam no `resto`) e os punha de volta: a
região a repintar pegava a planta inteira. Agora o grupo igual não sai da cena; só o que mudou ou sumiu sai.

Oráculo: a mesma planta desenhada inteira numa vista nova (o retrato do MS.2: tipo, Z, dados, caixa, caneta, pincel e
texto de cada item, na ordem de empilhamento), depois de cada comando, desfazer e troca de pavimento (a cena de cada
pavimento guardada pelo M2b leva as cargas dela).
"""
from __future__ import annotations

import pytest

from tests.test_cena_por_pavimento_m2b import _conferir, _vista
from tests.test_planta_por_partes_ms2 import EXEMPLO


def _mover(h, ed, ident):
    """Move o elemento 3 cm (na direção que a consistência aceitar)."""
    from estructo.modelo import comandos as cm
    for dx, dy in ((0.0, 0.03), (0.03, 0.0), (0.0, -0.03), (-0.03, 0.0)):
        try:
            return h.executar(cm.mover(ed, [ident], dx, dy))
        except cm.ComandoRecusado:
            continue
    raise AssertionError("nenhum movimento aceito")


@pytest.fixture()
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def _pavimentos(ed):
    cheios = sorted(ed.pavimentos, key=lambda p: -(len(p.vigas) + len(p.lajes)))
    return [p for p in cheios if p.vigas][:2]


def _carregar(h, ed, pav):
    """Cargas em todas as vigas do pavimento (cada viga, um grupo próprio) e uma pontual."""
    from estructo.modelo import comandos as cm
    from estructo.modelo.elementos import CargaAplicada
    for v in pav.vigas:
        h.executar(cm.alterar(ed, v.id, cargas=[*v.cargas, CargaAplicada(valor=10.0)]))


def _itens_de_carga(vista):
    return [i for i in vista.cena.items() if str(i.data(1) or "").startswith("carga_")]


def test_grupos_iguais_nao_saem_da_cena(qtbot, obra):
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    a, _b = _pavimentos(ed)
    h = cm.Historico(obra)
    _carregar(h, ed, a)
    vista = _vista(qtbot, ed, a.id)
    vista.redesenhar()                                  # o 1º redesenho por partes guarda os grupos
    antes = _itens_de_carga(vista)
    assert len(antes) >= len(a.vigas)
    tirados = []
    original = vista.cena.removeItem

    def espiar(item):
        tirados.append(item)
        return original(item)
    vista.cena.removeItem = espiar
    pilar = next(p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras))
    vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0)))
    _conferir(qtbot, vista, "mover pilar")
    mexidas = {id(i) for i in tirados}
    ficaram = [i for i in antes if id(i) not in mexidas]
    assert ficaram and all(i.scene() is vista.cena for i in ficaram)
    # só saem os grupos das vigas que o pilar mexeu (as vigas que chegam nele mudam o eixo); o resto nem sai da cena
    assert len(ficaram) > len(antes) // 2, (len(ficaram), len(antes))
    viga = a.vigas[len(a.vigas) // 2]
    vista.aplicar(_mover(h, ed, viga.id))
    _conferir(qtbot, vista, "mover viga carregada")
    vista.aplicar(h.executar(cm.alterar(ed, viga.id, cargas=[])))
    _conferir(qtbot, vista, "tirar a carga da viga")
    for passo in ("desfazer", "desfazer", "refazer"):
        vista.aplicar(h.desfazer() if passo == "desfazer" else h.refazer())
        _conferir(qtbot, vista, passo)


def test_troca_de_pavimento_nao_duplica_cargas(qtbot, obra):
    """A cena guardada de cada pavimento leva os grupos dela: voltar e comandar não deixa grupo velho na cena."""
    from estructo.modelo import comandos as cm
    ed = obra.edificios[0]
    a, b = _pavimentos(ed)
    h = cm.Historico(obra)
    _carregar(h, ed, a)
    _carregar(h, ed, b)
    vista = _vista(qtbot, ed, a.id)
    vista.redesenhar()
    pilar = next(p for p in ed.pilares if any(f.elemento_id == p.id and f.camada == "ativo" for f in vista.figuras))
    passos = [
        ("move o pilar em A", lambda: vista.aplicar(h.executar(cm.mover(ed, [pilar.id], 0.05, 0.0)))),
        ("vai a B", lambda: vista.definir_pavimento(b.id)),
        ("move uma viga de B", lambda: vista.aplicar(_mover(h, ed, b.vigas[0].id))),
        ("volta a A", lambda: vista.definir_pavimento(a.id)),
        ("move a viga de A", lambda: vista.aplicar(_mover(h, ed, a.vigas[-1].id))),
        ("desfaz em A", lambda: vista.aplicar(h.desfazer())),
        ("volta a B", lambda: vista.definir_pavimento(b.id)),
        ("desfaz em B", lambda: vista.aplicar(h.desfazer())),
        ("volta a A de novo", lambda: vista.definir_pavimento(a.id)),
    ]
    for nome, passo in passos:
        passo()
        _conferir(qtbot, vista, nome)
