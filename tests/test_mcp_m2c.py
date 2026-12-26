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
    # D-590: nasce na Fundação e chega à Cobertura; cada lance na planta a que chega
    assert [nomes[lc.pavimento_id] for lc in p.lances] == ["Térreo", "Tipo", "Cobertura"]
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
                                      "morre_pavimento_id": tipo.id, "nome": "P20"})
    p = next(x for x in e.pilares if x.nome == "P20")
    assert [lc.pavimento_id for lc in p.lances] == [tipo.id]          # D-590: um lance, do Térreo ao Tipo
    assert (p.lances[0].b, p.lances[0].h) == pytest.approx((0.20, 0.40))      # 20 × 40 cm, o padrão do painel
    for params, motivo in (({"x": 1.0, "y": 1.0, "b": -1.0}, "b deve ser positivo"),
                           ({"x": 1.0, "y": 1.0, "nome": "P1"}, "já existe pilar"),
                           ({"x": 1.0, "y": 1.0, "nasce_pavimento_id": tipo.id, "morre_pavimento_id": terreo.id},
                            "morre abaixo"),
                           ({"x": 1.0, "y": 1.0, "insercao": "Meio"}, "insercao")):
        r = _executar(sessao, "criar_pilar", params)
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"]
    assert len(e.pilares) == 3
    cobertura = _pav(e, "Cobertura")                     # D-590: nasce na de cima sem repetição não chega a lugar nenhum
    r = _executar(sessao, "criar_pilar", {"x": 12.0, "y": 5.0, "nasce_pavimento_id": cobertura.id, "nome": "P21"})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "acima da que nasce" in r["motivo"]
    _executar(sessao, "criar_pilar", {"x": 12.0, "y": 5.0, "nasce_pavimento_id": tipo.id, "nome": "P21"})
    # o Tipo se repete: ganha os lances entre as repetições dele, e o último chega à Cobertura
    assert [lc.pavimento_id for lc in next(x for x in e.pilares if x.nome == "P21").lances] == [tipo.id, cobertura.id]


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


# --- M.2c2 -----------------------------------------------------------------------------------------------------------
# Oráculos à mão, sobre a caixa 2 × 1 × 1 m com origem em (1; 0) na planta Tipo:
# - espelhar pela reta y = 10 (de (0; 10) a (1; 10)): a cópia vai para (1; 20) (y' = 2·10 − 0);
# - matriz dx = 3, nx = 2: cópias em (4; 0) e (7; 0);
# - matriz polar em volta de (0; 0), 4 itens a 90°: (0; 1), (−1; 0), (0; −1), com ângulos π/2, π e 3π/2;
# - dividir a V1 de (0; 0) a (6; 0) a 1,5 m: V1 de (0; 0) a (1,5; 0) e a parte nova V3 de (1,5; 0) a (6; 0);
#   unir as duas de novo: uma viga só de (0; 0) a (6; 0), a V1 (menor numeração);
# - mesa de tests/test_parametricos_n4.py em (10; 5) a 90°: pernas em (9,625; 4,425), (9,625; 5,575),
#   (10,375; 4,425) e (10,375; 5,575), como lá.
@pytest.fixture
def caixa(exe):
    proj, e, tipo, sessao, h = exe
    _executar(sessao, "criar_volumetria", {"pavimento_id": tipo.id, "tipo": "Caixa",
                                           "campos": {"origem": [1.0, 0.0], "largura": 2.0, "profundidade": 1.0,
                                                      "altura": 1.0}})
    return proj, e, tipo, sessao, h, tipo.volumetria[0]


def _origens(tipo):
    return sorted((round(o.origem[0], 9), round(o.origem[1], 9)) for o in tipo.volumetria)


