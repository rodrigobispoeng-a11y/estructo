"""AS.11m: a troca e a lista de perfis com os 2,5 kN do patamar da escada (D-4449).

Oráculo: a estática da travessa biapoiada, com P·ℓ/4 no lugar de 1,5·q·ℓ²/8, e a verificação do edifício inteiro com o perfil novo posto no modelo."""
import numpy as np
import pytest

from estructo.aco import lista_de_perfis as lp
from estructo.aco import troca_perfis as tp
from estructo.aco import verificacao_edificio as ve
from estructo.modelo import barras_de_aco as ba
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from tests.test_concentrada_no_patamar_as11l import P, _momento_no_meio
from tests.test_escada_com_giro_as11 import _escada, _mezanino, _verificar
from tests.test_escada_dois_patamares_as11e import _tres

def _caso():
    p, e = _mezanino()
    c = _escada(e)
    return p, e, c, lp.verificador(p, e)


def _travessas(c) -> set[str]:
    return {i for k, i in c.barras.items() if k.startswith("T")}


def _trocado(perfil: str):
    """O edifício com as travessas em `perfil`."""
    p, e = _mezanino()
    c = _escada(e)
    trocas = [{"id": b.id, "perfil": perfil} for b in e.barras_metalicas if b.id in _travessas(c) and b.perfil != perfil]
    if trocas:
        cm.aplicar(e, ba.trocar_perfis(e, trocas))
    return p, e, c


def _linhas(p, e) -> dict:
    return {x.nome: x for x in _verificar(p, e).perfis}


def _com_o_perfil(perfil: str) -> dict:
    """As linhas da verificação com as travessas em `perfil` no modelo, com o pórtico refeito."""
    p, e, _c = _trocado(perfil)
    return _linhas(p, e)


@pytest.mark.parametrize("perfil", ["", "U 68 × 30 × 2,00", "U 100 × 50 × 3,00"])
def test_o_momento_da_travessa_com_outro_perfil(perfil):
    """No meio, M = M das pontas + o da biapoiada, que com a força muda de P·ℓ/4 − 1,5·q·ℓ²/8, com qualquer perfil."""
    _p, e, c, v = _caso()
    barra = next(b for b in e.barras_metalicas if b.id == c.barras["T2"])
    (k,), n = v.da_peca(barra.id), v._nomes.index("ELU1")                     # noqa: SLF001
    vao = v.pecas[k].L
    biapoiada = abs(_momento_no_meio(v, k, n)) + P * vao / 4 - 1.5 * barra.carga_variavel * vao ** 2 / 8
    casos = [x._esforcos(k)[n, :, 4] for x in v.patamares[c.id, ""]._casos]                 # noqa: SLF001
    m = max(casos, key=lambda x: np.abs(x).max())
    pontas = (m[0] + m[-1]) / 2 * np.sign(m[np.abs(m).argmax()])                # negativas: aliviam o meio
    assert pontas < 0.0
    q = next(q for q in v.com_concentrada(k, perfil).verificacoes if q.nome == ve.MX)
    assert q.combinacao == "ELU1 com 2,5 kN no patamar" and q.solicitante == pytest.approx(biapoiada + pontas, rel=0.01)


def _na_lista(p, e, c, perfil: str = "") -> float:
    """A resistência de `perfil`, ou do perfil de agora, na lista da pior travessa."""
    v, saida = lp.verificador(p, e), []
    for i in _travessas(c):
        grupo, = lp.grupos_da_peca(e, i)
        saida += [x.resistencia for x in lp.listar(v, grupo) if x.perfil == (perfil or grupo.atual)]
    return max(saida)


@pytest.mark.parametrize("perfil", ["U 75 × 40 × 3,00", "U 50 × 25 × 2,00", "U 100 × 50 × 3,00"])
def test_a_lista_da_o_que_a_verificacao_da(perfil):
    """O perfil de agora aparece na lista com o que a linha das travessas mostra na verificação do edifício."""
    p, e, c = _trocado(perfil)
    assert _na_lista(p, e, c) == pytest.approx(_linhas(p, e)["EL1-travessas"].aproveitamento)


