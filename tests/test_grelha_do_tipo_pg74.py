"""PG.74: a grelha do pavimento-tipo reaproveitada entre andares iguais (`analitico.grelha_repetida`).

Oráculo: a grelha gerada, carregada e resolvida para o próprio andar (`gerar` + `carregar_grelha` + `resolver_snapshot`,
o caminho de antes). A cópia tem de ser a mesma grelha, elemento por elemento, e dar os mesmos números; e o andar que
difere em qualquer coisa que entre na grelha tem de ficar com a dele."""
import copy
import pickle
from collections import Counter
from concurrent.futures import Future
from dataclasses import replace

import pytest

from estructo.analitico import cargas, grelha
from estructo.analitico import grelha_repetida as gr
from estructo.analitico.contrato import arred
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import pavimento_tipo as pt


@pytest.fixture(scope="module")
def exemplo():
    from tools.exemplo_3d import projeto_exemplo
    return projeto_exemplo()


def _tipo(projeto):
    return next(p for p in projeto.edificios[0].pavimentos if p.repeticoes > 1)


def _do_andar(projeto, pav_id, k):
    ed = projeto.edificios[0]
    return cargas.carregar_grelha(projeto, ed, grelha.gerar(projeto, ed, pav_id, k), pav_id, k)


def _valor(v):
    """O conteúdo com os números nas casas do contrato (deslocados do meio da última casa: valor redondo como 0,5347265625
    cairia de um lado ou do outro por 1e-14)."""
    if isinstance(v, float):
        return arred(v + 1.7e-10)
    if isinstance(v, (tuple, list)):
        return tuple(_valor(x) for x in v)
    if hasattr(v, "__dataclass_fields__"):
        return tuple((c, _valor(getattr(v, c))) for c in v.__dataclass_fields__)
    return v


def _canonica(s):
    """A grelha sem os ids sorteados: cada nó pelo lugar, a ocorrência, as origens e o apoio; cada barra pelas pontas e
    pelo que ela é; cada carga pela barra. Contagens, para os elementos repetidos."""
    def fora(x, *campos):
        return tuple((c, _valor(getattr(x, c))) for c in x.__dataclass_fields__ if c not in ("id", *campos))
    apoio = {v.no: fora(v, "no") for v in s.vinculos}
    nos = {n.id: (*fora(n), apoio.get(n.id)) for n in s.nos}
    barras = {b.id: (nos[b.no_i], nos[b.no_j], *fora(b, "no_i", "no_j")) for b in s.barras}
    saida = {"nos": Counter(nos.values()), "barras": Counter(barras.values()), "erros": s.diagnosticos,
             "parametros": s.parametros, "casos": s.casos, "secoes": s.secoes, "materiais": s.materiais,
             "conjuntos": s.conjuntos_rigidez, "outros": (s.offsets, s.cascas, s.diafragmas, s.cargas_de_superficie),
             "origem": (s.hash_origem, s.revisao_origem, s.estrategia, s.gerador)}
    for nome in ("cargas", "cargas_concentradas", "engastamentos", "deformacoes_impostas"):
        saida[nome] = Counter((hash(barras[c.barra_id]), fora(c, "barra_id")) for c in getattr(s, nome))
    saida["nodais"] = Counter((nos[c.no], fora(c, "no")) for c in s.cargas_nodais)
    return saida


def _numeros(s, r):
    """Deslocamentos por nó e esforços por barra, na ordem da geometria."""
    xyz = {n.id: (n.x, n.y) for n in s.nos}
    desl = sorted((xyz[i], *map(float, d)) for i, d in r.deslocamentos.items())
    esf = sorted((xyz[b.no_i], xyz[b.no_j], b.tipo, *map(float, r.esforcos[b.id])) for b in s.barras
                 if b.id in r.esforcos)
    return [x[1:] for x in desl], [x[3:] for x in esf]


def _iguais(a, b):
    for ga, gb in zip(a, b):
        assert len(ga) == len(gb) and ga
        maior = max(abs(v) for x in gb for v in x)
        assert max(abs(u - v) for x, y in zip(ga, gb) for u, v in zip(x, y)) <= 1e-9 * maior