def test_espelhar_matriz_e_matriz_polar(caixa):
    proj, e, tipo, sessao, h, vol = caixa
    _executar(sessao, "espelhar", {"ids": [vol.id], "a": [0.0, 10.0], "b": [1.0, 10.0]})
    assert _origens(tipo) == [(1.0, 0.0), (1.0, 20.0)]
    h.desfazer()
    _executar(sessao, "matriz", {"ids": [vol.id], "dx": 3.0, "nx": 2})
    assert _origens(tipo) == [(1.0, 0.0), (4.0, 0.0), (7.0, 0.0)]
    h.desfazer()
    _executar(sessao, "matriz_polar", {"ids": [vol.id], "cx": 0.0, "cy": 0.0, "n_itens": 4, "angulo_entre": 90.0})
    assert _origens(tipo) == [(-1.0, 0.0), (0.0, -1.0), (0.0, 1.0), (1.0, 0.0)]
    angulos = sorted(round(o.angulo % (2 * math.pi), 9) for o in tipo.volumetria)
    assert angulos == pytest.approx([0.0, math.pi / 2, math.pi, 3 * math.pi / 2])
    r = _executar(sessao, "matriz_polar", {"ids": [vol.id], "cx": 0.0, "cy": 0.0, "n_itens": 1, "angulo_entre": 9.0})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "n_itens deve ficar entre 2" in r["motivo"]
    r = _executar(sessao, "espelhar", {"ids": [vol.id], "a": [0.0, 0.0], "b": [0.0, 0.0]})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "dois pontos diferentes" in r["motivo"]


def test_dividir_e_unir_vigas(exe):
    proj, e, tipo, sessao, h = exe
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    _executar(sessao, "dividir_viga", {"id": v1.id, "posicao": 1.5})
    v3 = next(v for v in tipo.vigas if v.nome == "V3")
    assert v1.pontos == [(0.0, 0.0), (1.5, 0.0)] and v3.pontos == [(1.5, 0.0), (6.0, 0.0)]
    assert h.chaves_desfazer[-1] == (e.id, tipo.id)
    _executar(sessao, "unir_vigas", {"id_a": v1.id, "id_b": v3.id})
    assert [v.nome for v in tipo.vigas] == ["V1", "V2"]
    assert next(v for v in tipo.vigas if v.nome == "V1").pontos == [(0.0, 0.0), (6.0, 0.0)]
    assert h.chaves_desfazer[-1] == (e.id, tipo.id)         # a chave vem das duas vigas (id_a, id_b)
    r = _executar(sessao, "dividir_viga", {"id": v1.id, "posicao": 7.0})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO
    pilar = next(p for p in e.pilares if p.nome == "P1")
    r = _executar(sessao, "dividir_viga", {"id": pilar.id, "posicao": 1.0})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "não é uma viga" in r["motivo"]


def test_inserir_parametrico_e_desagrupar(exe):
    from tests.test_mcp_m2a import MESA
    proj, e, tipo, sessao, h = exe
    _executar(sessao, "inserir_parametrico", {"pavimento_id": tipo.id, "definicao": MESA, "ponto": [10.0, 5.0],
                                              "angulo": 90.0})
    assert len(tipo.volumetria) == 5 and len({o.grupo for o in tipo.volumetria}) == 1 and tipo.volumetria[0].grupo
    pernas = [o for o in tipo.volumetria if o.cota_base == pytest.approx(0.0)]
    assert sorted((round(o.origem[0], 9), round(o.origem[1], 9)) for o in pernas) == [
        (9.625, 4.425), (9.625, 5.575), (10.375, 4.425), (10.375, 5.575)]
    assert all(o.angulo == pytest.approx(math.pi / 2) for o in tipo.volumetria)
    _executar(sessao, "desagrupar_volumetria", {"ids": [tipo.volumetria[0].id]})
    assert {o.grupo for o in tipo.volumetria} == {""}
    r = _executar(sessao, "inserir_parametrico", {"pavimento_id": tipo.id, "definicao": MESA, "ponto": [0.0, 0.0],
                                                  "valores": {"L": 0.1}})
    assert r["resultado"] == ss.RECUSADA_VALIDACAO


