"""P.6c1 (D-158): muro de arrimo em L como elemento da planta.

Oráculos à mão, nas convenções da seção do MuroCalc (x para o aterro, y para cima, origem na aresta inferior externa
da base):

1. Muro do exemplo `lint` do MuroCalc (Domingues, 1997, item 4.1): H = 4,45, t = 0,25, h = 0,25, B = 2,80, a = 0,70,
   dente 0,25 × 0,40 em x = 2,55. Base 2,80 × 0,25 = 0,700 m²; fuste 0,25 × (4,45 − 0,25) = 1,050 m²; dente
   0,25 × 0,40 = 0,100 m². Seção 1,850 m²/m; 10 m de muro reto: 18,50 m³.
2. Fuste trapezoidal: H = 3,0, t_topo = 0,20, t_base = 0,30, h = 0,30, B = 2,0, a = 0,30. Fuste (0,20 + 0,30)/2 × 2,70
   = 0,675 m²; base 0,600 m²; seção 1,275 m²/m.
3. Muro padrão (H = 3,0, t = 0,20, h = 0,30, B = 2,0, a = 0,30, L-INT) com a linha (0, 0) → (10, 0) → (10, 6) e o
   aterro à esquerda (dentro da curva). Base 0,600 m² com x̄ = 1,00; fuste 0,540 m² com x̄ = 0,30 + 0,10 = 0,40. Seção
   A = 1,140 m², x̄ = (0,600 × 1,00 + 0,540 × 0,40) / 1,140 = 0,715789 m. Linha de referência em x = a = 0,30: o
   centroide fica s = 0,415789 m à esquerda. Na esquadria, cada perna é um prisma truncado pelo plano bissetor, e o
   volume é A × (comprimento da paralela pelo centroide) = 1,140 × (10 − s + 6 − s) = 1,140 × 15,168421 = 17,292 m³.
"""
import dataclasses
import json
import math

import pytest

from estructo.geometria import solidos
from estructo.modelo import ERRO, validar
from estructo.modelo import arquivo
from estructo.modelo import arquivo_provisorio as provisorio
from estructo.modelo import comandos as cmd
from estructo.modelo import muros as mu

from test_cargas_k4a import _caso


def _lint(**k) -> mu.Muro:
    d = dict(nome="M1", id="M1", pontos=[(0.0, 0.0), (10.0, 0.0)], altura=4.45, espessura_topo=0.25,
             espessura_base=0.25, altura_base=0.25, largura_base=2.80, ponta=0.70, dente=True, dente_largura=0.25,
             dente_altura=0.40, dente_posicao=2.55)
    d.update(k)
    return mu.Muro(**d)


def _arranjo_lint(**k) -> mu.ArranjoMuro:
    """Arranjo do exemplo L-INT (P.6c3a, D-270: fora do muro; no programa ele virá do dimensionamento, P.6c8)."""
    d = dict(fuste_aterro=mu.BarrasMuro(16.0, 0.125), distribuicao=mu.BarrasMuro(8.0, 0.15),
             base_superior=mu.BarrasMuro(12.5, 0.10), base_inferior=mu.BarrasMuro(16.0, 0.15),
             dente=mu.BarrasMuro(10.0, 0.15))
    d.update(k)
    return mu.ArranjoMuro(**d)


def _com_muro(**k):
    proj, ed, tipo, _laje = _caso()
    m = _lint(**k)
    tipo.muros.append(m)
    return proj, ed, tipo, m


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and "muros" in p.caminho]


def test_secao_do_exemplo_lint():
    m = _lint()
    pol = mu.poligonos_secao(m)
    assert pol["concreto"] == [(0.0, 0.0), (2.8, 0.0), (2.8, 0.25), (0.95, 0.25), (0.95, 4.45), (0.7, 4.45),
                               (0.7, 0.25), (0.0, 0.25)]
    assert pol["dente"] == [(2.55, -0.4), (2.8, -0.4), (2.8, 0.0), (2.55, 0.0)]
    assert mu.area_secao(m) == pytest.approx(0.70 + 1.05 + 0.10, rel=1e-12)
    assert mu.volume(m) == pytest.approx(18.50, rel=1e-12)
    assert mu.comprimento(m) == 10.0 and not m.trapezoidal and m.talao == pytest.approx(2.80 - 0.70 - 0.25)


