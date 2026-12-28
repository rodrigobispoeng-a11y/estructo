"""MET.22b11: as chapas de nó do contraventamento menores (D-3751 e D-3752): ponto de trabalho junto da viga, folgas de 10 mm, solda do diâmetro do tubo e cantos
de 5 em 5 mm, com o pilar verificado para a excentricidade. Contas à mão em cada teste."""
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import conjuntos_soldados as cs
from estructo.aco import fabricacao as fb
from estructo.aco import verificacao_chapas_de_no as vc
from estructo.aco import verificacao_edificio as ve
from estructo.modelo import Criterio
from estructo.modelo import pecas_soldadas as ps

sys.path.insert(0, str(Path(__file__).parents[1] / "tools" / "bench"))
from capturar_met21b import galpao  # noqa: E402

NO_EIXO = "No eixo da viga"


def _nos(e, criterios):
    t = fb.nos_da_fabricacao(e, criterios)
    return t, {(e.barras_metalicas[[b.id for b in e.barras_metalicas].index(n.barras[0].ident)].nome, n.barras[0].ponta): (n, f.chapas[n.chave])
               for f in t.contraventamentos for n in f.nos}


def _com(p, e, valor):
    return [*p.criterios, Criterio("metalicas_detalhe_ponto_de_trabalho", valor, "edifício", e.id)]


@pytest.mark.parametrize("giro, nivel, excentricidade, t", [(0.0, 3.69, 0.155, 95.0), (90.0, 3.765, 0.080, 235.0)])
def test_o_ponto_de_trabalho_desce_so_o_que_a_viga_afasta(giro, nivel, excentricidade, t):
    """B12, de (0; 0) a (6; 4), com a W 310 × 38,7 (310 mm) embaixo do nível +4,00 e o tubo de raio 44,45. Do eixo da viga, a 3,845, ao topo da base, a 0 (o ponto do
    pé só sobe depois): sen 0,5396, cos 0,8420.
    Pela alma, a 3,8 mm: o pilar afasta (3,8 + 10 + 44,45·sen)/cos = 44,9 mm e a viga pede que o ponto desça 155 + 10 + 44,45·cos − 44,9·sen = 178,2, que para na face dela,
    155. Ali a ponta sai a (10 + 44,45·cos)/sen: com sen 0,5161, 93,2 → 95 mm.
    Pela mesa, a 158,5 mm: (158,5 + 10 + 24,0)/cos = 228,6; 155 + 10 + 37,4 − 228,6·sen = 79,1 → 80 mm. Ali, com sen 0,5238 e cos 0,8518, a viga
    ainda governa: (75 + 10 + 44,45·cos)/sen = 234,6 → 235 mm."""
    p, e = galpao()
    for q in e.pilares:
        q.angulo += math.radians(giro)
    saida, nos = _nos(e, p.criterios)
    n, c = nos["B12", 1]
    assert c.origem[2] == pytest.approx(nivel, abs=1e-6)
    ident = next(b.id for b in e.barras_metalicas if b.nome == "B12")
    pilar, braco = saida.excentricos[ident, 1]
    assert pilar == e.pilares[1].id and tuple(braco) == pytest.approx((0, 0, -excentricidade), abs=1e-9)
    assert math.dist(n.barras[0].eixo, n.barras[0].inicio) == pytest.approx(t, abs=0.1)


def test_com_o_ponto_no_eixo_da_viga_nao_ha_excentricidade():
    p, e = galpao()
    saida, nos = _nos(e, _com(p, e, NO_EIXO))
    assert not saida.excentricos and nos["B12", 1][1].origem[2] == pytest.approx(3.845, abs=1e-6)


def test_cantos_de_5_em_5_mm_e_a_medida_da_lista():
    """Os cantos são medidos do pé da chapa no perfil. O retângulo do corte é o de medidas redondas, também na chapa inclinada."""
    p, e = galpao()
    t = fb.nos_da_fabricacao(e, p.criterios)
    for f in t.contraventamentos + t.cruzamentos:
        for no in f.nos:
            c = f.chapas[no.chave]
            q = 1000 * np.array(c.contorno)
            passos = (q - q[0]) / 5
            assert np.abs(passos - passos.round()).max() < 1e-3
            x = cs.chapa_exata(t.edificio, c)
            assert x.largura % 5 == 0 and x.altura % 5 == 0 and max(x.largura, x.altura) <= 410


def test_a_medida_redonda_so_passa_na_frente_da_menor_ate_o_dobro():
    """Triângulo 200 × 100 (hipotenusa 223,6 × 89,4, a mesma área): fica 200 × 100. Tira de 300 × 20 a 45°, com pés de 5 mm no esquadro: continua a tira."""
    @dataclass
    class _E:
        parafusos_metalicos: list = field(default_factory=list)
        chapas_metalicas: list = field(default_factory=list)

    def medidas(contorno):
        x = cs.chapa_exata(_E(), ps.ChapaMetalica(contorno=[(a / 1000, b / 1000) for a, b in contorno], espessura=9.5, aco="ASTM A36"))
        return sorted((x.largura, x.altura))
    assert medidas([(0, 0), (200, 0), (0, 100)]) == [100, 200]
    a, b = medidas([(0, 0), (5, 0), (205, 200), (205, 205), (200, 205), (0, 5)])
    assert a < 10 and b > 280