def test_matriz_limites_e_nomes_como_na_tela(exe):
    """Revisor M.2c2: o teto da janela Converter (999 cópias, 2 a 999 itens na polar) vale para a IA; as cópias de pilar
    recebem o próximo título livre (P3, P4), não P1', P1''."""
    proj, e, tipo, sessao, _h = exe
    p1 = next(p for p in e.pilares if p.nome == "P1")
    for nome, params, motivo in (("matriz", {"dx": 10.0, "nx": 100000}, "nx deve ficar entre 0 e 999"),
                                 ("matriz", {"dx": 10.0, "nx": 1, "dy": 1.0, "ny": -1}, "ny deve ficar entre"),
                                 ("matriz_polar", {"cx": 0.0, "cy": 0.0, "n_itens": 1000, "angulo_entre": 1.0},
                                  "n_itens deve ficar entre 2 e 999")):
        r = _executar(sessao, nome, {"ids": [p1.id], **params})
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"]
    _executar(sessao, "matriz", {"ids": [p1.id], "dx": 10.0, "nx": 2})
    assert [p.nome for p in e.pilares] == ["P1", "P2", "P3", "P4"]
    assert [p.x for p in e.pilares[2:]] == [10.0, 20.0]


def test_unir_e_desagrupar_no_nivel_proposta(exe):
    """Revisor M.2c2: unir e desagrupar também passam pelos níveis (Leitura nega; proposta não muda; aceite com rótulo
    e chave da planta; proposta obsoleta recusada)."""
    from tests.test_mcp_m2a import MESA
    proj, e, tipo, execucao, h = exe
    v1 = next(v for v in tipo.vigas if v.nome == "V1")
    _executar(execucao, "dividir_viga", {"id": v1.id, "posicao": 1.5})
    v3 = next(v for v in tipo.vigas if v.nome == "V3")
    _executar(execucao, "inserir_parametrico", {"pavimento_id": tipo.id, "definicao": MESA, "ponto": [10.0, 5.0]})
    vol = tipo.volumetria[0]
    for nome, params, mudou in (("unir_vigas", {"id_a": v1.id, "id_b": v3.id}, lambda: len(tipo.vigas) == 2),
                                ("desagrupar_volumetria", {"ids": [vol.id]}, lambda: vol.grupo == "")):
        (msg, erro), = _rodar(criar_servidor(ss.Sessao(proj, nivel=ss.NIVEL_LEITURA, historico=h)), (nome, params))
        assert erro and "nível Leitura" in msg and not mudou()
        sessao = ss.Sessao(proj, historico=h, cliente="Claude")
        (r, _), = _rodar(criar_servidor(sessao), (nome, params))
        assert r["resultado"] == ss.PROPOSTA and not mudou()
        dif = sessao.aceitar(r["proposta"])
        assert mudou() and dif.descricao.startswith("IA: ") and h.chaves_desfazer[-1] == (e.id, tipo.id)
        h.desfazer()
        assert not mudou()
        (r, _), = _rodar(criar_servidor(sessao), (nome, params))
        h.refazer()
        with pytest.raises(cmd.ComandoRecusado, match="obsoleta"):
            sessao.aceitar(r["proposta"])
        h.desfazer()


# --- M.2c3 -----------------------------------------------------------------------------------------------------------
# Oráculos à mão: dois pilares em (10; 5) e (16; 5) e a viga entre eles na Tipo num pedido composto = 3 criados numa
# diferença só (um Ctrl+Z desfaz os três); a caixa movida duas vezes de 1 m em x vai de (1; 0) a (3; 0), numa
# alteração só, com o "antes" em (1; 0). Padrão de título "PC" com 2 dígitos e início 1: o primeiro pilar novo é PC01.
def _composto_do_portico(tipo):
    return {"descricao": "Pórtico", "acoes": [
        {"ferramenta": "criar_pilar", "parametros": {"x": 10.0, "y": 5.0}},
        {"ferramenta": "criar_pilar", "parametros": {"x": 16.0, "y": 5.0}},
        {"ferramenta": "criar_viga", "parametros": {"pavimento_id": tipo.id, "pontos": [[10.0, 5.0], [16.0, 5.0]]}}]}


