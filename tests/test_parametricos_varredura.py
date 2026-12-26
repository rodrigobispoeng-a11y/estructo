"""N.4d: varredura (extrusão ao longo de caminho, N.2c) como parte dos objetos paramétricos. Hipóteses em D-107.

Oráculos à mão (volumes em m³):
- Seção retangular b = 0,10 × h = 0,05 centrada no caminho (u de −0,05 a 0,05; v de 0 a 0,05) andando pelo caminho em L
  (0; 0) → (L; 0) → (L; L) com L = 2: o centroide fica no caminho (ū = 0), as esquadrias não mudam o volume,
  V = 0,10·0,05·(2 + 2) = 0,02.
- Perfil I (b = 0,20; h = 0,40; tf = 0,02; tw = 0,01; área 2·0,20·0,02 + 0,36·0,01 = 0,0116, como no N.4a) num trecho
  reto de comprimento c = 3: V = 0,0116·3 = 0,0348. Seção simétrica em u: ū = 0; a base fica no v mais baixo (v de
  0 a 0,40).
- Seção livre (u; v) = (0; 0), (a; 0), (0; a) com a = 0,3 (triângulo de área 0,045, ū = a/3 = 0,1) no mesmo L de
  lado 2 (dobra de 90° à esquerda, tg 45° = 1): V = 0,045·(4 − 2·0,1·1) = 0,045·3,8 = 0,171. Conferência pela fibra:
  na distância u a fibra mede 4 − 2u e a altura do triângulo é a − u, V = ∫₀^a (a − u)(4 − 2u) du
  = 4·a²/2 − 2·a³/6 = 0,18 − 0,009 = 0,171.
"""
import json

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import biblioteca_parametrica as bp
from estructo.modelo import comandos as cmd
from estructo.modelo import parametricos as pm
from tests.test_elementos_fisicos import _modelo, _pav

P, Parte, D = pm.Parametro, pm.ParteParametrica, pm.DefinicaoParametrica
L_CAMINHO = [("0", "0"), ("L", "0"), ("L", "L")]


def _corrimao():
    return D("Corrimão em L", parametros=[P("L", 2.0, 0.5, 10.0), P("b", 0.10), P("h", 0.05)], partes=[
        Parte("Barra", "Varredura", secao="Retangular", dimensoes={"b": "b", "h": "h"}, caminho=list(L_CAMINHO))])


def test_secao_retangular_no_caminho_em_l():
    obj, = pm.instanciar(_corrimao())
    assert obj.tipo == "Varredura" and obj.caminho == [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)]
    assert min(v for _, v in obj.secao) == pytest.approx(0.0) and max(v for _, v in obj.secao) == pytest.approx(0.05)
    assert gv.volume(obj) == pytest.approx(0.02, rel=1e-9)
    assert gv.volume_da_malha(*gv.malha(obj)) == pytest.approx(0.02, rel=1e-9)
    obj, = pm.instanciar(_corrimao(), {"L": 3.0})                       # o caminho segue o parâmetro
    assert gv.volume(obj) == pytest.approx(0.10 * 0.05 * 6, rel=1e-9)


def test_perfil_i_em_trecho_reto():
    d = D("Viga I deitada", parametros=[P("c", 3.0)], partes=[
        Parte("Perfil", "Varredura", secao="I", dimensoes={"b": "0.2", "h": "0.4", "tf": "0.02", "tw": "0.01"},
              caminho=[("0", "0"), ("c", "0")])])
    obj, = pm.instanciar(d)
    assert gv.volume(obj) == pytest.approx(0.0348, rel=1e-9)
    assert gv.cotas(obj) == pytest.approx((0.0, 0.4))


def test_secao_livre_pelo_perfil():
    d = D("Cantoneira de canto", parametros=[P("a", 0.3)], partes=[
        Parte("Peça", "Varredura", perfil=[("0", "0"), ("a", "0"), ("0", "a")], caminho=[("0", "0"), ("2", "0"),
                                                                                          ("2", "2")])])
    obj, = pm.instanciar(d)
    assert obj.secao == [(0.0, 0.0), (0.3, 0.0), (0.0, 0.3)]                 # a seção livre fica como escrita
    assert gv.volume(obj) == pytest.approx(0.171, rel=1e-9)


def test_insercao_gira_e_replica():
    # inserida em (10; 5) girada 90°: o caminho local é o mesmo e o ângulo do sólido é 90°; duas cópias com passo z 1
    d = _corrimao()
    d.partes[0].replicar = ("2", "0", "0", "1")
    a, b = pm.instanciar(d, origem=(10.0, 5.0), angulo=1.5707963267948966)
    assert a.origem == pytest.approx((10.0, 5.0)) and b.cota_base == pytest.approx(1.0)
    caixa = gv.caixa_envolvente(a)
    assert caixa[0] == pytest.approx(8.0) and caixa[3] == pytest.approx(10.05)   # (x; y) → (10 − y; 5 + x): y local
    # de −0,05 a 2 (a seção sai 0,05 para a direita do 1º trecho) vira x de 8 a 10,05


@pytest.mark.parametrize("parte, trecho", [
    (Parte("X", "Varredura", secao="Retangular", dimensoes={"b": "0.1", "h": "0.1"}, caminho=[("0", "0")]), "caminho"),
    (Parte("X", "Varredura", secao="Retangular", dimensoes={"b": "0.1"}, caminho=L_CAMINHO), "h"),
    (Parte("X", "Varredura", perfil=[("0", "0"), ("1", "0")], caminho=L_CAMINHO), "seção"),
    (Parte("X", "Caixa", dimensoes={"largura": "1", "profundidade": "1", "altura": "1"}, caminho=L_CAMINHO),
     "caminho"),                                                       # caminho só vale na varredura
])
def test_parte_ruim_e_recusada(parte, trecho):
    with pytest.raises(ValueError, match=trecho):
        pm.instanciar(D("X", parametros=[P("L", 2.0)], partes=[parte]))


def test_json_biblioteca_e_comando(tmp_path):
    d = _corrimao()
    dados = pm.para_json(d)
    assert dados["partes"][0]["caminho"] == [["0", "0"], ["L", "0"], ["L", "L"]]
    assert pm.de_json(json.loads(json.dumps(dados))) == d
    bib = bp.BibliotecaParametrica()
    bp.adicionar(bib, d, "Gerais")
    bp.gravar(bib, tmp_path / ("b" + bp.EXTENSAO))
    assert bp.abrir(tmp_path / ("b" + bp.EXTENSAO)) == bib
    antigo = pm.para_json(bp.procurar(bp.exemplos(), "Mesa"))
    for parte in antigo["partes"]:
        del parte["caminho"]                                            # arquivo de antes do N.4d abre igual
    assert pm.de_json(antigo) == bp.procurar(bp.exemplos(), "Mesa")
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    tipo = _pav(e, "Tipo")
    cmd.Historico(proj).executar(pm.inserir_parametrico(e, tipo.id, dados, (1.0, 1.0)))
    assert tipo.volumetria[-1].tipo == "Varredura" and tipo.volumetria[-1].objeto_parametrico == "Corrimão em L"



@pytest.mark.parametrize("caminho", ["abc", [["0", "0", "1"]], [["0"]], 5])
def test_json_com_caminho_mal_formado_e_recusado(caminho):
    dados = pm.para_json(_corrimao())
    dados["partes"][0]["caminho"] = caminho
    with pytest.raises(ValueError, match="caminho"):
        pm.de_json(dados)
