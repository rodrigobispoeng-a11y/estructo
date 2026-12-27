"""PRE.12 (D-3622): a calculadora de dente Gerber. A conta da ponta tem os oráculos dela em `test_ponta_pre_moldada_pre16c.py` e
`test_ponta_adotada_pre16e.py`; aqui, a entrada, as verificações, o detalhe e o 3D, contados à mão.

Viga 30 × 70, dente 25 × 35, fck 40, cobrimento 2,5, estribo ø 5, 3 ø 16 embaixo; reação 150 kN, γn = 1,2 e Hd = 0,20·Vd: Vd = 180 kN,
Vd/fyd = 1800/434,78 = 4,140 cm².
- suspensão: d = 70 − 2,5 − 0,5 − 0,8 = 66,2 e d/4 = 16,55 cm, onde cabem 5 a 4 cm: 4,140/(2 × 0,503) = 4,1 → 5 ø 8;
- com o ø 8 por fora, a largura do laço é 30 − 5 − 1,6 = 23,4 → 23 cm (com o ø 5 da viga seriam 24);
- tirante: 4,140 × (0,8/1,4 + 0,20) = 3,194 cm² → 1 laço ø 16 (4,021); d = 35 − 2,5 − 0,5 − 0,8 = 31,2 cm (assenta no estribo ø 5 do dente);
- a = 12,5 + 2,5 + 8,275 = 23,275 cm; a/d = 0,7460; pela norma, 4,140 × (0,8460 + 0,20) = 4,330 cm²: sai o aviso;
- biela: 180/(0,30 × 0,312) = 1,923 MPa ≤ 0,18 × 0,85 × 28,571/√(0,81 + 0,5565) = 3,740 MPa.
"""
import math
from collections import Counter

import ezdxf
import pytest

from estructo import unidades as un
from estructo.aplicacoes import dente_desenho as dt
from estructo.colisao import barra3d as b3
from estructo.colisao import dente_3d as d3
from estructo.colisao import ocorrencias as oc
from estructo.concreto import dente_gerber as dg
from estructo.desenho import dxf_documento as dx
from estructo_ui.janelas.calculadora_dente import CalculadoraDente
from estructo_ui.janelas.esquema_3d import Esquema3D, Linha3D

CASOS = [{}, {"dente": None, "asw": 5.0}, {"pela_norma": True}, {"dente": None, "asw": 3.0, "pela_norma": True},
         {"b": 0.40, "h": 1.00, "reacao": 350.0, "dente": (0.30, 0.55), "estribo_mm": 8.0, "barras": (4, 25.0)},
         {"b": 0.15, "h": 0.50, "dente": (0.15, 0.25), "reacao": 30.0, "barras": (2, 12.5)},
         {"b": 0.50, "h": 1.20, "dente": (0.20, 0.72), "fracao_h": 0.5, "fck": 30.0, "cobrimento": 0.02, "barras": (3, 12.5)},
         {"b": 0.40, "dente": (0.20, 0.35), "reacao": 400.0, "fracao_h": 0.5, "fck": 50.0, "cobrimento": 0.02, "estribo_mm": 6.3,
          "barras": (2, 12.5)}]


def test_exemplo_a_mao():
    r = dg.calcular(dg.DadosDente())
    p, n = r.ponta, r.ponta.necessarias
    assert (p.vd, p.hd, p.d, p.a) == pytest.approx((180.0, 36.0, 0.312, 0.23275))
    assert (n["suspensao"], n["tirante"], n["tirante_norma"]) == pytest.approx((4.140, 3.194, 4.330), abs=2e-3)
    assert (p.tau_wd, p.tau_wu) == pytest.approx((1.923, 3.740), abs=2e-3)
    assert {k: dg.descricao(x) for k, x in r.pecas.items() if k in ("tirante", "suspensao", "estribos")} == {
        "tirante": "1 laço ø16", "suspensao": "5 ø8 c/4", "estribos": "5 ø5 c/5"}
    assert {p.tirante.largura_cm, p.costura.largura_cm, p.adicionais.largura_cm} == {23}
    assert r.ok and [v.nome for v in r.verificacoes][:2] == ["Distância da carga, a/d", "Biela do dente"]
    (aviso,) = r.avisos
    assert "4,02 cm², menor que os 4,33 cm²" in aviso


def test_apoio_sem_recorte_pede_os_estribos_do_cortante():
    """Costura vertical: 0,25 do tirante de 6,36 cm² (o mínimo, 0,04 × 40/500 × 30 × 66,2) = 1,59; com 12 cm²/m do cortante, em 25 cm, 3,0."""
    sem = dg.calcular(dg.DadosDente(dente=None))
    assert sem.ponta.necessarias["estribos"] == pytest.approx(1.589, abs=2e-3) and any("cortante" in a for a in sem.avisos)
    com = dg.calcular(dg.DadosDente(dente=None, asw=12.0))
    assert com.ponta.necessarias["estribos"] == pytest.approx(3.0) and not com.avisos
    assert "adicionais" not in com.pecas and dg.nome_da_peca(com, "estribos") == "Costura vertical"


