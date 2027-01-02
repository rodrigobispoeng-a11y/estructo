"""PRE.15d (02/01/2027, D-4543): a viga girada 180° em planta é a mesma peça.

Oráculo: o mesmo edifício lançado de dois jeitos. Dois vãos de 6 m, com a viga em L e o dente só na ponta de fora. No primeiro, a V2 corre como a V1,
do pilar do meio para fora, e a fôrma dela é a da V1 girada; no segundo, corre ao contrário, e as duas têm a mesma fôrma sem girar. Os desenhos, as
quantidades e o lugar de cada barra na obra têm de ser os mesmos.
"""
import copy
from dataclasses import replace

import pytest

from estructo.aplicacoes import detalhar
from estructo.aplicacoes import viga_pre_moldada_armadura as va
from estructo.geometria import secoes_pecas as sp
from estructo.modelo import elementos as el
from estructo.modelo import montagem_pecas as mp
from estructo.modelo import pecas_pre_moldadas as pc
from estructo.vigas import peca_unica as pv
from tests.test_igualar_vigas_pre15a import _b
from tests.test_peca_pre_moldada_pre4 import portico

DENTE = {"c": 0.25, "h": 0.35}


def obra(ao_contrario: bool, forma=sp.L):
    p, e = portico(pontos=((0.0, 0.0), (6.0, 0.0)), xs=(0.0, 6.0, 12.0), b=0.40, h=0.70)
    v1 = e.pavimentos[1].vigas[0]
    _secao(v1, forma, "Direita")
    v1.dente_inicio_c, v1.dente_inicio_h = DENTE["c"], DENTE["h"]
    v2 = copy.deepcopy(v1)
    v2.id, v2.nome, v2.pontos = el._novo_id(), "V2", [(6.0, 0.0), (12.0, 0.0)]
    v2.dente_inicio_c = v2.dente_inicio_h = 0.0
    v2.dente_fim_c, v2.dente_fim_h = DENTE["c"], DENTE["h"]
    _secao(v2, forma, "Esquerda")
    if ao_contrario:
        v2.pontos = v2.pontos[::-1]
        v2.dente_inicio_c, v2.dente_inicio_h, v2.dente_fim_c, v2.dente_fim_h = DENTE["c"], DENTE["h"], 0.0, 0.0
        _secao(v2, forma, "Direita")
    e.pavimentos[1].vigas.append(v2)
    return p, e


def _secao(v, forma, lado):
    v.secao_peca, v.peca_lado = forma, lado
    if forma != sp.RETANGULAR:
        v.peca_alma, v.peca_bi, v.peca_hi, v.peca_mi = 0.25, 0.40, 0.25, 0.0


@pytest.fixture(scope="module", params=[0.0, 0.05], ids=["sem-capa", "com-capa"])
def obras(request):
    saida = []
    for ao_contrario in (False, True):
        p, e = obra(ao_contrario)
        for v in e.pavimentos[1].vigas:
            v.capa_h = request.param
        docs, avisos = detalhar.gerar(p, e, ("vigas", "pecas"))
        e.documentos = docs
        saida.append((p, e, docs, avisos))
    return saida


def _vigas(e):
    return [x for x in pc.pecas(e) if x.elemento == pc.VIGA]


def test_girar_duas_vezes_devolve_a_peca():
    _p, e = obra(False)
    v1, v2 = _vigas(e)
    assert v1.forma != v2.forma and pc.forma_girada(pc.forma_girada(v1.forma)) == v1.forma
    assert pc.de_fabrica(v1)[0] == pc.de_fabrica(v2)[0] and pc.girada_em_relacao(v2, v1) and not pc.simetrica(v1)


def test_furo_console_e_dobra_mudam_de_ponta_e_de_lado():
    """Peça de 5,56 m × 0,40: o furo a 1,00 m vai para 4,56; o consolo da esquerda a 2,00, para a direita a 3,56; a dobra à esquerda vira à
    direita; o furo do pino a 0,10 da ponta e 0,05 do lado, para 5,46 e 0,35."""
    _p, e = obra(False)
    v = replace(_vigas(e)[0], furos=((1.0, 0.2, 0.1, 0.3, False),), consolos=((2.0, 1.0, 0.0, 0.3, 0.3, 0.2, 0.1),), dobras=((3.0, 5.0),),
                furos_pino=((0.1, 0.05, 0.025),))
    _e, trechos, furos, _emb, dobras, consolos, _p, furos_pino, _alca = pc.forma_girada(v.forma)
    assert trechos[-1][1] == 5560 and furos == ((4560, 200, 100, 300, False),)
    assert consolos == ((3560, -1.0, 0, 300, 300, 200, 100),) and dobras == ((2560, -5.0),) and furos_pino == ((5460, 350, 25),)


def test_furos_na_mesma_abscissa_em_qualquer_ordem():
    """Dois furos um sobre o outro, lançados na mesma ordem nas duas vigas."""
    _p, e = obra(False)
    v1, v2 = e.pavimentos[1].vigas
    for v, x in ((v1, 2.0), (v2, 4.0)):
        for n, topo in enumerate((0.15, 0.45)):
            e.pavimentos[1].furos_viga.append(el.FuroViga(f"{v.nome}F{n}", viga_id=v.id, posicao=x, largura=0.10, altura=0.10, distancia=topo))
    a, b = _vigas(e)
    assert len(a.furos) == 2 and pc.de_fabrica(a)[0] == pc.de_fabrica(b)[0]