def test_secao_trapezoidal_e_divisa_sem_pontos_colineares():
    m = mu.Muro(pontos=[(0, 0), (1, 0)], espessura_topo=0.20, espessura_base=0.30)
    assert m.trapezoidal and mu.area_secao(m) == pytest.approx(0.675 + 0.600, rel=1e-12)
    # L-EXT (divisa): a = B − t_base = 1,70; a face do aterro do fuste continua a lateral da base (5 vértices)
    d = mu.Muro(pontos=[(0, 0), (1, 0)], tipologia="L-EXT", ponta=1.80)
    assert mu.poligonos_secao(d)["concreto"] == [(0.0, 0.0), (2.0, 0.0), (2.0, 3.0), (1.8, 3.0), (1.8, 0.3),
                                                 (0.0, 0.3)]
    assert mu.x_referencia(d) == 2.0 and mu.area_secao(d) == pytest.approx(0.6 + 0.54, rel=1e-12)


def test_planta_linha_de_referencia_e_lado_do_aterro():
    """L-INT com a linha na face livre (x = a = 0,70): aterro à esquerda da linha (0,0) → (10,0) põe a base de
    y = −0,70 a y = 2,10; à direita, de y = −2,10 a y = 0,70."""
    m = _lint()
    ys = sorted({round(p[1], 9) for p in mu.contorno_da_base(m)})
    assert ys == [-0.7, 2.1]
    m.lado_aterro = "Direito"
    assert sorted({round(p[1], 9) for p in mu.contorno_da_base(m)}) == [-2.1, 0.7]
    livre, aterro = mu.faces_do_fuste(m)
    assert livre[0][1] == pytest.approx(0.0) and aterro[0][1] == pytest.approx(-0.25)


def test_volume_com_esquadria_pelo_centroide():
    m = mu.Muro(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 6.0)])
    s = (0.600 * 1.00 + 0.540 * 0.40) / 1.140 - 0.30
    assert s == pytest.approx(0.415789, abs=1e-6)
    assert mu.volume(m) == pytest.approx(1.140 * (16.0 - 2 * s), rel=1e-12)
    # aterro do lado de fora da curva: o centroide anda pela paralela de fora
    m.lado_aterro = "Direito"
    assert mu.volume(m) == pytest.approx(1.140 * (16.0 + 2 * s), rel=1e-12)


def test_solidos_3d_cotas_e_volume():
    """Planta Tipo do caso K.4a (cota 3,00), topo 0,50 abaixo (dfs): topo 2,50, fundo 2,50 − 4,45 = −1,95; dente até
    −2,35. Malhas fechadas: o volume do poliedro é o da seção × comprimento."""
    _proj, ed, tipo, m = _com_muro(dfs=0.50)
    pecas = solidos.solidos_do_muro(ed, m, tipo.id)
    assert {p.tipo for p in pecas} == {"Muro"} and len(pecas) == 2
    concreto = next(p for p in pecas if p.id.endswith(":concreto"))
    dente = next(p for p in pecas if p.id.endswith(":dente"))
    assert (concreto.z0, concreto.z1) == pytest.approx((-1.95, 2.50))
    assert (dente.z0, dente.z1) == pytest.approx((-2.35, -1.95))
    assert concreto.volume == pytest.approx(17.50, rel=1e-12) and dente.volume == pytest.approx(1.0, rel=1e-12)
    assert "M1" in solidos.solidos_do_edificio(ed) and solidos.solidos_do_elemento(ed, "M1")


def test_modelo_valido_e_gravado_e_lido(tmp_path):
    proj, *_ = _com_muro()
    assert not _erros(proj)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "muro.estr"))
    (m,) = lido.edificios[0].pavimentos[1].muros
    assert isinstance(m, mu.Muro) and not hasattr(m, "arranjo")       # P.6c3a (D-270): o arranjo não é do modelador
    assert m.pontos == [(0.0, 0.0), (10.0, 0.0)] and m.dente_posicao == 2.55
    assert not _erros(lido)


@pytest.mark.parametrize("campos, trecho", [
    (dict(espessura_topo=0.30), "trapezoidal exige espessura no topo menor"),
    (dict(altura_base=4.45), "altura da base deve ser menor"),
    (dict(ponta=2.60), "o fuste sai da base"),
    (dict(ponta=2.55), "precisa de talão"),                     # a + t = B no L-INT
    (dict(tipologia="L-EXT"), "não tem talão"),                 # L-EXT com a + t ≠ B
    (dict(dente_posicao=2.60), "o dente sai da base"),
    (dict(lado_aterro="Cima"), "lado do aterro"),
    (dict(pontos=[(0.0, 0.0)]), "dois pontos distintos"),
    (dict(largura_base=0.0), "largura base deve ser número positivo"),
    (dict(integrado="sim"), "integrado ao pórtico deve ser Sim ou Não"),
])
def test_validacao(campos, trecho):
    proj, *_ = _com_muro(**campos)
    assert any(trecho in p.mensagem for p in _erros(proj)), [p.mensagem for p in _erros(proj)]


