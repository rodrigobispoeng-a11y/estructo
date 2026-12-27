"""TK.4e (D-3654): só parte das barras de uma posição mudou no Tekla, e a parte vira posição nova do detalhe. Oráculo: a mudança feita à mão nas
barras lidas, com as medidas e as quantidades contadas no próprio teste."""
import copy
from collections import Counter

import pytest

from estructo.modelo import arquivo, comandos
from estructo.tekla.armaduras import armaduras_do_edificio, armaduras_para_tekla
from estructo.tekla.atualizar import planejar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber_armaduras import sem_as_mudadas
from tekla_de_mentira import armaduras_lidas
from test_tekla_armaduras_forma import NADA, _barras, _comprimento, _de_la, _ferro, _iguais, _no_3d, _viga  # noqa: F401
from test_tekla_armaduras_volta import EXEMPLO, _aplicar, _base, _enviado, _id, _rebars, _resultado, _tabela, _textos  # noqa: F401


def _partir(lido, rebars, quais, forma=None, **muda):
    """As barras `quais` (índices na ordem do lugar) passam a uma armadura à parte, como no Tekla ao explodir o grupo e mudar algumas."""
    todas = sorted(((min(b), r, b) for r in rebars for b in r["barras"]), key=lambda q: q[0])
    saem = [todas[k] for k in quais]
    nova = {**copy.deepcopy(saem[0][1]), "guid": f"parte-{len(lido['armaduras'])}", **muda,
            "barras": [forma(copy.deepcopy(b)) if forma else copy.deepcopy(b) for _m, _r, b in saem]}
    for _m, r, b in saem:
        r["barras"] = [q for q in r["barras"] if q is not b]
    for r in rebars:
        if not r["barras"]:
            lido["armaduras"].remove(r)
    lido["armaduras"].append(nova)
    return nova


def _bitolas_3d(e, *nomes):
    return dict(Counter((b.posicao, b.bitola) for b in armaduras_do_edificio(e)[0] if b.posicao in nomes))


def _lance(e, lido, nome, k, *posicoes):
    """As armaduras das `posicoes` no lance `k` do pilar, de baixo para cima."""
    r = [r for r in lido["armaduras"] if r["peca"].startswith(_id(e, nome)) and r["nome"] in posicoes]
    pecas = sorted({(min(q[2] for b in q_["barras"] for q in b), q_["peca"]) for q_ in r if q_["nome"] == posicoes[0]})
    return [q for q in r if q["peca"] == pecas[k][1]]


def _limite(r):
    """Os 9 estribos c/15 da ponta da V1 passam a ir até x = 1,757 m, e os do meio, c/26,5, começam dali."""
    r["barras"].sort(key=lambda b: min(b)[0])
    modelo, x = r["barras"][0], [min(b)[0] for b in r["barras"]]
    novos = [x[0] + 150.0 * k for k in range(12)]
    novos += [novos[-1] + (x[18] - novos[-1]) * k / 8 for k in range(1, 9)] + x[19:]
    r["barras"] = [[[q[0] - x[0] + v, *q[1:]] for q in modelo] for v in novos]
    return len(novos)



def _confere_3d(e, nome, *rebars):
    assert _iguais(_no_3d(e, nome), _de_la(*rebars))


# --- a barra nova abaixo do detalhe -----------------------------------------------------------------------------------
def test_parte_da_sapata_com_outra_bitola(_base, tmp_path):
    e, _a, lido = _base("S3")
    original = copy.deepcopy(e.documentos[0])
    r = _rebars(lido, _id(e, "S3"), "N1")
    nova = _partir(lido, r, range(4, 7), bitola="16")                           # as três do meio das 11
    plano = _aplicar(e, lido)
    d = e.documentos[0]
    assert ("Muda", "Armadura de S3 N1: 3 de 11 barras mudaram (ø12,5 → ø16) e são agora a N3") in plano.linhas and _resultado(plano) == {"Resultado": 1, "Muda": 1}
    assert _tabela(original) == {1: (12.5, 11), 2: (12.5, 50)} and _tabela(d) == {1: (12.5, 8), 2: (12.5, 50), 3: (16.0, 3)}
    f = _ferro(d, 3)
    assert f.texto_adicional == "(NO LUGAR DE 3 N1)" and f.espacamento_chamada == pytest.approx(0.114, abs=0.001)
    embaixo = {n.numero for n in original.niveis if n.visivel}
    base = min(float(p[1]) for o in original.objetos if o.nivel in embaixo - {1} for q in (o.anotacao, o.primitiva, o.ferro) if q is not None for p in q.pontos)
    assert max(p[1] for p in f.pontos) < base                                   # abaixo do detalhe; o nível 1 são as notas, que não vão à folha
    _confere_3d(e, "N1", *r)
    _confere_3d(e, "N3", nova)
    assert _bitolas_3d(e, "N1", "N3") == {("N1", 12.5): 8, ("N3", 16.0): 3}
    assert planejar(e, lido).linhas == NADA                                     # no Tekla ela ainda se chama N1
    projeto = arquivo.abrir(EXEMPLO)
    projeto.edificios[0] = e
    arquivo.salvar(projeto, tmp_path / "a.estr")
    novo = arquivo.abrir(tmp_path / "a.estr").edificios[0]
    assert novo.documentos == e.documentos and _bitolas_3d(novo, "N1", "N3") == {("N1", 12.5): 8, ("N3", 16.0): 3}
    comandos.aplicar(e, plano.diferenca.inversa())
    assert e.documentos[0] == original


