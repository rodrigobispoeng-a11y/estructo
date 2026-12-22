"""K.4d: carga linear na laje (parede sobre laje; PLANEJAMENTO 4.4, CAR-02 e MOD-14). D-111.

Oráculos à mão sobre o caso base do K.4a (`test_cargas_k4a._caso`): laje L1 de 4,00 × 2,50 m (contorno nos eixos das
vigas, de (0; 0) a (4,0; 2,5)), vigas 20 × 50 nos quatro lados. Total da carga linear = valor × comprimento da
polilinha; momentos da resultante em torno dos eixos globais: M_x = Σ F·y e M_y = Σ F·x (F para baixo), com F no
centroide da linha (meio de cada trecho, ponderado pelo comprimento).

- Parede reta de (1,0; 0,5) a (1,0; 2,0): L = 1,5 m; 4 kN/m → F = 6 kN; centroide (1,0; 1,25): M_x = 6 × 1,25 = 7,5 e
  M_y = 6 × 1,0 = 6,0 kN·m.
- Parede em L de (0,5; 0,5) a (3,0; 0,5) a (3,0; 2,0): trechos de 2,5 e 1,5 m, L = 4,0 m; 3 kN/m → F = 12 kN.
  Centroide: x = (2,5 × 1,75 + 1,5 × 3,0)/4 = (4,375 + 4,5)/4 = 2,21875; y = (2,5 × 0,5 + 1,5 × 1,25)/4 = (1,25 +
  1,875)/4 = 0,78125. M_x = 12 × 0,78125 = 9,375 e M_y = 12 × 2,21875 = 26,625 kN·m.
- Parede sobre a borda y = 0 (eixo da V1), de (0,5; 0) a (3,5; 0): L = 3,0 m; 2 kN/m → F = 6 kN em (2,0; 0): M_x = 0 e
  M_y = 12 kN·m. Na borda é aceita; a carga vai às barras da V1 e às da laje junto dela (D-111).
"""
import math

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha
from estructo.cargas import somatorios as som
from estructo.modelo import AVISO, ERRO, validar
from estructo.modelo import arquivo
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo import pavimento_tipo as pt

from test_cargas_k4a import _caso, _pilares

# D-378: oráculos com a carga da laje no contorno nos eixos (critério «Contorno da laje»)
pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos", "carga_laje_tributaria_antes_d2324")

RETA = [(1.0, 0.5), (1.0, 2.0)]
EM_L = [(0.5, 0.5), (3.0, 0.5), (3.0, 2.0)]


def _grelha(proj, ed, tipo, k=1):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, k), tipo.id, k)


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and "cargas_lineares" in p.caminho]


# --- somatório ----------------------------------------------------------------------------------------------------
def test_somatorio_soma_valor_vezes_comprimento():
    proj, ed, tipo, laje = _caso()
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0, "revestimento"))      # 1,0 × 10 m² = 10 kN
    laje.cargas_lineares = [el.CargaLinearLaje(RETA, "Permanente", 4.0, "alvenaria"),
                            el.CargaLinearLaje(EM_L, "Variável", 3.0, "divisória")]
    s = som.somar(proj, ed, tipo.id)
    assert s.total("Permanente") == pytest.approx(10.0 + 6.0, rel=1e-12)
    assert s.total("Variável") == pytest.approx(12.0, rel=1e-12)
    lin = [(p.parte, p.intensidade, p.medida, p.total) for p in s.parcelas if p.parte]
    assert lin == [("linear:0", 4.0, pytest.approx(1.5), pytest.approx(6.0)),
                   ("linear:1", 3.0, pytest.approx(4.0), pytest.approx(12.0))]
    assert not _erros(proj)


# --- validação ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("pontos", [
    [(1.0, 0.5), (5.0, 0.5)],                 # sai da laje (x = 4,0 é a borda)
    [(1.0, 1.0)],                             # um ponto só
    [(1.0, 1.0), (1.0, 1.0)],                 # trecho nulo
    [(0.5, 1.0), (2.0, 1.0)],                 # passa pelo furo [1,0; 1,5] × [0,8; 1,4]
])
def test_validacao_recusa_linha_invalida(pontos):
    proj, _ed, _tipo, laje = _caso()
    laje.furos.append([(1.0, 0.8), (1.5, 0.8), (1.5, 1.4), (1.0, 1.4)])
    laje.cargas_lineares = [el.CargaLinearLaje(pontos, "Permanente", 4.0)]
    assert _erros(proj)


