"""N.4a: objetos paramétricos de volumetria no domínio (composição de partes, parâmetros, seção, chanfro, replicação).

Oráculos à mão:
- Expressões (vírgula decimal, ponto e vírgula entre argumentos): L = 1,5 → 2·L + 0,1 = 3,1; max(2; 3) = 3;
  max(10,20; 3) = 10,2; √9 = 3; 2³ = 8; −(1,5) = −1,5; 7 % 4 = 3.
- Áreas das seções (m²):
  · retangular 0,40 × 0,60 com chanfro 0,05: 0,24 − 4 × (0,05²/2) = 0,24 − 0,005 = 0,235 (cada canto tira um
    triângulo de catetos 0,05); extrudada 3 m → 0,705 m³;
  · I com b = 0,20, h = 0,40, tf = 0,02, tw = 0,01: 2·0,20·0,02 + (0,40 − 0,04)·0,01 = 0,008 + 0,0036 = 0,0116;
  · T com b = 0,30, h = 0,50, tf = 0,10, tw = 0,12: 0,30·0,10 + 0,40·0,12 = 0,03 + 0,048 = 0,078;
  · L com b = 0,30, h = 0,20, t = 0,05: 0,30·0,05 + 0,15·0,05 = 0,015 + 0,0075 = 0,0225.
- Mesa (L = 1,2; B = 0,8; H = 0,75; e = 0,04; p = 0,05): tampo 1,2 × 0,8 × 0,04 = 0,0384 m³ com a base em
  H − e = 0,71; quatro pernas 0,05 × 0,05 × 0,71 = 0,001775 cada, 0,0071 no total; soma 0,0455 m³. As pernas ficam
  nos centros (±(L − p)/2; ±(B − p)/2) = (±0,575; ±0,375). Inserida em (10; 5) girada 90° ((x; y) → (−y; x)): as
  pernas vão para (10 ∓ 0,375; 5 ± 0,575), isto é, (9,625; 4,425), (10,375; 4,425), (9,625; 5,575), (10,375; 5,575).
"""
import json
import math

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import parametricos as pm
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.mark.parametrize("expr, valores, esperado", [
    ("2*L + 0.1", {"L": 1.5}, 3.1), ("max(2; 3)", {}, 3.0), ("max(10,20; 3)", {}, 10.2), ("sqrt(9)", {}, 3.0), ("2**3", {}, 8.0),
    ("-x", {"x": 1.5}, -1.5), ("7 % 4", {}, 3.0), ("2*pi", {}, 2 * math.pi), (0.25, {}, 0.25),
    ("1,5 * 2", {}, 3.0),
])
def test_avaliar(expr, valores, esperado):
    assert pm.avaliar(expr, valores) == pytest.approx(esperado)


@pytest.mark.parametrize("expr", ["__import__('os')", "a.b", "1 if 1 else 2", "nada + 1", "open('x')", "[1]",
                                  "lambda: 1", "1/0", "", "10**400", "1" + "0" * 400, "(-8)**0.5", "a**0.5",
                                  "+".join(["1"] * 50000), "-" * 200000 + "1", "max(2, 3)", "1j"])
def test_avaliar_recusa(expr):
    with pytest.raises(ValueError):
        pm.avaliar(expr, {"a": -2.0})


@pytest.mark.parametrize("secao, dims, area", [
    ("Retangular", {"b": 0.40, "h": 0.60, "chanfro": 0.05}, 0.235),
    ("Retangular", {"b": 0.40, "h": 0.60}, 0.24),
    ("I", {"b": 0.20, "h": 0.40, "tf": 0.02, "tw": 0.01}, 0.0116),
    ("T", {"b": 0.30, "h": 0.50, "tf": 0.10, "tw": 0.12}, 0.078),
    ("L", {"b": 0.30, "h": 0.20, "t": 0.05}, 0.0225),
])
def test_area_das_secoes(secao, dims, area):
    contorno = pm.contorno_da_secao(secao, dims)
    assert pg.area_assinada(contorno) == pytest.approx(area, abs=1e-12)      # positiva: anti-horária
    assert not pg.problemas_poligono(contorno)