def test_arquivo_antigo_com_arranjo_no_muro_e_lido_sem_ele(tmp_path):
    """P.6c3a (D-270): o projeto gravado antes, com o arranjo no muro (e numa exceção H.3), abre sem erro e o campo sai.
    O muro vai dentro do JSON do pavimento; a leitura estrita final é a do `arquivo_provisorio.de_dicionario`."""
    proj, _ed, tipo, _m = _com_muro()
    bruto = provisorio.para_dicionario(proj)
    muros = [m for e in bruto["projeto"]["edificios"] for p in e["pavimentos"] for m in p.get("muros", [])]
    assert len(muros) == 1 and "arranjo" not in muros[0]
    antigo = json.loads(json.dumps(dataclasses.asdict(_arranjo_lint())))
    muros[0]["arranjo"] = antigo
    muros[0]["excecoes"] = {tipo.id: {"altura": 4.0, "arranjo": antigo}}
    lido = provisorio.de_dicionario(json.loads(json.dumps(bruto)))
    (m,) = lido.edificios[0].pavimentos[1].muros
    assert not hasattr(m, "arranjo") and m.excecoes == {tipo.id: {"altura": 4.0}}
    assert m.altura == 4.45 and m.pontos == [(0.0, 0.0), (10.0, 0.0)]
    # e pelo arquivo SQLite: o muro relido não tem o campo
    (m2,) = arquivo.abrir(arquivo.salvar(lido, tmp_path / "antigo.estr")).edificios[0].pavimentos[1].muros
    assert not hasattr(m2, "arranjo") and m2.excecoes == {tipo.id: {"altura": 4.0}}


def test_integrado_ao_portico_padrao_sim_e_arquivo_antigo(tmp_path):
    """D-270 (decisão do Eng. Rodrigo, 13/11/2026): o muro nasce integrado ao pórtico; arquivo sem o campo abre
    integrado; o Não é gravado e relido."""
    assert mu.Muro().integrado is True
    proj, _ed, _tipo, m = _com_muro()
    bruto = provisorio.para_dicionario(proj)
    (dm,) = [x for e in bruto["projeto"]["edificios"] for p in e["pavimentos"] for x in p.get("muros", [])]
    assert dm["integrado"] is True
    del dm["integrado"]
    (lido,) = provisorio.de_dicionario(json.loads(json.dumps(bruto))).edificios[0].pavimentos[1].muros
    assert lido.integrado is True
    m.integrado = False
    assert not _erros(proj)
    (m2,) = arquivo.abrir(arquivo.salvar(proj, tmp_path / "isolado.estr")).edificios[0].pavimentos[1].muros
    assert m2.integrado is False


def test_validacao_do_arranjo():
    """O arranjo do dimensionamento (D-270) é conferido por `validar_arranjo`, não pela validação do modelo."""
    proj, _ed, _tipo, m = _com_muro()
    arr = _arranjo_lint(fuste_livre=mu.BarrasMuro(9.0, 0.20),   # Ø fora da NBR 7480
                        altura_corte=4.20)                      # = H − h: o corte tem de ficar abaixo do topo
    msgs = [p.mensagem for p in mu.validar_arranjo(arr, m)]
    assert any("fuste livre com Ø da NBR 7480" in x for x in msgs)
    assert any("altura de corte" in x for x in msgs)
    assert not _erros(proj)                                     # o modelo não conhece o arranjo
    arr.fuste_livre, arr.altura_corte = mu.BarrasMuro(8.0, 0.20), 2.0
    assert not mu.validar_arranjo(arr, m)
    assert mu.validar_arranjo(None, m)[0].mensagem == "M1: arranjo das armaduras inválido."


def test_comandos_alterar_mover_estender_e_desfazer():
    proj, ed, tipo, m = _com_muro()
    h = cmd.Historico(proj)
    h.executar(cmd.alterar(ed, "M1", altura=4.0))
    h.executar(cmd.mover(ed, ["M1"], 1.0, 2.0))
    assert tipo.muros[0].altura == 4.0 and tipo.muros[0].pontos == [(1.0, 2.0), (11.0, 2.0)]
    h.desfazer()
    h.desfazer()
    assert (tipo.muros[0].altura, tipo.muros[0].pontos) == (4.45, [(0.0, 0.0), (10.0, 0.0)])
    with pytest.raises(cmd.ComandoRecusado):
        h.executar(cmd.alterar(ed, "M1", ponta=2.60))            # o fuste sairia da base: a validação recusa
    assert tipo.muros[0].ponta == 0.70


