"""Fatia 1 da frente de cargas (22/11/2026): casos de carga do edifício (D-460) e carga pontual da planta (D-461, D-462).

Oráculos à mão sobre o caso base do K.4a (`test_cargas_k4a._caso`): laje L1 de 4,00 × 2,50 m com o contorno nos eixos
das vigas, vigas 20 × 50 nos quatro lados (V1 em y = 0, V2 em y = 2,5, V3 em x = 0, V4 em x = 4,0). Balanço da grelha
(`analitico.cargas.balanco`): (F para baixo; Σ F·y − ΣMx; Σ F·x + ΣMy), a convenção do S.7d.

- Pontual na laje em (1,30; 0,90), FZ = 10 kN (permanente): F = 10; Σ F·y = 10 × 0,90 = 9,0; Σ F·x = 10 × 1,30 = 13,0.
  Com MX = 2 kN·m: a 2ª parcela fica 9,0 − 2,0 = 7,0. Com MY = 3 kN·m: a 3ª fica 13,0 + 3,0 = 16,0.
- Pontual sobre a V1 em (2,00; 0,05) (a 5 cm do eixo, dentro da meia largura de 10 cm), FZ = 6 kN: F = 6;
  Σ F·y = 6 × 0,05 = 0,30; Σ F·x = 6 × 2,00 = 12,0 (o momento da excentricidade fecha o 0,30 que a barra no eixo
  y = 0 não daria).
- Pontual no pilar P3 (20 × 20 centrado em (4,0; 2,5)) em (4,03; 2,46), FZ = 5 kN: F = 5; Σ F·y = 5 × 2,46 = 12,3;
  Σ F·x = 5 × 4,03 = 20,15.
- Somatório: o FZ entra pelo valor, no caso padrão da natureza (D-460): 10 + 6 permanente e 4 variável.
"""
import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico
from estructo.cargas import somatorios as som
from estructo.modelo import AVISO, ERRO, CasoCarga, validar
from estructo.modelo import arquivo
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo.casos_carga import caso_da_carga, casos_do_edificio, em_uso

from test_cargas_k4a import _caso, _pilares

# D-375: oráculos com a carga da laje no contorno nos eixos (critério «Contorno da laje»)
pytestmark = pytest.mark.usefixtures("area_de_carga_nos_eixos")


def _pontual(ponto, g=(0, 0, 0, 0, 0), q=(0, 0, 0, 0, 0), **kw):
    return el.CargaPontual(pontos=[ponto], permanente=[float(v) for v in g], variavel=[float(v) for v in q], **kw)


def _grelha(proj, ed, tipo, k=1):
    return cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, tipo.id, k), tipo.id, k)


def _erros(proj):
    return [p for p in validar(proj) if p.severidade == ERRO and p.caminho != "obra.nome"]


# --- casos de carga (D-460) ---------------------------------------------------------------------------------------
def test_casos_padrao_sempre_existem_e_nao_se_gravam(tmp_path):
    proj, ed, _tipo, laje = _caso()
    assert [(c.nome, c.natureza, c.id) for c in casos_do_edificio(ed)] == [("Permanente", "Permanente", ""),
                                                                         ("Variável", "Variável", "")]
    paredes = CasoCarga("Paredes", "Permanente")
    ed.casos_carga.append(paredes)
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0, "revestimento", caso=paredes.id))
    assert not _erros(proj)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "c.estr"))
    e2 = lido.edificios[0]
    assert [(c.nome, c.natureza, c.id) for c in e2.casos_carga] == [("Paredes", "Permanente", paredes.id)]
    carga = e2.pavimentos[1].lajes[0].cargas[0]
    assert caso_da_carga(e2, carga).nome == "Paredes"
    assert em_uso(e2, paredes.id) == 1


