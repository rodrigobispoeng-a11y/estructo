"""N.3: transformar sólidos de volumetria pelos comandos de domínio (mover, copiar, espelhar, girar, escalar).

Oráculo: a posição esperada de cada vértice é escrita à mão (translação somada, giro de 90° (x, y) → (−y, x),
espelho pela reta x = 0 (x, y) → (−x, y)) e comparada com a malha e a caixa envolvente do sólido transformado.
O volume não muda no mover, girar e espelhar, e no escalar de fator k multiplica por k³ (homotetia).
"""
import math

import pytest

from estructo.geometria import volumetria as gv
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from estructo.modelo import volumetria as vol
from tests.test_elementos_fisicos import _modelo, _pav

L_CONTORNO = [(0.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 1.0), (1.0, 2.0), (0.0, 2.0)]
ANEL = [(1.0, 0.0), (2.0, 0.0), (2.0, 1.0), (1.0, 1.0)]


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    h = cmd.Historico(proj)
    tipo = _pav(e, "Tipo")
    h.executar(vol.criar_volumetria(e, tipo.id, "Caixa", origem=(1.0, 0.0), largura=2, profundidade=1, altura=3))
    h.executar(vol.criar_volumetria(e, tipo.id, "Extrusão", origem=(2.0, 1.0), contorno=L_CONTORNO, altura=1))
    h.executar(vol.criar_volumetria(e, tipo.id, "Revolução", origem=(0.0, 0.0), perfil=ANEL,
                                    angulo_revolucao=math.pi / 2))
    h.executar(vol.criar_volumetria(e, tipo.id, "Cone", origem=(5.0, 5.0), raio=1, raio_topo=0.5, altura=2))
    return e, h, tipo


def _planta(obj):
    """Vértices da projeção em planta, arredondados (conjunto, para comparar sem depender da ordem)."""
    return {(round(x, 9) + 0.0, round(y, 9) + 0.0) for anel in gv.projecao_planta(obj, n=8) for x, y in anel}


def test_mover(ctx):
    e, h, tipo = ctx
    caixa, extr = tipo.volumetria[0], tipo.volumetria[1]
    h.executar(cmd.mover(e, [caixa.id, extr.id], 10.0, -1.0))
    assert caixa.origem == (11.0, -1.0) and extr.origem == (12.0, 0.0)
    assert _planta(caixa) == {(10.0, -1.5), (12.0, -1.5), (12.0, -0.5), (10.0, -0.5)}
    assert extr.contorno == L_CONTORNO                     # o contorno é local
    h.desfazer()
    assert caixa.origem == (1.0, 0.0)


def test_copiar_ganha_id_e_nome_novos(ctx):
    e, h, tipo = ctx
    caixa = tipo.volumetria[0]
    dif = h.executar(cmd.copiar(e, [caixa.id], 0.0, 5.0))
    copia = tipo.volumetria[-1]
    assert dif.criados[0].id == copia.id != caixa.id and copia.nome == "VOL1'" and copia.origem == (1.0, 5.0)
    assert gv.volume(copia) == gv.volume(caixa) == 6.0


def test_girar_90(ctx):
    e, h, tipo = ctx
    caixa, extr, rev = tipo.volumetria[:3]
    h.executar(cmd.girar(e, [caixa.id, extr.id, rev.id], (0.0, 0.0), math.pi / 2))
    # caixa de 2 × 1 com centro (1, 0): cantos (0, ±0,5) e (2, ±0,5) → (∓0,5, 0) e (∓0,5, 2)
    assert _planta(caixa) == {(0.5, 0.0), (0.5, 2.0), (-0.5, 2.0), (-0.5, 0.0)}
    # L com origem (2, 1): vértice local (3, 0) está em (5, 1) → (−1, 5)
    assert (-1.0, 5.0) in _planta(extr) and gv.caixa_envolvente(extr) == pytest.approx((-3.0, 2.0, 0, -1.0, 5.0, 1))
    # quarto de anel de 0 a π/2 → de π/2 a π: x ∈ [−2, 0], y ∈ [0, 2]
    assert gv.caixa_envolvente(rev) == pytest.approx((-2.0, 0.0, 0.0, 0.0, 2.0, 1.0))
    assert gv.volume(extr) == pytest.approx(4.0)