def test_girar_e_espelhar_levam_o_aterro_junto():
    """Espelhar pela reta y = 1 com o aterro à esquerda (base de y = −0,70 a 2,10): a linha vai a y = 2, o lado vira
    Direito e a base fica de y = −0,10 a 2,70, o espelho da original."""
    proj, ed, tipo, _m = _com_muro()
    h = cmd.Historico(proj)
    h.executar(cmd.espelhar(ed, ["M1"], (0.0, 1.0), (1.0, 1.0), apagar_originais=True))
    m = tipo.muros[0]
    assert m.lado_aterro == "Direito" and [round(c, 9) for q in m.pontos for c in q] == [0.0, 2.0, 10.0, 2.0]
    assert sorted({round(p[1], 9) for p in mu.contorno_da_base(m)}) == [-0.1, 2.7]
    h.desfazer()
    h.executar(cmd.girar(ed, ["M1"], (0.0, 0.0), math.pi / 2))
    m = tipo.muros[0]
    assert m.lado_aterro == "Esquerdo" and [round(c, 9) for q in m.pontos for c in q] == [0.0, 0.0, 0.0, 10.0]


def test_janela_do_edificio_guarda_os_muros(qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio
    proj, ed, tipo, _m = _com_muro()
    j = JanelaEdificio(ed, projeto=proj)
    qtbot.addWidget(j)
    novo = next(p for p in j.edificio().pavimentos if p.id == tipo.id)
    assert [m.nome for m in novo.muros] == ["M1"]


@pytest.mark.parametrize("lado", ["Esquerdo", "Direito"])
def test_malha_fechada_e_orientada(lado):
    """Cada aresta orientada aparece uma vez e a oposta também (poliedro fechado, faces para fora), com o volume
    positivo, nos dois lados do aterro e com a esquadria."""
    from collections import Counter
    m = mu.Muro(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 6.0)], lado_aterro=lado, dente=True, dente_posicao=1.0,
                espessura_base=0.30)
    for _nome, vert, tris, _ares in mu.malha(m, 3.0):
        c = Counter(e for i, j, k in tris for e in ((i, j), (j, k), (k, i)))
        assert all(n == 1 and c.get((b, a)) == 1 for (a, b), n in c.items())
        assert mu.volume_da_malha(vert, tris) > 0


# --- revisão do P.6c1: a varredura em esquadria precisa formar um sólido simples ---------------------------------

def test_canto_fechado_demais_para_a_base():
    # Canto de 90° à esquerda com o aterro à esquerda (por dentro da curva). A face x = B fica a B − a = 2,10 m da
    # linha (L-INT, referência em x = a); no canto em esquadria ela recua 2,10 · tan(45°) = 2,10 m em cada trecho.
    # Com o segundo trecho de 2,00 m a face inverte (erro); com 2,20 m sobra 0,10 m (válido).
    assert mu.deslocamento_esquerda(_lint(), 2.80) == pytest.approx(2.10)
    proj, *_ = _com_muro(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 2.0)])
    assert any("fechado demais" in p.mensagem for p in _erros(proj)), [p.mensagem for p in _erros(proj)]
    proj, *_ = _com_muro(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 2.2)])
    assert _erros(proj) == []
    # o aterro por fora da curva: o lado de dentro é o da ponta (0,70 m), e 2,00 m bastam
    proj, *_ = _com_muro(pontos=[(0.0, 0.0), (10.0, 0.0), (10.0, 2.0)], lado_aterro="Direito")
    assert _erros(proj) == []


@pytest.mark.parametrize("pontos, trecho", [
    ([(0.0, 0.0), (10.0, 0.0), (0.0, 0.001)], "fechado demais"),          # retorno quase sobre o trecho
    ([(0.0, 0.0), (10.0, 0.0), (0.0, 0.0)], "volta sobre o próprio trecho"),
    ([(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0)], "não pode ser fechada"),
])
def test_linhas_sem_solido_simples_sao_recusadas(pontos, trecho):
    proj, *_ = _com_muro(pontos=pontos, lado_aterro="Direito")
    assert any(trecho in p.mensagem for p in _erros(proj)), [p.mensagem for p in _erros(proj)]