def test_caso_do_usuario_fica_no_caso_proprio_com_o_nome_na_descricao():
    """1,0 kN/m² × 10 m² = 10 kN no caso «Paredes» (permanente). D-469 (fatia 4) substitui a regra provisória da D-460
    («soma no Permanente até a fatia 4»): os 10 kN ficam no caso «Paredes» e o Permanente fica zero."""
    proj, ed, tipo, laje = _caso()
    paredes = CasoCarga("Paredes", "Permanente")
    ed.casos_carga.append(paredes)
    laje.cargas.append(el.CargaAplicada("Permanente", 1.0, "revestimento", caso=paredes.id))
    s = som.somar(proj, ed, tipo.id)
    assert s.total("Paredes") == pytest.approx(10.0, rel=1e-12) and s.total("Permanente") == 0.0
    assert [p.descricao for p in s.parcelas if p.caso == "Paredes"] == ["[Paredes] revestimento"]


@pytest.mark.parametrize("estrago", ["inexistente", "natureza", "nome_repetido", "nome_padrao", "sem_nome"])
def test_validacao_dos_casos(estrago):
    proj, ed, _tipo, laje = _caso()
    caso = CasoCarga("Uso", "Variável")
    ed.casos_carga.append(caso)
    carga = el.CargaAplicada("Variável", 1.5, "uso", caso=caso.id)
    laje.cargas.append(carga)
    assert not _erros(proj)
    if estrago == "inexistente":
        carga.caso = "nao-existe"
    elif estrago == "natureza":
        carga.natureza = "Permanente"
    elif estrago == "nome_repetido":
        ed.casos_carga.append(CasoCarga("uso", "Permanente"))
    elif estrago == "nome_padrao":
        caso.nome = "Permanente"
    else:
        caso.nome = "  "
    assert any("casos_carga" in p.caminho for p in _erros(proj))


# --- carga pontual: domínio (D-461, D-462) ------------------------------------------------------------------------
def test_pontual_gravada_lida_e_validada(tmp_path):
    proj, ed, tipo, _laje = _caso()
    uso = CasoCarga("Equipamento", "Variável")
    ed.casos_carga.append(uso)
    tipo.cargas_pontuais.append(_pontual((1.3, 0.9), g=(1, 2, 10, 3, 4), q=(0, 0, 4, 0, 0), nome="C1",
                                         caso_variavel=uso.id))
    assert not _erros(proj)
    lido = arquivo.abrir(arquivo.salvar(proj, tmp_path / "p.estr"))
    c = lido.edificios[0].pavimentos[1].cargas_pontuais[0]
    assert (c.nome, c.ponto, c.permanente, c.variavel, c.caso_variavel) == (
        "C1", (1.3, 0.9), [1.0, 2.0, 10.0, 3.0, 4.0], [0.0, 0.0, 4.0, 0.0, 0.0], uso.id)
    c.caso_variavel = "nao-existe"
    assert _erros(lido)


@pytest.mark.parametrize("campo,valor", [("pontos", [(0.0, 0.0), (1.0, 1.0)]), ("pontos", []),
                                         ("permanente", [0.0, 0.0, 1.0]), ("variavel", [0, 0, float("nan"), 0, 0])])
def test_pontual_invalida(campo, valor):
    proj, _ed, tipo, _laje = _caso()
    c = _pontual((1.0, 1.0), g=(0, 0, 5, 0, 0))
    setattr(c, campo, valor)
    tipo.cargas_pontuais.append(c)
    assert any("cargas_pontuais" in p.caminho for p in _erros(proj))


def test_pontual_nula_e_para_cima_sao_avisos():
    proj, _ed, tipo, _laje = _caso()
    tipo.cargas_pontuais += [_pontual((1.0, 1.0)), _pontual((2.0, 1.0), g=(0, 0, -3, 0, 0))]
    problemas = [p for p in validar(proj) if "cargas_pontuais" in p.caminho]
    assert {p.severidade for p in problemas} == {AVISO} and len(problemas) == 2


def test_pontual_anda_gira_e_apaga_pelos_comandos():
    proj, ed, tipo, _laje = _caso()
    c = _pontual((1.0, 1.0), g=(0, 0, 5, 0, 0))
    tipo.cargas_pontuais.append(c)
    cmd.aplicar(ed, cmd.mover(ed, [c.id], 0.5, -0.25))
    assert c.ponto == pytest.approx((1.5, 0.75))
    cmd.aplicar(ed, cmd.girar(ed, [c.id], (0.0, 0.0), 3.141592653589793 / 2, apagar_originais=True))
    novo = tipo.cargas_pontuais[-1]
    assert novo.ponto == pytest.approx((-0.75, 1.5))
    cmd.aplicar(ed, cmd.apagar(ed, [novo.id]))
    assert tipo.cargas_pontuais == []


