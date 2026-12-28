"""PRE.6c: a janela da calculadora da ligação e o caminho pelo modelo. Oráculos: o exemplo da ADR-0022 (αR 0,712, f 0,588, My,lim
311,0 kN·m; conta em `test_ligacao_9062_pre6c.py`), a viga nos consolos (f 0,6447; `test_ligacao_no_modelo_pre6c.py`) e as medidas digitadas."""
import math

import pytest

from estructo import unidades as un
from estructo.modelo import elementos as el
from estructo.modelo import ligacao_calculada as lc
from estructo.modelo import ligacoes_pre_moldadas as lig
from estructo_ui.janelas.calculadora_ligacao import CalculadoraLigacao
from estructo_ui.janelas.esquema_3d import Esquema3D, Linha3D
from tests.test_apoio_viga_pre5b import com_consolos


def _janela(qtbot, **k) -> CalculadoraLigacao:
    j = CalculadoraLigacao(**k)
    qtbot.addWidget(j)
    return j


def _coluna(t, k):
    return {t.item(i, 0).text(): t.item(i, k).text() for i in range(t.rowCount())}


def test_exemplo_da_adr_na_tela(qtbot):
    j = _janela(qtbot)
    j.lef.setValue(7.70)
    j.msd.setValue(un.de_interna(200.0, "momento", j.u_momento))
    assert j.estado.estado == "desatualizado"
    assert j.calcular()
    assert (j.ind_f.valor.text(), j.ind_alfa.valor.text(), j.ind_alfa.detalhe.text()) == ("0,59", "0,71", "ligação semirrígida")
    limite = un.formatar_numero(un.de_interna(0.9 * 4 * math.pi * 1e-4 * 500e3 * 0.55, "momento", j.u_momento), 2)
    assert j.ind_m.valor.text() == f"{limite} {j.u_momento}"
    memoria = _coluna(j.memoria, 2)
    assert (memoria["Led"], memoria["αR"], memoria["f"]) == ("65,0 cm", "0,712", "0,588")
    assert set(_coluna(j.tabela, 3).values()) == {"Atende"}
    j.msd.setValue(un.de_interna(320.0, "momento", j.u_momento))
    assert j.calcular() and "Não atende" in _coluna(j.tabela, 3).values()


def test_luva_so_na_tipologia_6_e_barras_ao_lado(qtbot):
    j = _janela(qtbot)
    assert j.luva.isHidden() and not j.phi_fora.isEnabled()
    j.tipologia.setCurrentIndex(j.tipologia.findData(6))
    j.n_fora.setValue(5)
    assert not j.luva.isHidden() and j.phi_fora.isEnabled()
    assert j.calcular() and "44 %" not in j.tabela.item(0, 1).text()
    # 4 ø20 pelo pilar e 5 ø20 ao lado: 4/9 = 44 % da armadura, abaixo da metade
    j.phi_fora.setValue(20)
    assert j.calcular()
    assert (j.tabela.item(1, 1).text(), j.tabela.item(1, 3).text()) == ("44 %", "Não atende")


def test_entrada_recusada(qtbot):
    j = _janela(qtbot)
    j.d_linha.setValue(25)
    j.h.setValue(20)
    assert not j.calcular() and j.resultado is None and j.memoria.rowCount() == 0 and "altura útil" in j.erro.text()


@pytest.mark.parametrize("tipologia", (1, 6))
def test_esquema_3d_cota_as_medidas_digitadas(qtbot, tipologia):
    j = _janela(qtbot)
    j.tipologia.setCurrentIndex(j.tipologia.findData(tipologia))
    for campo, valor in ((j.b, 35), (j.h, 70), (j.la, 20), (j.n_dentro, 3)):
        campo.setValue(valor)
    q = j.findChild(Esquema3D)
    q.resize(460, 330)
    assert not q.grab().isNull() and not j.croqui.grab().isNull()
    cena = q.montar()
    assert {c.texto: math.dist(c.a, c.b) for c in cena.cotas} == {
        "b 35": pytest.approx(35), "h 70": pytest.approx(70), "La 20": pytest.approx(20)}
    assert len([p for p in cena.pecas if isinstance(p, Linha3D) and p.cor == "#C0392B"]) == 3


def test_do_modelo_aplica_na_viga_so_com_o_calculo_em_dia(qtbot):
    _p, e, v = com_consolos()
    v.capa_ligacao = el.SOLIDARIZADA
    gravados = []
    j = _janela(qtbot, ponta=lc.na_ponta(e, v.id, (0.0, 0.0)), ao_aplicar=lambda ponta, dados: gravados.append((ponta.pilar, dados)) or True)
    assert not j.h.isEnabled() and not j.aplicar_bt.isHidden() and j.aplicar_bt.isEnabled()
    j.d_linha.setValue(5.0)
    assert not j.aplicar_bt.isEnabled() and not j.aplicar()
    assert j.calcular() and j.aplicar()
    assert f"fator em uso: {j._n(j.resultado.fator)}" in j.faixa_origem.texto.text()      # o gravado, não o de quando abriu
    [(pilar, dados)] = gravados
    assert pilar == "P1" and j.resultado.fator == pytest.approx(0.6447, abs=2e-4)
    assert dados["lef"] == pytest.approx(7.0667, abs=1e-4)                     # sem o arredondamento do campo


def test_botao_da_calculadora_e_clique_no_modelo(qtbot, monkeypatch):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.ligacao") and j.registro.implementado("vigas.ligacao_9062")
    j.registro.executar("calculadora.ligacao")
    qtbot.waitUntil(lambda: j._calculadora_ligacao.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_ligacao)
    assert j._calculadora_ligacao.resultado.ok and j._calculadora_ligacao.aplicar_bt.isHidden()

    p, e, v = com_consolos()
    v.capa_ligacao = el.SOLIDARIZADA
    j.definir_projeto(p) if hasattr(j, "definir_projeto") else setattr(j, "projeto", p)
    monkeypatch.setattr(j, "_edificio_de_trabalho", lambda: e)
    planta = type("Planta", (), {"edificio": e, "pavimento_ativo": e.pavimentos[1].id})()
    avisos = []
    monkeypatch.setattr(j.comandos_modelador, "avisar", lambda texto, *_a: avisos.append(texto))
    assert not j.comandos_modelador.ligacao_pre_moldada(planta, (3.0, 5.0)) and "clique numa viga" in avisos[-1]
    assert j.comandos_modelador.ligacao_pre_moldada(planta, (7.0, 0.0))
    c = j._calculadora_ligacao
    qtbot.addWidget(c)
    qtbot.waitUntil(lambda: c.resultado is not None, timeout=60000)
    assert (c.ponta.pilar, c.ponta.lado) == ("P2", "fim") and c.aplicar()
    [a] = e.pavimentos[1].vigas[0].articulacoes
    assert (a["s"], a["lado"]) == (pytest.approx(8.0), "fim") and lig.CALCULADA in a