def test_de_mesma_forma_em_milimetros_continua_junta():
    """Comprimentos 5,5604 e 5,5596 m dão os mesmos 5560 mm; o furo a 1,0004 m, 1000 mm nas duas: giradas em metros, uma daria 4560 e a outra 4559."""
    _p, e = obra(False)
    v = _vigas(e)[0]
    a, b = (replace(v, trechos=(*v.trechos[:-1], replace(v.trechos[-1], s1=c)), furos=((1.0004, 0.2, 0.1, 0.3, False),)) for c in (5.5604, 5.5596))
    assert a.forma == b.forma and pc.de_fabrica(a) == pc.de_fabrica(b)


def test_espelhada_nao_e_a_mesma_peca():
    """O dente na outra ponta com a aba do mesmo lado é a peça espelhada: girar não leva uma na outra."""
    _p, e = obra(False)
    _secao(e.pavimentos[1].vigas[1], sp.L, "Direita")
    assert len([g for g in pc.grupos(pc.pecas(e)) if g.peca.elemento == pc.VIGA]) == 2


def test_uma_forma_e_uma_armadura_nos_dois_lancamentos(obras):
    for _p, e, docs, _a in obras:
        assert sorted(d.aplicacao["marca"] for d in docs if d.aplicacao.get("marca")) == ["FP1", "FV1", "VP1"]
    girado, direto = (next(d for d in docs if d.aplicacao.get("marca") == "VP1") for _p, _e, docs, _a in obras)
    v2 = obras[0][1].pavimentos[1].vigas[1].id
    assert [x[0] for x in girado.aplicacao["giradas"]] == [v2] and direto.aplicacao["giradas"] == []
    assert girado.multiplicador == direto.multiplicador == 2


def test_sem_a_forma_ao_lado_a_armadura_diz_quem_vai_girada():
    p, e = obra(False)
    for com_forma in (True, False):
        next(c for c in p.criterios if c.chave == "pre_moldados_forma_com_armadura").valor = com_forma
        doc, = (d for d in detalhar.gerar(p, e, ("vigas",))[0] if d.aplicacao["tipo"] == "viga_peca")
        assert sum("Montadas giradas" in o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto) == 1


def test_barras_no_mesmo_lugar_da_obra(obras):
    from estructo.bim.exportar_ifc import barras_do_edificio
    from estructo.geometria.solidos_pecas import solidos_do_edificio

    def da_v2(e):
        v2 = e.pavimentos[1].vigas[1].id
        barras, avisos = barras_do_edificio(e, [x for lista in solidos_do_edificio(e).values() for x in lista], {})
        assert not avisos
        return sorted((b.bitola, *(round(sum(p[k] for p in b.pontos) / len(b.pontos), 3) for k in range(3))) for b in barras if b.elemento_id == v2)
    girada, direta = (da_v2(e) for _p, e, _d, _a in obras)
    assert len(girada) == len(direta) > 20
    for a, b in zip(girada, direta):
        assert a == pytest.approx(b, abs=0.002)


def test_ponto_na_ponta_de_fora_das_duas(obras):
    """A esquerda do desenho é a ponta com o dente: na planta, as de fora, perto de x = 0 e de x = 12."""
    for _p, e, docs, _a in obras:
        montadas = {x.peca.nome: x for x in mp.pecas_montadas(e, pc.pecas(e)) if x.peca.elemento == pc.VIGA}
        assert {x.marca for x in montadas.values()} == {"FV1"}
        doc = next(d for d in docs if d.aplicacao["tipo"] == "montagem_pecas" and "FV1-a" in d.aplicacao["nomes"])
        pontos = [o.anotacao.pontos for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Hachura" and o.anotacao.cor == "#000000"]
        xs = sorted(sum(x for x, _y in p) / len(p) for p in pontos)
        assert len(xs) == 2 and xs[0] == pytest.approx(12.0 - xs[1]) and 0.2 < xs[0] < 0.6


def test_simetrica_nunca_esta_girada():
    _p, e = obra(False, sp.RETANGULAR)
    for v in e.pavimentos[1].vigas:
        v.dente_inicio_c = v.dente_inicio_h = v.dente_fim_c = v.dente_fim_h = 0.0
    assert not any(pc.de_fabrica(x)[1] for x in _vigas(e)) and len({x.forma for x in _vigas(e)}) == 1


def test_assinatura_le_as_pontas_da_outra_ponta():
    """Armadura com a ponta esquerda mais carregada: na peça girada, a mesma com as pontas trocadas é o mesmo desenho; sem trocar, é outro."""
    _p, e = obra(False)
    v1, v2 = _vigas(e)
    armada = pv.armar(_b())
    trocada = replace(armada, pontas=armada.pontas[::-1], faixas=armada.faixas[::-1])
    a, igual, outra = (va.assinatura(va.com_as_alcas(e, v, x, ())) for v, x in ((v1, armada), (v2, trocada), (v2, armada)))
    assert a == igual and a != outra