def test_a_lista_antes_da_troca():
    """Num perfil de rigidez perto da de agora, os esforços quase não mudam: a lista já dá o que se vê depois de trocar e processar."""
    p, e, c, v = _caso()
    grupo, = lp.grupos_da_peca(e, c.barras["T2"])
    assert _na_lista(p, e, c, "U 75 × 40 × 2,65") == pytest.approx(_com_o_perfil("U 75 × 40 × 2,65")["EL1-travessas"].aproveitamento, rel=0.05)
    governa = next(x.governa for x in lp.listar(v, grupo) if x.perfil == grupo.atual)
    assert governa.endswith(" com 2,5 kN no patamar")


def test_a_troca_propoe_travessa_que_atende():
    p, e, c, v = _caso()
    ids = _travessas(c)
    r = tp.otimizar(p, e, ids=ids)
    g, = r.grupos
    antes = _verificar(p, e)
    assert g.antes == pytest.approx(next(x for x in antes.perfis if x.nome == "EL1-travessas").aproveitamento)
    depois = _com_o_perfil(g.novo)
    assert g.muda and not r.impedimento and depois["EL1-travessas"].ok
    assert g.depois == pytest.approx(max(depois[n].aproveitamento for n in ("EL1-travessas", "EL1-T1", "EL1-T2", "EL1-T3")), rel=1e-6)
    # sem a força, a escolha era outra, mais leve, e a linha das travessas reprovava
    ks = [k for i in ids for k in v.da_peca(i)]
    leve = next(x for x in tp._candidatos(g.atual, None) if all(tp._passa(v.peca(k, x.nome), 1.0) for k in ks))          # noqa: SLF001
    assert leve.massa < tp.pf.perfil(g.novo).massa
    reprovada = _com_o_perfil(leve.nome)
    assert not reprovada["EL1-travessas"].ok and all(reprovada[f"EL1-T{n}"].ok for n in (1, 2, 3))


def test_nas_pecas_fora_do_patamar_nada_muda():
    _p, e, c, v = _caso()
    for ident in (c.barras["1.LE1"], e.pavimentos[1].vigas[0].id):
        for k in v.da_peca(ident):
            assert v.com_concentrada(k) == v.peca(k)
    assert "patamares" not in v.__dict__                       # nem se resolve o pórtico com a força


@pytest.mark.parametrize("forma", [cj.EM_U, cj.EM_L])
def test_vigas_e_pilaretes(forma):
    """O pior das barras com a força é o da linha delas na verificação do edifício."""
    p, e = _mezanino()
    c = _escada(e, forma)
    v, linhas = lp.verificador(p, e), _linhas(p, e)
    for nome, chaves in (("vigas", ("V1", "V2", "VE", "VD")), ("pilaretes", ("P1", "P2", "P3", "P4"))):
        rs = [v.com_concentrada(k) for x in chaves for k in v.da_peca(c.barras[x])]
        pior = max(q.aproveitamento for r in rs for q in r.verificacoes if not q.nome.startswith(("Flecha", "Esbeltez")))
        assert pior == pytest.approx(linhas[f"EL1-{nome}"].aproveitamento)


def test_para_no_primeiro_lugar_que_passa_do_limite():
    """Com o limite, a resposta é a mesma e a conta para antes."""
    _p, _e, c, v = _caso()
    k, = v.da_peca(c.barras["T2"])
    fraco = "U 50 × 25 × 2,00"
    assert not tp._passa(v.com_concentrada(k, fraco, 1.0), 1.0) and not tp._passa(v.com_concentrada(k, fraco), 1.0)      # noqa: SLF001
    contas, conta = [], ve.Verificador.peca
    try:
        ve.Verificador.peca = lambda *a, **b: contas.append(1) or conta(*a, **b)
        v.com_concentrada(k, fraco)
        todas = len(contas)
        v.com_concentrada(k, fraco, 1.0)
    finally:
        ve.Verificador.peca = conta
    assert len(contas) - todas < todas


def test_nos_dois_patamares():
    p, e = _mezanino(4.5)
    c = _tres(e)
    v = lp.verificador(p, e)
    assert set(v.patamares) == {(c.id, ""), (c.id, "b.")}
    for chave in ("T1", "b.T1"):
        k, = v.da_peca(c.barras[chave])
        assert v.com_concentrada(k).aproveitamento > v.peca(k).aproveitamento