def test_parte_com_aba_mais_longa(_base):
    e, _a, lido = _base("S3")
    r = _rebars(lido, _id(e, "S3"), "N1")
    antes = _comprimento(e.documentos[0], 1)

    def aba(b):
        b[-1][2] += 100.0
        return b
    nova = _partir(lido, r, range(3), aba)
    plano = _aplicar(e, lido)
    d = e.documentos[0]
    assert _resultado(plano) == {"Resultado": 1, "Muda": 1, "Confira": 1}
    assert _tabela(d) == {1: (12.5, 8), 2: (12.5, 50), 3: (12.5, 3)} and _comprimento(d, 3) == antes + 10 and _comprimento(d, 1) == antes
    _confere_3d(e, "N3", nova)
    assert planejar(e, lido).linhas == NADA


def test_uma_sim_outra_nao_e_duas_posicoes_da_mesma_peca(_base):
    e, _a, lido = _base("S3")
    s3 = _id(e, "S3")
    _partir(lido, _rebars(lido, s3, "N2"), range(0, 50, 2), bitola="16")
    _partir(lido, _rebars(lido, s3, "N1"), (0, 10), bitola="10")
    _aplicar(e, lido)
    assert _tabela(e.documentos[0]) == {1: (12.5, 9), 2: (12.5, 25), 3: (10.0, 2), 4: (16.0, 25)}
    assert planejar(e, lido).linhas == NADA


def test_duas_mudancas_na_mesma_posicao(_base):
    e, _a, lido = _base("S3")
    r = _rebars(lido, _id(e, "S3"), "N1")
    _partir(lido, r, range(2), bitola="16")
    _partir(lido, r, range(2), bitola="20")
    plano = _aplicar(e, lido)
    assert _tabela(e.documentos[0]) == {1: (12.5, 7), 2: (12.5, 50), 3: (16.0, 2), 4: (20.0, 2)}
    assert _resultado(plano) == {"Resultado": 1, "Muda": 2} and planejar(e, lido).linhas == NADA


def test_a_parte_muda_de_novo_e_depois_vai_com_o_nome_novo(_base):
    e, _a, lido = _base("S3")
    nova = _partir(lido, _rebars(lido, _id(e, "S3"), "N1"), range(4, 7), bitola="16")
    _aplicar(e, lido)
    nova["bitola"] = "20"                                                       # sem reenviar: lá ela ainda é N1
    plano = _aplicar(e, lido)
    assert ("Muda", "Armadura de S3 N3: ø16 → ø20") in plano.linhas and plano.conflitos == 0
    assert _tabela(e.documentos[0]) == {1: (12.5, 8), 2: (12.5, 50), 3: (20.0, 3)} and planejar(e, lido).linhas == NADA
    armaduras, _ = armaduras_para_tekla(armaduras_do_edificio(e)[0], edificio_para_tekla(e))
    assert sem_as_mudadas(armaduras, lido, {}, False) == (armaduras, [])        # o que mudou lá já veio: o envio segue
    lido["armaduras"] = armaduras_lidas(armaduras)
    assert {r["nome"]: len(r["barras"]) for r in lido["armaduras"]} == {"N1": 8, "N2": 50, "N3": 3} and planejar(e, lido).linhas == NADA