def test_espelhar_pelo_eixo_y(ctx):
    e, h, tipo = ctx
    extr, rev = tipo.volumetria[1], tipo.volumetria[2]
    esperado_extr = {(-x, y) for x, y in _planta(extr)}
    esperado_rev = gv.caixa_envolvente(rev)
    h.executar(cmd.espelhar(e, [extr.id, rev.id], (0.0, 0.0), (0.0, 1.0), apagar_originais=True))
    assert _planta(extr) == {(x + 0.0, y) for x, y in esperado_extr}
    # quarto de anel no 1º quadrante → 2º quadrante: x ∈ [−2, 0], y ∈ [0, 2]
    assert esperado_rev == pytest.approx((0.0, 0.0, 0.0, 2.0, 2.0, 1.0))
    assert gv.caixa_envolvente(rev) == pytest.approx((-2.0, 0.0, 0.0, 0.0, 2.0, 1.0))
    # a malha também: todos os vértices com x ≤ 0
    assert max(v[0] for v in gv.malha(rev)[0]) <= 1e-9
    assert vol.problemas_volumetria(extr) == []            # o contorno espelhado continua simples


def test_espelhar_copia_mantem_original(ctx):
    e, h, tipo = ctx
    caixa = tipo.volumetria[0]
    h.executar(cmd.espelhar(e, [caixa.id], (0.0, 0.0), (0.0, 1.0)))
    assert caixa.origem == (1.0, 0.0) and tipo.volumetria[-1].origem == (-1.0, 0.0)


def test_escalar(ctx):
    e, h, tipo = ctx
    caixa, cone = tipo.volumetria[0], tipo.volumetria[3]
    v_caixa, v_cone = gv.volume(caixa), gv.volume(cone)
    h.executar(cmd.escalar(e, [caixa.id, cone.id], (0.0, 0.0), 2.0))
    assert caixa.origem == (2.0, 0.0) and (caixa.largura, caixa.profundidade, caixa.altura) == (4, 2, 6)
    assert gv.volume(caixa) == pytest.approx(8 * v_caixa) and gv.volume(cone) == pytest.approx(8 * v_cone)
    assert cone.origem == (10.0, 10.0) and cone.raio_topo == 1.0 and caixa.cota_base == 0.0
    h.desfazer()
    assert caixa.largura == 2


def test_escalar_revolucao_mantem_a_base(ctx):
    """Perfil de z 0,5 a 1,5 m, fator 1,7 em volta da origem do eixo: z vai de 0,5 a 0,5 + 1,7 × 1,0 = 2,2 m (a base
    fica em 0,5 m acima do piso, D-101), r de 0–2 m para 0–3,4 m, volume × 1,7³."""
    e, h, tipo = ctx
    obj = tipo.volumetria[2]
    h.executar(vol.alterar_volumetria(e, obj.id, perfil=[(0.0, 0.5), (2.0, 0.5), (0.0, 1.5)]))
    v0 = gv.volume(obj)
    h.executar(cmd.escalar(e, [obj.id], (0.0, 0.0), 1.7))
    assert [c for p in obj.perfil for c in p] == pytest.approx([0.0, 0.5, 3.4, 0.5, 0.0, 2.2])
    z0, z1 = gv.cotas(obj, 0.0)
    assert (z0, z1) == pytest.approx((0.5, 2.2))
    assert gv.volume(obj) == pytest.approx(1.7 ** 3 * v0)


def test_duplicar_edificio_renova_ids_da_volumetria(ctx):
    from estructo.modelo import duplicar_edificio, validar
    e, h, tipo = ctx
    copia = duplicar_edificio(h.projeto, e, "Cópia")
    ids_copia = {o.id for o in _pav(copia, "Tipo").volumetria}
    assert len(ids_copia) == 4 and not ids_copia & {o.id for o in tipo.volumetria}
    assert not [p for p in validar(h.projeto) if "repetido" in p.mensagem]


def test_escalar_so_estrutural_continua_recusado(ctx):
    e, h, _ = ctx
    with pytest.raises(cmd.ComandoRecusado, match="escalar vale"):
        cmd.escalar(e, [e.pilares[0].id], (0.0, 0.0), 2.0)