@pytest.mark.parametrize("secao, dims", [("Retangular", {"b": 0.4, "h": 0.6, "chanfro": 0.2}),
                                         ("I", {"b": 0.2, "h": 0.4, "tf": 0.2, "tw": 0.01}),
                                         ("T", {"b": 0.3, "h": 0.5, "tf": 0.1, "tw": 0.4}),
                                         ("L", {"b": 0.3, "h": 0.2, "t": 0.2}), ("Retangular", {"b": 0, "h": 1})])
def test_secao_impossivel_e_recusada(secao, dims):
    with pytest.raises(ValueError):
        pm.contorno_da_secao(secao, dims)


def _mesa() -> pm.DefinicaoParametrica:
    return pm.DefinicaoParametrica("Mesa", parametros=[
        pm.Parametro("L", 1.2, minimo=0.3), pm.Parametro("B", 0.8, minimo=0.3), pm.Parametro("H", 0.75),
        pm.Parametro("e", 0.04), pm.Parametro("p", 0.05)], partes=[
        pm.ParteParametrica("Tampo", "Caixa", dimensoes={"largura": "L", "profundidade": "B", "altura": "e"},
                            posicao=("0", "0", "H - e"), material="Madeira"),
        pm.ParteParametrica("Perna", "Caixa", dimensoes={"largura": "p", "profundidade": "p", "altura": "H - e"},
                            posicao=("-(L - p)/2", "-(B - p)/2", "0"), replicar=("2", "L - p", "0", "0"),
                            replicar2=("2", "0", "B - p", "0"), material="Metal")])


def test_instanciar_mesa_girada():
    objs = pm.instanciar(_mesa(), {}, origem=(10.0, 5.0), angulo=math.pi / 2)
    assert len(objs) == 5
    tampo, *pernas = objs
    assert tampo.origem == pytest.approx((10.0, 5.0)) and tampo.cota_base == pytest.approx(0.71)
    assert tampo.angulo == pytest.approx(math.pi / 2) and tampo.material == "Madeira"
    centros = sorted((round(o.origem[0], 9), round(o.origem[1], 9)) for o in pernas)
    assert centros == [(9.625, 4.425), (9.625, 5.575), (10.375, 4.425), (10.375, 5.575)]
    assert sum(gv.volume(o) for o in objs) == pytest.approx(0.0455)


def test_valores_mudam_e_limites_recusam():
    tampo = pm.instanciar(_mesa(), {"L": 2.0}, origem=(0.0, 0.0))[0]
    assert tampo.largura == pytest.approx(2.0)
    with pytest.raises(ValueError, match="L"):
        pm.instanciar(_mesa(), {"L": 0.1}, origem=(0.0, 0.0))        # abaixo do mínimo 0,3
    with pytest.raises(ValueError, match="X"):
        pm.instanciar(_mesa(), {"X": 1.0}, origem=(0.0, 0.0))        # parâmetro que não existe


def test_pilar_de_secao_i_extrudado():
    d = pm.DefinicaoParametrica("Perfil I", parametros=[pm.Parametro("comp", 3.0)], partes=[
        pm.ParteParametrica("Alma", "Seção", secao="I", dimensoes={"b": "0.2", "h": "0.4", "tf": "0.02", "tw": "0.01",
                                                                    "altura": "comp"})])
    obj, = pm.instanciar(d, {}, origem=(1.0, 1.0))
    assert obj.tipo == "Extrusão" and gv.volume(obj) == pytest.approx(0.0116 * 3.0)


def test_replicacao_com_limite():
    d = _mesa()
    d.partes[1].replicar = ("2.5", "1", "0", "0")
    with pytest.raises(ValueError, match="inteiro"):
        pm.instanciar(d, {}, origem=(0.0, 0.0))
    d.partes[1].replicar = ("10000", "1", "0", "0")
    with pytest.raises(ValueError, match="partes"):
        pm.instanciar(d, {}, origem=(0.0, 0.0))


def test_json_ida_e_volta():
    d = _mesa()
    texto = json.dumps(pm.para_json(d))
    assert pm.de_json(json.loads(texto)) == d


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    return e, cmd.Historico(proj), _pav(e, "Tipo")