def test_a_parte_editada_aqui_e_mudada_la_e_conflito(_base):
    from estructo.desenho import comandos_documento as cd
    e, _a, lido = _base("S3")
    nova = _partir(lido, _rebars(lido, _id(e, "S3"), "N1"), range(4, 7), bitola="16")
    _aplicar(e, lido)
    d = e.documentos[0]
    o = next(o for o in d.objetos if o.ferro is not None and o.ferro.marca == 3)
    cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, o.id, bitola=10.0))
    nova["bitola"] = "20"
    plano = _aplicar(e, lido)
    assert plano.conflitos == 1 and _tabela(e.documentos[0])[3] == (10.0, 3)


# --- o ferro do desenho que troca de número ---------------------------------------------------------------------------
def test_faixa_do_meio_da_viga(_viga):
    e, _a, lido = _viga(45.0)
    antes = _textos(e.documentos[0])
    nova = _partir(lido, _barras(lido, "N4"), range(9, 19), bitola="8")
    _aplicar(e, lido)
    d = e.documentos[0]
    assert _tabela(d) == {1: (16.0, 4), 2: (8.0, 2), 3: (16.0, 6), 4: (6.3, 18), 5: (8.0, 10)}
    # sai «28» da chamada do croqui e entra «18»; a faixa do meio passa a dizer N5 e ø 8
    assert Counter(_textos(d)) - Counter(antes) == {"18": 1, "N5": 1, "ø 8": 1} and Counter(antes) - Counter(_textos(d)) == {"28": 1, "N4": 1, "ø 6.3": 1}
    croqui, = [o.ferro for o in d.objetos if o.ferro is not None and o.ferro.marca == 5 and o.ferro.vinculo]
    assert croqui.quantidade == 10 and croqui.bitola == 8.0
    _confere_3d(e, "N5", nova)
    assert planejar(e, lido).linhas == NADA
    nova["bitola"] = "10"                                                       # a faixa e o croqui dela mudam juntos
    _aplicar(e, lido)
    assert _tabela(e.documentos[0])[5] == (10.0, 10)
    assert {o.ferro.bitola for o in e.documentos[0].objetos if o.ferro is not None and o.ferro.marca == 5} == {10.0}


def test_faixa_que_tem_o_croqui_da_posicao(_viga):
    e, _a, lido = _viga(45.0)
    _partir(lido, _barras(lido, "N4"), range(9), bitola="8")
    _aplicar(e, lido)
    d = e.documentos[0]
    assert _tabela(d)[4] == (6.3, 19) and _tabela(d)[5] == (8.0, 9)
    for marca in (4, 5):                                                        # cada posição com a sua forma, uma vez
        assert sum(o.ferro.forma_desenhada for o in d.objetos if o.ferro is not None and o.ferro.marca == marca) == 1
    assert planejar(e, lido).linhas == NADA


def test_alguns_estribos_de_uma_faixa(_viga):
    e, _a, lido = _viga(45.0)
    nova = _partir(lido, _barras(lido, "N4"), (1, 2, 3), bitola="8")
    _aplicar(e, lido)
    d = e.documentos[0]
    assert _tabela(d)[4] == (6.3, 25) and _tabela(d)[5] == (8.0, 3) and _ferro(d, 5).texto_adicional == "(NO LUGAR DE 3 N4)"
    _confere_3d(e, "N5", nova)
    assert planejar(e, lido).linhas == NADA


def test_uma_ponta_da_viga(_viga):
    e, _a, lido = _viga(45.0)
    _partir(lido, _barras(lido, "N1"), range(2), bitola="20")
    antes = Counter(_textos(e.documentos[0]))
    _aplicar(e, lido)
    d = e.documentos[0]
    assert _tabela(d)[1] == (16.0, 2) and _tabela(d)[5] == (20.0, 2)
    assert Counter(_textos(d)) - antes == {"N5": 1, "ø 20": 1} and antes - Counter(_textos(d)) == {"N1": 1, "ø 16": 1}
    assert planejar(e, lido).linhas == NADA


def test_barras_de_canto_no_corte_da_viga(_viga):
    e, _a, lido = _viga(45.0)
    _partir(lido, _barras(lido, "N3"), range(2), bitola="20")                   # a da esquerda em cada uma das duas camadas de três
    _aplicar(e, lido)
    d = e.documentos[0]
    assert _tabela(d)[3] == (16.0, 4) and _tabela(d)[5] == (20.0, 2)
    assert Counter(_textos(d))["ø 16 + 1 ø 20"] == 2 and _ferro(d, 5).espacamento_chamada is None
    raios = sorted(round(1000 * o.primitiva.raio, 1) for o in d.objetos
                   if o.primitiva is not None and o.primitiva.tipo == "Círculo" and "N3" in (o.conjunto or ""))
    assert len(raios) == 6 and raios[4:] == [round(raios[0] * 20 / 16, 1)] * 2 and len(set(raios[:4])) == 1
    assert planejar(e, lido).linhas == NADA