# --- o pilar ----------------------------------------------------------------------------------------------------------------
def test_momento_da_excentricidade():
    """10 kN de tração numa barra que sai do nó para +x e para baixo, 30° com a horizontal; o ponto de trabalho 155 mm abaixo do cruzamento. A parcela vertical passa
    pelo eixo do pilar; a horizontal, 10·cos 30° = 8,66 kN, faz 8,66·0,155 = 1,342 kN·m em torno de y."""
    d = (math.cos(math.radians(30)), 0.0, -0.5)
    m = vc.momento_da_excentricidade([10.0, -20.0], d, (0.0, 0.0, -0.155))
    assert m[0] == pytest.approx([0, -1.3423, 0], abs=1e-4) and m[1] == pytest.approx([0, 2.6847, 0], abs=1e-4)


class _Falso:
    """Dois lances de 4 e 3 m do pilar P, em (0; 0), e a diagonal D, que chega nele em +4,00 vinda de (3; 0; 0): 3-4-5."""
    def __init__(self):
        def peca(i, a, b, L):
            return SimpleNamespace(elemento=SimpleNamespace(id=i, inicio=a, fim=b), L=L, tipo="Pilar" if i == "P" else "Contraventamento")
        self.pecas = [peca("P", None, None, 4.0), peca("P", None, None, 3.0), peca("D", (3.0, 0.0, 0.0), (0.0, 0.0, 4.0), 5.0)]
        self._estacoes = [(None, np.array(x)) for x in ([0.0, 2.0, 4.0], [0.0, 1.5, 3.0], [0.0, 5.0])]

    def alturas(self, n):
        return ((0.0, 4.0), (4.0, 7.0), (0.0, 4.0))[n]

    def eixos_da_secao(self, n):
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])

    def _esforcos(self, n):
        esf = np.zeros((2, 3 if n < 2 else 2, 6))
        if n < 2:
            esf[0, :, 5], esf[1, :, 5] = 1.0, -2.0           # em torno do y do edifício
        else:
            esf[0, :, 0], esf[1, :, 0] = 50.0, -20.0
        return esf

    def _com(self, n, _perfil):
        return self.pecas[n], None, 1.0

    def _nomes_da(self, _n):
        return ["C1", "C2"]

    _da_escada, _moveis = {}, {}
    alinhados, _nas_posicoes = ve.Verificador.alinhados, ve.Verificador._nas_posicoes  # noqa: SLF001


def test_o_pilar_leva_o_momento_inteiro_no_no_e_a_metade_na_outra_ponta(monkeypatch):
    """A horizontal da diagonal é 3/5 da força: 30 kN e 12 kN, que a 0,10 m fazem 3,0 e 1,2 kN·m. Somam-se em módulo a 1,0 e a 2,0: no nó, 4,0 e −3,2; na outra ponta, com
    a metade, 2,5 e −2,6; e no meio, com 3/4, 3,25 e −2,9."""
    vistos = {}

    def verificar(p, _aco, _nomes, _xs, esf):
        vistos[p.L] = esf[..., 5].copy()
        assert np.abs(esf[..., 4]).max() < 1e-12
        return {}, []
    monkeypatch.setattr(ve, "_verificar_peca", verificar)
    saida = vc._pilares_com_excentricidade(_Falso(), {("D", 1): ("P", np.array((0.0, 0.0, -0.10)))}, {"D": 2}, {"P": "P1"})
    assert vistos[4.0] == pytest.approx(np.array([[2.5, 3.25, 4.0], [-2.6, -2.9, -3.2]]))
    assert vistos[3.0] == pytest.approx(np.array([[4.0, 3.25, 2.5], [-3.2, -2.9, -2.6]]))
    assert saida == {("D", 1): []}


def test_o_pilar_do_galpao_aparece_na_verificacao_da_chapa():
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e = galpao()
    port = portico_resolvido(p, e, "teste")

    def linhas(criterios):
        p.criterios[:] = criterios
        r = ve.Verificador(p, e, port).resultado()
        assert r.chapas and all(c.ok for c in r.chapas)
        return {c.nome: x for c in r.chapas for x in c.verificacoes if "excentricidade" in x.nome}
    antes = list(p.criterios)
    com = linhas(antes)
    # só os nós sob as vigas: dois níveis, dois pilares, dois pórticos
    assert len(com) == 8 and all("+4,00" in n or "+7,00" in n for n in com)
    assert all(x.passos[0].valor == pytest.approx(155) and x.aproveitamento < 1 for x in com.values())
    assert not linhas(_com(p, e, NO_EIXO))