def test_comando_inserir_parametrico_e_desfazer(ctx):
    e, h, tipo = ctx
    h.executar(pm.inserir_parametrico(e, tipo.id, pm.para_json(_mesa()), ponto=[10.0, 5.0], angulo=math.pi / 2,
                                      cota_base=0.5, valores={"H": 1.0}))
    assert [o.nome for o in tipo.volumetria] == ["VOL1", "VOL2", "VOL3", "VOL4", "VOL5"]
    assert len({o.grupo for o in tipo.volumetria}) == 1 and tipo.volumetria[0].grupo
    assert {o.objeto_parametrico for o in tipo.volumetria} == {"Mesa"}
    assert tipo.volumetria[0].cota_base == pytest.approx(0.5 + 1.0 - 0.04)
    h.desfazer()
    assert tipo.volumetria == []


def test_comando_recusa_definicao_ruim(ctx):
    e, _, tipo = ctx
    d = pm.para_json(_mesa())
    d["partes"][0]["dimensoes"]["altura"] = "e - 1"                   # altura negativa
    with pytest.raises(cmd.ComandoRecusado, match="Tampo"):
        pm.inserir_parametrico(e, tipo.id, d, ponto=[0.0, 0.0])
    with pytest.raises(cmd.ComandoRecusado):
        pm.inserir_parametrico(e, "nao-existe", pm.para_json(_mesa()), ponto=[0.0, 0.0])
    ruim = pm.para_json(_mesa())
    ruim["parametros"][0]["nome"] = 1                                  # nome que não é texto (JSON à mão)
    with pytest.raises(cmd.ComandoRecusado, match="parâmetro"):
        pm.inserir_parametrico(e, tipo.id, ruim, ponto=[0.0, 0.0])
    ruim = pm.para_json(_mesa())
    ruim["partes"][0]["dimensoes"]["altura"] = "1" + "0" * 400        # inteiro enorme
    with pytest.raises(cmd.ComandoRecusado):
        pm.inserir_parametrico(e, tipo.id, ruim, ponto=[0.0, 0.0])
    ruim = pm.para_json(_mesa())
    ruim["partes"][0]["nome"] = ""
    with pytest.raises(cmd.ComandoRecusado, match="nome"):
        pm.inserir_parametrico(e, tipo.id, ruim, ponto=[0.0, 0.0])


def test_salvar_e_abrir_com_grupo(ctx, tmp_path):
    from estructo.modelo import arquivo, arquivo_provisorio
    e, h, tipo = ctx
    h.executar(pm.inserir_parametrico(e, tipo.id, pm.para_json(_mesa()), ponto=[1.0, 1.0]))
    proj = h.projeto
    assert arquivo_provisorio.de_dicionario(arquivo_provisorio.para_dicionario(proj)).edificios[0] == e
    aberto = arquivo.abrir(arquivo.salvar(proj, tmp_path / "p.estr"))
    pav = next(p for p in aberto.edificios[0].pavimentos if p.id == tipo.id)
    assert pav.volumetria == tipo.volumetria and pav.volumetria[0].objeto_parametrico == "Mesa"


def test_arquivo_antigo_sem_grupo_abre():
    """Arquivo gravado antes do N.4a (sem os campos novos): abre com grupo e objeto_parametrico vazios."""
    from estructo.modelo.volumetria import ObjetoVolumetria, construir_volumetria
    from estructo.modelo.arquivo_provisorio import _construir
    obj = construir_volumetria({"nome": "VOL1", "id": "a", "tipo": "Caixa"}, _construir)
    assert isinstance(obj, ObjetoVolumetria) and obj.grupo == "" and obj.objeto_parametrico == ""


def test_validacao_do_grupo(ctx):
    from estructo.modelo import validar
    e, h, tipo = ctx
    h.executar(pm.inserir_parametrico(e, tipo.id, pm.para_json(_mesa()), ponto=[1.0, 1.0]))
    tipo.volumetria[0].grupo = 3
    assert any("grupo" in p.mensagem for p in validar(h.projeto))


def test_painel_mostra_o_objeto_parametrico(ctx):
    from estructo_ui.volumetria import DESCRICAO_VOLUMETRIA, AtributosVolumetria
    e, h, tipo = ctx
    h.executar(pm.inserir_parametrico(e, tipo.id, pm.para_json(_mesa()), ponto=[1.0, 1.0]))
    prop = next(p for p in DESCRICAO_VOLUMETRIA.propriedades if p.chave == "objeto_parametrico")
    assert prop.calcular(AtributosVolumetria(tipo.volumetria[0], tipo)) == "Mesa"
