"""TK.5d: a ligação daqui que é um componente do Tekla, mudada aqui, muda o componente no envio; o componente apagado lá pode sair daqui.

Oráculos: o Tekla de mentira refaz o componente pelos atributos com a regra dele, escrita aqui à parte (o grupo de parafusos fica a `lba` do topo da viga,
e a chapa sai dele com as bordas `rb` e `rw`), e as medidas somadas à mão no teste dos atributos."""
import copy

import pytest
from test_macros_de_ligacao_met28 import fazer, galpao
from test_tekla_componentes_tk5b import _inclinada, do_tekla
from test_tekla_componentes_tk5c import atualizar, com, em_dia, importado, novas_pecas, quantas

from estructo.modelo import comandos as cmd
from estructo.modelo import ligacoes_modelo as lgm
from estructo.modelo import pecas_soldadas as ps
from estructo.tekla import enviar_componentes as ec
from estructo.tekla.atualizar import planejar
from estructo.tekla.casar import casar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.vinculo import depois_do_envio, pecas_do_modelo
from estructo_ui.comandos_tekla import resumo_envio

EM_BRANCO = -2147483648
COS_DA_INCLINADA = 3 / 10 ** 0.5            # a viga de teste sobe 1 m em 3 m
ACOS = {"A36": "ASTM A36", "A572-GR.50": "ASTM A572 Gr. 50"}


@pytest.fixture
def g():
    return galpao()


def vaos(texto):
    return [float(t) for t in str(texto).split()]