def test_copia_e_a_grelha_do_proprio_andar(exemplo):
    """A geometria, as rigidezes, os apoios, as cargas (com a escada do andar de baixo), os avisos e os números."""
    ed, tipo = exemplo.edificios[0], _tipo(exemplo)
    assert tipo.escadas and tipo.repeticoes >= 4
    with grelha.mesas_guardadas():
        k = tipo.repeticoes - 1
        de = gr.representante(exemplo, ed, tipo.id, k)
        assert de < k
        copia, propria = grelha.carregada(exemplo, ed, tipo.id, k), _do_andar(exemplo, tipo.id, k)
        a, b = _canonica(copia), _canonica(propria)
        for parte in b:
            assert a[parte] == b[parte], parte
        assert {n.ocorrencia for n in copia.nos} == {k}
        assert copia.hash != grelha.carregada(exemplo, ed, tipo.id, de).hash
        for c in propria.casos:
            r = grelha.resolvido(copia, c.id)
            assert r.hash_snapshot == copia.hash
            _iguais(_numeros(copia, r), _numeros(propria, ss.resolver_snapshot(propria, c.id)))


def test_so_uma_grelha_por_andares_iguais(exemplo, monkeypatch):
    """Os andares iguais não geram nem resolvem nada; com `ESTRUCTO_GRELHA_POR_ANDAR=1`, cada um a sua."""
    ed, tipo = exemplo.edificios[0], _tipo(exemplo)
    geradas = []
    original = grelha.gerar
    monkeypatch.setattr(grelha, "gerar", lambda p, e, pid, k=1, n=0: geradas.append(k) or original(p, e, pid, k, n))
    with grelha.mesas_guardadas():
        de = {k: gr.representante(exemplo, ed, tipo.id, k) for k in range(1, tipo.repeticoes + 1)}
        for k in de:
            grelha.carregada(exemplo, ed, tipo.id, k)
    assert geradas == sorted(set(de.values())) and len(geradas) <= tipo.repeticoes // 2
    monkeypatch.setenv("ESTRUCTO_GRELHA_POR_ANDAR", "1")
    assert gr.representante(exemplo, ed, tipo.id, tipo.repeticoes - 1) == tipo.repeticoes - 1


# --- o que muda num andar só ------------------------------------------------------------------------------------------
def _excecao(elemento, tipo, k, **campos):
    elemento.excecoes = {**(elemento.excecoes or {}), pt.chave(tipo.id, k): campos}


def _laje_mais_espessa(ed, tipo):
    _excecao(tipo.lajes[1], tipo, 4, espessura=tipo.lajes[1].espessura + 0.02)


def _laje_mais_carregada(ed, tipo):
    laje = tipo.lajes[1]
    _excecao(laje, tipo, 4, cargas=[replace(c, valor=c.valor + 0.5) for c in laje.cargas])


def _viga_mais_alta(ed, tipo):
    _excecao(tipo.vigas[1], tipo, 4, h=tipo.vigas[1].h + 0.1)


def _viga_mais_carregada(ed, tipo):
    from estructo.modelo.elementos import CargaAplicada
    _excecao(tipo.vigas[1], tipo, 4, cargas=[CargaAplicada("Permanente", 5.0)])


def _pilar_mais_largo(ed, tipo):
    """O lance que chega ao andar 4: muda as molas do 4 e as do 3, de onde ele sai."""
    _excecao(ed.pilares[0], tipo, 4, h=0.6)


def _pilar_com_mola(ed, tipo):
    _excecao(ed.pilares[0], tipo, 4, vinculo="Elástico contínuo", mola_rotacao=500.0, mola_translacao=80000.0)


def _escada_mais_carregada(ed, tipo):
    """A escada do andar 4 apoia no 4 e no andar vizinho."""
    from estructo.modelo.elementos import CargaAplicada
    _excecao(tipo.escadas[0], tipo, 4, cargas=[CargaAplicada("Variável", 6.0)])


@pytest.mark.parametrize("mudar,diferentes", [
    (_laje_mais_espessa, {4}), (_laje_mais_carregada, {4}), (_viga_mais_alta, {4}), (_viga_mais_carregada, {4}),
    (_pilar_mais_largo, {3, 4}), (_pilar_com_mola, {4}),
    (_escada_mais_carregada, {4})], ids=lambda v: getattr(v, "__name__", ""))
