"""TK.5c: a ligação daqui que é um componente do Tekla acompanha o que mudou nele.

Oráculos: os parâmetros dados à ligação de origem, que o Tekla de mentira devolve só como chapas, parafusos e soldas, e as posições somadas à mão."""
import copy
import math

import pytest
from test_macros_de_ligacao_met28 import fazer, galpao
from test_tekla_componentes_tk5b import NUMEROS, do_tekla

from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lgm
from estructo.tekla import ligacoes as lt
from estructo.tekla.atualizar import planejar
from estructo.tekla.receber import tekla_para_edificio


@pytest.fixture
def g():
    return galpao()


def com(e, x, **valores):
    """O edifício com a ligação mudada, como o componente mudado no Tekla."""
    e = copy.deepcopy(e)
    y = copy.deepcopy(next(q for q in e.ligacoes_metalicas if q.id == x.id))
    y.parametros.update(valores)
    cmd.aplicar(e, lgm.lancar(e, y))
    return e, next(q for q in e.ligacoes_metalicas if q.id == x.id)


def novas_pecas(lido):
    """O Tekla pode refazer as peças do componente: GUIDs novos, e o do componente igual."""
    lido = copy.deepcopy(lido)
    troca = {d["guid"]: "N" + d["guid"] for k in ("pecas", "parafusos", "soldas") for d in lido[k] if d.get("componente")}
    for k in ("pecas", "parafusos", "soldas"):
        for d in lido[k]:
            d["guid"] = troca.get(d["guid"], d["guid"])
            for c in ("principal", "secundaria"):
                if c in d:
                    d[c] = troca.get(d[c], d[c])
            if k == "parafusos":
                d["pecas"] = [troca.get(i, i) for i in d["pecas"]]
    return lido


def atualizar(e, lido):
    r = planejar(e, copy.deepcopy(lido))
    antes = copy.deepcopy(e)
    cmd.aplicar(e, r.diferenca)
    volta = copy.deepcopy(e)                                                # o Desfazer devolve tudo
    cmd.aplicar(volta, r.diferenca.inversa())
    for campo in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas", "ligacoes_metalicas"):
        assert [q.id for q in getattr(volta, campo)] == [q.id for q in getattr(antes, campo)]
    e.ponte_tekla = r.registro()
    return r


def em_dia(e, lido):
    r = planejar(e, copy.deepcopy(lido))
    assert r.diferenca.vazia and not r.conflitos, r.linhas


def importado(e, x):
    novo, avisos = tekla_para_edificio(do_tekla(e, x))
    [y] = novo.ligacoes_metalicas
    em_dia(novo, do_tekla(e, x))
    return novo, y


def quantas(e):
    return len(e.chapas_metalicas), len(e.parafusos_metalicos), len(e.soldas_metalicas), len(e.ligacoes_metalicas)


def confere(e, lido, medidas):
    [y] = e.ligacoes_metalicas
    for chave, valor in medidas.items():
        assert y.parametros[chave] == (pytest.approx(valor, abs=0.1) if isinstance(valor, float) else valor), chave
    chapas = {c.id for c in e.chapas_metalicas}
    assert chapas <= set(y.criadas.values()) and not y.problema
    em_dia(e, lido)


CASOS = ((lgm.TOPO, ("v1", "p1"), {}, {"espessura": 25.0, "largura": 190.0, "perna": 8.0}),
         (lgm.TOPO, ("v1", "p1"), {}, {"linhas": 4, "passos": "80", "sobra_cima": 80.0, "borda": 40.0, "diametro": '7/8"', "classe": "ASTM A490"}),
         (lgm.SIMPLES, ("v3", "v1"), {}, {"espessura": 12.5, "linhas": 2, "passos": "80", "lado": lgm.OUTRO_LADO}),
         (lgm.TALAS, ("v2",), {"posicao": 2000.0}, {"t_mesa": 19.0, "na_mesa": 3}),
         (lgm.BASE, ("p1",), {}, {"espessura": 31.5, "largura": 400.0, "comprimento": 520.0, "borda": 60.0}),
         (lgm.VIGA_SOLDADA, ("v1", "p1"), {"perna": 6.0}, {"perna": 9.0}),
         (lgm.ENRIJECEDORES, ("v1",), {"posicao": 1000.0, "quantidade": 2}, {"espessura": 12.5, "quantidade": 4, "passo": 400.0}))


