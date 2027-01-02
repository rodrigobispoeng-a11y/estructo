"""PRE.17b (02/01/2027, D-4544): as plantas de montagem dos painéis π e das vigotas separadas por etapa.

Oráculo: contagem à mão. A região A chega aos pisos 2 e 4 nas etapas 1 e 2; a B vai uma etapa atrás, aos pisos 0 e 2, e o resto dela fica para
depois da tabela.
"""
from types import SimpleNamespace

import pytest

from estructo.aplicacoes import montagem_pecas_desenho as mpd
from estructo.lajes import processamento as lpr
from estructo.modelo import alveolares as al
from estructo.modelo import comandos as cm
from estructo.modelo import etapas_montagem as em
from estructo.modelo import montagem_pecas as mp
from estructo.modelo.elementos import CargaAplicada, Laje, Viga


def _etapas(e, da_b=()):
    """As duas regiões e as etapas; `da_b`: os nomes do que é da região B."""
    e.pre_moldado.regioes = [em.RegiaoMontagem(n, n) for n in "AB"]
    e.pre_moldado.etapas = [em.EtapaMontagem(f"Etapa {k + 1}", f"e{k}", montada={"A": a, "B": b}, solidarizada={"A": 0, "B": 0})
                            for k, (a, b) in enumerate(((2, 0), (4, 2)))]
    for x, _t, _pav in em.elementos(e):
        x.regiao = "B" if x.nome in da_b else "A"


DA_B = ("L2", "V5", "P3", "P6")


@pytest.fixture(scope="module")
def _vigotas():
    from tests.test_laje_trelicada_pre_moldada_pre8e import montar
    p, e = montar()
    piso = e.pavimentos[1]
    piso.repeticoes = 4
    res = lpr.processar_pavimento(p, e, piso.id)
    return p, e, piso, list(res.lajes.values())


@pytest.fixture
def vigotas(_vigotas):
    _p, e, _piso, _lajes = _vigotas
    _etapas(e, DA_B)
    return _vigotas


def _das_vigotas(vigotas, escala=50):
    from estructo.aplicacoes import vigota_montagem_desenho as vmd
    _p, e, piso, lajes = vigotas
    return vmd.documentos(e, piso, lajes, escala)


def paineis():
    """Duas lajes π de 10 × 8 m lado a lado em quatro repetições, sobre V1 e V2; a L2 é da região B."""
    from tests.test_laje_pi_edificio_pre23 import secao
    from tests.test_peca_pre_moldada_pre4 import portico
    p, e = portico(xs=(0.0, 10.0, 20.0), repeticoes=4)
    pav = e.pavimentos[1]
    pav.vigas = [Viga(n, pontos=q, b=0.40, h=0.90) for n, q in
                 (("V1", [(0, 0), (10, 0)]), ("V2", [(0, 8), (10, 8)]), ("V3", [(10, 0), (20, 0)]), ("V4", [(10, 8), (20, 8)]), ("V5", [(0, 0), (0, 8)]),
                  ("V6", [(10, 0), (10, 8)]), ("V7", [(20, 0), (20, 8)]))]
    pav.lajes = [Laje(f"L{k + 1}", contorno=[(x, 0), (x + 10, 0), (x + 10, 8), (x, 8)], espessura=0.12,
                      cargas=[CargaAplicada("Permanente", 1.5), CargaAplicada("Variável", 3.0)]) for k, x in enumerate((0, 10))]
    cm.Historico(p).executar(al.distribuir_nas_lajes(e, [x.id for x in pav.lajes], secao(), 0.05, 90.0, al.CriteriosPaineis()))
    _etapas(e, ("L2", "V3", "V4", "V7", "P3"))
    return p, e, pav


def _dos_paineis(e):
    from estructo.aplicacoes import painel_pi_montagem_desenho as ppm
    return ppm.documentos(e)


def _textos(doc) -> list[str]:
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


ESPERADAS = [", Etapa 1 (repetições 1 e 2)", ", Etapa 2 (repetições 1 e 2)", ", Etapa 2 (repetições 3 e 4)", ", Depois da Etapa 2 (repetições 3 e 4)"]


def test_quais_lajes_sobem_em_cada_planta(vigotas):
    _p, e, piso, _lajes = vigotas
    ids = {x.nome: x.id for x, _t, _pav in em.elementos(e)}
    l1, l2 = ids["L1"], ids["L2"]
    lista = mp.das_lajes(e, piso, [l1, l2], mp.Etapas(e))
    assert [(x.etapa, x.repeticoes, x.sobem, x.de_pe) for x in lista] == [
        (0, (1, 2), {l1}, set()), (1, (1, 2), {l2}, {l1}), (1, (3, 4), {l1}, set()), (2, (3, 4), {l2}, {l1})]
    # o pilar sobe inteiro na Etapa 2; a viga e a laje da B, piso a piso
    assert [x.fora for x in lista] == [{ids[n] for n in DA_B}, set(), {l2, ids["V5"]}, set()]