def refazer(tipo, v, a, h_viga, desce=False):
    """Os parâmetros da ligação que têm a forma do componente com estes atributos."""
    n = dict(v)
    if "tpl1" in a:
        n["t_alma" if tipo == lgm.TALAS else "espessura"] = a["tpl1"]
    if n_soldas := {lgm.TOPO: 3, lgm.BASE: 1, lgm.ENRIJECEDORES: 3}.get(tipo):         # a perna lida é a menor das soldas do componente
        n["perna"] = min(a.get(f"w{k}_size{lado}", v["perna"] or 0.0) for k in range(1, n_soldas + 1) for lado in ("", "2"))
    if tipo == lgm.SIMPLES:
        n["perna"] = min(a.get(f"w5_size{lado}", v["perna"] or 0.0) for lado in ("", "2"))
    if v.get("solda") == ps.TOTAL:                                          # a medida escrita não faz filete
        n["perna"] = None
    tipos = {a.get(f"w{k}_type{lado}", 0) for k in {lgm.SIMPLES: (5,), lgm.BASE: (1, 2)}.get(tipo, (1, 2, 3)) for lado in ("", "2") if not lado or f"w{k}_type2" in a}
    if tipos in ({4}, {10}):                                                # só com todas as soldas do mesmo tipo
        n["solda"] = ps.TOTAL if tipos == {4} else ps.FILETE
        n["perna"] = None if tipos == {4} else a.get("w5_size" if tipo == lgm.SIMPLES else "w1_size", 5.0)
    if "mat" in a:
        n["aco"] = ACOS[a["mat"]]
    if "diameter" in a:
        n["diametro"] = {16: '5/8"', 19: '3/4"', 22: '7/8"', 25: '1"'}[round(a["diameter"])]
        if "screwdin" in a:
            n["classe"] = "ASTM A490" if "490" in a["screwdin"] else "ASTM A325"
    if "lbd" in a and tipo != lgm.BASE:
        grupo = sum(vaos(a["lbd"]))
        n.update(linhas=a["nb"], passos="; ".join(a["lbd"].split()), borda=a["rb1"])
        altura = a["rb1"] + grupo + a["rb2"]
        if tipo == lgm.TOPO:
            n.update(sobra_cima=a["rb1"] - a["lba"], sobra_baixo=altura - h_viga - (a["rb1"] - a["lba"]))
        elif tipo == lgm.SIMPLES:
            if v["inclinada"]:                                              # as bordas são perpendiculares à viga, e a altura, a prumo
                # visto em 27/12: com mais colunas a chapa cresce o que a viga anda entre elas; `lba` é o da primeira coluna
                anda = sum(vaos(a["lwd"])) / 3 if "lwd" in a else (v["colunas"] - 1) * (v["passo_colunas"] or 0.0) / 3
                altura = grupo + anda + (a["rb1"] + a["rb2"]) / COS_DA_INCLINADA
                a = {**a, "lba": a["lba"] - anda * COS_DA_INCLINADA * desce}
            n.update(do_topo=a["lba"] - a["rb1"], altura=altura)
    if "lwa" in a and tipo == lgm.SIMPLES:                                  # numa viga de apoio, a viga começa a uma folga da alma
        n.update(colunas=a["nw"], passo_colunas=(vaos(a.get("lwd", "")) or [v["passo_colunas"]])[0], borda_h=a["lwa"], largura=a["rw1"] + sum(vaos(a.get("lwd", ""))) + a["lwa"] + v["folga"])
    if "lwd" in a and tipo == lgm.TOPO:
        n.update(colunas=str(a["nw"]), gabarito=vaos(a["lwd"])[len(vaos(a["lwd"])) // 2], largura=a["rw1"] + sum(vaos(a["lwd"])) + a["rw2"])
    if "bpl1" in a:
        n.update(largura=a["bpl1"], comprimento=a["hpl1"], na_largura=a["nw"], no_comprimento=a["nb"], passo_x=vaos(a["lwd"])[0], passo_y=vaos(a["lbd"])[0])
    return n


class Tekla:
    """O modelo aberto, com uma ligação que é um componente; `surdo`: atributos que ele ignora."""

    def __init__(self, e, x, surdo=()):
        self.e, self.x, self.surdo, self.atributos, self.chamadas, self.recebido = copy.deepcopy(e), x, surdo, {}, [], None
        # o componente guarda medidas, não automáticos: as que ele tem são as que se leem dele
        _novo, y = importado(e, x)
        self.original = copy.deepcopy(y.parametros)
        self.desce = any(b.nome == "I1" and b.inicio[2] > b.fim[2] for b in e.barras_metalicas)

    def ligacao(self):
        return next(q for q in self.e.ligacoes_metalicas if q.id == self.x.id)

    def ler(self):
        return novas_pecas(do_tekla(self.e, self.ligacao())) if self.chamadas else do_tekla(self.e, self.ligacao())

    def catalogo(self):
        return None

    def gravar(self, dados):
        self.recebido = dados
        return {"criadas": 0, "atualizadas": 0, "mapa": {}, "tekla": {}}

    def componentes(self, dados):
        self.chamadas.append(copy.deepcopy(dados))
        r = []
        for c in dados["componentes"]:
            assert c["guid"] == "C0"
            r.append({"guid": "C0", "mudou": True, "antes": [
                {**a, "valor": self.atributos.get(a["nome"], "" if a["tipo"] == "s" else EM_BRANCO)} for a in c["atributos"]]})
            for a in c["atributos"]:
                assert a["tipo"] == {int: "i", float: "d", str: "s"}[type(a["valor"])] or a["valor"] == EM_BRANCO
                self.atributos[a["nome"]] = a["valor"]
        valem = {k: v for k, v in self.atributos.items() if v not in ("", EM_BRANCO) and k not in self.surdo}
        self.e, _x = com(self.e, self.x, **{**self.original, **refazer(self.x.tipo, self.original, valem, 310.0, self.desce)})
        return {"componentes": r}


def enviar(e, t, substituir=False):
    dados, lido = edificio_para_tekla(e), t.ler()
    comp = ec.preparar(e, dados, dados, lido, None, None, substituir)
    dados = comp.anotar(casar(comp.dados, comp.sem_catalogo, lido, substituir, pecas_do_modelo(e.ponte_tekla, lido)))
    feito = t.gravar(dados)
    e.ponte_tekla = comp.concluir(t, depois_do_envio(e.ponte_tekla, lido, dados, feito, "e1"), feito)
    return dados, feito


def nada_dela(dados, y):
    dela = set(y.criadas.values())
    return not [d["id"] for k in ("pecas", "parafusos", "soldas") for d in dados.get(k, ()) if d["id"].split(":")[0] in dela] and not dados.get("secoes")


CASOS = ((lgm.TOPO, ("v1", "p1"), {"espessura": 25.0}),
         (lgm.TOPO, ("v1", "p1"), {"linhas": 4, "passos": "80", "sobra_cima": 80.0, "borda": 40.0, "diametro": '7/8"', "classe": "ASTM A490"}),
         (lgm.TOPO, ("v1", "p1"), {"largura": 190.0, "gabarito": 100.0}),
         (lgm.SIMPLES, ("v3", "v1"), {"espessura": 12.5, "linhas": 2, "passos": "80", "diametro": '5/8"'}),
         (lgm.SIMPLES, ("v3", "v1"), {"borda_h": 45.0, "largura": 100.0}),
         (lgm.TOPO, ("v1", "p1"), {"aco": "ASTM A572 Gr. 50"}),
         (lgm.BASE, ("p1",), {"espessura": 31.5, "largura": 520.0, "comprimento": 400.0}),
         (lgm.BASE, ("p1",), {"passo_x": 300.0, "borda": 40.0, "largura": 440.0}),
         (lgm.TALAS, ("v2",), {"t_alma": 16.0}),
         (lgm.ENRIJECEDORES, ("v1",), {"espessura": 12.5}))


@pytest.mark.parametrize("tipo, pecas, muda", CASOS, ids=[f"{k}-{c[0]}" for k, c in enumerate(CASOS)])
def test_mudada_aqui_muda_o_componente(g, tipo, pecas, muda):
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas))
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, **muda)
    t = Tekla(g.e, x)
    dados, feito = enviar(novo, t)
    assert "Componentes do Tekla" in dict(resumo_envio(dados, feito))
    assert nada_dela(dados, y) and feito.get("componentes") == 1 and len(t.chamadas) == 1, feito.get("avisos")
    assert not dados["mudadas_no_tekla"] and not feito["avisos"]
    for chave, valor in muda.items():
        if chave == "passos":
            assert lgm.passos(t.ligacao().parametros[chave], muda["linhas"] - 1) == lgm.passos(valor, muda["linhas"] - 1)
            continue
        if chave == "borda" and tipo == lgm.BASE:                           # com a largura e o espaçamento dados, é o que sobra
            continue
        assert t.ligacao().parametros[chave] == (pytest.approx(valor, abs=0.05) if isinstance(valor, float) else valor), chave
    em_dia(novo, t.ler())
    # o segundo envio não tem o que mudar
    dados, feito = enviar(novo, t)
    assert len(t.chamadas) == 1 and nada_dela(dados, y) and "componentes" not in feito and not dados["mudadas_no_tekla"]