@pytest.mark.parametrize("refeitas", (False, True), ids=("mesmas peças", "peças refeitas"))
@pytest.mark.parametrize("tipo, pecas, antes, muda", CASOS, ids=[f"{k}-{c[0]}" for k, c in enumerate(CASOS)])
def test_componente_mudado(g, tipo, pecas, antes, muda, refeitas):
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas), **antes)
    novo, y = importado(g.e, x)
    e2, x2 = com(g.e, x, **muda)
    lido = do_tekla(e2, x2)
    if refeitas:
        lido = novas_pecas(lido)
    r = atualizar(novo, lido)
    [texto] = [t for q, t in r.linhas if q == "Muda"]
    assert texto.startswith(f"ligação {y.nome}: ") and not [q for q in r.linhas if q[0] in ("Cria", "Não veio", "Conflito", "Apagado no Tekla")], r.linhas
    assert quantas(novo) == quantas(e2)
    confere(novo, lido, muda)
    assert all(any(lt.mesma_chapa(a, b) and a.espessura == b.espessura for b in novo.chapas_metalicas) for a in e2.chapas_metalicas)


@pytest.mark.parametrize("tipo, pecas, move, chave, soma", ((lgm.TOPO, ("v1", "p1"), (0.0, 0.0, -10.0), "borda", 10.0),
                                                            (lgm.SIMPLES, ("v3", "v1"), (0.0, 5.0, 0.0), "borda_h", 5.0)))
def test_parafusos_movidos(g, tipo, pecas, move, chave, soma):
    """O grupo inteiro 10 mm para baixo na chapa de topo, e 5 mm para longe do apoio na chapa simples."""
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas))
    lido = do_tekla(g.e, x)
    novo, y = importado(g.e, x)
    era, [antes] = y.parametros[chave], copy.deepcopy(novo.parafusos_metalicos)
    [grupo] = [d for d in lido["parafusos"] if d.get("componente")]
    grupo["pontos"] = [[a + b for a, b in zip(p, move)] for p in grupo["pontos"]]
    r = atualizar(novo, lido)
    [y] = novo.ligacoes_metalicas
    [depois] = novo.parafusos_metalicos                                     # nenhum grupo novo ao lado do que havia
    assert y.parametros[chave] == pytest.approx(era + soma, abs=0.1), r.linhas
    assert depois.id == antes.id
    for p, q in zip(sorted(antes.lugares), sorted(depois.lugares)):
        assert [1000 * (b - a) for a, b in zip(p, q)] == pytest.approx(move, abs=0.1)
    em_dia(novo, lido)


def test_parafuso_movido_que_a_ligacao_nao_faz(g):
    """Um parafuso só, 12 mm para o lado: fica como estava, com o motivo, e nada entra em dobro."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = do_tekla(g.e, x)
    novo, y = importado(g.e, x)
    [grupo] = [d for d in lido["parafusos"] if d.get("componente")]
    grupo["pontos"] = [[a + b for a, b in zip(p, (0.0, 12.0 if k == 0 else 0.0, 0.0))] for k, p in enumerate(grupo["pontos"])]
    for _vez in range(2):
        r = atualizar(novo, lido)
        assert r.diferenca.vazia, r.linhas
        [texto] = [t for q, t in r.linhas if q == "Não veio"]
        assert texto.startswith(f"ligação {y.nome}: mudou no Tekla (End plate (144)), e a daqui fica como estava: os furos"), texto


def test_mudou_aqui_outra_medida(g):
    """A espessura muda lá e a largura, aqui: ficam as duas. A largura daqui não volta atrás."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, largura=170.0, espessura=16.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, largura=200.0)
    em_dia(novo, do_tekla(g.e, x))
    e2, x2 = com(g.e, x, espessura=22.0)
    r = atualizar(novo, do_tekla(e2, x2))
    [y] = novo.ligacoes_metalicas
    assert (y.parametros["espessura"], y.parametros["largura"]) == (22.0, 200.0) and ("Muda", f"ligação {y.nome}: espessura 16 mm → 22 mm") in r.linhas
    em_dia(novo, do_tekla(e2, x2))


def test_conflito_na_mesma_medida(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=19.0)
    e2, x2 = com(g.e, x, espessura=22.0)
    for _vez in range(2):                                                   # continua na lista até ser resolvido
        r = atualizar(novo, do_tekla(e2, x2))
        assert r.diferenca.vazia and r.conflitos == 1
        assert ("Conflito", f"ligação {y.nome}: mudou no Tekla (espessura 19 mm → 22 mm) e também no Estructo; fica a do Estructo") in r.linhas
    e3, x3 = com(g.e, x, espessura=19.0)                                    # igualados à mão
    atualizar(novo, do_tekla(e3, x3))
    assert novo.ponte_tekla["componentes"]["C0"]["parametros"]["espessura"] == 19.0