def test_estribo_e_grampo_de_um_lance_do_pilar(_base):
    e, _a, lido = _base("P2")
    antes = [_tabela(d) for d in e.documentos]
    for r in _lance(e, lido, "P2", 1, "N2"):
        r.update(bitola="6.3", aco="CA-50")
    plano = planejar(e, lido)                                                   # a chamada da faixa é de N2 e N3: um sem o outro não vem
    assert plano.diferenca.vazia and any("também é de N3" in t for _r, t in plano.linhas)
    for r in _lance(e, lido, "P2", 1, "N3"):
        r.update(bitola="6.3", aco="CA-50")
    plano = _aplicar(e, lido)
    assert _resultado(plano) == {"Resultado": 1, "Muda": 2}
    a, b = (_tabela(d) for d in e.documentos)
    assert a == {**antes[0], 2: (5.0, 135 - 25), 3: (5.0, 130 - 25), 7: (6.3, 25), 8: (6.3, 25)} and b == antes[1]      # 300 cm c/12
    assert _bitolas_3d(e, "N2", "N3", "N7", "N8") == {("N2", 5.0): 158, ("N3", 5.0): 153, ("N7", 6.3): 25, ("N8", 6.3): 25}
    assert planejar(e, lido).linhas == NADA


def test_barras_de_um_lance_e_uma_barra_so_dele(_base):
    e, _a, lido = _base("P2")
    r = _lance(e, lido, "P2", 0, "N5")
    r[0]["bitola"] = "20"                                                       # a seção mostra «6 N5 ø 10» para o lance todo
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any("a seção do pilar" in t.lower() for _r, t in plano.linhas)
    for q in r:
        q["bitola"] = "20"
    _aplicar(e, lido)
    assert _tabela(e.documentos[0])[5] == (10.0, 18) and _tabela(e.documentos[0])[7] == (20.0, 6) and _tabela(e.documentos[1])[5] == (10.0, 6)
    assert planejar(e, lido).linhas == NADA


def test_detalhe_de_tres_pilares_so_com_a_parte_igual_em_todos(_base):
    e, _a, lido = _base("P1=P4=P9")
    for k, nome in enumerate(("P1", "P4", "P9")):
        for r in _lance(e, lido, nome, 0, "N2"):
            r.update(bitola="6.3", aco="CA-50")
        plano = planejar(e, lido)
        assert bool(plano.diferenca.vazia) is (k < 2)
    n = sum(len(r["barras"]) for r in _lance(e, lido, "P1", 0, "N2"))
    _aplicar(e, lido)
    assert _tabela(e.documentos[0])[6] == (6.3, n) and _bitolas_3d(e, "N6") == {("N6", 6.3): 3 * n}
    assert planejar(e, lido).linhas == NADA


# --- os limites das faixas (D-3655) -----------------------------------------------------------------------------------
def test_limite_entre_as_faixas_da_viga(_viga):
    e, _a, lido = _viga(45.0)
    (r,) = _barras(lido, "N4")
    assert _limite(r) == 29                                                     # 12 até x = 1,757; 8 até 3,693; 9 na outra ponta
    plano = _aplicar(e, lido)
    d = e.documentos[0]
    assert _resultado(plano) == {"Resultado": 1, "Muda": 1, "Confira": 1} and any("120 → 158" in t for _r, t in plano.linhas)
    faixas = sorted((o.ferro for o in d.objetos if o.ferro is not None and o.ferro.faixa), key=lambda f: f.faixa[0][0])
    extensoes = [round(abs(f.faixa[1][0] - f.faixa[0][0]), 3) for f in faixas]
    assert sum(extensoes) == pytest.approx(4.80, abs=0.001) and extensoes[2] == pytest.approx(1.20, abs=0.001)
    assert faixas[0].faixa[1][0] == pytest.approx(faixas[1].faixa[0][0])        # continuam se tocando
    assert extensoes[0] == pytest.approx(1.20 + (1.607 + 1.757) / 2 - 1.307, abs=0.002)        # o meio do vão entre as duas
    assert _tabela(d)[4] == (6.3, 29) and Counter(_textos(d))["(158)"] == 1 and "29" in _textos(d)
    _confere_3d(e, "N4", r)
    assert planejar(e, lido).linhas == NADA