def test_validacao_natureza_valor_e_borda():
    proj, _ed, _tipo, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje(RETA, "Acidental", 4.0),
                            el.CargaLinearLaje(RETA, "Permanente", float("nan")),
                            el.CargaLinearLaje(RETA, "Permanente", -1.0),
                            el.CargaLinearLaje([(0.5, 0.0), (3.5, 0.0)], "Permanente", 2.0)]   # na borda: aceita
    problemas = validar(proj)
    erros = {p.caminho for p in problemas if p.severidade == ERRO}
    avisos = {p.caminho for p in problemas if p.severidade == AVISO}
    assert any(c.endswith("cargas_lineares[0].natureza") for c in erros)
    assert any(c.endswith("cargas_lineares[1].valor") for c in erros)
    assert any(c.endswith("cargas_lineares[2].valor") for c in avisos)
    assert not any("cargas_lineares[3]" in c for c in erros)


# --- arquivo e exceção por ocorrência -------------------------------------------------------------------------------
def test_gravada_e_lida_do_arquivo_com_excecao(tmp_path):
    """Tipo com 3 ocorrências: só a 2ª tem a parede reta (6 kN); a exceção sobrevive à gravação."""
    proj, ed, tipo, laje = _caso(repeticoes=3)
    laje.cargas_lineares = [el.CargaLinearLaje(EM_L, "Permanente", 3.0, "alvenaria", {"arquivo": "x"})]
    h = cmd.Historico(proj)
    h.executar(pt.alterar_ocorrencia(ed, laje.id, tipo.id, 2,
                                     cargas_lineares=[el.CargaLinearLaje(RETA, "Permanente", 4.0)]))
    assert [som.somar(proj, ed, tipo.id, k).total("Permanente") for k in (1, 2, 3)] == \
        pytest.approx([12.0, 6.0, 12.0], rel=1e-12)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr"))
    laje2 = lido.edificios[0].pavimentos[1].lajes[0]
    assert laje2.cargas_lineares == laje.cargas_lineares
    assert isinstance(laje2.cargas_lineares[0], el.CargaLinearLaje)
    assert all(isinstance(q, tuple) for q in laje2.cargas_lineares[0].pontos)
    assert som.somar(lido, lido.edificios[0], tipo.id, 2).total("Permanente") == pytest.approx(6.0, rel=1e-12)
    assert not _erros(lido)


# --- transformações -------------------------------------------------------------------------------------------------
def test_parede_anda_e_gira_com_a_laje():
    """Mover (2; 3): (1,0; 0,5) → (3,0; 3,5). Girar 90° em volta da origem: (x; y) → (−y; x), (1,0; 0,5) → (−0,5; 1,0)."""
    proj, ed, tipo, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje(RETA, "Permanente", 4.0)]
    ids = [laje.id] + [v.id for v in tipo.vigas]
    h = cmd.Historico(proj)
    h.executar(cmd.mover(ed, ids, 2.0, 3.0))
    assert _plano(laje.cargas_lineares[0].pontos) == pytest.approx([3.0, 3.5, 3.0, 5.0])
    h.desfazer()
    assert _plano(laje.cargas_lineares[0].pontos) == pytest.approx(_plano(RETA))
    h.executar(cmd.girar(ed, ids, (0.0, 0.0), math.pi / 2))
    assert _plano(laje.cargas_lineares[0].pontos) == pytest.approx([-0.5, 1.0, -2.0, 1.0], abs=1e-12)


def _plano(pontos):
    return [c for q in pontos for c in q]


def test_copiar_propriedades_nao_leva_a_parede():
    proj, ed, tipo, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje(RETA, "Permanente", 4.0)]
    assert "cargas_lineares" not in cmd.campos_copiaveis("Laje", laje)


# --- entrega à grelha -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("pontos, valor, esperado", [
    (RETA, 4.0, (6.0, 7.5, 6.0)),
    (EM_L, 3.0, (12.0, 9.375, 26.625)),
    ([(0.5, 0.0), (3.5, 0.0)], 2.0, (6.0, 0.0, 12.0)),
])
def test_grelha_preserva_resultante_e_momentos(pontos, valor, esperado):
    """Só a parede no caso Permanente (o caso base não tem outra carga permanente): o balanço do caso é o da linha."""
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    laje.cargas_lineares = [el.CargaLinearLaje(pontos, "Permanente", valor)]
    g = _grelha(proj, ed, tipo)
    assert cg.balanco(g)["Permanente"] == pytest.approx(esperado, rel=1e-9, abs=1e-9)
    assert not [d for d in g.diagnosticos if d.codigo == "K4-LINHA-MOMENTO"]
    da_linha = [c for c in g.cargas if c.caso == "Permanente"]
    assert da_linha and all(c.q[2] < 0.0 for c in da_linha)          # nenhuma barra carregada para cima
    barras = {b.id: b for b in g.barras}
    assert all(barras[c.barra_id].tipo in ("grelha_laje", "grelha_viga") for c in da_linha)


