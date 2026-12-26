"""K.2e2 (decisão do Eng. Rodrigo, 11/11/2026 22h12, "Um edifício por corpo"): cada corpo separado por junta é um
edifício do projeto, com o seu pórtico; corpos e juntas dentro de um edifício só geram aviso (D-82)."""
from __future__ import annotations

from estructo.analitico import portico
from estructo.modelo import Corpo, Junta
from tests.test_portico_espacial import _portico_simples


def test_dois_edificios_dois_porticos_independentes():
    proj, ed1, p1, _p2, _v1 = _portico_simples()
    proj2, ed2, q1, _q2, _w1 = _portico_simples()
    proj.edificios.append(ed2)
    s1, s2 = portico.gerar(proj, ed1), portico.gerar(proj, ed2)
    assert s1.erros == [] and s2.erros == []
    # mesmas coordenadas (os dois corpos no mesmo lugar do exemplo), mas cada pórtico só tem as barras do seu edifício
    assert s1.barras_de(p1.id) and not s1.barras_de(q1.id)
    assert s2.barras_de(q1.id) and not s2.barras_de(p1.id)
    assert not any(d.codigo == "K2-CORPOS" for d in s1.diagnosticos)


def test_juntas_dentro_do_edificio_so_avisam():
    proj, ed, *_ = _portico_simples()
    a, b = Corpo("A"), Corpo("B")
    ed.corpos += [a, b]
    ed.juntas.append(Junta("J1", a.id, b.id))
    s = portico.gerar(proj, ed)
    aviso = next(d for d in s.diagnosticos if d.codigo == "K2-CORPOS")
    assert aviso.gravidade == "aviso" and "edifício do projeto" in aviso.mensagem and not s.bloqueado


def test_dados_do_edificio_esconde_a_tabela_de_corpos(qtbot):
    from PySide6.QtWidgets import QLabel
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janelas.edificio import JanelaEdificio
    _proj, ed, *_ = _portico_simples()
    j = JanelaEdificio(ed, projeto=Projeto(obra=Obra("O", autores=["A"])))
    qtbot.addWidget(j)
    assert j.grupo_corpos_juntas.isHidden()
    assert "edifício do projeto" in j.findChild(QLabel, "notaCorposJuntas").text()
    ed.corpos.append(Corpo("A"))                                           # arquivo antigo com corpos: continua
    j2 = JanelaEdificio(ed, projeto=Projeto(obra=Obra("O", autores=["A"])))
    qtbot.addWidget(j2)
    assert not j2.grupo_corpos_juntas.isHidden()