def test_faixa_unica_encurtada_na_sapata(_base):
    e, _a, lido = _base("S3")
    (r,) = _rebars(lido, _id(e, "S3"), "N2")
    r["barras"] = sorted(r["barras"], key=min)[10:]                             # as 10 da esquerda apagadas
    x = [_ferro(e.documentos[0], 2).faixa[k][0] for k in (0, 1)]
    _aplicar(e, lido)
    f = _ferro(e.documentos[0], 2)
    passo = (max(x) - min(x)) / 49
    assert _tabela(e.documentos[0])[2] == (12.5, 40)
    assert min(p[0] for p in f.faixa[:2]) == pytest.approx(min(x) + 10 * passo, abs=0.02) and max(p[0] for p in f.faixa[:2]) == pytest.approx(max(x), abs=0.001)
    _confere_3d(e, "N2", r)
    assert planejar(e, lido).linhas == NADA


# --- armaduras novas nas plantas de laje (D-3656) ---------------------------------------------------------------------
def laje_enviada():
    """A laje L1 de `test_fatia_laje`: eixos de 7,00 × 3,00 m, h = 10 cm, topo em 3,00 m."""
    from estructo.aplicacoes import detalhar as dt
    from test_fatia_laje import caso as caso_laje
    p, e, _t, _l = caso_laje(carga=2.0)
    comandos.aplicar(e, dt.detalhar(p, e, ("lajes",)).diferenca)
    return e, _enviado(e)[1]


@pytest.fixture(scope="module")
def _laje():
    feita = laje_enviada()
    return lambda: copy.deepcopy(feita)


def _na_laje(lido, barras, nome="REFORCO", **outros):
    r = {**copy.deepcopy(lido["armaduras"][0]), "guid": f"nova-{len(lido['armaduras'])}", "id": "", "base": "", "nome": nome, "bitola": "10", "aco": "CA-50",
         "barras": barras, **outros}
    lido["armaduras"].append(r)
    return r


def _planta(e, face):
    return next(d for d in e.documentos if d.nome.endswith(face))


def test_reforco_entra_na_positiva_no_lugar_dele(_laje):
    e, lido = _laje()
    antes = copy.deepcopy(e.documentos)
    r = _na_laje(lido, [[[1500 + 150 * k, 600, 2935], [1500 + 150 * k, 2400, 2935]] for k in range(9)])      # 9 ø10 c/15 de 1,80 m, em y
    plano = _aplicar(e, lido)
    assert ("Nova", "Armadura de Térreo - Armadura positiva N3: na L1, 9 barras ø10 c/15, C=180, feita no Tekla («REFORCO»)") in plano.linhas
    d = _planta(e, "positiva")
    assert _tabela(d) == {**_tabela(antes[0]), 3: (10.0, 9)} and _planta(e, "negativa") == antes[1] and d.verificacao == "Editada"
    f = _ferro(d, 3)
    (x0, y0), (x1, y1) = f.pontos
    assert x0 == x1 and sorted((y0, y1)) == [0.6, 2.4] and any(abs(x0 - (1.5 + 0.15 * k)) < 1e-6 for k in range(9))
    (a, b, s, n) = f.faixa
    assert (a[0], b[0], s, n) == (pytest.approx(1.425), pytest.approx(2.775), 0.15, 9) and a[1] == b[1] and 0.6 < a[1] < 2.4       # meio vão além das pontas
    _confere_3d(e, "N3 positiva", r)
    assert planejar(e, lido).linhas == NADA
    comandos.aplicar(e, plano.diferenca.inversa())
    assert e.documentos == antes


def test_barra_de_cima_vai_para_a_negativa_com_as_dobras_para_baixo(_laje):
    e, lido = _laje()
    antes = _tabela(_planta(e, "negativa"))
    r = _na_laje(lido, [[[4000, y, 2900], [4000, y, 2965], [6000, y, 2965], [6000, y, 2900]] for y in range(1000, 2000, 200)])
    _aplicar(e, lido)
    d = _planta(e, "negativa")
    nova = max(_tabela(d))
    assert _tabela(d) == {**antes, nova: (10.0, 5)}
    p = _ferro(d, nova).pontos
    assert [q[0] for q in p] == [4.0, 4.0, 6.0, 6.0] and p[1][1] == p[2][1] and [round(p[1][1] - p[k][1], 3) for k in (0, 3)] == [0.065, 0.065]
    _confere_3d(e, f"N{nova} negativa", r)
    assert planejar(e, lido).linhas == NADA