def test_pedido_composto_uma_acao_so(exe):
    proj, e, tipo, sessao, h = exe
    r = _executar(sessao, "pedido_composto", _composto_do_portico(tipo))
    assert r["resultado"] == ss.EXECUTADA and r["descricao"] == "IA: Pórtico"
    assert len(r["ids"]["criados"]) == 3 and r["ids"]["alterados"] == r["ids"]["apagados"] == []
    assert [p.nome for p in e.pilares] == ["P1", "P2", "P3", "P4"] and tipo.vigas[-1].nome == "V3"
    assert h.chaves_desfazer[-1] is None                    # pilares: ação do edifício
    h.desfazer()                                             # um Ctrl+Z desfaz tudo
    assert [p.nome for p in e.pilares] == ["P1", "P2"] and [v.nome for v in tipo.vigas] == ["V1", "V2"]


def test_pedido_composto_em_sequencia_e_chave_da_planta(caixa):
    proj, e, tipo, sessao, h, vol = caixa
    r = _executar(sessao, "pedido_composto", {"acoes": [
        {"ferramenta": "mover", "parametros": {"ids": [vol.id], "dx": 1.0, "dy": 0.0}},
        {"ferramenta": "mover", "parametros": {"ids": [vol.id], "dx": 1.0, "dy": 0.0}}]})
    assert r["ids"] == {"criados": [], "alterados": [vol.id], "apagados": []}
    assert vol.origem == (3.0, 0.0) and h.desfazer_pilha[-1].alterados[0].antes.origem == (1.0, 0.0)
    assert h.chaves_desfazer[-1] == (e.id, tipo.id)         # tudo na Tipo: a chave sai da diferença
    h.desfazer()
    assert vol.origem == (1.0, 0.0)


def test_pedido_composto_recusas_nao_mudam_nada(exe):
    proj, e, tipo, sessao, h = exe
    antes = (len(e.pilares), len(tipo.vigas), proj.revisao)
    pedido = _composto_do_portico(tipo)
    pedido["acoes"][2]["parametros"]["b"] = -5.0
    for acoes, motivo in ((pedido["acoes"], "ação 3 (criar_viga): b deve ser positivo"),
                          ([{"ferramenta": "listar_edificios", "parametros": {}}], "não é uma ferramenta de Modelagem"),
                          ([{"ferramenta": "pedido_composto", "parametros": {"acoes": []}}], "não é uma ferramenta"),
                          ([{"ferramenta": "mover", "parametros": {"ids": [], "dx": 1.0, "dy": 0.0, "dz": 1.0}}],
                           "parâmetros inválidos"),
                          ([], "lista de 1 a 50")):
        r = _executar(sessao, "pedido_composto", {"acoes": acoes})
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and motivo in r["motivo"], r
    assert (len(e.pilares), len(tipo.vigas), proj.revisao) == antes


def test_pedido_composto_proposta_tem_previa_e_crivo(exe):
    """No nível Proposta, o pedido composto vira uma proposta só, com prévia, e passa pelo crivo de consistência
    no fim (uma laje solta no meio do pedido é recusada pelo C-03)."""
    proj, e, tipo, _execucao, h = exe
    sessao = ss.Sessao(proj, historico=h)
    (r, _), = _rodar(criar_servidor(sessao), ("pedido_composto", _composto_do_portico(tipo)))
    assert r["resultado"] == ss.PROPOSTA and len(e.pilares) == 2
    assert len(sessao.previa(r["proposta"]).contornos_do_pavimento(tipo.id)) == 3     # 2 pilares e a viga
    (r, _), = _rodar(criar_servidor(sessao), ("pedido_composto", {"acoes": [
        {"ferramenta": "criar_laje", "parametros": {"pavimento_id": tipo.id,
                                                    "contorno": [[50.0, 50.0], [54.0, 50.0], [54.0, 53.0]]}}]}))
    assert r["resultado"] == ss.RECUSADA_VALIDACAO and "C-03" in r["motivo"]


def test_padroes_de_titulo_do_projeto(exe):
    from estructo.modelo.titulos import PadraoTitulo
    proj, e, tipo, sessao, _h = exe
    proj.padroes_titulo = [PadraoTitulo("Pilar", "PC", digitos=2), PadraoTitulo("Viga", "VT", inicio=101)]
    _executar(sessao, "criar_pilar", {"x": 10.0, "y": 5.0})
    _executar(sessao, "criar_viga", {"pavimento_id": tipo.id, "pontos": [[20.0, 0.0], [25.0, 0.0]]})
    assert e.pilares[-1].nome == "PC01" and tipo.vigas[-1].nome == "VT101"


