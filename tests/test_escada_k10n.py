"""K.10n (pedidos do Eng. Rodrigo de 13/11/2026 14h41–14h42 Cuiabá): patamar dentro do lance, no editor da escada: o
usuário indica a altura do patamar, o comprimento e a espessura da laje.

Oráculo à mão: lance do K.9b1 (e = 0,175, 8 espelhos, piso 0,28, h = 0,10, b = 1,20) com a linha alongada para 2,28 m
e patamar a 0,70 m (4 × 0,175: o topo do 4.º degrau, piso de índice 3), comprimento 0,60 e espessura 0,15:
- pisos 0,28, 0,28, 0,28, 0,60, 0,28, 0,28, 0,28 (6 × 0,28 + 0,60 = 2,28, sem ajuste); começos 0; 0,28; 0,56; 0,84;
  1,44; 1,72; 2,00; fim 2,28.
- Lisa: fundo do 1.º lance z = 0,625·s − 0,10 × 1,179248 = 0,625·s − 0,117925 (paralela pelos cantos (s_k, k·e));
  sob o patamar z = 0,70 − 0,15 = 0,55; 2.º lance pelo canto (1,44; 0,70): z = 0,70 + 0,625(s − 1,44) − 0,117925.
  Encontros: 0,625·s − 0,117925 = 0,55 → s = 1,068680; 0,55 = 0,582075 + 0,625(s − 1,44) → s = 1,388680.
  Fundo: (0; −0,117925), (1,068680; 0,55), (1,388680; 0,55), (2,28; 1,107075).
  ∫ topo = e·Σ(k + 1)·p_k = 1,596; ∫ fundo (trapézios) = 1,145367; área = 0,450633 m²; volume × 1,20 = 0,540759 m³.
- Plissada (h = 0,12, o mínimo dela): h·(e + p_k) nos degraus e t·p + h·e no patamar (aproximação: os cantos se
  compensam só com t = h): 6 × 0,12 × 0,455 + 0,15 × 0,60 + 0,12 × 0,175 = 0,4386; × 1,20 = 0,52632 m³.
- Patamar mais curto que o piso (0,20 < 0,28, linha 1,88): recusado. O fundo não afina: a reta do patamar
  (z = 0,55) só valeria entre os encontros 1,068680 e 1,068680 − (0,28 − 0,20) (some); as retas dos dois lances são
  paralelas (0,625·s − 0,117925 e 0,70 + 0,625(s − 1,04) − 0,117925 = 0,625·s − 0,067925) e fica a de baixo: fundo
  (0; −0,117925) a (1,88; 1,057075), espessura vertical ≥ h·u = 0,117925 em todo o lance.
"""
import pytest

from estructo.geometria import solidos
from estructo.modelo import ERRO
from estructo.modelo import elementos as el
from estructo.modelo import escadas as esc

from test_escada_k9b1 import _com_escada
from tests.test_lancamento import janela_planta  # noqa: F401


def _com_patamar(tipo="Lisa"):
    proj, ed, pav, e1 = _com_escada()
    e1.tipo = tipo
    e1.pontos = [(5.0, 0.6), (7.28, 0.6)]
    e1.patamar_altura, e1.patamar_comprimento, e1.patamar_espessura = 0.70, 0.60, 0.15
    return proj, ed, pav, e1


def test_padroes_sem_patamar():
    e = el.Escada()
    assert (e.patamar_altura, e.patamar_comprimento, e.patamar_espessura) == (None, 1.20, 0.12)
    *_r, e1 = _com_escada()
    assert esc.indice_do_patamar(e1) is None


def test_pisos_com_patamar():
    *_r, e1 = _com_patamar()
    assert esc.indice_do_patamar(e1) == 3
    assert esc.pisos(e1) == pytest.approx([0.28, 0.28, 0.28, 0.60, 0.28, 0.28, 0.28])
    assert esc.inicios_dos_pisos(e1) == pytest.approx([0, 0.28, 0.56, 0.84, 1.44, 1.72, 2.00, 2.28])
    assert not [p for p in el.validar_escada(e1, "e") if p.severidade == ERRO]