def test_atributos_da_chapa_de_topo(g):
    """W 310 com 70 mm acima e 30 abaixo: chapa de 410. Três linhas a 90 e 110, borda 35: sobram 410 − 35 − 200 = 175 embaixo, e o primeiro
    parafuso fica 35 mm acima do topo da viga. Largura 180, gabarito 100: 40 de cada lado."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=22.0, linhas=3, passos="90; 110", borda=35.0, sobra_cima=70.0, sobra_baixo=30.0, largura=180.0, gabarito=100.0)
    t = Tekla(g.e, x)
    enviar(novo, t)
    a = {q["nome"]: q["valor"] for q in t.chamadas[0]["componentes"][0]["atributos"]}
    assert a == {"tpl1": 22.0, "nb": 3, "lbd": "90 110", "rb1": 35.0, "rb2": pytest.approx(175.0, abs=0.01), "lbtyp": 1, "lba": -35.0,
                 "nw": 2, "lwd": "100", "rw1": 40.0, "rw2": 40.0, "lwtyp": 2, "lwa": 0.0}


def test_sem_mudanca_nada_se_dobra(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    novo, y = importado(g.e, x)
    t = Tekla(g.e, x)
    dados, feito = enviar(novo, t)
    assert nada_dela(dados, y) and not t.chamadas and not dados["mudadas_no_tekla"] and not dados["apagadas_no_tekla"]


def test_o_que_ficou_diferente_volta(g):
    """O componente ignora a espessura: os atributos voltam ao que eram, e a ligação daqui continua diferente, dita na lista."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0)
    novo, y = importado(g.e, x)
    base = copy.deepcopy(novo.ponte_tekla["componentes"])
    novo, y = com(novo, y, espessura=22.0)
    t = Tekla(g.e, x, surdo=("tpl1",))
    _dados, feito = enviar(novo, t)
    assert "componentes" not in feito and len(t.chamadas) == 2
    assert t.chamadas[1]["componentes"][0]["atributos"] == [{"nome": "tpl1", "tipo": "d", "valor": EM_BRANCO}]
    [aviso] = feito["avisos"]
    assert f"Ligação {y.nome}: a mudança (espessura 16 mm → 22 mm) não foi" in aviso and "voltou ao que era" in aviso
    assert novo.ponte_tekla["componentes"] == base and novo.ligacoes_metalicas[0].parametros["espessura"] == 22.0


def test_sem_atributo_conhecido_diz_o_que_mudar(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0, chanfro=0.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=22.0, chanfro=20.0)
    t = Tekla(g.e, x)
    dados, feito = enviar(novo, t)
    assert feito["componentes"] == 1 and t.ligacao().parametros["espessura"] == 22.0
    [aviso] = [a for a in dados["avisos"] if y.nome in a]
    assert "não recebe daqui" in aviso and "0 mm → 20 mm; mude no Tekla" in aviso
    r = novo.ponte_tekla["componentes"]["C0"]["parametros"]
    assert (r["espessura"], r["chanfro"]) == (22.0, 0.0)                    # o chanfro continua a ser uma mudança só daqui


