"""M.2c1 (ADR-0008, seção 2): a IA cria pilar, viga, laje e eixo pelos mesmos comandos do lançamento na planta.

Modelo de `tests.test_elementos_fisicos._modelo`: plantas Fundação (−1,5), Térreo (0), Tipo (3) e Cobertura (26,04);
P1 (0; 0) e P2 (6; 0); V1 de (0; 0) a (6; 0) e V2 de (3; 0) a (3; 4) na Tipo; laje L1 em L sobre a V1.
Oráculos à mão, nas unidades da borda (m, cm, graus) e do núcleo (m, rad):
- pilar 25 × 50 cm a 90°: b = 0,25 m e h = 0,50 m em todos os lances; ângulo π/2 rad; sem plantas dadas nasce na
  Fundação (a mais baixa) e morre na Tipo (a penúltima), então tem 3 lances (Fundação, Térreo, Tipo);
- viga de (20; 0) a (25; 0) com 19 × 60 cm: b = 0,19 m, h = 0,60 m;
- laje do triângulo (0; 0), (6; 0), (6; −3) com 12 cm: o lado de (0; 0) a (6; 0) está sobre a V1, que vira o
  contorno de apoio; espessura 0,12 m; área 6 × 3 / 2 = 9 m²;
- eixo de (0; −2) a (10; −2): horizontal (y igual nas duas pontas).
"""
import math

import pytest

from estructo.geometria import poligonos as pg
from estructo.mcp import sessao as ss
from estructo.mcp.servidor import criar_servidor
from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cmd
from tests.test_elementos_fisicos import _modelo, _pav
from tests.test_mcp_m2a import _rodar


@pytest.fixture
def exe():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    h = cmd.Historico(proj)
    sessao = ss.Sessao(proj, nivel=ss.NIVEL_EXECUCAO, historico=h, cliente="Claude")
    return proj, e, _pav(e, "Tipo"), sessao, h


def _executar(sessao, nome, params):
    (r, erro), = _rodar(criar_servidor(sessao), (nome, params))
    assert not erro, r
    return r


def test_criar_pilar_unidades_e_plantas(exe):
    proj, e, tipo, sessao, h = exe
    r = _executar(sessao, "criar_pilar", {"x": 10.0, "y": 5.0, "b": 25.0, "h": 50.0, "angulo": 90.0})
    assert r["resultado"] == ss.EXECUTADA
    p = next(x for x in e.pilares if x.nome not in ("P1", "P2"))
    assert (p.x, p.y) == (10.0, 5.0) and p.angulo == pytest.approx(math.pi / 2)
    nomes = {x.id: x.nome for x in e.pavimentos}
    assert [nomes[lc.pavimento_id] for lc in p.lances] == ["Fundação", "Térreo", "Tipo"]
    assert all((lc.b, lc.h) == pytest.approx((0.25, 0.50)) for lc in p.lances)
    assert p.nome == "P3"                                  # P1 e P2 já existem
    (lido, _), = _rodar(criar_servidor(sessao), ("ler_elemento", {"id": p.id}))
    assert lido["secoes"][0]["b"] == pytest.approx(25.0) and lido["angulo"] == pytest.approx(90.0)
    h.desfazer()
    assert [x.nome for x in e.pilares] == ["P1", "P2"]


def test_criar_pilar_entre_plantas_dadas_e_recusas(exe):
    proj, e, tipo, sessao, _h = exe
    terreo = _pav(e, "Térreo")
    _executar(sessao, "criar_pilar", {"x": 10.0, "y": 5.0, "nasce_pavimento_id": terreo.id,
                                      "morre_pavimento_id": terreo.id, "nome": "P20"})
    p = next(x for x in e.pilares if x.nome == "P20")
    assert [lc.pavimento_id for lc in p.lances] == [terreo.id]
    assert (p.lances[0].b, p.lances[0].h) == pytest.approx((0.20, 0.40))      # 20 × 40 cm, o padrão do painel
    for params, motivo in (({"x": 1.0, "y": 1.0, "b": -1.0}, "b deve ser positivo"),
                           ({"x": 1.0, "y": 1.0, "nome": "P1"}, "já existe pilar"),
                           ({"x": 1.0, "y": 1.0, "nasce_pavimento_id": tipo.id, "morre_pavimento_id": terreo.id},
                            "morre abaixo"),
                           ({"x": 1.0, "y": 1.0, "insercao": "Meio"}, "insercao")):
        r = _executar(sessao, "criar_pilar", params)
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"]
    assert len(e.pilares) == 3
    cobertura = _pav(e, "Cobertura")                     # nasce na de cima sem morre dado: morre nela mesma
    _executar(sessao, "criar_pilar", {"x": 12.0, "y": 5.0, "nasce_pavimento_id": cobertura.id, "nome": "P21"})
    assert [lc.pavimento_id for lc in next(x for x in e.pilares if x.nome == "P21").lances] == [cobertura.id]