def test_lisa_com_patamar():
    proj, ed, pav, e1 = _com_patamar()
    fundo = esc.fundo_da_linha(e1, 0.0, lambda u: 0.10 * u, 0.15)
    assert fundo == [pytest.approx(q, abs=1e-6) for q in
                     [(0.0, -0.117925), (1.068680, 0.55), (1.388680, 0.55), (2.28, 1.107075)]]
    assert esc.volume(e1) == pytest.approx(0.540759, abs=1e-6)
    (malha,) = solidos.solidos_do_elemento(ed, e1.id)
    assert malha.volume == pytest.approx(esc.volume(e1), rel=1e-9)


def test_plissada_com_patamar():
    proj, ed, pav, e1 = _com_patamar("Plissada")
    e1.espessura = 0.12                                  # mínimo da plissada; h·(e + p) com h = 0,12
    # 6 × 0,12 × 0,455 + 0,15 × 0,60 + 0,12 × 0,175 = 0,3276 + 0,09 + 0,021 = 0,4386; × 1,20 = 0,52632
    assert esc.volume(e1) == pytest.approx(0.52632, rel=1e-9)
    pr = {p.id.split(":")[-1]: p for p in solidos.solidos_do_elemento(ed, e1.id)}
    assert pr["3"].altura == pytest.approx(0.15) and pr["2"].altura == pytest.approx(0.12)
    xs = sorted(q[0] for q in pr["3"].contorno)
    assert (xs[0], xs[-1]) == pytest.approx((5.84, 6.44))


def test_validacao_do_patamar():
    *_r, e1 = _com_patamar()
    e1.patamar_altura = 0.75                             # não é múltiplo de 0,175
    assert any(p.caminho == "e.patamar_altura" for p in el.validar_escada(e1, "e") if p.severidade == ERRO)
    e1.patamar_altura = 1.40                             # 8 × 0,175: a chegada, fora do lance
    assert any(p.caminho == "e.patamar_altura" for p in el.validar_escada(e1, "e") if p.severidade == ERRO)
    e1.patamar_altura, e1.patamar_comprimento = 0.70, 2.20   # sobra 0,08 para 6 pisos
    assert any(p.caminho == "e.patamar_comprimento" for p in el.validar_escada(e1, "e") if p.severidade == ERRO)
    e1.patamar_comprimento, e1.tipo = 0.60, "Balanço"   # K.10n2: o patamar passou a valer também no balanço e na espinha
    assert not [p for p in el.validar_escada(e1, "e") if p.severidade == ERRO]


def test_patamar_no_painel(janela_planta):
    from estructo_ui.janelas import elementos as jel
    janela, planta, ed, tipo = janela_planta
    e1 = el.Escada("E1", pontos=[(30.0, 40.0), (32.28, 40.0)], espelho=0.175, piso=0.28, desnivel_inicio=1.40)
    from estructo.modelo import comandos as cmd
    assert janela._executar_dominio(cmd.criar(ed, e1, tipo.id))
    janela._ao_clicar_no_3d(e1.id, False)
    obj = janela.inspector.objetos[0]
    assert obj.get("patamar_altura") == 0.0
    assert any(p.chave == "patamar_altura" for p in jel.DESCRICAO_ESCADA.propriedades)
    janela._aplicar_propriedades({"patamar_altura": 0.70, "patamar_comprimento": 0.60})
    assert (tipo.escadas[0].patamar_altura, tipo.escadas[0].patamar_comprimento) == (0.70, 0.60)
    janela._ao_clicar_no_3d(e1.id, False)
    janela._aplicar_propriedades({"patamar_altura": 0.0})
    assert tipo.escadas[0].patamar_altura is None


def test_patamar_curto_recusado_e_fundo_sem_afinar():
    *_r, e1 = _com_patamar()
    e1.pontos = [(5.0, 0.6), (6.88, 0.6)]
    e1.patamar_comprimento = 0.20
    assert any(p.caminho == "e.patamar_comprimento" for p in el.validar_escada(e1, "e") if p.severidade == ERRO)
    fundo = esc.fundo_da_linha(e1, 0.0, lambda u: 0.10 * u, 0.15)
    assert fundo == [pytest.approx(q, abs=1e-6) for q in [(0.0, -0.117925), (1.88, 1.057075)]]