def test_grelha_carga_perto_da_linha_e_nao_na_laje_toda():
    """A parede reta em x = 1,0 carrega só as barras a menos de um passo de malha dela: nenhuma carga em x > 2,5."""
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    laje.cargas_lineares = [el.CargaLinearLaje(RETA, "Permanente", 4.0)]
    g = _grelha(proj, ed, tipo)
    nos = {n.id: n for n in g.nos}
    barras = {b.id: b for b in g.barras}
    for c in g.cargas:
        if c.caso == "Permanente":
            b = barras[c.barra_id]
            assert (nos[b.no_i].x + nos[b.no_j].x) / 2 < 2.5


def test_area_e_linha_juntas_somam():
    """Revestimento 1,0 kN/m² (10 kN em (2,0; 1,25)) + parede reta (6 kN em (1,0; 1,25)): 16 kN, M_x = 16 × 1,25 = 20 e
    M_y = 10 × 2,0 + 6 × 1,0 = 26 kN·m."""
    proj, ed, tipo, laje = _caso()
    _pilares(ed)
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0, "revestimento"))
    laje.cargas_lineares = [el.CargaLinearLaje(RETA, "Permanente", 4.0)]
    assert cg.balanco(_grelha(proj, ed, tipo))["Permanente"] == pytest.approx((16.0, 20.0, 26.0), rel=1e-9)


# --- tela (K.4d) ----------------------------------------------------------------------------------------------------
TF = 9.80665          # 1 tf = 9,80665 kN (ADR-0001)


def test_tela_da_laje_lanca_parede_no_perfil_tqs(qtbot):
    """Perfil TQS: 0,4 tf/m = 3,92266 kN/m; pontos em metros com vírgula."""
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    _proj, _ed, _tipo, laje = _caso()
    j = JanelaCargasElemento(laje, "Laje", "TQS")
    qtbot.addWidget(j)
    assert j.tabela_lineares.rowCount() == 0 and j.unidade_linear == "tf/m"
    j.adicionar_linear()
    j.tabela_lineares.item(0, 1).setText("0,4")
    j.tabela_lineares.item(0, 3).setText("1; 0,5 | 1; 2")
    [c] = j.cargas_lineares()
    assert (c.natureza, c.descricao) == ("Permanente", "parede")
    assert c.valor == pytest.approx(0.4 * TF, rel=1e-12)
    assert _plano(c.pontos) == pytest.approx(_plano(RETA))
    j.tabela_lineares.item(0, 3).setText("1; 0,5")
    assert not j.barra.botao_aplicar.isEnabled() and "parede 1" in j.barra.motivo.text()


def test_tela_da_viga_nao_tem_paredes(qtbot):
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    _proj, _ed, tipo, _laje = _caso()
    j = JanelaCargasElemento(tipo.vigas[0], "Viga", "TQS")
    qtbot.addWidget(j)
    assert j.tabela_lineares is None and j.cargas_lineares() == []


def test_parede_existente_sem_edicao_guarda_o_valor_exato(qtbot):
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    _proj, _ed, _tipo, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje([(1.0 / 3, 0.5), (1.0 / 3, 2.0)], "Variável", 1.0 / 3, "x")]
    j = JanelaCargasElemento(laje, "Laje", "SI")
    qtbot.addWidget(j)
    assert j.cargas_lineares() == laje.cargas_lineares