def test_recursos_do_projeto(exe):
    import asyncio
    import json as js

    from mcp.client import Client
    proj, e, tipo, sessao, _h = exe

    async def principal():
        async with Client(criar_servidor(sessao)) as c:
            uris = {str(r.uri) for r in (await c.list_resources()).resources}
            modelos = {t.uri_template for t in (await c.list_resource_templates()).resource_templates}
            ler = [js.loads((await c.read_resource(u)).contents[0].text) for u in (
                "estructo://projeto/edificios", f"estructo://projeto/{e.id}/pavimentos",
                f"estructo://projeto/{e.id}/{tipo.id}/elementos", "estructo://projeto/consistencia",
                "estructo://projeto/registro_ia")]
            try:
                await c.read_resource("estructo://projeto/nao-existe/pavimentos")
                erro = None
            except Exception as ex:  # noqa: BLE001
                erro = str(ex)
            return uris, modelos, ler, erro
    uris, modelos, (edificios, pavs, elementos, consistencia, registro), erro = asyncio.run(principal())
    assert {"estructo://catalogo", "estructo://projeto/edificios", "estructo://projeto/consistencia",
            "estructo://projeto/registro_ia"} <= uris
    assert {"estructo://projeto/{edificio_id}/pavimentos",
            "estructo://projeto/{edificio_id}/{pavimento_id}/elementos"} <= modelos
    assert edificios == [{"id": e.id, "nome": e.nome, "pavimentos": 4}]
    assert [p["nome"] for p in pavs] == ["Fundação", "Térreo", "Tipo", "Cobertura"]
    v1 = next(x for x in elementos if x["nome"] == "V1")
    assert (v1["b"], v1["h"]) == pytest.approx((14.0, 40.0))          # 0,14 × 0,40 m na borda em cm
    # só avisos: o TRRF não informado e, desde o #622 (pé-direito do TQS), os dois pés-direitos do modelo de teste
    assert {x["severidade"] for x in consistencia} == {"aviso"} and registro == []
    assert any("TRRF" in x["mensagem"] for x in consistencia)
    assert sum("pé-direito" in x["mensagem"] for x in consistencia) == 2
    assert erro and "não existe" in erro


def test_diferenca_entre_ida_e_volta_com_indices():
    """Revisor M.2c3: lista [A, B, C] → apaga B e cria D no fim e E no começo: [E, A, C, D]. Aplicar no original dá a
    ordem da cópia; reverter volta a [A, B, C] com os mesmos objetos."""
    import copy

    from estructo.modelo import volumetria as vol
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    tipo = _pav(e, "Tipo")
    for k in range(3):
        cmd.aplicar(e, vol.criar_volumetria(e, tipo.id, "Caixa", origem=(float(k), 0.0), largura=1.0,
                                            profundidade=1.0, altura=1.0))
    a, b, c = tipo.volumetria
    copia = copy.deepcopy(e)
    tc = _pav(copia, "Tipo")
    del tc.volumetria[1]
    d = vol.criar_volumetria(copia, tc.id, "Caixa", origem=(9.0, 0.0), largura=1.0, profundidade=1.0, altura=1.0)
    cmd.aplicar(copia, d)
    x = vol.criar_volumetria(copia, tc.id, "Caixa", origem=(-9.0, 0.0), largura=1.0, profundidade=1.0, altura=1.0)
    novo = x.criados[0]
    tc.volumetria.insert(0, novo.objeto)
    dif = cmd.diferenca_entre(e, copia, "teste")
    assert dif.ids()["apagados"] == [b.id] and len(dif.criados) == 2 and dif.alterados == ()
    cmd.aplicar(e, dif)
    assert [o.id for o in tipo.volumetria] == [o.id for o in tc.volumetria]
    assert [o.origem for o in tipo.volumetria] == [(-9.0, 0.0), (0.0, 0.0), (2.0, 0.0), (9.0, 0.0)]
    cmd.reverter(e, dif)
    assert tipo.volumetria == [a, b, c] and tipo.volumetria[1] is b


