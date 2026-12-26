"""N.2c: extrusão ao longo de caminho (varredura) de volumetria (PLANEJAMENTO 15.4, hipóteses em DUVIDAS D-106).

A seção (u, v) anda por um caminho em planta (polilinha aberta, local): u à esquerda do sentido do caminho, v para
cima a partir da base. Nas dobras a seção é cortada no plano da bissetriz (junta em meia-esquadria).

Oráculos à mão, caminho em L: (0, 0) → (4, 0) → (4, 3), dobra de 90° à esquerda em (4, 0), comprimento 7.
- Seção quadrada 0,2 × 0,2 centrada no caminho (u de −0,1 a 0,1, v de 0 a 0,2): pelos dois trechos, cada pedaço
  cortado na esquadria perde de um lado o que ganha do outro, V = 0,04 · 7 = 0,28.
- Seção 0,4 × 0,3 toda à esquerda (u de 0 a 0,4, v de 0 a 0,3): a reta paralela ao caminho na distância u é y = u no
  1º trecho e x = 4 − u no 2º; elas se encontram em (4 − u, u). O 1º trecho vai de x = 0 a 4 − u (comprimento 4 − u)
  e o 2º de y = u a 3 (comprimento 3 − u): 7 − 2u. V = 0,3 · ∫₀^0,4 (7 − 2u) du = 0,3 · (2,8 − 0,16) = 0,792.
  A planta é o polígono (0; 0,4), (3,6; 0,4), (3,6; 3), (4; 3), (4; 0), (0; 0), de área 2,8 − 0,16 = 2,64.
- A mesma seção toda à direita (u de −0,4 a 0): V = 0,3 · ∫₋₀,₄⁰ (7 − 2u) du = 0,3 · (2,8 + 0,16) = 0,888.
"""
import math

import pytest

from estructo.geometria import poligonos as pg
from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import volumetria as vol
from estructo.modelo.volumetria import ObjetoVolumetria
from tests.test_elementos_fisicos import _modelo, _pav

APROX = dict(rel=1e-9, abs=1e-9)
CAMINHO_L = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)]
CENTRADA = [(-0.1, 0.0), (0.1, 0.0), (0.1, 0.2), (-0.1, 0.2)]
ESQUERDA = [(0.0, 0.0), (0.4, 0.0), (0.4, 0.3), (0.0, 0.3)]
DIREITA = [(-0.4, 0.0), (0.0, 0.0), (0.0, 0.3), (-0.4, 0.3)]


def _varredura(caminho=CAMINHO_L, secao=ESQUERDA, **campos):
    return ObjetoVolumetria(tipo="Varredura", caminho=list(caminho), secao=list(secao), **campos)


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    return proj, e, cmd.Historico(proj)


# --- volume exato e malha -------------------------------------------------------------------------
@pytest.mark.parametrize("secao, esperado", [
    (CENTRADA, 0.28), (ESQUERDA, 0.792), (DIREITA, 0.888), (ESQUERDA[::-1], 0.792),   # sentido horário também
])
def test_volume_exato_e_da_malha(secao, esperado):
    obj = _varredura(secao=secao)
    assert gv.volume(obj) == pytest.approx(esperado, **APROX)
    vert, faces = gv.malha(obj)
    assert gv.volume_da_malha(vert, faces) == pytest.approx(esperado, **APROX)   # faces para fora, malha fechada
    lados = {}
    for f in faces:
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            lados[(a, b)] = lados.get((a, b), 0) + 1
    assert all(lados.get((b, a)) == 1 for a, b in lados)                        # cada aresta nas duas faces


def test_caminho_reto_e_prisma():
    # trecho reto de 5 m, seção triangular de catetos 0,6 e 0,3 (área 0,09): V = 0,45 (A·L, sem dobra)
    obj = _varredura([(0, 0), (5, 0)], [(0, 0), (0.6, 0), (0, 0.3)])
    assert gv.volume(obj) == pytest.approx(0.45, **APROX)
    assert gv.volume_da_malha(*gv.malha(obj)) == pytest.approx(0.45, **APROX)


def test_dobra_a_direita_espelha_a_conta():
    # o mesmo L com a dobra à direita, (0, 0) → (4, 0) → (4, −3): a seção à esquerda fica do lado de fora (0,888)
    obj = _varredura([(0, 0), (4, 0), (4, -3)], ESQUERDA)
    assert gv.volume(obj) == pytest.approx(0.888, **APROX)
    assert gv.volume_da_malha(*gv.malha(obj)) == pytest.approx(0.888, **APROX)


def test_vertices_das_juntas_na_esquadria():
    # o canto de dentro da seção à esquerda (u = 0,4) fica em (3,6; 0,4), na bissetriz da dobra
    vert, _ = gv.malha(_varredura())
    assert any(v == pytest.approx((3.6, 0.4, 0.0), abs=1e-12) for v in vert)
    assert any(v == pytest.approx((3.6, 0.4, 0.3), abs=1e-12) for v in vert)


