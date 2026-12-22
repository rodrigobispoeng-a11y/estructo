"""MS.1 (11/12/2026, «Zerar os travamentos do modelador»): o que o comando de modelagem refazia sem precisar.

- Emendas do 3D (`encontros.marcar_emendas`): guardadas pelo valor da planta e com triagem por caixas; oráculo = a regra
  de sempre escrita por extenso aqui (todos os lados de todos os vizinhos, todos os furos), sem triagem nem memória.
- Diferença que não muda nenhum campo (grip solto no mesmo ponto) não executa.
- Seção que o lançamento põe no catálogo não remonta as vistas.
- Depois de desfazer, a validação que a tela faz fica guardada para o próximo comando; a consistência da planta da
  validação do comando serve aos marcadores.
- Planta escondida atrás de outra aba só se redesenha ao aparecer.
"""
from __future__ import annotations

import math

import pytest

from estructo.geometria import encontros as en
from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import Prisma


# --- oráculo das emendas: a regra de 27/11/2026, sem triagem -----------------------------------------------------------

def _dentro_por_extenso(ponto, q) -> bool:
    if pg.ponto_no_poligono(ponto, q.contorno) != pg.DENTRO:
        return False
    return all(pg.ponto_no_poligono(ponto, f) == pg.FORA for f in q.furos)


def _marcas_por_extenso(p, acima, abaixo) -> frozenset:
    marcas = set()
    for ia, anel in enumerate(en._aneis_da_malha(p)):
        m = len(anel)
        for i in range(m):
            a, b = anel[i], anel[(i + 1) % m]
            comp = math.dist(a, b)
            if comp < 1e-9:
                continue
            meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            dentro = (meio[0] - (b[1] - a[1]) / comp * 1e-3, meio[1] + (b[0] - a[0]) / comp * 1e-3)
            for cota, vizinhos in (("z1", acima), ("z0", abaixo)):
                for q in vizinhos:
                    lados = [(an[j], an[(j + 1) % len(an)]) for an in en._aneis_da_malha(q) for j in range(len(an))]
                    if any(en._contido(a, b, c, d) for c, d in lados) and _dentro_por_extenso(dentro, q):
                        marcas.add((ia, i, cota))
                        break
    return frozenset(marcas)


def _quadrado(x, y, lado):
    return ((x, y), (x + lado, y), (x + lado, y + lado), (x, y + lado))