def test_mudou_no_tekla_outra_medida(g):
    """A largura mudou lá e a espessura aqui: vai a espessura, a largura de lá fica e é dita."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0, largura=170.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=22.0)
    e2, x2 = com(g.e, x, largura=200.0)
    t = Tekla(e2, x2)
    dados, feito = enviar(novo, t)
    assert y.nome in dados["mudadas_no_tekla"] and feito["componentes"] == 1
    assert [t.ligacao().parametros[k] for k in ("espessura", "largura")] == [22.0, 200.0]
    atualizar(novo, t.ler())                                                # e o «Atualizar» traz a largura
    assert [novo.ligacoes_metalicas[0].parametros[k] for k in ("espessura", "largura")] == [22.0, 200.0]


@pytest.mark.parametrize("substituir", (False, True))
def test_conflito(g, substituir):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=22.0)
    e2, x2 = com(g.e, x, espessura=25.0)
    t = Tekla(e2, x2)
    dados, _feito = enviar(novo, t, substituir)
    assert t.ligacao().parametros["espessura"] == (22.0 if substituir else 25.0) and nada_dela(dados, y)
    assert (y.nome in dados["mudadas_no_tekla"]) is not substituir


def test_falha_no_tekla_nao_perde_o_envio(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=22.0)
    t = Tekla(g.e, x)

    def cai(_dados):
        raise RuntimeError("o Tekla não respondeu")
    t.componentes = cai
    _dados, feito = enviar(novo, t)
    assert "não se concluíram: o Tekla não respondeu" in feito["avisos"][0] and novo.ponte_tekla["envios"] == ["e1"]


def sem_o_componente(lido, x):
    """O componente apagado leva as chapas, os parafusos e as soldas."""
    lido = copy.deepcopy(lido)
    for k in ("pecas", "parafusos", "soldas"):
        lido[k] = [d for d in lido[k] if not d.get("componente")]
    return {**lido, "componentes": []}


@pytest.mark.parametrize("tipo, pecas", ((lgm.TOPO, ("v1", "p1")), (lgm.SIMPLES, ("v3", "v1")), (lgm.BASE, ("p1",)), (lgm.VIGA_SOLDADA, ("v1", "p1")),
                                         (lgm.ENRIJECEDORES, ("v1",))))
def test_componente_apagado_no_tekla(g, tipo, pecas):
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas))
    novo, y = importado(g.e, x)
    lido = sem_o_componente(do_tekla(g.e, x), x)
    r = planejar(novo, copy.deepcopy(lido))
    assert [q for q in r.linhas if q[0] == "Apagado no Tekla"] == [("Apagado no Tekla", f"ligação {y.nome}, com as peças dela")], r.linhas
    assert list(r.apagados.values()) == [y.id] and not [q for q in r.linhas if q[0] in ("Não veio", "Não estão no Tekla")], r.linhas
    # sem marcar, fica, e o envio não a cria de novo
    t = Tekla(g.e, x)
    t.ler = lambda: copy.deepcopy(lido)
    dados, _feito = enviar(copy.deepcopy(novo), t)
    assert dados["apagadas_no_tekla"] == [y.nome] and nada_dela(dados, y)
    assert "Foram apagados no Tekla" in " ".join(v for _k, v in resumo_envio(dados, {"criadas": 0, "atualizadas": 0}))
    # substituindo, volta ao Tekla como peças do Estructo
    dados, _feito = enviar(copy.deepcopy(novo), t, True)
    assert not dados["apagadas_no_tekla"] and not nada_dela(dados, y)
    # marcada, sai com as peças dela
    antes = copy.deepcopy(novo)
    dif = r.com_apagados([y.id])
    cmd.aplicar(novo, dif)
    assert quantas(novo) == (0, 0, 0, 0)
    novo.ponte_tekla = r.registro([y.id])
    assert "componentes" not in novo.ponte_tekla
    em_dia(novo, lido)
    cmd.aplicar(novo, dif.inversa())
    assert quantas(novo) == quantas(antes)


def test_componente_que_ficou_sem_pecas(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    novo, y = importado(g.e, x)
    lido = {**sem_o_componente(do_tekla(g.e, x), x), "componentes": ["C0"]}
    r = planejar(novo, lido)
    assert not r.apagados and any(q == "Não veio" and y.nome in v for q, v in r.linhas), r.linhas


@pytest.mark.parametrize("tipo, pecas", ((lgm.TOPO, ("v1", "p1")), (lgm.VIGA_SOLDADA, ("v1", "p1"))))
def test_componente_explodido(g, tipo, pecas):
    """As peças continuam no modelo, soltas: a ligação não foi apagada."""
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas))
    novo, _y = importado(g.e, x)
    lido = copy.deepcopy(do_tekla(g.e, x))
    for k in ("pecas", "parafusos", "soldas"):
        for d in lido[k]:
            d.pop("componente", None)
    r = planejar(novo, {**lido, "componentes": []})
    assert not r.apagados and r.diferenca.vazia, r.linhas


def test_viga_apagada_leva_a_ligacao(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    novo, y = importado(g.e, x)
    lido = sem_o_componente(do_tekla(g.e, x), x)
    lido["pecas"] = [p for p in lido["pecas"] if p["guid"].split(":")[0] != g.v1.id]
    r = planejar(novo, lido)
    assert y.id not in r.apagados.values() and y.pecas[0] in r.apagados.values()
    cmd.aplicar(novo, r.com_apagados([y.pecas[0]]))
    assert not novo.ligacoes_metalicas


def test_ligacao_enviada_e_apagada_no_tekla(g):
    """A que o Estructo mandou, sem componente: apagada a chapa lá, sai aqui a ligação inteira."""
    from estructo.tekla.simular import leitura
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = leitura({**edificio_para_tekla(g.e), "envio": "e1"})
    g.e.ponte_tekla = {"envios": ["e1"], "pecas": {p["guid"]: {"ids": [p["id"]], "envio": "e1", "marca": None} for p in lido["pecas"]}}
    dela = set(x.criadas.values())
    for k in ("pecas", "parafusos", "soldas"):
        lido[k] = [d for d in lido[k] if d["id"].split(":")[0] not in dela]
    r = planejar(g.e, lido)
    assert x.id in r.apagados.values() and not any(q == "Não veio" for q, _v in r.linhas), r.linhas


@pytest.mark.parametrize("tipo, pecas", ((lgm.TOPO, ("v1", "p1")), (lgm.BASE, ("p1",)), (lgm.VIGA_SOLDADA, ("v1", "p1"))))
def test_pilar_apagado_junto_nada_da_ligacao_vai(g, tipo, pecas):
    """O pilar e o componente dele apagados no Tekla: os chumbadores e a solda não vão soltos."""
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas))
    novo, y = importado(g.e, x)
    lido = sem_o_componente(do_tekla(g.e, x), x)
    lido["pecas"] = [p for p in lido["pecas"] if p["guid"].split(":")[0] != g.p1.id]
    t = Tekla(g.e, x)
    t.ler = lambda: copy.deepcopy(lido)
    dados, _feito = enviar(novo, t)
    assert nada_dela(dados, y) and y.nome in dados["apagadas_no_tekla"]


@pytest.mark.parametrize("tipo, pecas", ((lgm.BASE, ("p1",)), (lgm.VIGA_SOLDADA, ("v1", "p1"))))
def test_componente_sem_pecas_nada_vai(g, tipo, pecas):
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas))
    novo, y = importado(g.e, x)
    t = Tekla(g.e, x)
    t.ler = lambda: {**sem_o_componente(do_tekla(g.e, x), x), "componentes": ["C0"]}
    dados, _feito = enviar(novo, t)
    assert nada_dela(dados, y) and any(y.nome in a and "sem peça nenhuma" in a for a in dados["avisos"])


@pytest.mark.parametrize("muda", ({"gabarito": 103.0}, {"largura": 182.0}, {"borda": 36.5}))
def test_mudanca_pequena_vai_e_e_conferida(g, muda):
    """3 mm no gabarito são 1,5 mm em cada parafuso: vão, e o componente que não os recebeu não passa por igual."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, largura=180.0, gabarito=100.0, sobra_cima=70.0, borda=35.0, linhas=3, passos="90; 110")
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=22.0, **muda)
    surdo = Tekla(g.e, x, surdo=("lbd", "lwd", "rw1", "rw2", "rb1", "rb2", "lba"))
    _dados, feito = enviar(copy.deepcopy(novo), surdo)
    assert "componentes" not in feito and "voltou ao que era" in feito["avisos"][0]
    t = Tekla(g.e, x)
    _dados, feito = enviar(novo, t)
    [(chave, valor)] = muda.items()
    assert feito["componentes"] == 1 and t.ligacao().parametros[chave] == pytest.approx(valor, abs=0.05)
    em_dia(novo, t.ler())