# --- planta, caixa e cotas ------------------------------------------------------------------------
def test_projecao_em_planta():
    anel, = gv.projecao_planta(_varredura())
    assert pg.area(anel) == pytest.approx(2.64, **APROX)
    esperado = {(0.0, 0.4), (3.6, 0.4), (3.6, 3.0), (4.0, 3.0), (4.0, 0.0), (0.0, 0.0)}
    assert {(round(x, 9) + 0.0, round(y, 9) + 0.0) for x, y in anel} == esperado


def test_caixa_e_cotas_com_giro_e_origem():
    # origem (10, 5) e giro de 90°: (x, y) local → (10 − y, 5 + x); x de 0 a 4 e y de 0 a 3 → x de 7 a 10, y de 5 a 9
    obj = _varredura(origem=(10.0, 5.0), angulo=math.pi / 2, cota_base=0.5)
    assert gv.caixa_envolvente(obj, 3.0) == pytest.approx((7.0, 5.0, 3.5, 10.0, 9.0, 3.8), **APROX)
    assert gv.cotas(obj, 3.0) == pytest.approx((3.5, 3.8), **APROX)
    vert, _ = gv.malha(obj, 3.0)
    assert min(v[2] for v in vert) == pytest.approx(3.5) and max(v[2] for v in vert) == pytest.approx(3.8)


def test_secao_abaixo_da_base():
    # v pode ser negativo (a seção desce do ponto de inserção): v de −0,2 a 0,1 → cotas −0,2 e 0,1
    obj = _varredura(secao=[(-0.1, -0.2), (0.1, -0.2), (0.1, 0.1), (-0.1, 0.1)])
    assert gv.cotas(obj) == pytest.approx((-0.2, 0.1))
    assert gv.volume(obj) == pytest.approx(0.06 * 7, **APROX)


# --- validação ------------------------------------------------------------------------------------
@pytest.mark.parametrize("campos, campo", [
    ({"caminho": [(0.0, 0.0)]}, "caminho"),                                    # um ponto só
    ({"caminho": [(0.0, 0.0), (0.0, 0.0), (1.0, 0.0)]}, "caminho"),            # trecho nulo
    ({"caminho": [(0.0, 0.0), (2.0, 0.0), (1.0, 0.0)]}, "caminho"),            # volta sobre si
    ({"caminho": [(0, 0), (2, 0), (2, 2), (1, 2), (1, -1)]}, "caminho"),     # cruza
    ({"secao": [(0.0, 0.0), (1.0, 0.0)]}, "secao"),                            # seção sem área
    ({"secao": [(0, 0), (1, 1), (1, 0), (0, 1)]}, "secao"),                    # seção cruzada
    # 1º trecho de 0,1 m e a seção a 0,4 m à esquerda de uma dobra à esquerda: o lado de dentro some (0,1 − 0,4 < 0)
    ({"caminho": [(0.0, 0.0), (0.1, 0.0), (0.1, 1.0)]}, "secao"),
    # gancho: o último trecho desce até y = 0,05 em x = 1 sem tocar no caminho do 1º (y = 0), mas a faixa dele
    # (x de 0,9 a 1,1, seção centrada de 0,2) entra na faixa do 1º (y de −0,1 a 0,1); as juntas, sozinhas, cabem
    # (trechos de 3; 1; 2 e 0,95 m contra 0,1·(tg 45° + tg 45°) = 0,2 no pior)
    ({"caminho": [(0, 0), (3, 0), (3, 1), (1, 1), (1, 0.05)], "secao": CENTRADA}, "secao"),
])
def test_validacao(campos, campo):
    obj = _varredura(**{"caminho": CAMINHO_L, "secao": ESQUERDA, **campos})
    assert campo in {c for c, _ in vol.problemas_volumetria(obj)}


def test_dobra_quase_de_volta_e_recusada():
    # 179,5°: a esquadria iria para o infinito (1/cos 89,75°); acima de 179° a dobra é recusada (D-106)
    a = math.radians(179.5)
    obj = _varredura([(0, 0), (5, 0), (5 + 5 * math.cos(a), 5 * math.sin(a))], CENTRADA)
    assert "caminho" in {c for c, _ in vol.problemas_volumetria(obj)}


def test_valida_e_sem_problemas():
    assert vol.problemas_volumetria(_varredura()) == []
    assert vol.problemas_volumetria(_varredura(secao=CENTRADA)) == []