def _nervurada(n=12, deslocar=0.0):
    """Capa sem furos sobre a região das nervuras com n × n cubetas (como a laje nervurada vira prismas no 3D), mais um
    trecho de nervuras com as mesmas cubetas abaixo, para as duas cotas."""
    contorno = ((0.0, 0.0), (0.8 * n, 0.0), (0.8 * n, 0.8 * n), (0.0, 0.8 * n))
    furos = tuple(_quadrado(0.1 + 0.8 * i + deslocar, 0.1 + 0.8 * j, 0.6) for i in range(n) for j in range(n))
    nervuras = Prisma("L:nervuras", "L", "Laje", "pav", 1, contorno, furos, 0.0, 0.25)
    capa = Prisma("L:capa", "L", "Laje", "pav", 1, contorno, (), 0.25, 0.30)
    # vizinho abaixo com metade das cubetas (lados que coincidem e lados que não)
    meio = Prisma("L:baixo", "L", "Laje", "pav", 1, contorno, furos[: len(furos) // 2], -0.2, 0.0)
    return nervuras, capa, meio


@pytest.mark.parametrize("deslocar", [0.0, 0.05])
def test_emendas_iguais_a_regra_por_extenso(deslocar):
    nervuras, capa, baixo = _nervurada(deslocar=deslocar)
    esperado = _marcas_por_extenso(nervuras, [capa], [baixo])
    assert esperado                               # o caso tem emendas de verdade (lados do contorno)
    obtido = en._marcas_de_emenda(nervuras.contorno, nervuras.furos, ((capa.contorno, capa.furos),),
                                  ((baixo.contorno, baixo.furos),))
    assert obtido == esperado
    esperado_capa = _marcas_por_extenso(capa, [], [nervuras])
    assert en._marcas_de_emenda(capa.contorno, capa.furos, (), ((nervuras.contorno, nervuras.furos),)) == esperado_capa


def test_marcar_emendas_guarda_pela_planta():
    """A mesma planta em outra cota (pavimento tipo repetido) não refaz a conta."""
    en._marcas_de_emenda.cache_clear()
    nervuras, capa, _ = _nervurada(n=6)
    saida = {"L": [nervuras, capa]}
    en.marcar_emendas(saida, [])
    feitas = en._marcas_de_emenda.cache_info().misses
    outra = {"L": [Prisma("L:nervuras", "L", "Laje", "pav2", 1, nervuras.contorno, nervuras.furos, 3.0, 3.25),
                   Prisma("L:capa", "L", "Laje", "pav2", 1, capa.contorno, (), 3.25, 3.30)]}
    en.marcar_emendas(outra, [])
    assert en._marcas_de_emenda.cache_info().misses == feitas
    assert outra["L"][0].emendas == saida["L"][0].emendas and outra["L"][1].emendas == saida["L"][1].emendas


def test_furo_vazio_e_ponto_na_borda_do_furo():
    """Triagem dos furos pela caixa com a folga do `ponto_no_poligono`: ponto sobre o lado do furo (BORDA) e furo
    degenerado dão o mesmo que a conta por extenso."""
    contorno = _quadrado(0.0, 0.0, 10.0)
    furos = tuple(_quadrado(1.0 + i, 1.0, 0.5) for i in range(9)) + ((),)
    q = Prisma("Q", "Q", "Laje", "pav", 1, contorno, furos, 0.0, 1.0)
    pontos = [(1.0, 1.2), (1.25, 1.25), (1.5, 1.0), (1.5 + 1e-7, 1.2), (5.0, 5.0), (9.9, 9.9), (2.2, 1.2)]
    assert en._dentro_varios(pontos, q, {}) == [_dentro_por_extenso(pt, q) for pt in pontos]


# --- diferença sem mudança --------------------------------------------------------------------------------------------

def _edificio_com_viga():
    from estructo.modelo import Obra, Projeto, adicionar_edificio
    from tests.test_elementos_fisicos import _modelo, _pav
    projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    ed = adicionar_edificio(projeto, _modelo())
    viga = _pav(ed, "Tipo").vigas[0]
    return projeto, ed, viga


def test_diferenca_sem_mudanca():
    from estructo.modelo import comandos as cm
    _projeto, ed, viga = _edificio_com_viga()
    assert cm.mover(ed, [viga.id], 0.0, 0.0).sem_mudanca
    assert not cm.mover(ed, [viga.id], 0.01, 0.0).sem_mudanca
    assert not cm.Diferenca("vazia", ed.id).sem_mudanca         # vazia: o caminho de sempre decide


def test_validar_agora_vale_como_antes_do_proximo_comando():
    from estructo.modelo import comandos as cm
    projeto, ed, viga = _edificio_com_viga()
    h = cm.Historico(projeto)
    h.executar(cm.mover(ed, [viga.id], 0.1, 0.0))
    h.desfazer()
    assert h._erros_guardados(False) is None          # desfazer não valida
    h.validar_agora()
    guardados = h._erros_guardados(False)
    assert guardados is not None and guardados == cm._erros(projeto, False)
    assert h.problemas() is not None


def test_consistencia_do_comando_vale_so_sem_mudanca_depois():
    from estructo.modelo import comandos as cm
    from estructo.modelo import consistencia_planta as cp
    projeto, ed, viga = _edificio_com_viga()
    h = cm.Historico(projeto)
    h.executar(cm.mover(ed, [viga.id], 0.1, 0.0))
    memo = h.memo_consistencia()
    assert memo.get(id(ed), (None,))[0] is ed
    assert memo[id(ed)][1] == cp._ocorrencias(ed)
    h.desfazer()
    assert h.memo_consistencia() == {}


# --- janela: catálogo de seções e planta escondida ---------------------------------------------------------------------

def test_secao_no_catalogo_nao_remonta_as_vistas(qtbot, monkeypatch):
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.catalogo_secoes import secao_do_lancamento
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.secoes import SubstituirSecoes
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    janela.projeto = Projeto(obra=Obra("Obra", autores=["A"]))
    remontou = []
    monkeypatch.setattr(janela, "_aplicar_estilo_planta", lambda: remontou.append(1))
    secao, _ = secao_do_lancamento(janela.projeto.secoes, 0.2, 0.5, "V")
    janela._configurar(SubstituirSecoes(janela.projeto, [*janela.projeto.secoes, secao]))
    assert remontou == []
    janela.pilha_configuracoes.undo()
    assert remontou == []

    class Outro(SubstituirSecoes):
        muda_vistas = True
    janela._configurar(Outro(janela.projeto, list(janela.projeto.secoes)))
    assert remontou == [1]


def test_planta_escondida_redesenha_ao_aparecer(qtbot, monkeypatch):
    from PySide6.QtWidgets import QLabel, QTabWidget

    from estructo_ui.planta import VistaPlanta
    _projeto, ed, viga = _edificio_com_viga()
    abas = QTabWidget()
    qtbot.addWidget(abas)
    planta = VistaPlanta(None)
    abas.addTab(planta, "Planta")
    abas.addTab(QLabel("outra"), "Outra")
    abas.show()
    from tests.test_elementos_fisicos import _pav
    planta.carregar(ed, _pav(ed, "Tipo").id)
    abas.setCurrentIndex(1)
    assert not planta.isVisible()
    feitos = []
    original = planta.redesenhar
    monkeypatch.setattr(planta, "redesenhar", lambda *a: (feitos.append(1), original(*a)))
    from estructo.modelo import comandos as cm
    dif = cm.mover(ed, [viga.id], 0.0, 0.3)
    cm.aplicar(ed, dif)
    planta.aplicar(dif)
    assert feitos == []                                  # escondida: só anota
    abas.setCurrentIndex(0)
    assert feitos == [1]
    assert planta.figuras == planta._figuras_do_pavimento()