# --- somatório e grelha -------------------------------------------------------------------------------------------
def test_somatorio_soma_o_fz_por_natureza():
    proj, ed, tipo, _laje = _caso()
    tipo.cargas_pontuais += [_pontual((1.3, 0.9), g=(5, 0, 10, 2, 0), q=(0, 0, 4, 0, 0), nome="C1"),
                             _pontual((2.0, 0.05), g=(0, 0, 6, 0, 0), nome="C2")]
    s = som.somar(proj, ed, tipo.id)
    assert (s.total("Permanente"), s.total("Variável")) == pytest.approx((16.0, 4.0), rel=1e-12)
    assert sorted((p.nome, p.caso, p.total, p.parte) for p in s.parcelas if p.parte == "pontual") == [
        ("C1", "Permanente", 10.0, "pontual"), ("C1", "Variável", 4.0, "pontual"), ("C2", "Permanente", 6.0, "pontual")]


@pytest.mark.parametrize("ponto,g,esperado", [
    ((1.3, 0.9), (0, 0, 10, 0, 0), (10.0, 9.0, 13.0)),          # na laje: triângulo de pontas
    ((1.3, 0.9), (0, 0, 10, 2, 3), (10.0, 7.0, 16.0)),          # com MX e MY
    ((2.0, 0.05), (0, 0, 6, 0, 0), (6.0, 0.30, 12.0)),          # sobre a V1, excêntrica
])
def test_grelha_preserva_resultante_e_momentos(ponto, g, esperado):
    proj, ed, tipo, _laje = _caso()
    tipo.cargas_pontuais.append(_pontual(ponto, g=g))
    b = cg.balanco(_grelha(proj, ed, tipo))
    assert b["Permanente"] == pytest.approx(esperado, rel=1e-9, abs=1e-9)


def test_grelha_sobre_viga_vai_a_barra_da_viga():
    proj, ed, tipo, _laje = _caso()
    tipo.cargas_pontuais.append(_pontual((2.0, 0.05), g=(0, 0, 6, 0, 0)))
    g = _grelha(proj, ed, tipo)
    tipos = {b.id: b.tipo for b in g.barras}
    concentradas = [c for c in g.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    assert [tipos[c.barra_id] for c in concentradas] == ["grelha_viga"]


def test_grelha_no_pilar_e_horizontal_com_aviso():
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    tipo.cargas_pontuais.append(_pontual((4.03, 2.46), g=(1, 0, 5, 0, 0)))
    g = _grelha(proj, ed, tipo)
    assert cg.balanco(g)["Permanente"] == pytest.approx((5.0, 12.3, 20.15), rel=1e-9, abs=1e-9)
    assert "K4-PONTUAL-HORIZONTAL" in {d.codigo for d in g.diagnosticos}


def test_portico_recebe_as_cinco_componentes_na_viga_e_no_pilar():
    """Pórtico: FZ 6 kN na V1 e FZ 5 kN com FX 1 kN no P3; a força concentrada soma as componentes (FZ vira −z)."""
    proj, ed, tipo, _laje = _caso()
    _pilares(ed)
    tipo.cargas_pontuais += [_pontual((2.0, 0.05), g=(0, 0, 6, 0, 0)), _pontual((4.03, 2.46), g=(1, 0, 5, 0, 0))]
    p = cg.carregar_portico(proj, ed, portico.gerar(proj, ed))
    pontuais = [c for c in p.cargas_concentradas if c.origem[0].motivo == "carga_pontual"]
    assert len(pontuais) == 2
    assert sum(c.forca[2] for c in pontuais) == pytest.approx(-11.0)
    assert sum(c.forca[0] for c in pontuais) == pytest.approx(1.0)