# --- comandos, arquivo e transformações ------------------------------------------------------------
def test_criar_pelo_comando_com_listas_do_json(ctx):
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    h.executar(vol.criar_volumetria(e, tipo.id, "Varredura", caminho=[[0, 0], [4, 0], [4, 3]],
                                    secao=[list(p) for p in ESQUERDA]))
    obj = tipo.volumetria[-1]
    assert obj.caminho[1] == (4, 0) and obj.secao[2] == (0.4, 0.3)
    assert gv.volume(obj) == pytest.approx(0.792, **APROX)
    assert obj.descricao().startswith("Varredura")
    with pytest.raises(cmd.ComandoRecusado):
        vol.criar_volumetria(e, tipo.id, "Varredura", caminho=[[0, 0]], secao=ESQUERDA)


def test_salvar_e_abrir(ctx, tmp_path):
    from estructo.modelo import arquivo
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    h.executar(vol.criar_volumetria(e, tipo.id, "Varredura", caminho=CAMINHO_L, secao=ESQUERDA, origem=(1, 1)))
    aberto = arquivo.abrir(arquivo.salvar(proj, tmp_path / "p.estr"))
    pav = next(p for p in aberto.edificios[0].pavimentos if p.id == tipo.id)
    assert pav.volumetria == tipo.volumetria and pav.volumetria[0].secao[1] == (0.4, 0.0)


def _criada(ctx, **campos):
    proj, e, h = ctx
    tipo = _pav(e, "Tipo")
    h.executar(vol.criar_volumetria(e, tipo.id, "Varredura", caminho=CAMINHO_L, secao=ESQUERDA, **campos))
    return e, h, tipo.volumetria[-1]


def _planta(obj):
    return {(round(x, 9) + 0.0, round(y, 9) + 0.0) for anel in gv.projecao_planta(obj) for x, y in anel}


def test_mover_e_girar(ctx):
    e, h, obj = _criada(ctx)
    h.executar(cmd.mover(e, [obj.id], 1.0, 2.0))
    assert obj.caminho == CAMINHO_L and (1.0, 2.4) in _planta(obj)
    h.executar(cmd.girar(e, [obj.id], (0.0, 0.0), math.pi / 2))
    # (x, y) → (−y, x): (4,6; 2,4) → (−2,4; 4,6)
    assert (-2.4, 4.6) in _planta(obj) and gv.volume(obj) == pytest.approx(0.792, **APROX)


def test_espelhar_leva_a_secao_para_o_outro_lado(ctx):
    # espelho pela reta x = 0: (x, y) → (−x, y). A dobra vira à direita e a seção à esquerda do caminho original
    # tem que ficar à direita do caminho espelhado, do lado de dentro de novo: o volume continua 0,792, e a planta é
    # o espelho da planta (sem a troca de lado da seção daria 0,888)
    e, h, obj = _criada(ctx)
    antes = _planta(obj)
    h.executar(cmd.espelhar(e, [obj.id], (0.0, 0.0), (0.0, 1.0), apagar_originais=True))
    novo = next(o for p in e.pavimentos for o in p.volumetria)
    assert gv.volume(novo) == pytest.approx(0.792, **APROX)
    assert gv.volume_da_malha(*gv.malha(novo)) == pytest.approx(0.792, **APROX)
    assert _planta(novo) == {(-x + 0.0, y) for x, y in antes}


def test_escalar_mantem_a_base(ctx):
    # homotetia k = 2 em volta de (0, 0): o volume vezes 8; a base (v mínimo) fica na mesma cota (D-101)
    e, h, obj = _criada(ctx, cota_base=0.5)
    h.executar(cmd.escalar(e, [obj.id], (0.0, 0.0), 2.0))
    assert gv.volume(obj) == pytest.approx(0.792 * 8, **APROX)
    assert gv.cotas(obj) == pytest.approx((0.5, 1.1))
    assert obj.caminho == [(0.0, 0.0), (8.0, 0.0), (8.0, 6.0)]


# --- painel Propriedades ------------------------------------------------------------------------
def test_painel_mostra_e_altera_caminho_e_secao():
    from estructo_ui import volumetria as vol_ui
    obj = _varredura()
    chaves = {p.chave for p in vol_ui.descricao_para([obj]).propriedades}
    assert {"caminho_texto", "secao_texto"} <= chaves and "contorno_texto" not in chaves
    at = vol_ui.AtributosVolumetria(obj)
    assert at.get("caminho_texto") == "0;0 | 400;0 | 400;300" and at.get("secao_texto") == "0;0 | 40;0 | 40;30 | 0;30"
    campos = at.campos_do_dominio({"caminho_texto": "0;0 | 500;0", "secao_texto": "0;0 | 20;0 | 0;20"})
    assert campos == {"caminho": [(0.0, 0.0), (5.0, 0.0)], "secao": [(0.0, 0.0), (0.2, 0.0), (0.0, 0.2)]}
    assert vol_ui.TIPO_DO_COMANDO["vol_extrusao"] == "Extrusão"          # a extrusão vertical continua no clique