def test_primeiro_parafuso_da_chapa_simples_inclinada():
    """Visto no Tekla em 26/12: na viga de 1 m em 3 m, com `lba` = 100 o 1º furo fica a 994,7 + 80 = 1.074,7, isto é, 100/cos abaixo do topo da viga na prumada dele."""
    from types import SimpleNamespace
    cos = 3 / 10 ** 0.5
    c = SimpleNamespace(encontro=lambda: SimpleNamespace(cos=cos, tan=1 / 3))
    topo_no_furo = 1000.0 + 50.25 / 3 + 155.0 / cos
    do_topo = (topo_no_furo - 1074.7) * cos - 35.0                       # da chapa, com a borda de 35
    a = ec._linhas_da_simples({"linhas": 3, "passos": "80", "borda": 35.0, "altura": 160.0 + 70.0 / cos, "do_topo": do_topo, "inclinada": True, "colunas": 1}, c)
    assert a["lba"] == pytest.approx(100.0, abs=0.05) and a["rb2"] == pytest.approx(35.0, abs=0.01) and a["lbd"] == "80 80"


def test_automatico_igual_ao_componente_nao_e_mudanca(g):
    """A ligação daqui com tudo automático, igualada a um componente posto no mesmo lugar."""
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1)
    lido = do_tekla(g.e, x)
    atualizar(g.e, lido)
    assert g.e.ponte_tekla["componentes"]["C0"]["ligacao"] == x.id
    t = Tekla(g.e, x)
    t.ler = lambda: copy.deepcopy(lido)
    for _vez in range(2):
        dados, _feito = enviar(g.e, t)
        assert not [a for a in dados["avisos"] if x.nome in a] and not t.chamadas and nada_dela(dados, x), dados["avisos"]


