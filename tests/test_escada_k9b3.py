"""K.9b3 (D-113, D-115): ferramenta Escada na planta (dois cliques), desenho em planta, painel e cópia de planta.

Casos à mão:
- Lançamento por dois cliques no Tipo do caso K.9a2 (Fundação na cota 0 com altura 3,00; Tipo na cota 3,00), de
  (0; 1,50) a (4,80; 1,50): o topo fica no nível da planta e o pé na Fundação, desnível 3,00. n = 3,00 / 0,175 = 17,14
  → 17 espelhos de 3,00 / 17 = 0,176470588 m (fecham exato); 16 pisos de 4,80 / 16 = 0,30 m.
- Tipo que se repete (altura 2,88): o pé desce à ocorrência de baixo, que é o próprio Tipo: desnível 2,88;
  2,88 / 0,175 = 16,46 → 16 espelhos de 0,18 m; com linha de 4,50 m, 15 pisos de 0,30 m.
- Desenho do lance E1 do caso K.9b2 (de (0; 1,50) a (4; 1,50), largura 1,20, 8 espelhos, piso 4/7): 6 divisas de degrau
  em x = 4k/7 (k = 1 a 6), de y = 0,90 a 2,10; a seta no meio da largura, de (0; 1,50) a (4; 1,50), com pernas de
  min(1,20/4; 4/4) = 0,30 m a ±30°: pontas em (4 − 0,30 cos 30°; 1,50 ± 0,30 sen 30°) = (3,740192379; 1,65 e 1,35).
"""
import math

import pytest

from estructo import planta as pl
from estructo.geometria import poligonos as pg
from estructo.modelo import AVISO, ERRO, validar
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k9b2 import _caso as caso_k9b2
from test_nivel_auxiliar_k9a2 import _caso as caso_k9a2


def test_dois_cliques_fecham_o_desnivel_da_planta_de_baixo():
    proj, ed, tipo = caso_k9a2()
    campos = esc.parametros_por_dois_pontos(ed, tipo.id, (0.0, 1.5), (4.8, 1.5))
    assert campos["desnivel_inicio"] == pytest.approx(3.0) and campos["desnivel_fim"] == 0.0
    assert campos["espelho"] == pytest.approx(0.176470588, rel=1e-8)
    assert campos["piso"] == pytest.approx(0.30, rel=1e-12)
    e1 = el.Escada("E1", **campos)
    assert esc.numero_de_espelhos(e1) == 17
    tipo.escadas.append(e1)
    # só o aviso de conforto (Blondel, decisão de 12/11/2026): 2 × 17,65 + 30 = 65,3 cm, acima de 65
    assert [p.mensagem for p in validar(proj) if p.severidade in (ERRO, AVISO) and "escadas" in p.caminho] == [
        "E1: conforto (Blondel) 2e + p = 65.3 cm, fora de 63 a 65 cm."]
    with pytest.raises(ValueError):
        esc.parametros_por_dois_pontos(ed, tipo.id, (1.0, 1.0), (1.0, 1.0))


def test_planta_que_se_repete_desce_a_altura_dela():
    _proj, ed, tipo = caso_k9a2()
    tipo.repeticoes, tipo.pe_direito = 2, 2.88
    campos = esc.parametros_por_dois_pontos(ed, tipo.id, (0.0, 0.0), (4.5, 0.0))
    assert campos["desnivel_inicio"] == pytest.approx(2.88)
    assert campos["espelho"] == pytest.approx(0.18, rel=1e-12) and campos["piso"] == pytest.approx(0.30, rel=1e-12)


def test_linhas_da_planta_degraus_e_seta():
    *_r, e1 = caso_k9b2()
    linhas = esc.linhas_da_planta(e1)
    divisas, seta = linhas[:6], linhas[6:]
    for k, (a, b) in enumerate(divisas, start=1):
        assert (a[0], b[0]) == (pytest.approx(4 * k / 7), pytest.approx(4 * k / 7))
        assert sorted((a[1], b[1])) == [pytest.approx(0.9), pytest.approx(2.1)]
    assert seta[0] == (pytest.approx((0.0, 1.5)), pytest.approx((4.0, 1.5)))
    pontas = sorted(round(c, 9) for _a, b in seta[1:] for c in b)
    assert pontas == [pytest.approx(1.35), pytest.approx(1.65), pytest.approx(3.740192379), pytest.approx(3.740192379)]


def test_figura_da_escada_na_planta():
    _proj, ed, tipo, e1 = caso_k9b2()
    (f,) = [f for f in pl.figuras_da_planta(ed, tipo.id) if f.tipo == "Escada"]
    assert f.elemento_id == "E1" and f.titulo == "E1" and f.camada == "ativo"
    assert pg.area(f.contornos[0]) == pytest.approx(4.0 * 1.2)        # anti-horário, 4,00 × 1,20
    assert len(f.arestas) == 6 + 3
    assert f.posicao_rotulo == pytest.approx((2.0, 1.8))              # a um quarto da largura, ao lado da seta
    e1.pontos = [(1.0, 1.0), (1.0, 1.0)]                              # geometria inválida: não desenha
    assert not [f for f in pl.figuras_da_planta(ed, tipo.id) if f.tipo == "Escada"]