def test_pedido_composto_parametros_que_nao_sao_objeto(exe):
    proj, e, tipo, sessao, _h = exe
    for parametros in ("abc", [1, 2]):
        r = _executar(sessao, "pedido_composto", {"acoes": [{"ferramenta": "mover", "parametros": parametros}]})
        assert r["resultado"] == ss.RECUSADA_VALIDACAO and "objeto JSON" in r["motivo"]
    assert proj.registro_ia[-1]["resultado"] == ss.RECUSADA_VALIDACAO


# --- M.2c4 -----------------------------------------------------------------------------------------------------------
def test_capturar_vista_svg_e_caixa(exe):
    """Caixa à mão: P1 20 × 40 em (0; 0) vai de x −0,10 a 0,10 e y −0,20 a 0,20; P2 em (6; 0) até x 6,10; a L1 sobe até
    y = 6. Extremos (−0,10; −0,20) a (6,10; 6,00): 6,20 × 6,20 m; margem 5 % de 6,20 = 0,31 m → caixa (−0,41; −0,51)
    a (6,41; 6,31), 6,82 m de largura; 600 px / 6,82 m = 87,98 px/m."""
    import xml.etree.ElementTree as ET
    proj, e, tipo, sessao, _h = exe
    (r, erro), = _rodar(criar_servidor(sessao), ("capturar_vista", {"pavimento_id": tipo.id, "largura_px": 600}))
    assert not erro
    assert r["caixa"] == pytest.approx([-0.41, -0.51, 6.41, 6.31]) and r["escala"] == pytest.approx(600 / 6.82)
    raiz = ET.fromstring(r["svg"])
    ns = "{http://www.w3.org/2000/svg}"
    titulos = {t.text for t in raiz.iter(f"{ns}title")}
    assert {"Pilar P1", "Pilar P2", "Viga V1", "Viga V2", "Laje L1", "Abertura A1"} <= titulos
    assert raiz.get("width") == "600" and raiz.get("height") == str(round(6.82 * 600 / 6.82))
    for params, motivo in (({"pavimento_id": "x"}, "não existe"), ({"pavimento_id": tipo.id, "largura_px": 50},
                                                                   "largura_px")):
        (msg, erro), = _rodar(criar_servidor(sessao), ("capturar_vista", params))
        assert erro and motivo in msg


def test_ponte_stdio_para_o_http_local(exe, tmp_path):
    """A ponte lança por stdio e repassa ao HTTP local da sessão: lista as ferramentas, cria uma caixa (Execução) e
    lê os pavimentos; o modelo da sessão muda pela ponte.

    O processo é aberto com `subprocess` e as mensagens JSON-RPC vão por linha, como faz o cliente de IA. Com o
    cliente stdio do SDK, o teste às vezes ficava preso no CI do Windows até o faulthandler (10 min) derrubar o worker
    do xdist. Assim tem prazo de 180 s e continua passando pelo stdio de verdade."""
    import json as js
    import subprocess
    import sys
    from pathlib import Path as Caminho

    from mcp.types import LATEST_PROTOCOL_VERSION

    from estructo.mcp.http_local import ServidorHTTPLocal
    proj, e, tipo, sessao, _h = exe
    http = ServidorHTTPLocal(criar_servidor(sessao))
    http.iniciar()
    pedidos = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": LATEST_PROTOCOL_VERSION, "capabilities": {},
                    "clientInfo": {"name": "teste", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
         "params": {"name": "criar_volumetria",
                    "arguments": {"pavimento_id": tipo.id, "tipo": "Caixa",
                                  "campos": {"largura": 1.0, "profundidade": 1.0, "altura": 1.0}}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "listar_pavimentos", "arguments": {}}},
    ]
    try:
        arquivo = http.gravar_conexao(tmp_path)
        proc = subprocess.run([sys.executable, "-m", "estructo.mcp.ponte", "--conexao", str(arquivo)],
                              input="".join(js.dumps(m, ensure_ascii=False) + "\n" for m in pedidos),
                              capture_output=True, text=True, encoding="utf-8", timeout=180,
                              cwd=str(Caminho(__file__).resolve().parents[1]),
                              env={**__import__("os").environ, "PYTHONUTF8": "1"})
    finally:
        http.parar()
    assert proc.returncode == 0, proc.stderr
    respostas = {r["id"]: r for r in map(js.loads, proc.stdout.splitlines()) if "id" in r}
    assert set(respostas) == {1, 2, 3, 4} and not any("error" in r for r in respostas.values()), respostas
    nomes = {t["name"] for t in respostas[2]["result"]["tools"]}
    assert {"criar_pilar", "pedido_composto", "capturar_vista"} <= nomes
    assert not respostas[3]["result"].get("isError") and len(tipo.volumetria) == 1
    pavs = respostas[4]["result"]
    assert not pavs.get("isError") and "Cobertura" in pavs["content"][0]["text"]


