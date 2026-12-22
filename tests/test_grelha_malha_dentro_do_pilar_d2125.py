"""D-2125 (VI.10b3h8): a malha da laje continua dentro do pilar, como o .GRE do TQS V26.

Medido no FOR0006M.GRE do TQS V26 da OBRA-8, 04-TIPO_02 (arquivos só na pasta privada, VI10b3h6), nos 20 pilares da
planta: a linha que chega ao pilar por um lado só fica com o G11; a que ATRAVESSA o pilar (laje dos dois lados, também
na nervurada) segue dentro dele como barra da própria seção, com nó em cada cruzamento, e cada face vai por RIGID ao
apoio mais perto da linha (o centroide ou, com a D-2124, o apoio da viga que entra pela face). P16 25 × 100: três linhas
em x e uma em y cruzando-se dentro dele, as oito faces no centroide 1534 («EEREEE»).

Caso montado à mão (nervurada bidirecional de intereixo 0,65, fôrmas 0,60, laje 3,90 × 3,90 com vigas de borda):
- nervuras nas linhas x = 0,65·k e y = 0,65·k; as quatro células do centro sem fôrma (maciço em volta do pilar);
- P5 0,20 × 0,60 com centro em (1,95; 1,95): faces x = 1,85 e 2,05, y = 1,65 e 2,25;
- a nervura y = 1,95 atravessa o P5 de x = 1,85 a 2,05 e a nervura x = 1,95, de y = 1,65 a 2,25; elas se cruzam no
  ponto (1,95; 1,95).
Esperado com o critério: barras de laje (1,85; 1,95)–(1,95; 1,95)–(2,05; 1,95) e (1,95; 1,65)–(1,95; 1,95)–(1,95; 2,25)
dentro do pilar, as quatro faces por elo rígido ao nó do centroide (1,95; 1,95), que é o único apoio da laje no P5, e
nenhum G11 nas faces. Sem o critério (padrão): na nervurada fora de capitel, o G11 de antes (D-186): a linha y = 1,95
com um nó de mola ligado às duas faces e a x = 1,95 com uma mola em cada face; nenhuma barra de laje dentro do pilar.
"""
import pytest

from estructo import criterios as cr
from estructo.modelo import Criterio, Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.formas_nervura import FormaNervura
from tests.test_grelha_pavimento import _gerar, _no_em, _pilar
from tests.test_grelha_viga_pela_face_d2123 import _barras_entre, _montar_d2124

pytestmark = pytest.mark.usefixtures("linha_na_face_antes_d2304")   # D-2304: oráculo da regra anterior

LADO = 3.90