def test_moldado_no_local_aparece_em_todas(vigotas):
    _p, e, piso, _lajes = vigotas
    v5 = next(v for v in piso.vigas if v.nome == "V5")
    v5.moldada_no_local = True
    try:
        assert not any(v5.id in x.fora for x in mp.das_lajes(e, piso, [x.id for x in piso.lajes], mp.Etapas(e)))
    finally:
        v5.moldada_no_local = False


def test_plantas_das_vigotas(vigotas):
    docs, lajes = _das_vigotas(vigotas), {lp.nome: lp for lp in vigotas[3]}
    assert [d.nome for d in docs] == [f"Piso 1 - Montagem e escoramento das vigotas{x}" for x in ESPERADAS]
    assert [d.aplicacao["lajes"] for d in docs] == [[lajes[n].laje_id] for n in ("L1", "L2", "L1", "L2")]
    primeira, segunda = docs[:2]
    assert "L2" not in _textos(primeira) and "V5" not in " ".join(_textos(primeira))
    # a L1 já montada sai só no contorno: tantas vigotas quantas ela tem, sem nome nem escora
    ja = [o for o in segunda.objetos if o.nivel == mpd.N_JA and o.primitiva.tipo == "Polilinha"]
    assert len(ja) == sum(t.quantidade for t in lajes["L1"].trelicada.tipos) and "L1" not in _textos(segunda)
    assert not [o for o in primeira.objetos if o.nivel == mpd.N_JA]
    assert any("vale para 2" in t for t in _textos(primeira))


def test_plantas_dos_paineis():
    from estructo.aplicacoes import painel_pi_montagem_desenho as ppm
    from estructo.lajes import paineis_pi as lpi
    _p, e, pav = paineis()
    docs = _dos_paineis(e)
    assert [d.nome for d in docs] == [f"{pav.nome} - Montagem dos painéis duplo T{x}" for x in ESPERADAS]
    do_pi = [x.posicao for x in lpi.pecas(e)]
    marcas = {x.nome for x in do_pi}
    # cada painel da obra com o nome numa planta, e numa só
    escritos = sum(len(d.aplicacao["repeticoes"]) * sum(o.nivel == ppm.N_MARCA and o.anotacao.texto in marcas for o in d.objetos) for d in docs)
    assert escritos == sum(x.quantidade for x in do_pi)
    ja = [o for o in docs[1].objetos if o.nivel == mpd.N_JA and o.primitiva.tipo == "Polilinha"]
    assert len(ja) == len(pav.lajes[0].nervura.paineis)


def test_titulo_e_tabela_no_mesmo_lugar_e_mesma_escala(vigotas):
    for docs in (_das_vigotas(vigotas), _dos_paineis(paineis()[1])):
        titulos = {tuple(round(c, 6) for c in o.anotacao.pontos[0]) for d in docs for o in d.objetos
                   if o.anotacao is not None and o.anotacao.texto.startswith("(ESCALA")}
        assert len(titulos) == 1 and len({d.escala for d in docs}) == 1


def test_sem_etapas_fica_a_planta_de_antes(vigotas):
    _p, e, piso, _lajes = vigotas
    e.pre_moldado.etapas = []
    docs = _das_vigotas(vigotas)
    assert [d.nome for d in docs] == ["Piso 1 - Montagem e escoramento das vigotas"] and "etapa" not in docs[0].aplicacao
    _p, e, pav = paineis()
    e.pre_moldado.etapas = []
    docs = _dos_paineis(e)
    assert [d.nome for d in docs] == [f"{pav.nome} - Montagem dos painéis duplo T"] and "etapa" not in docs[0].aplicacao
    assert any("a planta se repete em 4" in t for t in _textos(docs[0]))