def test_recusas_e_forca_horizontal():
    for campos, motivo in (({"dente": (0.60, 0.30)}, "a/d"), ({"reacao": 900.0}, "cabe|biela"), ({"reacao": 0.0}, "reação"),
                           ({"dente": (0.25, 0.70)}, "altura do dente")):
        with pytest.raises(ValueError, match=motivo):
            dg.calcular(dg.DadosDente(**campos))
    assert any("PTFE" in a for a in dg.calcular(dg.DadosDente(fracao_h=0.10)).avisos)


def test_laco_estreito_para_a_dobra():
    """Viga de 15 com dente 15 × 20: com a suspensão ø 6,3 o laço tem 15 − 5 − 1,26 = 8,74 → 8 cm por fora; a dobra do ø 12,5 com o pino de
    5φ pede 6,25 + 2,5 = 8,75 → 9 cm."""
    r = dg.calcular(dg.DadosDente(b=0.15, h=0.40, dente=(0.15, 0.20), reacao=50.0, fracao_h=0.16, barras=(2, 20.0)))
    assert (r.ponta.tirante.phi, r.ponta.suspensao.phi, r.ponta.tirante.largura_cm) == (12.5, 6.3, 8)
    assert any("tem 8 cm" in a and "pede 9 cm" in a for a in r.avisos)
    assert d3.barras_dente(r)[0]
    assert not any("pino" in a for a in dg.calcular(dg.DadosDente()).avisos)


def test_costura_fica_abaixo_do_topo_da_viga():
    """Pela norma, os laços sobem 2/3 de d acima do tirante: na viga de 40, o de cima ficaria a 40,5 cm do fundo. Ele encosta por baixo do estribo,
    com os outros mais juntos (D-3623)."""
    r = dg.calcular(dg.DadosDente(b=0.40, h=0.40, dente=None, reacao=700.0, fck=30.0, estribo_mm=8.0, barras=(4, 16.0), al_d=0.5, asw=30.0,
                                  s_dente=0.10, pela_norma=True))
    c, mais_grosso = r.ponta.costura, r.ponta.dados.estribo_mm
    assert r.ok and c.y[-1] == pytest.approx(0.40 - 0.025 - (mais_grosso + c.phi / 2) / 1000)
    passos = [b - a for a, b in zip((r.ponta.tirante.y[-1], *c.y), c.y)]
    assert min(passos) == pytest.approx(max(passos)) and min(passos) >= 0.05
    with pytest.raises(ValueError, match="não cabe na altura"):
        dg.calcular(dg.DadosDente(b=0.40, h=0.26, dente=None, reacao=200.0, fck=30.0, barras=(4, 16.0), pela_norma=True))


@pytest.mark.parametrize("campos", CASOS)
def test_barras_em_3d_iguais_as_da_tabela_e_sem_colisao(campos):
    r = dg.calcular(dg.DadosDente(**campos))
    barras, hospedeiros, contatos = d3.barras_dente(r)
    assert Counter(b.marca for b in barras) == {n: i.n for n, i in dt.itens(r).items()}
    assert sum(i.n for i in dt.itens(r).values()) == sum(getattr(x, "camadas", 0) or x.quantidade for x in r.pecas.values())
    assert not [o.mensagem for o in oc.verificar(barras, hospedeiros, tuple(contatos)) if o.severidade != "leve"]
    d = r.dados
    dentro = [hospedeiros[0].contem(p) for b in barras for x in b3.capsulas(b) for p in (x.a, x.b)]     # o eixo já dobrado: o vértice do gancho sai dele
    assert all(dentro) and len(d3.barras_de_baixo(r)) == d.barras[0]


@pytest.mark.parametrize("campos", CASOS)
def test_estribos_com_ganchos_e_defasagem_na_dobra(campos):
    """Rodrigo, 26/12/2026: o estribo não é um anel fechado. As duas pontas são ganchos de 135°, com 5 bitolas (no mínimo 5 cm) retas depois da dobra, e o
    lado que fecha passa ao lado do outro: a distância entre as duas pontas, na direção da viga, é a bitola com as nervuras."""
    r = dg.calcular(dg.DadosDente(**campos))
    estribos = [b for b in d3.barras_dente(r)[0] if b.papel == "estribo"]
    assert estribos and not any(b.fechada for b in estribos)
    for b in estribos:
        assert abs(b.pontos[-1][0] - b.pontos[0][0]) == pytest.approx(b.diametro(True) / 1000.0, abs=1e-6)
        assert math.dist(b.pontos[0], b.pontos[1]) >= max(5 * b.bitola, 50.0) / 1000.0