def test_janela_principal_grava_parede_pelo_comando_e_desfaz(qtbot, monkeypatch):
    from estructo.modelo import Obra, Projeto
    from estructo_ui.janela_principal import JanelaPrincipal
    from estructo_ui.janelas.cargas_elemento import JanelaCargasElemento
    _proj, ed, _tipo, laje = _caso()
    jp = JanelaPrincipal()
    qtbot.addWidget(jp)
    jp.definir_projeto(Projeto(obra=Obra("X", autores=["A"]), edificios=[ed]))
    jp._fora_da_arvore = {laje.id}

    def aceitar(self):
        self.adicionar_linear("Permanente", 4.0, RETA, "alvenaria")
        return 1
    monkeypatch.setattr(JanelaCargasElemento, "exec", aceitar)
    assert jp.editar_cargas_do_elemento()
    assert laje.cargas_lineares == [el.CargaLinearLaje(RETA, "Permanente", 4.0, "alvenaria")]
    assert laje.cargas == []
    jp.pilha_desfazer.undo()
    assert laje.cargas_lineares == []


def test_espelhar_pela_reta_x_igual_a_2_leva_a_parede():
    """Espelho pela reta x = 2,0 (de (2; 0) a (2; 1)), apagando os originais: (x; y) → (4 − x; y); a parede em x = 1,0
    vai para x = 3,0."""
    proj, ed, tipo, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje(RETA, "Permanente", 4.0)]
    ids = [laje.id] + [v.id for v in tipo.vigas]
    cmd.Historico(proj).executar(cmd.espelhar(ed, ids, (2.0, 0.0), (2.0, 1.0), apagar_originais=True))
    assert _plano(laje.cargas_lineares[0].pontos) == pytest.approx([3.0, 0.5, 3.0, 2.0], abs=1e-12)


# --- pendências da revisão do K.4d -----------------------------------------------------------------------------------
def test_parede_da_excecao_anda_gira_e_espelha_com_a_laje():
    """A parede gravada só na exceção da 2ª ocorrência acompanha mover (2; 3), girar 90° em volta da origem e espelhar
    pela reta x = 2: (1,0; 0,5) → (3,0; 3,5); (x; y) → (−y; x); (x; y) → (4 − x; y). Desfazer volta ao original."""
    proj, ed, tipo, laje = _caso(repeticoes=3)
    h = cmd.Historico(proj)
    h.executar(pt.alterar_ocorrencia(ed, laje.id, tipo.id, 2,
                                     cargas_lineares=[el.CargaLinearLaje(RETA, "Permanente", 4.0)]))
    ids = [laje.id] + [v.id for v in tipo.vigas]

    def da_excecao():
        return _plano(pt.ler(laje, tipo.id, 2).cargas_lineares[0].pontos)

    h.executar(cmd.mover(ed, ids, 2.0, 3.0))
    assert da_excecao() == pytest.approx([3.0, 3.5, 3.0, 5.0])
    h.desfazer()
    assert da_excecao() == pytest.approx(_plano(RETA))
    h.executar(cmd.girar(ed, ids, (0.0, 0.0), math.pi / 2))
    assert da_excecao() == pytest.approx([-0.5, 1.0, -2.0, 1.0], abs=1e-12)
    h.desfazer()
    h.executar(cmd.espelhar(ed, ids, (2.0, 0.0), (2.0, 1.0), apagar_originais=True))
    assert da_excecao() == pytest.approx([3.0, 0.5, 3.0, 2.0], abs=1e-12)
    assert som.somar(proj, ed, tipo.id, 2).total("Permanente") == pytest.approx(6.0, rel=1e-12)
    assert not _erros(proj)


def test_copiar_leva_a_parede_da_excecao_transladada():
    proj, ed, tipo, laje = _caso(repeticoes=3)
    h = cmd.Historico(proj)
    h.executar(pt.alterar_ocorrencia(ed, laje.id, tipo.id, 2,
                                     cargas_lineares=[el.CargaLinearLaje(RETA, "Permanente", 4.0)]))
    dif = cmd.copiar(ed, [laje.id], 10.0, 0.0)
    nova = next(e.objeto for e in dif.criados if isinstance(e.objeto, el.Laje))
    assert _plano(pt.ler(nova, tipo.id, 2).cargas_lineares[0].pontos) == pytest.approx([11.0, 0.5, 11.0, 2.0])
    assert _plano(laje.excecoes[next(iter(laje.excecoes))]["cargas_lineares"][0].pontos) == pytest.approx(_plano(RETA))