def test_a_da_laje_muda_de_novo_e_o_envio_nao_a_repete(_laje):
    from estructo.tekla.armaduras_novas import do_envio
    e, lido = _laje()
    r = _na_laje(lido, [[[1500 + 150 * k, 600, 2935], [1500 + 150 * k, 2400, 2935]] for k in range(9)])
    _aplicar(e, lido)
    donos = []
    barras, _ = armaduras_do_edificio(e, donos)
    vao, avisos = do_envio(e, barras, donos, lido, {}, False)
    assert len(vao) == len(barras) - 9 and len(avisos) == 1 and "Térreo - Armadura positiva N3." in avisos[0]
    r["bitola"], r["barras"] = "12.5", r["barras"][:-1]
    plano = _aplicar(e, lido)
    assert ("Muda", "Armadura de Térreo - Armadura positiva N3: ø10 → ø12,5; 9 barras c/15 → 8 barras c/15") in plano.linhas
    assert _tabela(_planta(e, "positiva"))[3] == (12.5, 8) and planejar(e, lido).linhas == NADA


def test_dois_grupos_da_mesma_barra_em_lugares_diferentes_sao_duas_posicoes(_laje):
    e, lido = _laje()
    _na_laje(lido, [[[x, 600, 2935], [x, 2400, 2935]] for x in range(1000, 2000, 200)])
    _na_laje(lido, [[[x, 900, 2935], [x, 2700, 2935]] for x in range(4000, 5000, 200)])
    _aplicar(e, lido)
    assert {m: q for m, q in _tabela(_planta(e, "positiva")).items() if m > 2} == {3: (10.0, 5), 4: (10.0, 5)} and planejar(e, lido).linhas == NADA


@pytest.mark.parametrize("barras, motivo", [
    ([[[4000, 1000, 2935], [5000, 2000, 2935]]], "não é paralela"),
    ([[[x, 600, 2935], [x, 2400, 2935]] for x in (1000, 1200, 1900)], "espaçamento só"),
    ([[[4000, 1000, 2820], [4000, 1000, 2960]]], "não está deitado")])
def test_a_que_a_planta_nao_mostra_e_listada(_laje, barras, motivo):
    e, lido = _laje()
    _na_laje(lido, barras)
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any(r == "Só no Tekla" and motivo in t for r, t in plano.linhas)


def test_sem_a_planta_da_face_e_mudanca_nas_barras_do_calculo_sao_listadas(_laje):
    e, _l = _laje()
    e.documentos = [_planta(e, "positiva")]
    lido = _enviado(e)[1]
    _na_laje(lido, [[[x, 600, 2965], [x, 2400, 2965]] for x in range(1000, 2000, 200)])
    next(r for r in lido["armaduras"] if r["nome"] == "N1 positiva")["bitola"] = "8"
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any("falta a planta da armadura negativa" in t for _r, t in plano.linhas)
    assert any(r == "Não veio" and "Na planta de armação da laje, mude no detalhe" in t for r, t in plano.linhas)


# --- da revisão independente: a tabela é igual ao 3D em cada posição --------------------------------------------------
def _tabela_igual_ao_3d(e):
    do_3d, da_tabela = Counter(), Counter()
    for (nome, bitola), n in Counter((b.posicao, round(float(b.bitola), 1)) for b in armaduras_do_edificio(e)[0]).items():
        do_3d[nome, bitola] += n
    for d in e.documentos:
        for m, (bitola, n) in _tabela(d).items():
            da_tabela[f"N{m}", bitola] += n
    return do_3d == da_tabela


@pytest.mark.parametrize("lance", [0, 1, 2])
def test_ponta_de_um_lance_com_estribo_e_grampo_na_mesma_linha(_base, lance):
    e, _a, lido = _base("P2")
    for nome in ("N2", "N3"):                                                   # os 5 de baixo de cada um
        r = _lance(e, lido, "P2", lance, nome)
        barras = sorted((b for q in r for b in q["barras"]), key=lambda b: min(p[2] for p in b))[:5]
        lido["armaduras"].append({**copy.deepcopy(r[0]), "guid": f"p{nome}", "bitola": "6.3", "aco": "CA-50", "barras": barras})
        for q in r:
            q["barras"] = [b for b in q["barras"] if b not in barras]
    _aplicar(e, lido)
    t = _tabela(e.documentos[0])
    assert (t[2], t[3], t[7], t[8]) == ((5.0, 130), (5.0, 125), (6.3, 5), (6.3, 5)) and _tabela_igual_ao_3d(e)
    assert planejar(e, lido).linhas == NADA