@pytest.mark.parametrize("como, fim", (("sumiu", "Nada mudou nele."), ("preso", "não voltou ao que era: confira-o no Tekla")))
def test_o_que_se_diz_da_volta(g, como, fim):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=22.0, aco="ASTM A572 Gr. 50")
    t = Tekla(g.e, x, surdo=("mat",))
    faz = t.componentes

    def componentes(dados):
        if como == "sumiu":
            return {"componentes": [{"guid": "C0", "erro": "o componente não está mais no modelo"}]}
        if t.chamadas:
            return {"componentes": [{"guid": "C0", "mudou": False, "antes": []}]}
        return faz(dados)
    t.componentes = componentes
    _dados, feito = enviar(novo, t)
    [aviso] = feito["avisos"]
    assert fim in aviso and "voltou ao que era;" not in aviso, aviso


def test_componente_que_a_ligacao_nao_refaz_diz_a_mudanca_daqui(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, espessura=16.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, espessura=22.0)
    lido = do_tekla(g.e, x)
    [grupo] = [d for d in lido["parafusos"] if d.get("componente")]
    grupo["pontos"][0][1] += 12.0
    t = Tekla(g.e, x)
    t.ler = lambda: copy.deepcopy(lido)
    dados, _feito = enviar(novo, t, True)
    assert nada_dela(dados, y) and any(y.nome in a and "espessura 16 mm → 22 mm" in a for a in dados["avisos"]), dados["avisos"]


def test_perna_automatica_diz_a_medida(g):
    """Na viga soldada, cujas soldas o componente numera de um jeito que não se conhece."""
    from estructo.aco.conjuntos_soldados import perna_minima
    [x] = fazer(g, lgm.VIGA_SOLDADA, g.v1, g.p1, perna=9.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, perna=None)
    dados, _feito = enviar(novo, Tekla(g.e, x))
    [aviso] = [a for a in dados["avisos"] if y.nome in a]
    [s] = [q for q in novo.soldas_metalicas if q.id in y.criadas.values()]
    assert f"perna do filete 9 mm → {perna_minima(novo, s.principal, s.secundarias):g} mm; mude no Tekla" in aviso


@pytest.mark.parametrize("tipo, pecas, nomes", ((lgm.TOPO, ("v1", "p1"), {"w1_size", "w1_size2", "w2_size", "w2_size2", "w3_size", "w3_size2"}),
                                                (lgm.SIMPLES, ("v3", "v1"), {"w5_size", "w5_size2"}), (lgm.BASE, ("p1",), {"w1_size", "w1_size2", "w2_size", "w2_size2"}),
                                                (lgm.ENRIJECEDORES, ("v1",), {"w1_size", "w1_size2", "w2_size", "w2_size2", "w3_size", "w3_size2"})))
def test_perna_da_solda(g, tipo, pecas, nomes):
    """TK.5e: os números de cada solda são os vistos no Tekla 2025, mudando um atributo por vez."""
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas), perna=6.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, perna=9.0)
    t = Tekla(g.e, x)
    dados, feito = enviar(novo, t)
    assert feito.get("componentes") == 1, (dados["avisos"], feito["avisos"])
    assert {a["nome"]: a["valor"] for a in t.chamadas[0]["componentes"][0]["atributos"]} == dict.fromkeys(nomes, 9.0)
    assert t.ligacao().parametros["perna"] == 9.0
    em_dia(novo, t.ler())


@pytest.mark.parametrize("numero, tipo, nomes", ((29, lgm.TOPO, (1, 2, 3)), (101, lgm.TOPO, (1,)), (103, lgm.SIMPLES, (1,)), (31, lgm.VIGA_SOLDADA, (4, 5, 6)),
                                                 (1004, lgm.BASE, (1, 2, 3)), (128, lgm.VIGA_SOLDADA, ()), (35, lgm.SIMPLES, ())))
def test_soldas_de_cada_componente(numero, tipo, nomes):
    """Os números vistos na rodada de 26/12 no Tekla 2025. O 128 é de penetração, e o 35 não fez peça nenhuma: neles a perna fica na lista."""
    do_grupo = [f for chaves, f in ec.grupos_do(tipo, numero) if chaves == ("perna",)]
    feitos = {k: v for f in do_grupo for k, v in f({"perna": 7.0, "lados": "Dois lados"}, None).items()}
    assert feitos == {f"w{n}_size{lado}": 7.0 for n in nomes for lado in ("", "2")}