def test_o_rasgo_da_ponta_deixa_a_chapa_redonda_entrar():
    """Em cada ponta, nenhum ponto da chapa dentro do tubo passa do fim do rasgo, e o rasgo não sobra 5 mm."""
    from shapely.geometry import Point, Polygon
    p, e = galpao()
    t = fb.nos_da_fabricacao(e, p.criterios)
    vistos = 0
    for f in t.contraventamentos:
        for no in f.nos:
            b, c = no.barras[0], f.chapas[no.chave]
            u = np.array(b.direcao)
            chapa = Polygon([(1000 * x, 1000 * y) for x, y in c.contorno])
            entra = max(s for s in np.arange(60.0, 130.0, 0.5) for w in np.linspace(-44, 44, 45)
                        if chapa.buffer(0.01).contains(Point(np.array(b.inicio) + s * u + w * np.array([-u[1], u[0]]))))
            perto = [1000 * math.dist(a, z) for i, a, z, *_r in f.rasgos if i == b.ident and math.dist(a, c.ponto(b.inicio[0] / 1000, b.inicio[1] / 1000)) < 0.05]
            assert len(perto) == 2 and all(entra - 0.01 <= x <= entra + 5.6 and round(x, 3) % 5 == pytest.approx(0, abs=1e-6) for x in perto)
            vistos += 1
    assert vistos == 12 + 4


def test_a_barra_lancada_ao_contrario_da_a_mesma_chapa():
    p, e = galpao()
    for q in e.pilares:
        q.angulo += math.pi / 2
    antes = {k: (tuple(c.origem), c.medidas) for k, (_n, c) in _nos(e, p.criterios)[1].items()}
    for b in e.barras_metalicas:
        if b.funcao == "Contraventamento":
            b.inicio, b.fim = b.fim, b.inicio
    depois = {(nome, 1 - k): (tuple(c.origem), c.medidas) for (nome, k), (_n, c) in _nos(e, p.criterios)[1].items()}
    assert antes.keys() == depois.keys()
    for k, (o, m) in antes.items():
        assert depois[k][0] == pytest.approx(o, abs=1e-6) and depois[k][1] == pytest.approx(m, abs=1e-6)


@pytest.mark.parametrize("perfil", ["TC 88,90 × 3,00", "TC 168,30 × 3,75", "TC 219,10 × 4,75", "TR 120 × 60 × 3,00"])
def test_o_pe_nao_passa_da_borda_da_chapa_de_base(perfil):
    """A chapa de base vai a 195 mm do eixo do pilar, e o pé da chapa de nó para a 10 mm dela: 185. Contado da alma, a 3,8, o último múltiplo de 5 é 183,8. No
    tubo de 219 a quina dele fica a 4 mm da base, sem lugar para a chapa redonda, e vale a exata."""
    from estructo.modelo import perfis_metalicos as pf
    assert perfil in pf.catalogo()
    p, e = galpao()
    for b in e.barras_metalicas:
        if b.funcao == "Contraventamento":
            b.perfil = perfil
    _t, nos = _nos(e, p.criterios)
    vistos = 0
    for (_nome, k), (_n, c) in nos.items():
        rentes = [c.ponto(*q) for q in c.contorno if abs(c.ponto(*q)[2] - 0.075) < 1e-4]
        if k == 0 and rentes:
            assert max(min(abs(x - q.x) for q in e.pilares) for x, _y, _z in rentes) <= (0.185 if "219" in perfil else 0.1838) + 1e-6
            vistos += 1
    assert vistos


def test_pilar_em_cantoneira_avisa_que_nao_verificou_a_excentricidade():
    from estructo.aplicacoes.pilares_do_modelo import portico_resolvido
    p, e = galpao()
    for q in e.pilares:
        q.perfil = 'L 6" × 1/2"'
        for x in getattr(q, "lances", None) or ():
            if hasattr(x, "perfil"):
                x.perfil = q.perfil
    r = ve.Verificador(p, e, portico_resolvido(p, e, "teste")).resultado()
    assert any("não foi verificado com a excentricidade" in a for c in r.chapas for a in c.avisos)


def test_as_chapas_das_cantoneiras_tambem_saem_em_multiplos_de_5():
    """O galpão com tesouras e contraventamentos em cantoneira: todas as medidas da lista, e os cantos da chapa no desenho dela."""
    from tests.test_macros_metalicas_met20d import _completo
    p, e, *_ = _completo()
    t = fb.nos_da_fabricacao(e, p.criterios)
    xs = {cs.chapa_exata(t.edificio, f.chapas[n.chave]) for f in t.contraventamentos for n in f.nos}
    assert len(xs) == 4
    for x in xs:
        assert all(abs(v / 5 - round(v / 5)) < 0.03 for v in (x.largura, x.altura, *(w for q in x.contorno for w in q)))