def test_estribos_de_baixo_de_um_lance_apagados(_base):
    e, _a, lido = _base("P2")
    original = copy.deepcopy(e.documentos)
    antes = [o.ferro.faixa for o in e.documentos[0].objetos if o.ferro is not None and o.ferro.marca == 2]
    (r2,), (r3,) = (_lance(e, lido, "P2", 1, n) for n in ("N2", "N3"))
    r2["barras"] = sorted(r2["barras"], key=lambda b: min(p[2] for p in b))[5:]
    plano = planejar(e, lido)                                                   # a linha é também a dos grampos
    assert plano.diferenca.vazia and any("também é de N3" in t for _r, t in plano.linhas)
    r3["barras"] = sorted(r3["barras"], key=lambda b: min(p[2] for p in b))[5:]
    plano = _aplicar(e, lido)
    t = _tabela(e.documentos[0])
    assert (t[2], t[3]) == ((5.0, 130), (5.0, 125)) and _tabela_igual_ao_3d(e) and planejar(e, lido).linhas == NADA
    for marca in (2, 3):
        depois = [o.ferro.faixa for o in e.documentos[0].objetos if o.ferro is not None and o.ferro.marca == marca]
        f = min(depois, key=lambda f: abs(min(p[1] for p in f[:2]) - 0.6))
        assert min(p[1] for p in f[:2]) == pytest.approx(0.60, abs=0.02) and f[3] == 20                # 5 × 12 cm acima do começo, em 0,00
    assert any(min(p[1] for p in f[:2]) == pytest.approx(0.0, abs=0.001) for f in antes) and any("sem barras entre duas faixas" in t for _r, t in plano.linhas)
    comandos.aplicar(e, plano.diferenca.inversa())
    assert e.documentos == original


@pytest.mark.parametrize("fora, vem", [((14, 15), False), ((3, 4), False), ((8, 9), True), ((9, 19), False), ((12, 15), False)])
def test_estribos_apagados_na_viga(_viga, fora, vem):
    """Nos limites há dois estribos no mesmo lugar (1307 e 3693 mm). Só a falta de um deles não abre um vão."""
    e, _a, lido = _viga(45.0)
    (r,) = _barras(lido, "N4")
    r["barras"].sort(key=lambda b: min(b)[0])
    del r["barras"][slice(*fora)]
    plano = _aplicar(e, lido)
    assert _resultado(plano).get("Não veio", 0) == (0 if vem else 1), plano.linhas
    assert _tabela(e.documentos[0])[4] == (6.3, 27 if vem else 28) and _tabela_igual_ao_3d(e)


@pytest.mark.parametrize("nome, quais, bitola, campo", [("N4", range(9, 19), "8", "faixa"), ("N1", range(2), "20", "quantidade")])
def test_a_parte_editada_aqui_continua_no_3d(_viga, nome, quais, bitola, campo):
    from estructo.desenho import comandos_documento as cd
    e, _a, lido = _viga(45.0)
    nova = _partir(lido, _barras(lido, nome), quais, bitola=bitola)
    _aplicar(e, lido)
    d = e.documentos[0]
    o = next(o for o in d.objetos if o.ferro is not None and o.ferro.marca == 5 and not o.ferro.vinculo)
    valor = [*o.ferro.faixa[:3], o.ferro.faixa[3] + 1] if campo == "faixa" else o.ferro.quantidade + 1
    cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, o.id, **{campo: valor}))
    _confere_3d(e, "N5", nova)
    assert len(armaduras_do_edificio(e)[0]) == 40                               # as da viga: 28 + 4 + 2 + 6
    linhas = planejar(e, lido).linhas
    assert any(r == "Confira" and "editada aqui depois" in t for r, t in linhas) and len(linhas) == 2


def test_uma_partida_e_outra_apagada(_viga):
    e, _a, lido = _viga(45.0)
    _partir(lido, _barras(lido, "N4"), (1, 2, 3), bitola="8")
    lido["armaduras"].remove(_barras(lido, "N2")[0])                            # o número de armaduras da peça é o de antes
    plano = _aplicar(e, lido)
    assert _resultado(plano) == {"Resultado": 1, "Muda": 1, "Não veio": 1} and any("V1 N2" in t for _r, t in plano.linhas)