@pytest.mark.parametrize("tipo, pecas, numeros", ((lgm.TOPO, ("v1", "p1"), (1, 2, 3)), (lgm.SIMPLES, ("v3", "v1"), (5,)), (lgm.BASE, ("p1",), (1, 2))))
@pytest.mark.parametrize("de, para, perna", ((ps.FILETE, ps.TOTAL, None), (ps.TOTAL, ps.FILETE, 8.0), (ps.TOTAL, ps.FILETE, None)))
def test_tipo_da_solda_vai_ao_componente(g, tipo, pecas, numeros, de, para, perna):
    """TK.5i: visto no Tekla em 27/12, `w1_type` (144) e `w5_type` (146) valem 10 no filete e 4 no bisel. O lado de baixo só vai onde há solda: não na
    chapa simples soldada de um lado nem no contorno da placa de base. A perna automática vai com a medida."""
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas), solda=de)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, solda=para, perna=perna, espessura=25.0)
    t = Tekla(g.e, x)
    dados, feito = enviar(novo, t)
    assert feito.get("componentes") == 1 and not feito["avisos"] and not [a for a in dados["avisos"] if y.nome in a], (dados["avisos"], feito["avisos"])
    foi = {a["nome"]: a["valor"] for a in t.chamadas[0]["componentes"][0]["atributos"] if a["nome"].startswith("w") and a["nome"][1].isdigit()}
    assert {k: v for k, v in foi.items() if "type" in k} == {
        f"w{n}_type{lado}": {ps.TOTAL: 4, ps.FILETE: 10}[para] for n in numeros for lado in ("", "2") if not lado or (tipo, n) != (lgm.BASE, 1) and y.parametros["lados"] != "Um lado"}
    assert ({v for k, v in foi.items() if "size" in k} == {8.0}) if perna else any("size" in k for k in foi) == (para == ps.FILETE)
    assert t.ligacao().parametros["solda"] == para and t.ligacao().parametros["espessura"] == 25.0
    em_dia(novo, t.ler())


def test_tipo_da_solda_so_no_lado_que_tem_solda():
    """Visto no Tekla em 27/12: o 1042 nasce com `w1_type2` = 0 e a solda do contorno sem nada embaixo; mandar o tipo ali criaria a do outro lado."""
    def vai(tipo, numero, lados):
        [f] = [f for chaves, f in ec.grupos_do(tipo, numero) if chaves == ("solda",)]
        return f({"solda": ps.FILETE, "lados": lados}, None)
    assert vai(lgm.BASE, 1042, "Todo o contorno") == {"w1_type": 10, "w2_type": 10, "w2_type2": 10}
    assert vai(lgm.SIMPLES, 146, "Um lado") == {"w5_type": 10}
    assert vai(lgm.SIMPLES, 146, "Dois lados") == {"w5_type": 10, "w5_type2": 10}


@pytest.mark.parametrize("embaixo, porque", (("WELD_TYPE_FILLET", "o outro lado de uma solda dele não mudou de tipo"), ("WELD_TYPE_NONE", "uma solda dele mudou de lados")))
def test_lado_de_baixo_da_solda_e_conferido(g, embaixo, porque):
    """A ligação daqui só guarda o tipo do lado de cima: o de baixo que ficou outro também desfaz a mudança."""
    class OutroEmbaixo(Tekla):
        def ler(self):
            lido, mudou = super().ler(), self.chamadas and self.ligacao().parametros["solda"] == ps.TOTAL
            for s in lido["soldas"]:
                s["tipo_embaixo"] = embaixo if mudou else s["tipo"]
            return lido
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, perna=6.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, solda=ps.TOTAL)
    _dados, feito = enviar(novo, OutroEmbaixo(g.e, x))
    assert "componentes" not in feito and porque in feito["avisos"][0] and "voltou ao que era" in feito["avisos"][0]


def test_tipo_da_solda_que_o_componente_ignora_volta(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, perna=6.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, solda=ps.TOTAL)
    _dados, feito = enviar(novo, Tekla(g.e, x, surdo=("w2_type",)))
    assert "componentes" not in feito and "voltou ao que era" in feito["avisos"][0]


def test_tipo_da_solda_sem_numero_conhecido_fica_na_lista(g):
    """A viga soldada do Tekla de mentira é o 128, cujas soldas não se conhecem."""
    [x] = fazer(g, lgm.VIGA_SOLDADA, g.v1, g.p1, solda=ps.TOTAL)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, solda=ps.FILETE, perna=8.0)
    t = Tekla(g.e, x)
    dados, _feito = enviar(novo, t)
    [aviso] = [a for a in dados["avisos"] if y.nome in a]
    assert "tipo de solda Penetração total → Filete" in aviso and "8 mm" in aviso and "mude no Tekla" in aviso and not t.chamadas


@pytest.mark.parametrize("sentido", (1, -1))
def test_segunda_coluna_na_chapa_inclinada(g, sentido):
    [x] = fazer(g, lgm.SIMPLES, _inclinada(g, sentido), g.p2, dentro=True, inclinada=True, linhas=2, passos="80", borda=40.0, borda_h=35.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, colunas=2, passo_colunas=70.0, largura=None, altura=None, do_topo=None)
    t = Tekla(g.e, x)
    dados, feito = enviar(novo, t)
    assert feito.get("componentes") == 1 and not feito["avisos"], (dados["avisos"], feito["avisos"])
    assert t.ligacao().parametros["altura"] == pytest.approx(80.0 + 70.0 / 3 + 80.0 / COS_DA_INCLINADA, abs=0.02)
    em_dia(novo, t.ler())