def test_estender_recusa_parede_que_sai_da_laje():
    """Caixa só em volta da ponta (1,0; 2,0) da parede e arrasto de 1,0 m em y: a ponta iria a (1,0; 3,0), fora da laje
    (y vai até 2,5); o contorno não muda porque nenhum canto está na caixa."""
    proj, ed, tipo, laje = _caso()
    laje.cargas_lineares = [el.CargaLinearLaje(RETA, "Permanente", 4.0)]
    with pytest.raises(cmd.ComandoRecusado, match="carga linear 1 ficaria fora da laje"):
        cmd.estender(ed, [laje.id], (0.9, 1.9, 1.1, 2.1), 0.0, 1.0, tipo.id)
    dif = cmd.estender(ed, [laje.id], (0.9, 1.9, 1.1, 2.1), 0.0, 0.3, tipo.id)    # (1,0; 2,3): ainda na laje
    assert _plano(dif.alterados[0].depois.cargas_lineares[0].pontos) == pytest.approx([1.0, 0.5, 1.0, 2.3])


class _Barra:
    def __init__(self, ident):
        self.id = ident


class _Geo:
    """Geometria mínima de barras no plano z = 0 (só o que `_partes_da_linha` lê)."""

    def __init__(self, trechos):
        self._t = {b: ((a[0], a[1], 0.0), (c[0], c[1], 0.0)) for b, (a, c) in trechos.items()}

    def trecho(self, bid):
        a, c = self._t[bid]
        return a, c, math.dist(a, c)


def test_linha_numa_barra_so_preserva_a_resultante_e_avisa():
    """Uma barra só, de (0; 0) a (1; 0), e a parede de (0; 1) a (1; 1): a carga toda vai à barra (fração 1) e o momento
    em y não tem como ser preservado (centroide da linha em y = 1, barra em y = 0) → K4-LINHA-MOMENTO."""
    geo = _Geo({"B1": ((0.0, 0.0), (1.0, 0.0))})
    partes, avisos = cg._partes_da_linha(geo, [_Barra("B1")], {}, [(0.0, 1.0), (1.0, 1.0)], "L1", "l1")
    assert partes == [("B1", pytest.approx(1.0), None)]           # longe de viga: barra inteira (trecho None)
    assert [a.codigo for a in avisos] == ["K4-LINHA-MOMENTO"]


def test_laje_sem_barra_entrega_a_parede_da_borda_as_vigas():
    """Sem barra de laje, a parede sobre a viga y = 0 (de (0,5; 0) a (3,5; 0), 3,0 m) vai às barras da viga, que são
    duas, de (0; 0) a (2; 0) e de (2; 0) a (4; 0), meia largura 0,10. D-184 (CT-D1): a parede sobre a viga fica como
    carga distribuída parcial no trecho exato. Na V1a, de x = 0,5 a 2,0 (a = 0,5, b = 2,0 a partir do início da barra):
    1,5/3,0 = 0,5 da carga; na V1b, de x = 2,0 a 3,5 (a = 0, b = 1,5): 0,5. Resultante 1 e momento Σ f·x_meio =
    0,5 × 1,25 + 0,5 × 2,75 = 2,0 = centroide da parede, sem correção."""
    geo = _Geo({"V1a": ((0.0, 0.0), (2.0, 0.0)), "V1b": ((2.0, 0.0), (4.0, 0.0))})
    partes, avisos = cg._partes_da_linha(geo, [], {"V1a": 0.1, "V1b": 0.1}, [(0.5, 0.0), (3.5, 0.0)], "L1", "l1")
    assert sorted(partes) == [("V1a", pytest.approx(0.5), pytest.approx((0.5, 2.0))),
                              ("V1b", pytest.approx(0.5), pytest.approx((0.0, 1.5)))]
    assert not avisos


def test_matriz_polar_gira_a_parede_da_excecao():
    """Matriz polar de 2 itens, 90° em volta da origem: na cópia, a parede da 2ª ocorrência vai de (1,0; 0,5)–(1,0; 2,0)
    a (−0,5; 1,0)–(−2,0; 1,0), dentro da laje girada (x de −2,5 a 0, y de 0 a 4)."""
    proj, ed, tipo, laje = _caso(repeticoes=3)
    h = cmd.Historico(proj)
    h.executar(pt.alterar_ocorrencia(ed, laje.id, tipo.id, 2,
                                     cargas_lineares=[el.CargaLinearLaje(RETA, "Permanente", 4.0)]))
    dif = cmd.matriz_polar(ed, [laje.id], (0.0, 0.0), 2, math.pi / 2)
    nova = next(e.objeto for e in dif.criados if isinstance(e.objeto, el.Laje))
    assert _plano(pt.ler(nova, tipo.id, 2).cargas_lineares[0].pontos) == pytest.approx([-0.5, 1.0, -2.0, 1.0],
                                                                                          abs=1e-12)