def test_o_andar_que_muda_fica_com_a_grelha_dele(exemplo, mudar, diferentes):
    """Nenhum andar mudado reaproveita a grelha de outro nem a empresta, e a de todos segue igual à gerada para ele."""
    projeto = copy.deepcopy(exemplo)
    ed, tipo = projeto.edificios[0], _tipo(projeto)
    mudar(ed, tipo)
    with grelha.mesas_guardadas():
        de = {k: gr.representante(projeto, ed, tipo.id, k) for k in range(1, tipo.repeticoes + 1)}
        assert all(de[k] == k for k in diferentes)
        assert not any(de[k] in diferentes for k in de if k not in diferentes)
        assert len(set(de.values())) < len(de)                    # os outros continuam reaproveitando
        for k in [k for k in de if de[k] != k or k in diferentes]:
            a, b = _canonica(grelha.carregada(projeto, ed, tipo.id, k)), _canonica(_do_andar(projeto, tipo.id, k))
            assert all(a[parte] == b[parte] for parte in b), k


def test_planta_no_terreno_ou_com_pilar_nascendo_gera_por_andar(exemplo):
    """As molas do solo e o muro dependem da cota; o andar em que nasce pilar tem a mola da laje dele."""
    def reps(mudar):
        projeto = copy.deepcopy(exemplo)
        ed, tipo = projeto.edificios[0], _tipo(projeto)
        mudar(ed, tipo)
        return [gr.assinatura(projeto, ed, tipo.id, k) for k in range(2, 5)]
    assert None not in reps(lambda ed, tipo: None)
    assert reps(lambda ed, tipo: setattr(tipo.lajes[0], "base_elastica", 5000.0)) == [None] * 3
    assert reps(lambda ed, tipo: setattr(tipo.lajes[0], "base_elastica_kv", 9000.0)) == [None] * 3
    assert reps(lambda ed, tipo: tipo.muros.append(object())) == [None] * 3
    projeto = copy.deepcopy(exemplo)
    ed, tipo = projeto.edificios[0], _tipo(projeto)
    pilar = ed.pilares[0]
    pilar.nasce_pavimento_id = tipo.id
    from estructo.modelo.elementos import trechos_do_pilar
    base = trechos_do_pilar(ed, pilar)[0].base
    assert base.pavimento_id == tipo.id
    assert gr.assinatura(projeto, ed, tipo.id, base.indice) is None


def test_ligacao_da_peca_pre_moldada_diferente_num_andar(exemplo, monkeypatch):
    """PRE.6a: a ligação da viga pré-moldada depende dos pilares que terminam no andar, sem exceção da repetição."""
    from estructo.modelo import ligacoes_pre_moldadas as lig
    ed, tipo = exemplo.edificios[0], _tipo(exemplo)
    viga = tipo.vigas[0].id
    monkeypatch.setattr(lig, "ligacoes", lambda e, pid, k, criterios=(): {viga: [{"s": 0.0, "fator": 0.5 if k == 4 else 1.0}]})
    de = {k: gr.representante(exemplo, ed, tipo.id, k) for k in range(2, 6)}
    assert de[4] == 4 and de[5] == de[3] != 4


def test_criterio_ou_modelo_novo_nao_usa_a_assinatura_antiga(exemplo):
    """As assinaturas guardadas são do edifício e dos critérios com que foram feitas."""
    from estructo.modelo import Criterio
    projeto = copy.deepcopy(exemplo)
    ed, tipo = projeto.edificios[0], _tipo(projeto)
    guardadas = {}
    gr.representante(projeto, ed, tipo.id, 3, 0, guardadas)
    outro = replace(projeto, criterios=[*projeto.criterios, Criterio("grelha_g11_divisor_rotacao", 4.0, "edifício", ed.id)])
    gr.representante(outro, ed, tipo.id, 3, 0, guardadas)
    assert len(guardadas) == 2
    segundo = copy.deepcopy(projeto)
    gr.representante(segundo, segundo.edificios[0], tipo.id, 3, 0, guardadas)
    assert len(guardadas) == 3


# --- processos e arquivo ----------------------------------------------------------------------------------------------
class _Aqui:
    """Executor que roda na hora, com a passagem por pickle dos processos."""
    def submit(self, f, *args):
        fut = Future()
        try:
            fut.set_result(pickle.loads(pickle.dumps(f(*pickle.loads(pickle.dumps(args))))))
        except Exception as erro:                # noqa: BLE001
            fut.set_exception(erro)
        return fut