def test_copiar_planta_leva_a_escada():
    from test_nivel_auxiliar_k9a2 import _caso_dois_pavimentos
    _proj, ed, tipo = _caso_dois_pavimentos()
    fund = ed.pavimentos[0]
    fund.escadas.append(el.Escada("E1", pontos=[(0.0, 0.0), (3.0, 0.0)], espelho=0.1875, piso=3.0 / 15,
                                  desnivel_inicio=3.0))
    dif = cmd.copiar_planta(ed, fund.id, ["Escadas"])
    cmd.aplicar(ed, dif)
    assert [(x.nome, x.pontos) for x in tipo.escadas] == [("E1", [(0.0, 0.0), (3.0, 0.0)])]
    assert tipo.escadas[0].id != fund.escadas[0].id


# --- tela -----------------------------------------------------------------------------------------------------------
from tests.test_lancamento import janela_planta  # noqa: E402,F401  (fixture: Tipo do exemplo, 6 ocorrências de 2,88 m)


def test_ferramenta_escada_por_dois_cliques(janela_planta, tmp_path):
    """Lajes › Escada: o pé e o topo por dois cliques (K.10h: com a janela inicial e o botão direito entre eles); o segundo lança e volta ao Selecionar. No Tipo do exemplo
    (repetido, altura 2,88), linha de 4,50 m: 16 espelhos de 0,18 m e 15 pisos de 0,30 m (à mão, no cabeçalho). A planta
    desenha os degraus e a seta; a escada vai e volta pelo arquivo; Delete apaga e Ctrl+Z desfaz."""
    from estructo.modelo import arquivo
    janela, planta, ed, tipo = janela_planta
    # K.10h: a janela inicial (padrão: nasce na planta de baixo, morre na planta ativa), o pé, o botão direito e o topo
    from PySide6.QtCore import QPointF
    assert janela.iniciar_escada()
    janela._dialogo_escada._aplicar()
    assert planta.comando == "escada"
    planta.ponto_escolhido((30.0, 40.0))
    assert planta.pontos_em_andamento() == [(30.0, 40.0)] and not tipo.escadas
    planta.botao_direito(QPointF(0.0, 0.0))
    assert planta.pontos_em_andamento() == [(30.0, 40.0)] and not tipo.escadas
    planta.ponto_escolhido((34.5, 40.0))
    (e1,) = tipo.escadas
    assert planta.comando != "escada"
    assert (e1.nome, e1.pontos) == ("E1", [(30.0, 40.0), (34.5, 40.0)])
    assert (e1.desnivel_inicio, e1.desnivel_fim) == (pytest.approx(2.88), 0.0)
    # K.10j/K.10l (13/11/2026): pela janela os degraus saem do conforto, piso múltiplo de 5 cm (oráculo em
    # test_escada_k10j: 2,88 em 4,50 → 16 espelhos de 0,18 e pisos de 0,30, B 0,66, fora por 0,01; a sobra é 0,30)
    assert (e1.espelho, e1.piso) == (pytest.approx(0.18), pytest.approx(0.30))
    assert any(f.tipo == "Escada" and f.elemento_id == e1.id for f in planta.figuras)
    assert [i for i in planta.cena.items() if i.data(1) == "linhas_escada"]
    lido = arquivo.abrir(arquivo.salvar(janela.projeto, tmp_path / "e.estr"))
    pav = next(p for p in lido.edificios[0].pavimentos if p.id == tipo.id)
    assert [(x.id, x.pontos, x.espelho) for x in pav.escadas] == [(e1.id, e1.pontos, e1.espelho)]
    janela._selecionar_do_3d(frozenset({e1.id}))
    assert janela.apagar_selecao() and tipo.escadas == []
    janela.pilha_desfazer.undo()
    assert [x.id for x in tipo.escadas] == [e1.id]


def test_escada_no_painel_pelo_dominio(janela_planta):
    """O painel mostra a escada e altera pelo comando `alterar` (uma ação no Ctrl+Z); o que a validação recusa não
    muda nada: espelho de 20 cm não fecha 2,88 m (14 × 0,20 = 2,80, 8 cm de diferença, acima dos 5 mm)."""
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = janela_planta
    campos = esc.parametros_por_dois_pontos(ed, tipo.id, (30.0, 40.0), (34.5, 40.0))
    e1 = el.Escada("E1", **campos)
    assert janela._executar_dominio(cmd.criar(ed, e1, tipo.id))
    janela._ao_clicar_no_3d(e1.id, False)
    assert janela.inspector.descricao.tipo == jel.DESCRICAO_ESCADA.tipo      # K.10: com os pavimentos nas escolhas de nível
    assert janela.inspector.objetos[0].get("espelhos") == "16"
    assert janela.inspector.objetos[0].get("comprimento") == "4,50 m"
    janela._aplicar_propriedades({"largura": 1.0})
    assert tipo.escadas[0].largura == pytest.approx(1.0)
    janela.pilha_desfazer.undo()
    assert tipo.escadas[0].largura == pytest.approx(1.2)
    janela._ao_clicar_no_3d(e1.id, False)
    janela._aplicar_propriedades({"espelho": 0.20})
    assert tipo.escadas[0].espelho == pytest.approx(0.18)
    assert math.isclose(tipo.escadas[0].piso, 0.30)