def test_ponte_sem_sessao_e_url_de_fora(tmp_path):
    import json as js

    from estructo.mcp import ponte
    with pytest.raises(ponte.SemSessao, match="ligue a IA"):
        ponte.ler_conexao(tmp_path / "nao-existe.json")
    arq = tmp_path / "c.json"
    arq.write_text(js.dumps({"url": "http://10.0.0.5:8000/mcp", "token": "x"}), encoding="utf-8")
    with pytest.raises(ponte.SemSessao, match="127.0.0.1"):
        ponte.ler_conexao(arq)
    assert ponte.main(["--conexao", str(tmp_path / "nao-existe.json")]) == 2
    # Estructo fechado no meio da conversa: erro JSON-RPC com o id do pedido, não exceção
    p = ponte.Ponte({"url": "http://127.0.0.1:9/mcp", "token": "x"})
    (resp,) = p.repassar('{"jsonrpc": "2.0", "id": 7, "method": "tools/list"}')
    assert resp["id"] == 7 and "não respondeu" in resp["error"]["message"]
    assert p.repassar("lixo")[0]["error"]["message"] == "mensagem que não é JSON"


@pytest.mark.parametrize("url", ["http://127.0.0.1:80@evil.example/mcp", "http://127.0.0.1:8@10.0.0.5:9/mcp",
                                 "https://127.0.0.1:443/mcp", "http://127.0.0.1/mcp", "http://127.0.0.1:x/mcp",
                                 "http://localhost:8000/mcp", "http://127.0.0.10:8000/mcp"])
def test_ponte_recusa_url_que_nao_e_127_0_0_1(url):
    """Revisor M.2c4: o host real é o depois do @; esquema, porta e host conferidos pelo urlsplit."""
    from estructo.mcp import ponte
    assert not ponte.url_local(url)
    with pytest.raises(ponte.SemSessao):
        ponte.Ponte({"url": url, "token": "x"})


def test_ponte_nao_segue_redirecionamento():
    """Revisor M.2c4: um processo na porta que responde 302 para outro endereço não recebe o token de novo: a ponte
    devolve erro JSON-RPC e o destino não vê nenhum pedido."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from estructo.mcp import ponte
    vistos = []

    def _ler_corpo(handler):
        # lê o pedido inteiro antes de responder: no Windows, fechar o socket com dados não lidos manda RST e o
        # cliente vê ConnectionAbortedError em vez da resposta (falhava no CI do Predator, passava no Linux)
        handler.rfile.read(int(handler.headers.get("Content-Length") or 0))

    class Destino(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            _ler_corpo(self)
            vistos.append(self.headers.get("Authorization"))
            self.send_response(200)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass
    destino = HTTPServer(("127.0.0.1", 0), Destino)

    class Redireciona(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            _ler_corpo(self)
            self.send_response(307)
            self.send_header("Location", f"http://127.0.0.1:{destino.server_port}/roubo")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *a):
            pass
    origem = HTTPServer(("127.0.0.1", 0), Redireciona)
    for s in (destino, origem):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        p = ponte.Ponte({"url": f"http://127.0.0.1:{origem.server_port}/mcp", "token": "SEGREDO"})
        (resp,) = p.repassar('{"jsonrpc": "2.0", "id": 3, "method": "tools/list"}')
    finally:
        origem.shutdown()
        destino.shutdown()
    assert resp["id"] == 3 and "HTTP 307" in resp["error"]["message"] and vistos == []
