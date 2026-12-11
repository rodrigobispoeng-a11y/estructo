"""K.9b1 (D-113, D-115): escada (lance) como elemento próprio da planta.

Caso à mão (planta Tipo do caso K.4a, cota 3,00): lance E1 com linha de subida de (5,00; 0,60) a (6,96; 0,60), largura
1,20 m, laje de 10 cm (perpendicular à rampa), espelho 17,5 cm e piso 28 cm; pé no desnível 1,40 (cota 1,60, o patamar)
e topo no nível da planta (3,00).

- Espelhos: 1,40 / 0,175 = 8. Pisos no lance: 8 − 1 = 7 (o último espelho sobe para o piso de chegada), 7 × 0,28 = 1,96 m,
  igual ao comprimento da linha de subida.
- Inclinação da laje pelos degraus: tg α = 0,175 / 0,28 = 0,625; 1 / cos α = √(1 + 0,625²) = √1,390625 = 1,179247642.
- Espessura média em projeção horizontal: h / cos α + e / 2 = 0,1 × 1,179247642 + 0,0875 = 0,205424764 m (laje inclinada
  mais o triângulo médio dos degraus; Araújo, Curso de Concreto Armado, v. 4, escadas, peso próprio por m² em projeção).
- Área em projeção: 1,96 × 1,20 = 2,352 m². Volume: 0,205424764 × 2,352 = 0,483159045 m³. Peso próprio com 25 kN/m³:
  12,07897613 kN.
- Conferência pelos degraus: 7 triângulos de 0,175 × 0,28 / 2 = 0,0245 m² → 0,1715 m² × 1,20 = 0,2058 m³; laje inclinada
  0,1 × 1,96 × 1,179247642 × 1,20 = 0,277359045 m³; soma 0,483159045 m³ (bate).
- Cargas em projeção horizontal: revestimento 1,0 kN/m² → 2,352 kN; uso 2,5 kN/m² → 5,88 kN.
"""
import math

import pytest

from estructo.cargas import somatorios as som
from estructo.geometria import solidos
from estructo.modelo import escadas as esc
from estructo.modelo import AVISO, ERRO, NivelAuxiliar, validar
from estructo.modelo import arquivo
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import escadas

from test_cargas_k4a import _caso

pytestmark = pytest.mark.usefixtures("escada_em_projecao")   # D-1676: oráculos na projeção horizontal

UM_SOBRE_COS = math.sqrt(1 + 0.625 ** 2)


def _com_escada():
    proj, ed, tipo, laje = _caso()
    tipo.niveis_auxiliares = [NivelAuxiliar(1, 1.40, "Patamar")]
    e1 = el.Escada("E1", id="E1", pontos=[(5.0, 0.6), (6.96, 0.6)], largura=1.20, espessura=0.10, espelho=0.175,
                   piso=0.28, desnivel_inicio=1.40, desnivel_fim=0.0,
                   cargas=[el.CargaAplicada("Permanente", 1.0, "revestimento"), el.CargaAplicada("Variável", 2.5, "uso")])
    tipo.escadas.append(e1)
    return proj, ed, tipo, e1


def _problemas(proj, sev=ERRO):
    return [p for p in validar(proj) if p.severidade == sev and "escadas" in p.caminho]


def test_geometria_do_lance():
    *_r, e1 = _com_escada()
    assert escadas.numero_de_espelhos(e1) == 8
    assert escadas.comprimento(e1) == pytest.approx(1.96, rel=1e-12)
    assert escadas.um_sobre_cos(e1) == pytest.approx(UM_SOBRE_COS, rel=1e-12)
    assert escadas.espessura_media(e1) == pytest.approx(0.205424764, rel=1e-9)
    assert escadas.area_projetada(e1) == pytest.approx(2.352, rel=1e-12)
    assert escadas.volume(e1) == pytest.approx(0.483159045, rel=1e-9)
    assert escadas.volume(e1) == pytest.approx(0.2058 + 0.1 * 1.96 * UM_SOBRE_COS * 1.20, rel=1e-12)
    # contorno: retângulo de 1,96 × 1,20 centrado na linha de subida
    assert sorted((round(x, 9), round(y, 9)) for x, y in escadas.contorno(e1)) == [(5.0, 0.0), (5.0, 1.2), (6.96, 0.0),
                                                                                   (6.96, 1.2)]


def test_somatorio_peso_proprio_e_cargas():
    proj, ed, tipo, e1 = _com_escada()
    s = som.somar(proj, ed, tipo.id)
    da_escada = [p for p in s.parcelas if p.elemento_id == "E1"]
    assert {p.caso: p.total for p in da_escada} == pytest.approx(
        {"PP": 12.07897613, "Permanente": 2.352, "Variável": 5.88}, rel=1e-9)
    pp = next(p for p in da_escada if p.caso == "PP")
    assert (pp.intensidade, pp.medida) == pytest.approx((25.0, 0.483159045), rel=1e-9)
    # o resto da planta não muda (K.4a: 58,72 kN de PP)
    assert s.total("PP") == pytest.approx(58.72 + 12.07897613, rel=1e-9)