def test_criar_viga_secao_em_cm(exe):
    proj, e, tipo, sessao, _h = exe
    _executar(sessao, "criar_viga", {"pavimento_id": tipo.id, "pontos": [[20.0, 0.0], [25.0, 0.0]],
                                     "b": 19.0, "h": 60.0})
    v = tipo.vigas[-1]
    assert v.nome == "V3" and v.pontos == [(20.0, 0.0), (25.0, 0.0)]
    assert (v.b, v.h) == pytest.approx((0.19, 0.60))
    for params, motivo in (({"pontos": [[1.0, 1.0]]}, "pelo menos 2"),
                           ({"pontos": [[1.0, 1.0], [1.0, 1.0]]}, "iguais"),
                           ({"pontos": [[1.0, 1.0], [2.0, 1.0]], "h": 0.0}, "h deve ser positivo")):
        r = _executar(sessao, "criar_viga", {"pavimento_id": tipo.id, **params})
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"]
    r = _executar(sessao, "criar_viga", {"pavimento_id": "nao-existe", "pontos": [[0.0, 0.0], [1.0, 0.0]]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "não existe" in r["motivo"]


def test_criar_laje_apoio_na_viga_e_sobreposicao(exe):
    proj, e, tipo, sessao, _h = exe
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    _executar(sessao, "criar_laje", {"pavimento_id": tipo.id, "espessura": 12.0,
                                     "contorno": [[0.0, 0.0], [6.0, 0.0], [6.0, -3.0], [0.0, 0.0]]})
    laje = tipo.lajes[-1]
    assert laje.nome == "L2" and laje.vigas_contorno == [v1.id]
    assert len(laje.contorno) == 3 and abs(pg.area(laje.contorno)) == pytest.approx(9.0)
    assert laje.espessura == pytest.approx(0.12)
    # sobre a L1: recusada antes da consistência
    r = _executar(sessao, "criar_laje", {"pavimento_id": tipo.id, "contorno": [[1.0, 1.0], [2.0, 1.0], [2.0, 2.0]]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "entra na laje L1" in r["motivo"]
    # longe de tudo: a consistência (C-03, laje sem apoio) recusa e nada entra
    r = _executar(sessao, "criar_laje", {"pavimento_id": tipo.id,
                                         "contorno": [[50.0, 50.0], [54.0, 50.0], [54.0, 53.0]]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "C-03" in r["motivo"]
    r = _executar(sessao, "criar_laje", {"pavimento_id": tipo.id, "contorno": [[0.0, 9.0], [1.0, 9.0], [2.0, 9.0]]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "sem área" in r["motivo"]
    assert [lj.nome for lj in tipo.lajes] == ["L1", "L2"]


def test_criar_eixo_nome_e_orientacao(exe):
    proj, e, tipo, sessao, _h = exe
    _executar(sessao, "criar_eixo", {"inicio": [0.0, -2.0], "fim": [10.0, -2.0]})
    _executar(sessao, "criar_eixo", {"inicio": [0.0, -5.0], "fim": [0.0, 10.0]})
    _executar(sessao, "criar_eixo", {"inicio": [1.0, -5.0], "fim": [3.0, 10.0], "nome": "C"})
    assert [(x.nome, x.orientacao) for x in e.eixos] == [("1", "Horizontal"), ("2", "Vertical"), ("C", "Inclinado")]
    r = _executar(sessao, "criar_eixo", {"inicio": [0.0, 0.0], "fim": [1.0, 0.0], "nome": "C"})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "já existe eixo" in r["motivo"]


def test_proposta_de_pilar_tem_previa(exe):
    """A prévia fantasma (M.2b2) também vale para os elementos novos: o pilar 25 × 50 cm em (10; 5), sem giro,
    vai de x 9,875 a 10,125 e de y 4,75 a 5,25 na planta Tipo."""
    proj, e, tipo, _sessao, h = exe
    sessao = ss.Sessao(proj, historico=h)
    (r, _), = _rodar(criar_servidor(sessao), ("criar_pilar", {"x": 10.0, "y": 5.0, "b": 25.0, "h": 50.0}))
    previa = sessao.previa(r["proposta"])
    c, = previa.contornos_do_pavimento(tipo.id)
    assert (min(p[0] for p in c), max(p[0] for p in c)) == pytest.approx((9.875, 10.125))
    assert (min(p[1] for p in c), max(p[1] for p in c)) == pytest.approx((4.75, 5.25))
    assert len(e.pilares) == 2