@pytest.mark.parametrize("sentido", (1, -1))
def test_chapa_inclinada_mudada_aqui_muda_o_componente(g, sentido):
    [x] = fazer(g, lgm.SIMPLES, _inclinada(g, sentido), g.p2, dentro=True, inclinada=True, linhas=2, passos="80", colunas=2, passo_colunas=70.0, borda=40.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, linhas=3, passos="70", borda=35.0, do_topo=45.0, altura=None)
    t = Tekla(g.e, x)
    dados, feito = enviar(novo, t)
    assert feito.get("componentes") == 1 and not feito["avisos"], (dados["avisos"], feito["avisos"])
    p = t.ligacao().parametros
    assert (p["linhas"], p["borda"]) == (3, 35.0) and p["do_topo"] == pytest.approx(45.0, abs=0.02) and p["altura"] == pytest.approx(140.0 + 70.0 / 3 + 70.0 / COS_DA_INCLINADA, abs=0.02)
    em_dia(novo, t.ler())


@pytest.mark.parametrize("aqui, la, diz, solda", (
    ({"perna": 8.0}, {"solda": ps.TOTAL}, "Conflito", ps.FILETE),          # a perna mudada aqui não se perde calada
    ({"solda": ps.TOTAL}, {"perna": 9.0}, "Não veio", ps.TOTAL),                  # a de lá não conta aqui
    ({}, {"solda": ps.TOTAL}, "Muda", ps.TOTAL)))
def test_tipo_da_solda_e_perna_mudados_dos_dois_lados(g, aqui, la, diz, solda):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, perna=6.0)
    novo, y = importado(g.e, x)
    novo, _y = com(novo, y, **aqui)
    de_la, z = com(g.e, x, **la)
    r = atualizar(novo, do_tekla(de_la, z))
    dela = [q for q in r.linhas if y.nome in str(q)]
    assert [q[0] for q in dela] == [diz], r.linhas
    assert novo.ligacoes_metalicas[0].parametros["solda"] == solda


def test_perna_que_o_componente_ignora_volta(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, perna=6.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, perna=9.0)
    _dados, feito = enviar(novo, Tekla(g.e, x, surdo=("w2_size2",)))
    assert "componentes" not in feito and "a solda dele não mudou como aqui" in feito["avisos"][0] and "voltou ao que era" in feito["avisos"][0]


def test_perna_menor_que_so_uma_solda_recebe_volta(g):
    """A perna que se lê é a menor das soldas: a que ficou maior também conta."""
    class ComUmaParada(Tekla):
        def ler(self):
            lido = super().ler()
            if self.chamadas and self.ligacao().parametros["perna"] == 6.0:
                s = next(q for q in lido["soldas"] if q.get("componente"))
                lido["soldas"].append({**copy.deepcopy(s), "guid": "PARADA", "perna": 9.0})
            return lido
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, perna=9.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, perna=6.0)
    _dados, feito = enviar(novo, ComUmaParada(g.e, x))
    assert "componentes" not in feito and "a solda dele não mudou como aqui" in feito["avisos"][0]


def test_perna_automatica_sem_a_solda_fica_como_esta_la(g):
    [x] = fazer(g, lgm.TOPO, g.v1, g.p1, perna=6.0)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, perna=None)
    cmd.aplicar(novo, cmd.apagar(novo, [q.id for q in novo.soldas_metalicas if q.id in y.criadas.values()]))
    t = Tekla(g.e, x)
    enviar(novo, t)
    assert not t.chamadas


@pytest.mark.parametrize("tipo, pecas", ((lgm.TOPO, ("v1", "p1")), (lgm.SIMPLES, ("v3", "v1"))))
def test_filete_sem_a_solda_aqui_fica_na_lista(g, tipo, pecas):
    """Apagada aqui, a solda não tem medida para dar ao filete que nasceria lá; o envio segue com o resto."""
    [x] = fazer(g, tipo, *(getattr(g, p) for p in pecas), solda=ps.TOTAL)
    novo, y = importado(g.e, x)
    novo, y = com(novo, y, solda=ps.FILETE, perna=None, espessura=25.0)
    cmd.aplicar(novo, cmd.apagar(novo, [q.id for q in novo.soldas_metalicas if q.id in y.criadas.values()]))
    t = Tekla(g.e, x)
    dados, feito = enviar(novo, t)
    [aviso] = [a for a in dados["avisos"] if y.nome in a]
    assert "tipo de solda Penetração total → Filete" in aviso and "mude no Tekla" in aviso
    foi = {a["nome"] for a in t.chamadas[0]["componentes"][0]["atributos"]}
    assert feito.get("componentes") == 1 and "tpl1" in foi and not any(n.startswith("w") and n[1].isdigit() for n in foi)