def _caso(ligado):
    ed = Edificio("Malha no pilar", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                               Pavimento("Cobertura", 3.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (LADO, 0.0), (LADO, LADO), (0.0, LADO)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, fund)
    p5 = _pilar(ed, "P5", 1.95, 1.95, fund, fund, b=0.20, h=0.60)
    for nome, pts in (("V1", [(0.0, 0.0), (LADO, 0.0)]), ("V2", [(0.0, LADO), (LADO, LADO)]),
                      ("V3", [(0.0, 0.0), (0.0, LADO)]), ("V4", [(LADO, 0.0), (LADO, LADO)])):
        cob.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    forma = FormaNervura("C65", "Teste", "bidirecional", 0.21, 0.65, 0.60, 0.56, 0.65, 0.60, 0.56)
    vazios = [(0.325 + 0.65 * i, 0.325 + 0.65 * j) for i in range(6) for j in range(6)
              if not (2 <= i <= 3 and 2 <= j <= 3)]
    cob.lajes.append(el.Laje("L1", tipo="Nervurada", contorno=[(0.0, 0.0), (LADO, 0.0), (LADO, LADO), (0.0, LADO)],
                             espessura=0.25, nervura=el.NervuraLaje(forma, 0.04, 0.0, 0.0,
                                                                    [el.VazioLaje(c) for c in vazios])))
    if ligado is not None:
        proj.criterios.append(Criterio("grelha_malha_dentro_do_pilar", 1.0 if ligado else 0.0, "edifício", ed.id))
    return proj, ed, cob, p5


def _vinculos_no_p5(s, p5):
    nos = {n.id: n for n in s.nos}
    return sorted((round(nos[v.no].x, 6), round(nos[v.no].y, 6), (v.mola_regra.regra if v.mola_regra else "")[:3])
                  for v in s.vinculos if v.origem[0].elemento_id == p5.id)


def _laje_entre(s, a, b):
    return [x for x in s.barras if x.tipo == "grelha_laje" and
            {(round(s.no(x.no_i).x, 6), round(s.no(x.no_i).y, 6)),
             (round(s.no(x.no_j).x, 6), round(s.no(x.no_j).y, 6))} == {a, b}]


def _elos_ao(s, face, alvo):
    ids_face = {n.id for n in _no_em(s, *face)}
    ids_alvo = {n.id for n in _no_em(s, *alvo)}
    return [x for x in s.barras if x.tipo == "elo_rigido" and {x.no_i, x.no_j} & ids_face and
            {x.no_i, x.no_j} & ids_alvo]


def test_criterio_no_catalogo_ligado_por_padrao():
    d = cr.POR_CHAVE["grelha_malha_dentro_do_pilar"]     # D-2367: ligado por padrão (Eng. Rodrigo, 20/12/2026)
    assert d.padrao == 1.0 and (d.minimo, d.maximo) == (0.0, 1.0)


def test_nervuras_atravessam_o_pilar_e_as_faces_vao_ao_centroide():
    proj, ed, cob, p5 = _caso(True)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    meio = (1.95, 1.95)
    for face in ((1.85, 1.95), (2.05, 1.95), (1.95, 1.65), (1.95, 2.25)):
        assert _laje_entre(s, face, meio), face                # barra da nervura dentro do pilar até o cruzamento
        assert _elos_ao(s, face, meio), face                   # face por elo rígido ao centroide
    # um só apoio da laje no P5, no centroide (com as molas do pilar inteiro, G11 desligado); nenhum G11 nas faces
    (apoio,) = _vinculos_no_p5(s, p5)
    assert apoio[:2] == (1.95, 1.95) and apoio[2] == "G11"
    assert "desligado" in next(v for v in s.vinculos if v.origem[0].elemento_id == p5.id).mola_regra.regra


@pytest.mark.parametrize("ligado", (False,))
def test_desligado_g11_nas_faces_como_antes(ligado):
    proj, ed, cob, p5 = _caso(ligado)
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    assert [v[:2] for v in _vinculos_no_p5(s, p5)] == [(1.85, 1.95), (1.95, 1.65), (1.95, 2.25)]
    assert not _laje_entre(s, (1.85, 1.95), (1.95, 1.95))
    assert not _laje_entre(s, (1.95, 1.65), (1.95, 1.95))


def test_com_a_d2124_a_face_vai_ao_apoio_da_viga_mais_perto():
    """Caso da D-2124 (laje maciça, P5 0,20 × 1,00 com a V5 entrando pela face y = 1,00 e apoiada em (2,05; 1,15)) com
    a malha: a linha y = 1,05 cruza a V5 em (2,05; 1,05) e as faces vão ao apoio da V5 (0,10 da linha × 0,45 do
    centroide), com a barra de laje de cada face até o nó da V5. A linha y = 1,40 chega pela direita na borda da faixa
    da V7 (y = 1,20 a 1,40): não atravessa (D-1931) e fica com o G11 nas duas faces."""
    proj, ed, cob, _p5 = _montar_d2124(True)
    proj.criterios.append(Criterio("grelha_malha_dentro_do_pilar", 1.0, "edifício", ed.id))
    s = _gerar(proj, ed, cob)
    assert s.erros == []
    for face in ((1.95, 1.05), (2.15, 1.05)):
        assert _barras_entre(s, "elo_rigido", face, (2.05, 1.15))
        assert _laje_entre(s, face, (2.05, 1.05))
    assert _barras_entre(s, "grelha_viga", (2.05, 0.70), (2.05, 1.05))
    assert _barras_entre(s, "grelha_viga", (2.05, 1.05), (2.05, 1.15))
    g11 = {(round(s.no(v.no).x, 6), round(s.no(v.no).y, 6)) for v in s.vinculos
           if v.mola_regra and v.mola_regra.regra.startswith("G11: apoio elástico independente")}
    assert {(1.95, 1.40), (2.15, 1.40)} <= g11


def test_transferencia_no_alem_da_ponta_da_viga_vai_a_ponta_da_barra():
    """D-2125: o nó da grelha numa abscissa da viga além da ponta da barra do pórtico (dentro do pilar: o apoio da
    D-2123 e o cruzamento da D-2124, na OBRA-8 a −0,175 m) vai à ponta da barra mais perto; antes não havia destino e
    a grelha inteira da planta saía do pórtico (S3-GRELHA-FORA). Pórtico montado à mão: viga V de x = 0 a 4 em duas
    barras (intervalos 0–2 e 2–4). s = −0,175 → barra 1 na posição 0, Q = (0, 0, 3); s = 4,30 → barra 2 na posição
    2,0, Q = (4, 0, 3); s = −1,20 (além de 1 m) e s = 2,0 + meio de vão sem barra continuam como antes."""
    from types import SimpleNamespace as NS

    from estructo.analitico.transferencia import _Portico

    def no(i, x):
        return NS(id=i, x=x, y=0.0, z=3.0, origem=())

    def barra(i, a, b, s0, s1):
        return NS(id=i, tipo="viga", no_i=a, no_j=b, offset_i=None, offset_j=None,
                  origem=(NS(elemento_id="V", ocorrencia=1, motivo="trecho_viga", intervalo=(s0, s1)),))

    snap = NS(nos=(no("a", 0.0), no("b", 2.0), no("c", 4.0)), offsets=(), cascas=(),
              barras=(barra("B1", "a", "b", 0.0, 2.0), barra("B2", "b", "c", 2.0, 4.0)))
    pt = _Portico(snap)
    b, pos, q = pt.na_viga("V", 1, -0.175, (-0.175, 0.0, 3.0))
    assert (b.id, pos, q) == ("B1", 0.0, (0.0, 0.0, 3.0))
    b, pos, q = pt.na_viga("V", 1, 4.30, (4.30, 0.0, 3.0))
    assert (b.id, pos, q) == ("B2", 2.0, (4.0, 0.0, 3.0))
    assert pt.na_viga("V", 1, -1.20, (-1.20, 0.0, 3.0)) is None
    b, pos, _q = pt.na_viga("V", 1, 1.0, (1.0, 0.0, 3.0))           # dentro: como antes
    assert (b.id, pos) == ("B1", 1.0)