def test_nos_processos_da_o_mesmo(exemplo):
    """O caminho dos processos do global: os andares repetidos voltam sem grelha e se abrem com a do andar de origem."""
    from estructo import execucao_global as eg
    from estructo.vigas import processamento as pv
    antes = pv._PROJETO_DO_PROCESSO
    pv._PROJETO_DO_PROCESSO = exemplo
    try:
        ed, tipo = exemplo.edificios[0], _tipo(exemplo)
        lista = [(tipo.id, k, 0) for k in range(1, tipo.repeticoes + 1)]
        ex = _Aqui()
        futs = eg._com_a_de_origem(lista, [ex.submit(eg._grelha_no_processo, ed.id, *g) for g in lista])
        prontas = pickle.loads(pickle.dumps(list(zip(lista, [f.result(1) for f in futs]))))
    finally:
        pv._PROJETO_DO_PROCESSO = antes
    repetidas = [g for _c, g in prontas if isinstance(g, eg.GrelhaRepetida)]
    assert len(repetidas) >= 3 and all(g.n_barras == g.base.n_barras for g in repetidas)
    with grelha.mesas_guardadas():
        for (pid, k, _n), (snap, res) in eg._abertas(prontas):
            serial = grelha.carregada(exemplo, ed, pid, k)
            assert snap == serial and snap.hash == serial.hash
            assert set(res) == {c.id for c in serial.casos}
            for caso, r in res.items():
                _iguais(_numeros(snap, r), _numeros(serial, grelha.resolvido(serial, caso)))
        (pid, k, _n), g = next((c, g) for c, g in prontas if isinstance(g, eg.GrelhaRepetida))
        assert tuple(g)[0] == grelha.carregada(exemplo, ed, pid, k)


def test_falha_da_grelha_de_origem_chega_ao_andar_repetido():
    from estructo import execucao_global as eg
    lista = [("p", 1, 0), ("p", 2, 0), ("p", 3, 0)]
    futs = [Future(), Future(), Future()]
    saida = eg._com_a_de_origem(lista, futs)
    futs[1].set_result(eg.GrelhaRepetida(1, 2, 3.0))
    futs[2].set_exception(ValueError("a do próprio andar"))
    assert not saida[1].done()                                    # espera a de origem
    futs[0].set_exception(RuntimeError("a de origem"))
    with pytest.raises(RuntimeError, match="a de origem"):
        saida[1].result(0)
    with pytest.raises(ValueError, match="a do próprio andar"):
        saida[2].result(0)


def test_contexto_em_arquivo_mantem_a_origem(exemplo, tmp_path):
    """PG.58: a 2ª volta do pórtico relê o contexto noutro processo; a grelha repetida segue achando a de origem."""
    ed, tipo = exemplo.edificios[0], _tipo(exemplo)
    k = tipo.repeticoes - 1
    with grelha.mesas_guardadas():
        snap = grelha.carregada(exemplo, ed, tipo.id, k)
        grelha.contexto_no_arquivo(ed, str(tmp_path / "c.pk"))
        assert not grelha._MESAS.guardados
        grelha.contexto_do_arquivo(ed, str(tmp_path / "c.pk"))
        relida = grelha.carregada(exemplo, ed, tipo.id, k)
        assert relida == snap
        origem = grelha._MESAS.guardados[("repetida", id(relida))]
        assert origem[0] is relida and origem[1].hash != relida.hash
        grelha.esquecer_grelhas()
        assert not [c for c in grelha._MESAS.guardados if c[0] in ("repetida", "assinaturas", "grelha")]


def test_portico_com_as_grelhas_repetidas_e_o_mesmo(exemplo, monkeypatch):
    """As cargas que a transferência leva ao pórtico, uma a uma, com e sem o reaproveitamento."""
    from estructo.analitico import portico, transferencia
    ed = exemplo.edificios[0]

    def cargas_do_portico():
        snap = cargas.carregar_portico(exemplo, ed, portico.gerar(exemplo, ed))
        s = transferencia.transferir_edificio(exemplo, ed, snap).portico
        with grelha.mesas_guardadas():                                # dentro do contexto do global, o mesmo pórtico
            assert transferencia.transferir_edificio(exemplo, ed, snap).portico.hash == s.hash
        lista = sorted((c.caso, c.barra_id, c.posicao, *c.forca, *c.momento) for c in s.cargas_concentradas)
        return lista + sorted((c.caso, c.barra_id, c.trecho or (), *c.q) for c in s.cargas)
    com = cargas_do_portico()
    monkeypatch.setenv("ESTRUCTO_GRELHA_POR_ANDAR", "1")
    sem = cargas_do_portico()
    assert len(com) == len(sem) > 100
    for a, b in zip(com, sem):
        assert a[:2] == b[:2]
        assert a[3:] == pytest.approx(b[3:], rel=1e-9, abs=1e-9)