def test_a_parte_e_o_resto_mudaram(_viga):
    e, _a, lido = _viga(45.0)
    r = _barras(lido, "N4")
    _partir(lido, r, range(9), bitola="8")
    r[0]["bitola"] = "10"
    plano = _aplicar(e, lido)
    assert ("Muda", "Armadura de V1 N4: as outras 19 barras mudaram (ø6,3 → ø10)") in plano.linhas
    assert _tabela(e.documentos[0])[4] == (10.0, 19) and _tabela(e.documentos[0])[5] == (8.0, 9) and _tabela_igual_ao_3d(e)


def test_laje_dois_grupos_na_mesma_linha_e_barra_que_muda_de_face(_laje):
    e, lido = _laje()
    r = _na_laje(lido, [[[x, 600, 2935], [x, 2400, 2935]] for x in (1000, 1200, 1400)])
    _na_laje(lido, [[[x, 600, 2935], [x, 2400, 2935]] for x in (4000, 4200, 4400)])
    _aplicar(e, lido)
    assert {m: q for m, q in _tabela(_planta(e, "positiva")).items() if m > 2} == {3: (10.0, 3), 4: (10.0, 3)} and planejar(e, lido).linhas == NADA
    r["barras"] = [[[x, 600, 2965], [x, 2400, 2965]] for x in (1000, 1200, 1400)]
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any("outra face" in t for _r, t in plano.linhas)


def test_parte_na_segunda_prancha_do_pilar(_base):
    e, _a, lido = _base("P2")
    r = _lance(e, lido, "P2", -1, "N5")
    for q in r:
        q["bitola"] = "16"
    _aplicar(e, lido)
    n = sum(len(q["barras"]) for q in r)
    assert _tabela(e.documentos[1])[7] == (16.0, n) and 7 not in _tabela(e.documentos[0]) and _tabela_igual_ao_3d(e)
    assert planejar(e, lido).linhas == NADA
    for q in r:
        q["bitola"] = "20"
    _aplicar(e, lido)
    assert _tabela(e.documentos[1])[7] == (20.0, n) and _tabela_igual_ao_3d(e) and planejar(e, lido).linhas == NADA


@pytest.mark.parametrize("partidas", [("N1",), ("N1", "N4")])
def test_renumerar_depois_nao_perde_barras(_viga, partidas):
    from estructo.desenho import comandos_documento as cd
    e, _a, lido = _viga(45.0)
    for nome in partidas:
        _partir(lido, _barras(lido, nome), range(2), bitola="20" if nome == "N1" else "8")
    _aplicar(e, lido)
    antes = sorted((float(b.bitola), b.pontos) for b in armaduras_do_edificio(e)[0])
    d = e.documentos[0]
    cd.HistoricoDocumento(d).executar(cd.renumerar_ferros(d))
    assert next(o.ferro.marca for o in d.objetos if o.ferro is not None and o.ferro.bitola == 20.0) != 5        # trocou mesmo
    assert sorted((float(b.bitola), b.pontos) for b in armaduras_do_edificio(e)[0]) == antes and len(antes) == 40
    assert not any(q in ("Muda", "Não veio") for q, _t in planejar(e, lido).linhas)


def test_medidas_da_barra_da_laje_somam_o_c(_laje):
    from estructo.desenho import ferro_desenho as fdz
    e, lido = _laje()
    # ø10 pelo eixo: 2,00 m com dobras de 6,5 cm. Pelas faces externas: 200 + 2·0,5 = 201 e 6,5 + 0,5 = 7; C = 201 + 2·7 = 215
    _na_laje(lido, [[[4000, 1000 + 200 * k, 2900], [4000, 1000 + 200 * k, 2965], [6000, 1000 + 200 * k, 2965], [6000, 1000 + 200 * k, 2900]] for k in range(5)])
    _aplicar(e, lido)
    d = _planta(e, "negativa")
    m = max(_tabela(d))
    textos = [t.texto for t in fdz.representacao(_ferro(d, m), d.escala, formato=fdz.FORMATO_LAJE).textos]
    assert f"5 N{m} ø 10 C/20 C=215" in textos and sorted(t for t in textos if t.isdigit()) == ["201", "7", "7"]