def test_trocar_as_etapas_troca_as_plantas_das_vigotas(vigotas):
    """A planta do pavimento inteiro sai do projeto quando as das etapas entram; a verificada à mão fica."""
    from estructo.aplicacoes import detalhar as dt
    from estructo.desenho import verificacao as vf
    p, e, _piso, _lajes = vigotas
    guardadas, e.pre_moldado.etapas = e.pre_moldado.etapas, []
    velha = _das_vigotas(vigotas)
    e.pre_moldado.etapas = guardadas
    e.documentos[:] = velha
    try:
        for estado, sai in ((vf.GERADA, True), (vf.VERIFICADA, False)):
            velha[0].verificacao = estado
            r = dt.detalhar(p, e, ("lajes",), docs=_das_vigotas(vigotas), avisos=[])
            assert len(r.diferenca.criados) == 4 and [x.id for x in r.diferenca.apagados] == ([velha[0].id] if sai else [])
            assert [x.depois.desatualizado for x in r.diferenca.alterados] == ([] if sai else [True]) and bool(r.avisos) is not sai
        velha[0].verificacao = vf.GERADA                 # o cálculo da L2 falhou: a planta com ela não sai
        so_l1 = [d for d in _das_vigotas(vigotas) if d.aplicacao["lajes"] == [_piso.lajes[0].id]]
        assert not dt.detalhar(p, e, ("lajes",), docs=so_l1, avisos=[]).diferenca.apagados
    finally:
        e.documentos[:] = []


def test_laje_mudada_desatualiza_so_as_plantas_dela(vigotas):
    from estructo.modelo import invalidacao as iv
    _p, _e, piso, _lajes = vigotas
    # a L1 sobe em duas plantas e aparece já montada nas outras duas; a L2 não aparece nas da L1
    for laje, quais in zip(piso.lajes, ([True] * 4, [False, True, False, True]), strict=True):
        muda = SimpleNamespace(id=laje.id, tipo="Laje", pavimento_id=piso.id)
        assert [iv._detalha(d, muda, laje.nome) for d in _das_vigotas(vigotas)] == quais


def test_viga_sai_inteira_onde_a_outra_ainda_nao_chegou(vigotas):
    """V4 em x = 4, de y = 0 a 5, entre pilares de 40 cm. Com a V1 e a V2 de 60 cm encostadas, a face dela tem 5 − 2 × 0,30 = 4,40 m; sem as duas, 4,60."""
    from estructo.aplicacoes import laje_desenho as ld
    _p, e, piso, _lajes = vigotas
    as_duas = [v for v in piso.vigas if v.nome in ("V1", "V2")]

    def face_da_v4(fora) -> float:
        objetos: list = []
        ld._forma(objetos, e, piso.id, 0.05, False, [], fora)
        linhas = [o.primitiva.pontos for o in objetos if o.primitiva is not None and o.primitiva.tipo == "Linha"]
        return sum(abs(a[1] - b[1]) for a, b in linhas if abs(a[0] - 4.10) < 1e-6 and abs(b[0] - 4.10) < 1e-6)
    for v in as_duas:
        v.b = 0.60
    try:
        assert face_da_v4(frozenset()) == pytest.approx(4.40) and face_da_v4(frozenset(v.id for v in as_duas)) == pytest.approx(4.60)
    finally:
        for v in as_duas:
            v.b = 0.20


@pytest.mark.parametrize("vez, esperadas", [(3, {"Etapa 1": [[1, 2]], "Etapa 2": [[1, 2], [3, 4]], "Depois da Etapa 2": [[4]]}),
                                            (1, {"Etapa 1": [[1, 2]], "Etapa 2": [[2], [3, 4]], "Depois da Etapa 2": [[3, 4]]})])
def test_laje_sem_paineis_numa_repeticao(vez, esperadas):
    """A L2 maciça numa repetição só: a planta dela vale só para as outras."""
    from estructo.modelo import pavimento_tipo as pt
    _p, e, pav = paineis()
    pav.lajes[1].excecoes = {pt.chave(pav.id, vez): {"tipo": "Maciça", "nervura": None}}
    achadas: dict[str, list] = {}
    for d in _dos_paineis(e):
        achadas.setdefault(d.aplicacao["etapa"], []).append(d.aplicacao["repeticoes"])
    assert {k: sorted(v) for k, v in achadas.items()} == esperadas


def test_trocar_as_etapas_troca_as_plantas_dos_paineis():
    from estructo.aplicacoes import detalhar as dt
    p, e, _pav = paineis()
    guardadas, e.pre_moldado.etapas = e.pre_moldado.etapas, []
    velha = _dos_paineis(e)
    e.pre_moldado.etapas = guardadas
    e.documentos[:] = velha
    r = dt.detalhar(p, e, ("pecas",), docs=_dos_paineis(e), avisos=[])
    assert len(r.diferenca.criados) == 4 and [x.id for x in r.diferenca.apagados] == [velha[0].id]


def test_laje_de_outro_tipo_que_ainda_nao_subiu(vigotas):
    """Piso misto: a planta só da L1 não mostra a L2, que também é de peças e sobe depois."""
    _p, e, piso, _lajes = vigotas
    l1, l2 = (x.id for x in piso.lajes)
    assert [(x.etapa, l2 in x.fora) for x in mp.das_lajes(e, piso, [l1], mp.Etapas(e))] == [(0, True), (1, True)]
