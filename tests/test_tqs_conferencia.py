"""T.5N2c — conferência lado a lado da armadura do TQS com a armação do Estructo (`tqs.conferencia`).

Oráculo à mão do lado do TQS no B1 sintético (números do B1 do Mod-Padrão, `test_tqs_armadura_blocos.DADOS`), massa
nominal da NBR 7480 (7850 kg/m³ · π · ø² / 4: ø6,3 → 0,24471 kg/m; ø12,5 → 0,96331 kg/m):
- ø6,3: N1 4 × 386 + N3 3 × 143 + N4 7 × 200 (52 × 40 com os ganchos de 135°: 2 · 92 + 2 · 7,97 = 199,9 → 200)
  = 15,44 + 4,29 + 14,00 = 33,73 m → 8,254 kg;
- ø12,5: N2 5 × 193 = 9,65 m → 9,296 kg.
"""
from __future__ import annotations

import pytest
from test_tqs_armadura_blocos import DADOS
from test_tqs_blocos_ldf import _edificio

from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import Ferro
from estructo.tqs import conferencia as cf


def _doc(nome, ferros):
    return dd.DocumentoDesenho(tipo="armadura_fundacao", nome=nome, escala=25.0, niveis=[dd.NivelDesenho(1, "F")],
                               objetos=[dd.ObjetoDesenho(1, ferro=f) for f in ferros])


def _f(marca, phi, q, c, aco="50A"):
    return Ferro(pontos=[(0.0, 0.0), (c / 100.0, 0.0)], bitola=phi, aco=aco, marca=marca, quantidade=q,
                 comprimento_cm=c)


def test_comparar_por_bitola_conta_a_mao():
    t = _doc("B1", [_f(1, 10.0, 4, 200), _f(2, 12.5, 2, 100)])
    e = _doc("B1", [_f(1, 10.0, 2, 200), _f(2, 8.0, 3, 100)])
    c = cf.comparar(t, e, "bloco")
    m10, m125, m8 = (7850 * 3.141592653589793 * (d / 1000) ** 2 / 4 for d in (10.0, 12.5, 8.0))
    por = {x.bitola: (x.kg_tqs, x.kg_estructo) for x in c.linhas}
    assert [x.bitola for x in c.linhas] == ["8", "10", "12.5"]
    assert por["8"][0] == 0.0 and por["12.5"][1] == 0.0
    assert c.kg_tqs == pytest.approx(8 * m10 + 2 * m125)
    assert c.kg_estructo == pytest.approx(4 * m10 + 3 * m8)
    assert c.diferenca == pytest.approx((c.kg_tqs - c.kg_estructo) / c.kg_estructo)
    texto = cf.linhas_da_conferencia([c])
    assert texto[0][0] == "B1 (bloco)" and texto[0][1].startswith("TQS ")
    assert texto[-1][0] == "Total" and all(isinstance(v, str) for _r, v in texto)


def test_bloco_importado_conferido_com_o_estructo():
    from estructo.modelo import Obra, Projeto
    e, _ = _edificio()
    b1 = next(b for b in e.pavimentos[0].blocos if b.nome == "B1")
    b1.armadura_tqs = DADOS
    confs, avisos = cf.conferir(Projeto(obra=Obra("x"), edificios=[e]), e, ("blocos",))
    assert [(c.documento, c.tipo) for c in confs] == [("B1", "bloco")]
    c = confs[0]
    assert c.kg_tqs == pytest.approx(33.73 * 0.244706 + 9.65 * 0.963311, abs=0.01)
    assert c.kg_estructo > 0 and avisos == []
    assert b1.armadura_tqs == DADOS                         # o edifício não muda (a cópia é sem a armadura do TQS)


def test_comando_conferir_com_o_estructo(qtbot):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    janela = JanelaPrincipal()
    qtbot.addWidget(janela)
    assert not janela.comandos_modelador.conferir_tqs()              # sem projeto: só o aviso
    e, _ = _edificio()
    janela.definir_projeto(Projeto(obra=Obra("x"), edificios=[e]))
    assert not janela.comandos_modelador.conferir_tqs()              # sem armadura do TQS: nada a conferir
    next(b for b in e.pavimentos[0].blocos if b.nome == "B1").armadura_tqs = DADOS
    vistos = []
    janela.comandos_modelador.mostrar_consulta = lambda titulo, linhas, nota="": vistos.append((titulo, linhas))
    assert janela.comandos_modelador.conferir_tqs()
    titulo, linhas = vistos[0]
    assert titulo.startswith("Conferir com o Estructo") and linhas[0][0] == "B1 (bloco)"
    assert linhas[0][1].startswith("TQS 17,6 kg × Estructo ")
    from estructo_ui.janelas.consultas import JanelaResultadoConsulta
    tela = JanelaResultadoConsulta(titulo, linhas, "")        # a janela de verdade aceita as linhas
    qtbot.addWidget(tela)
    assert tela.tabela.item(0, 0).text() == "B1 (bloco)"