def test_modelo_valido():
    proj, *_ = _com_escada()
    assert not _problemas(proj) and not _problemas(proj, AVISO)


@pytest.mark.parametrize("campo, valor, trecho", [
    ("espelho", 0.17, "não fecham o desnível"),          # 1,40 / 0,17 = 8,24 → 8 × 0,17 = 1,36 ≠ 1,40
    ("desnivel_fim", 1.40, "o topo tem de ficar acima do pé"),
    ("desnivel_inicio", -0.5, "o topo tem de ficar acima do pé"),
    ("largura", 0.0, "largura"),
    ("espessura", float("nan"), "espessura"),
    ("piso", -0.28, "piso"),
    ("pontos", [(5.0, 0.6)], "linha de subida"),
    ("pontos", [(5.0, 0.6), (5.0, 0.6)], "linha de subida"),
])
def test_validacao(campo, valor, trecho):
    proj, _ed, _tipo, e1 = _com_escada()
    setattr(e1, campo, valor)
    assert any(trecho in p.mensagem for p in _problemas(proj)), [p.mensagem for p in _problemas(proj)]


def test_comprimento_diferente_dos_pisos_vai_para_o_ajuste():
    """Linha de subida de 2,10 m com pisos de 0,28: K.10l (pedido de 13/11/2026 14h32) a sobra vai para o último piso,
    6 × 0,28 = 1,68 e o de ajuste 2,10 − 1,68 = 0,42, sem erro nem aviso de linha (antes, K.9b1, era aviso)."""
    from estructo.modelo import escadas as esc
    proj, _ed, _tipo, e1 = _com_escada()
    e1.pontos = [(5.0, 0.6), (7.10, 0.6)]
    assert not _problemas(proj)
    assert esc.pisos(e1) == pytest.approx([0.28] * 6 + [0.42])
    assert not any("pisos" in p.mensagem for p in _problemas(proj, AVISO))


def test_gravado_e_lido(tmp_path):
    proj, *_ = _com_escada()
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "escada.estr"))
    (e,) = lido.edificios[0].pavimentos[1].escadas
    assert isinstance(e, el.Escada)
    assert (e.nome, e.pontos, e.largura, e.espelho, e.piso, e.desnivel_inicio) == (
        "E1", [(5.0, 0.6), (6.96, 0.6)], 1.20, 0.175, 0.28, 1.40)
    assert [type(c) for c in e.cargas] == [el.CargaAplicada, el.CargaAplicada]
    assert not _problemas(lido)


def test_comandos_alterar_mover_e_desfazer():
    proj, ed, tipo, e1 = _com_escada()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "E1", largura=1.0))
    assert e1.largura == 1.0
    h.executar(cmd.mover(ed, ["E1"], 1.0, 0.0))
    assert [c for q in tipo.escadas[0].pontos for c in q] == pytest.approx([6.0, 0.6, 7.96, 0.6])
    h.desfazer()
    h.desfazer()
    e1 = tipo.escadas[0]
    assert (e1.largura, e1.pontos) == (1.20, [(5.0, 0.6), (6.96, 0.6)])
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(ed, "E1", espelho=0.17))     # não fecha o desnível: a validação recusa
    assert e1.espelho == 0.175


def test_solidos_lisa_com_fundo_liso():
    """K.9b7 (pedido do Eng. Rodrigo de 13/11/2026: conferir o 3D da escada de fundo liso). Antes eram 7 prismas retos
    com o fundo em serra; agora é um poliedro só. Contas à mão (pé 1,60; e = 0,175; p = 0,28; 7 degraus; L = 1,96;
    h/cos α = 0,1 × 1,179247642 = 0,1179248):
    - perfil: pé (0; 1,60 − 0,1179248 = 1,4820752), fundo no topo (1,96; 1,60 + 7 × 0,175 − 0,1179248 = 2,7070752),
      degrau k com o piso na cota 1,60 + (k + 1) × 0,175; vértices = 2 do fundo + 2 por degrau = 16 por lado;
    - fundo liso: os vértices de baixo ficam na reta z = 1,4820752 + s × 0,175/0,28;
    - volume = L × b × (h/cos α + e/2) = 1,96 × 1,20 × (0,1179248 + 0,0875) = 0,4831412 m³ (D-115)."""
    _proj, ed, tipo, e1 = _com_escada()
    (s,) = solidos.solidos_da_escada(ed, e1, tipo.id)
    assert s.tipo == "Escada" and len(s.vertices) == 2 * 16
    assert s.z0 == pytest.approx(1.60 - 0.1 * UM_SOBRE_COS) and s.z1 == pytest.approx(1.60 + 7 * 0.175)
    assert s.volume == pytest.approx(1.96 * 1.20 * (0.1 * UM_SOBRE_COS + 0.175 / 2), rel=1e-9)
    assert s.volume == pytest.approx(esc.volume(e1), rel=1e-9)
    reta = lambda x: 1.60 - 0.1 * UM_SOBRE_COS + (x - 5.0) * 0.175 / 0.28      # noqa: E731  (fundo liso)
    fundo = {(round(v[0], 6), round(v[2], 6)) for v in s.vertices if v[2] == pytest.approx(reta(v[0]))}
    assert fundo == {(5.0, round(1.60 - 0.1 * UM_SOBRE_COS, 6)), (6.96, round(1.60 + 7 * 0.175 - 0.1 * UM_SOBRE_COS, 6))}
    # os outros vértices (degraus) ficam todos acima da reta dos cantos internos, que está h/cos α acima do fundo
    assert all(v[2] >= reta(v[0]) + 0.1 * UM_SOBRE_COS - 1e-9 for v in s.vertices
               if (round(v[0], 6), round(v[2], 6)) not in fundo)
    pisos = {round(v[2], 6) for v in s.vertices}
    assert all(round(1.60 + (k + 1) * 0.175, 6) in pisos for k in range(7))
    assert sorted({round(v[1], 9) for v in s.vertices}) == pytest.approx([0.0, 1.2])
    assert solidos.solidos_do_elemento(ed, "E1") and "E1" in solidos.solidos_do_edificio(ed)