def test_projeto_sem_o_registro_dos_componentes(g):
    """O projeto salvo antes da TK.5c: a ligação se acha pelas chapas."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0)
    novo, y = importado(g.e, x)
    del novo.ponte_tekla["componentes"]
    r = atualizar(novo, do_tekla(g.e, x))
    assert r.diferenca.vazia and novo.ponte_tekla["componentes"]["C0"]["ligacao"] == y.id
    # mudada nele antes da primeira comparação, não se sabe de que lado: só se diz
    del novo.ponte_tekla["componentes"]
    e2, x2 = com(g.e, x, espessura=22.0)
    r = atualizar(novo, do_tekla(e2, x2))
    assert r.diferenca.vazia and r.conflitos == 1 and any("espessura 16 mm → 22 mm" in t for _q, t in r.linhas), r.linhas


def test_sem_o_registro_a_mudanca_daqui_fica(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, largura=170.0)
    novo, y = importado(g.e, x)
    del novo.ponte_tekla["componentes"]
    novo, y = com(novo, y, largura=200.0)
    r = atualizar(novo, do_tekla(g.e, x))
    assert r.diferenca.vazia and not r.conflitos, r.linhas
    e2, x2 = com(g.e, x, espessura=22.0)
    atualizar(novo, do_tekla(e2, x2))
    assert [novo.ligacoes_metalicas[0].parametros[k] for k in ("largura", "espessura")] == [200.0, 22.0]


def test_embutimento_daqui_fica(g):
    """O que não se lê no Tekla não vem de lá."""
    [x] = fazer(g, lgm.BASE, g.p1, espessura=25.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, embutimento=500.0)
    e2, x2 = com(g.e, x, espessura=31.5)
    atualizar(novo, do_tekla(e2, x2))
    [y] = novo.ligacoes_metalicas
    assert (y.parametros["espessura"], y.parametros["embutimento"]) == (31.5, 500.0)


def test_componente_apagado_e_posto_de_novo(g):
    """Outro GUID: é a mesma ligação, e a largura mudada só aqui fica."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, largura=170.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, largura=200.0)
    e2, x2 = com(g.e, x, espessura=22.0)
    lido = novas_pecas(do_tekla(e2, x2))
    for k in ("pecas", "parafusos", "soldas"):
        for d in lido[k]:
            if d.get("componente"):
                d["componente"]["guid"] = "OUTRO"
    r = atualizar(novo, lido)
    [y] = novo.ligacoes_metalicas
    assert [y.parametros[k] for k in ("largura", "espessura")] == [200.0, 22.0], r.linhas
    assert list(novo.ponte_tekla["componentes"]) == ["OUTRO"] and quantas(novo) == quantas(e2)
    em_dia(novo, lido)


def test_componente_novo_ao_lado_de_ligacao_daqui(g):
    """Enrijecedores postos aqui a 1.000 mm e, no Tekla, um componente a 3.000 mm da mesma viga: são duas ligações."""
    novo, _a = tekla_para_edificio(do_tekla(g.e))
    viga = next(v for p in novo.pavimentos for v in p.vigas if v.nome == "V1")
    cmd.aplicar(novo, lgm.lancar(novo, lgm.LigacaoMetalica("EN1", lgm.ENRIJECEDORES, [viga.id], {"posicao": 1000.0})))
    [x] = fazer(g, lgm.ENRIJECEDORES, g.v1, posicao=3000.0)
    atualizar(novo, do_tekla(g.e, x))
    assert sorted(y.parametros["posicao"] for y in novo.ligacoes_metalicas) == [1000.0, pytest.approx(3000.0, abs=0.1)]
    assert len(novo.chapas_metalicas) == 4