def test_medidas_do_laco_em_3d():
    """O tirante do exemplo: perna 25 + 35 + lb; por fora, 23 cm de largura e o cobrimento de 2,5 cm até a ponta."""
    r = dg.calcular(dg.DadosDente())
    (b,) = [b for b in d3.barras_dente(r)[0] if b.bitola == 16.0]
    fim, canto = b.pontos[0], b.pontos[1]
    assert canto[0] == pytest.approx(0.025 + 0.008) and fim[0] == pytest.approx(0.025 + r.ponta.tirante.perna_cm / 100)
    assert abs(canto[1]) == pytest.approx(0.115 - 0.008, abs=0.002) and canto[2] == pytest.approx(0.35 + 0.025 + 0.005 + 0.008, abs=0.002)


@pytest.fixture
def janela(qtbot) -> CalculadoraDente:
    j = CalculadoraDente()
    qtbot.addWidget(j)
    return j


def test_botao_abre_a_calculadora(qtbot):
    from estructo_ui.janela_principal import JanelaPrincipal
    j = JanelaPrincipal()
    qtbot.addWidget(j)
    assert j.registro.implementado("calculadora.dente")
    j.registro.executar("calculadora.dente")
    qtbot.waitUntil(lambda: j._calculadora_dente.resultado is not None, timeout=60000)
    qtbot.addWidget(j._calculadora_dente)
    assert j._calculadora_dente.resultado.ok


def test_dados_da_tela_nas_unidades_internas(janela):
    j, padrao = janela, dg.DadosDente()
    d = j.dados()
    assert d.reacao == pytest.approx(150.0, abs=0.05)              # duas casas em tf
    assert d == dg.DadosDente(reacao=d.reacao, **{k: getattr(padrao, k) for k in ("nome", "b", "h", "dente")})
    j.reacao.setValue(un.de_interna(200.0, "forca", j.u_forca))
    assert j.estado.estado == "desatualizado" and j.croqui.resultado is None and j.abrir_3d() is None
    assert j.calcular() and j.indicadores["tirante"].valor.text() == dg.descricao(j.resultado.ponta.tirante)
    assert j.tabela.rowCount() == len(j.resultado.verificacoes)
    j.tipo.definir_valor(False)
    j.tipo.escolhaAlterada.emit(False)                             # o clique avisa a janela; `definir_valor`, não
    assert j.dados().dente is None and j.asw.isEnabled() and not j.altura_dente.isEnabled()
    assert j.calcular() and j.indicadores["adicionais"].valor.text() == "—"
    assert not j.croqui.grab().isNull()


def test_recusa_com_o_motivo(janela):
    janela.comprimento.setValue(80)
    assert not janela.calcular() and "⚠" in janela.erro.text() and janela.tabela.rowCount() == 0 and janela.documentos_do_detalhe() == []


def test_esquema_3d_cota_as_medidas_digitadas(janela):
    j = janela
    for campo, valor in ((j.comprimento, 22), (j.altura_dente, 38), (j.b, 32), (j.h, 80)):
        campo.setValue(valor)
    q = j.findChild(Esquema3D)
    q.resize(460, 330)
    assert not q.grab().isNull()
    assert {c.texto: round(math.dist(c.a, c.b), 6) for c in q.montar().cotas} == {"b 32": 32, "h 80": 80, "22": 22, "38": 38}
    sem = len([p for p in q.montar().pecas if isinstance(p, Linha3D)])
    assert j.calcular() and len([p for p in q.montar().pecas if isinstance(p, Linha3D)]) > sem
    j.altura_dente.setValue(90)                                    # dente maior que a viga: figura vazia, sem quebrar
    assert q.montar() is None and not j.croqui.grab().isNull()


def test_ferros_em_3d_e_detalhe(janela, tmp_path):
    j = janela
    j.botao_3d.click()
    v = j.janela_3d
    assert {b.id for b in v.sessao.barras} == {b.id for b in d3.barras_dente(j.resultado)[0]}
    assert "TQS" not in j.botao_3d.toolTip() + j.pela_norma.toolTip()
    v.close()
    (doc,) = j.documentos_do_detalhe()
    textos = {o.anotacao.texto for o in doc.objetos if o.anotacao is not None}
    assert "DENTE DA VIGA V1" in textos
    dx.exportar(doc, str(tmp_path / "d.dxf"))
    assert len(ezdxf.readfile(tmp_path / "d.dxf").modelspace()) > 0