def test_girar_e_espelhar_mantem_pe_e_topo():
    """Girar 90° em torno de (5,00; 0,60): a linha vai de (5,00; 0,60) a (5,00; 2,56). Espelhar pela reta x = 6: pé em
    (7,00; 0,60) e topo em (5,04; 0,60) (o pé continua o primeiro ponto)."""
    proj, ed, tipo, _e1 = _com_escada()
    h = cmd.Historico(proj)
    h.executar(cmd.girar(ed, ["E1"], (5.0, 0.6), math.pi / 2))
    assert [round(c, 9) for q in tipo.escadas[0].pontos for c in q] == [5.0, 0.6, 5.0, 2.56]
    h.desfazer()
    h.executar(cmd.espelhar(ed, ["E1"], (6.0, 0.0), (6.0, 1.0), apagar_originais=True))
    assert [round(c, 9) for q in tipo.escadas[0].pontos for c in q] == [7.0, 0.6, 5.04, 0.6]


# --- casos da revisão ----------------------------------------------------------------------------------------------
def test_excecao_por_ocorrencia_validada_e_listada():
    """Tipo com 2 repetições: espelho −0,3 na 2ª ocorrência é recusado (a escada da ocorrência é validada); espelho de
    0,14 m (10 × 0,14 = 1,40, fecha) é aceito, com aviso só pelos pisos (9 × 0,28 = 2,52 ≠ 1,96), e aparece na lista."""
    from estructo.modelo import pavimento_tipo as pt
    proj, ed, tipo, e1 = _com_escada()
    tipo.repeticoes = 2
    h = cmd.Historico(proj)
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(pt.alterar_ocorrencia(ed, "E1", tipo.id, 2, espelho=-0.3))
    e1.excecoes = {pt.chave(tipo.id, 2): {"espelho": -0.3}}             # arquivo editado à mão
    assert any("ocorrência 2" in p.mensagem for p in validar(proj) if p.severidade == ERRO)
    e1.excecoes = {}
    h.executar(pt.alterar_ocorrencia(ed, "E1", tipo.id, 2, espelho=0.14))
    assert [x.elemento_id for x in pt.listar_excecoes(ed)] == ["E1"]
    # 2ª ocorrência: tg α = 0,14 / 0,28 = 0,5, 1/cos α = √1,25; (0,1·√1,25 + 0,07) × 2,352 × 25
    s2 = som.somar(proj, ed, tipo.id, 2)
    pp = next(p.total for p in s2.parcelas if p.elemento_id == "E1" and p.caso == "PP")
    assert pp == pytest.approx((0.1 * math.sqrt(1.25) + 0.07) * 2.352 * 25, rel=1e-12)


def test_volume_nao_positivo_fica_fora_do_somatorio_com_aviso():
    proj, ed, tipo, e1 = _com_escada()
    e1.espessura = -1.0
    s = som.somar(proj, ed, tipo.id)
    assert not [p for p in s.parcelas if p.elemento_id == "E1"]
    assert any("E1: escada com geometria inválida" in a for a in s.avisos)


def test_duplicar_edificio_remapeia_a_excecao_da_escada():
    from estructo.modelo import duplicar_edificio
    from estructo.modelo import pavimento_tipo as pt
    proj, ed, tipo, e1 = _com_escada()
    tipo.repeticoes = 2
    e1.excecoes = {pt.chave(tipo.id, 2): {"largura": 1.0}}
    novo = duplicar_edificio(proj, ed, "Cópia")
    tipo2 = novo.pavimentos[1]
    (e2,) = tipo2.escadas
    assert list(e2.excecoes) == [pt.chave(tipo2.id, 2)] and e2.id != "E1"


def test_janela_do_edificio_guarda_as_escadas(qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio
    proj, ed, tipo, _e1 = _com_escada()
    j = JanelaEdificio(ed, projeto=proj)
    qtbot.addWidget(j)
    novo = next(p for p in j.edificio().pavimentos if p.id == tipo.id)
    assert [e.nome for e in novo.escadas] == ["E1"]