def test_ligacao_apagada_aqui_nao_volta(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    novo, y = importado(g.e, x)
    cmd.aplicar(novo, cmd.apagar(novo, [y.id], propagar=True))
    assert quantas(novo) == (0, 0, 0, 0)
    for _vez in range(2):
        r = atualizar(novo, do_tekla(g.e, x))
        assert r.diferenca.vazia and [t for q, t in r.linhas if q == "Só no Tekla"] == [
            "ligação feita com End plate (144): apagada aqui depois de ligada ao Tekla, e continua lá; não volta"], r.linhas


def test_viga_mudada_junto(g):
    """A viga passa a W 250 no Tekla, e o componente a acompanha: a ligação é refeita sobre a viga nova."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, sobra_cima=20.0, sobra_baixo=20.0)
    novo, y = importado(g.e, x)
    e2 = copy.deepcopy(g.e)
    e2.pavimentos[1].vigas[0].perfil = "W 250 × 32,7"
    e2, x2 = com(e2, x, espessura=22.0)
    lido = do_tekla(e2, x2)
    atualizar(novo, lido)
    [y] = novo.ligacoes_metalicas
    assert y.parametros["espessura"] == 22.0 and novo.pavimentos[1].vigas[0].perfil == "W 250 × 32,7"
    [c] = [c for c in novo.chapas_metalicas if c.id == y.criadas["CH"]]
    zs = [1000 * c.ponto(*q)[2] for q in c.contorno]
    assert max(zs) - min(zs) == pytest.approx(258.0 + 40.0, abs=0.5)
    em_dia(novo, lido)


def _com_enrijecedores(g):
    g.p1.angulo += math.pi / 2                                              # a viga chega à mesa do pilar
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = copy.deepcopy(do_tekla(g.e, x))
    enr = [p for p in lido["pecas"] if p.get("componente") and ".EN" in p["nome"]]
    assert len(enr) == 4
    return x, lido, enr


def test_enrijecedores_tirados_do_componente(g):
    _x, lido, enr = _com_enrijecedores(g)
    novo, _a = tekla_para_edificio(copy.deepcopy(lido))
    fora = {p["guid"] for p in enr}
    lido["pecas"] = [p for p in lido["pecas"] if p["guid"] not in fora]
    lido["soldas"] = [s for s in lido["soldas"] if not fora & {s["principal"], s["secundaria"]}]
    r = atualizar(novo, lido)
    [y] = novo.ligacoes_metalicas
    assert not y.parametros["enrijecer"] and len(novo.chapas_metalicas) == 1, r.linhas
    em_dia(novo, lido)


def test_um_enrijecedor_apagado(g):
    """Sem um dos quatro, a ligação daqui não faz os outros: eles ficam soltos, sem dobrar."""
    _x, lido, enr = _com_enrijecedores(g)
    novo, _a = tekla_para_edificio(copy.deepcopy(lido))
    lido["pecas"].remove(enr[0])
    lido["soldas"] = [s for s in lido["soldas"] if enr[0]["guid"] not in (s["principal"], s["secundaria"])]
    r = atualizar(novo, lido)
    assert len(novo.chapas_metalicas) == 4 and not novo.ligacoes_metalicas[0].parametros["enrijecer"], r.linhas
    em_dia(novo, lido)


def test_ligacao_mudada_e_viga_apagada(g):
    """A ligação que ganhou enrijecedores, com a viga dela marcada para sair: nada dela fica."""
    g.p1.angulo += math.pi / 2
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, enrijecer=False)
    novo, y = importado(g.e, x)
    e2, x2 = com(g.e, x, enrijecer=True)
    r = planejar(novo, do_tekla(e2, x2))
    assert len([c for c in r.diferenca.criados if c.tipo == "ChapaMetalica"]) == 4
    cmd.aplicar(novo, r.com_apagados([y.pecas[0]]))
    assert quantas(novo) == (0, 0, 0, 0)


def test_dois_componentes_um_mudado(g):
    a, b = (*fazer(g, lgm.TOPO, g.v1, g.p1), *fazer(g, lgm.SIMPLES, g.v3, g.v1))
    novo, _a = tekla_para_edificio(do_tekla(g.e, a, b))
    antes = copy.deepcopy(novo)
    e2, b2 = com(g.e, b, espessura=12.5)
    a2 = next(q for q in e2.ligacoes_metalicas if q.id == a.id)
    r = atualizar(novo, do_tekla(e2, a2, b2))
    assert len([q for q in r.linhas if q[0] == "Muda"]) == 1 and quantas(novo) == quantas(antes)
    mudadas = [q.tipo for p, q in zip(antes.ligacoes_metalicas, novo.ligacoes_metalicas) if p.parametros != q.parametros]
    assert mudadas == [lgm.SIMPLES]


def test_registro_se_guarda_no_arquivo_e_no_envio(g, tmp_path):
    from estructo.tekla.vinculo import guardar
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    novo, y = importado(g.e, x)
    assert novo.ponte_tekla["componentes"]["C0"]["ligacao"] == y.id and NUMEROS[lgm.TOPO][0] == 144
    assert guardar(novo.ponte_tekla, {}, "e1")["componentes"] == novo.ponte_tekla["componentes"]


@pytest.mark.parametrize("refeitas", (False, True))
def test_mudanca_que_nao_se_faz_com_a_daqui(g, refeitas):
    """Aqui a chapa ganhou uma linha de parafusos; lá mudaram os espaçamentos de três linhas e saiu um enrijecedor: nada vem pela metade."""
    x, lido, enr = _com_enrijecedores(g)
    novo, _a = tekla_para_edificio(copy.deepcopy(lido))
    [y] = novo.ligacoes_metalicas
    novo, y = com(novo, y, linhas=4, passos="70", borda=40.0)
    e2, x2 = com(g.e, x, passos="80; 90", linhas=3)
    lido = copy.deepcopy(do_tekla(e2, x2))
    fora = next(p["guid"] for p in lido["pecas"] if p.get("componente") and ".EN" in p["nome"])
    lido["pecas"] = [p for p in lido["pecas"] if p["guid"] != fora]
    lido["soldas"] = [s for s in lido["soldas"] if fora not in (s["principal"], s["secundaria"])]
    if refeitas:
        lido = novas_pecas(lido)
    antes = quantas(novo)
    r = atualizar(novo, lido)
    assert r.diferenca.vazia and quantas(novo) == antes, r.linhas
    assert any(q in ("Não veio", "Conflito") and t.startswith(f"ligação {y.nome}") for q, t in r.linhas) and not any(q == "Cria" for q, _t in r.linhas), r.linhas


@pytest.mark.parametrize("refeitas", (False, True))
def test_conflito_com_enrijecedor_tirado_nao_dobra(g, refeitas):
    x, _lido, _enr = _com_enrijecedores(g)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=19.0)
    e2, x2 = com(g.e, x, espessura=25.0)
    lido = copy.deepcopy(do_tekla(e2, x2))
    fora = next(p["guid"] for p in lido["pecas"] if p.get("componente") and ".EN" in p["nome"])
    lido["pecas"] = [p for p in lido["pecas"] if p["guid"] != fora]
    lido["soldas"] = [s for s in lido["soldas"] if fora not in (s["principal"], s["secundaria"])]
    if refeitas:
        lido = novas_pecas(lido)
    antes = quantas(novo)
    r = atualizar(novo, lido)
    assert r.conflitos == 1 and r.diferenca.vazia and quantas(novo) == antes and not any("solda" in t for _q, t in r.linhas), r.linhas


@pytest.mark.parametrize("refeitas", (False, True))
@pytest.mark.parametrize("qual", range(4))
def test_enrijecedor_que_volta(g, qual, refeitas):
    """Três soltos ao lado da ligação; o quarto volta no Tekla: os quatro passam a ser dela, e nenhum se perde nem dobra."""
    _x, inteiro, enr = _com_enrijecedores(g)
    lido, fora = copy.deepcopy(inteiro), enr[qual]["guid"]
    lido["pecas"] = [p for p in lido["pecas"] if p["guid"] != fora]
    lido["soldas"] = [s for s in lido["soldas"] if fora not in (s["principal"], s["secundaria"])]
    novo, _a = tekla_para_edificio(lido)
    assert len(novo.chapas_metalicas) == 4 and not novo.ligacoes_metalicas[0].parametros["enrijecer"]
    if refeitas:
        inteiro = novas_pecas(inteiro)
    r = atualizar(novo, inteiro)
    [y] = novo.ligacoes_metalicas
    assert y.parametros["enrijecer"] and quantas(novo) == quantas(g.e), r.linhas
    assert {c.id for c in novo.chapas_metalicas} <= set(y.criadas.values()) and {s.id for s in novo.soldas_metalicas} <= set(y.criadas.values())
    em_dia(novo, inteiro)


@pytest.mark.parametrize("refeitas", (False, True))
def test_apagada_aqui_com_enrijecedores_que_ficaram(g, refeitas):
    _x, lido, enr = _com_enrijecedores(g)
    lido["pecas"].remove(enr[0])
    lido["soldas"] = [s for s in lido["soldas"] if enr[0]["guid"] not in (s["principal"], s["secundaria"])]
    novo, _a = tekla_para_edificio(copy.deepcopy(lido))
    cmd.aplicar(novo, cmd.apagar(novo, [novo.ligacoes_metalicas[0].id], propagar=True))
    antes = quantas(novo)
    assert antes[:2] == (3, 0) and antes[3] == 0
    for _vez in range(2):
        r = atualizar(novo, novas_pecas(lido) if refeitas else lido)
        assert r.diferenca.vazia and quantas(novo) == antes, r.linhas
