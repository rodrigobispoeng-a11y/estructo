"""TK.4c (D-3650): as armaduras mudadas no Tekla voltam ao detalhe. Oráculo: a mudança feita à mão nas barras lidas, com os números esperados
contados no próprio teste."""
import copy
import math
from collections import Counter
from pathlib import Path

import pytest

from estructo.desenho import relacao_ferros as rf
from estructo.modelo import arquivo, comandos
from estructo.tekla.armaduras import armaduras_do_edificio, armaduras_para_tekla
from estructo.tekla.atualizar import planejar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber_armaduras import sem_as_mudadas
from tekla_de_mentira import armaduras_lidas, leitura

EXEMPLO = Path(__file__).parents[1] / "exemplos" / "Edificio-exemplo-completo.estr"


def _enviado(e):
    """(armaduras do envio, o modelo lido logo depois dele)."""
    envio = edificio_para_tekla(e)
    armaduras, _ = armaduras_para_tekla(armaduras_do_edificio(e)[0], envio)
    lido = leitura(envio)
    lido["armaduras"] = armaduras_lidas(armaduras)
    return armaduras, lido


@pytest.fixture(scope="module")
def _base():
    projeto = arquivo.abrir(EXEMPLO)
    feitos = {}

    def de(nome):
        if nome not in feitos:
            e = copy.deepcopy(projeto.edificios[0])
            e.documentos = [d for d in e.documentos if d.nome.split(" Lance")[0] == nome]
            feitos[nome] = (e, *_enviado(e))
        return copy.deepcopy(feitos[nome])
    return de


def _id(e, nome):
    return next(x.id for x in (*e.pilares, *(s for p in e.pavimentos for s in (*p.sapatas, *p.blocos))) if x.nome == nome)


def _rebars(lido, ident, *posicoes):
    r = [r for r in lido["armaduras"] if r["peca"].startswith(ident) and r["nome"] in posicoes]
    assert r
    return r


def _bitola(rebars, bitola, aco="CA-50"):
    for r in rebars:
        r.update(bitola=bitola, aco=aco)


def _espacar(r, passo):
    """O grupo refeito no Tekla com outro espaçamento, na mesma faixa."""
    a, b = min(r["barras"]), max(r["barras"])
    d = [q - p for p, q in zip(a[0], b[0])]
    total = math.hypot(*d)
    n = round(total / passo)
    r["barras"] = [[[c + v * passo * k / total for c, v in zip(q, d)] for q in a] for k in range(n + 1)]
    return n + 1


def _aplicar(e, lido):
    plano = planejar(e, lido)
    comandos.aplicar(e, plano.diferenca)
    return plano


def _tabela(doc):
    return {p.marca: (p.bitola_mm, p.quantidade) for p in rf.posicoes(doc)}


def _textos(doc):
    return [o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto]


def _no_corte(doc):
    """A maior fila horizontal de círculos do desenho: as barras do N2 da sapata no corte A-A."""
    circulos = [o for o in doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"]
    return max(Counter((o.nivel, round(o.primitiva.pontos[0][1], 4)) for o in circulos).values())


def _resultado(plano):
    return dict(Counter(r for r, _t in plano.linhas))


def test_sem_mudanca_nada_vem(_base):
    e, _a, lido = _base("S3")
    assert planejar(e, lido).linhas == [("Resultado", "nada mudou no Tekla")]


def test_bitola_muda_no_desenho_na_tabela_e_no_3d(_base):
    e, _a, lido = _base("S3")
    antes = _tabela(e.documentos[0])
    assert antes == {1: (12.5, 11), 2: (12.5, 50)}
    _bitola(_rebars(lido, _id(e, "S3"), "N1"), "16")
    original = copy.deepcopy(e.documentos[0])
    plano = _aplicar(e, lido)
    d = e.documentos[0]
    assert ("Muda", "Armadura de S3 N1: ø12,5 → ø16") in plano.linhas and _resultado(plano) == {"Resultado": 1, "Muda": 1}
    assert _tabela(d) == {1: (16.0, 11), 2: (12.5, 50)} and d.verificacao == "Editada"
    barras, _ = armaduras_do_edificio(e)
    assert Counter((b.posicao, b.bitola) for b in barras) == {("N1", 16.0): 11, ("N2", 12.5): 50}
    assert planejar(e, lido).linhas == [("Resultado", "nada mudou no Tekla")]          # já veio
    comandos.aplicar(e, plano.diferenca.inversa())
    assert e.documentos[0] == original


def test_espacamento_muda_a_faixa_e_o_3d(_base):
    e, _a, lido = _base("S3")
    (r,) = _rebars(lido, _id(e, "S3"), "N2")
    n = _espacar(r, 200.0)
    esperadas = sorted([round(c) for c in q] for b in r["barras"] for q in b)
    plano = _aplicar(e, lido)
    d = e.documentos[0]
    assert n == 33 and _tabela(d) == {1: (12.5, 11), 2: (12.5, n)}
    assert next(p.espacamento_cm for p in rf.posicoes(d) if p.marca == 2) == 20
    assert _no_corte(d) == n                                                    # os círculos do corte, os do N1 (11) no outro corte
    assert _resultado(plano) == {"Resultado": 1, "Muda": 1, "Confira": 1}               # com menos aço, pede a conferência
    barras, _ = armaduras_do_edificio(e)
    postas = sorted([round(1000 * c) for c in q] for b in barras if b.posicao == "N2" for q in b.pontos)
    assert len(postas) == len(esperadas) and all(math.dist(p, q) < 3 for p, q in zip(postas, esperadas))
    assert planejar(e, lido).linhas == [("Resultado", "nada mudou no Tekla")]


def test_o_que_veio_fica_no_arquivo_e_sai_com_a_edicao_a_mao(_base, tmp_path):
    from estructo.desenho import comandos_documento as cd
    projeto = arquivo.abrir(EXEMPLO)
    e, _a, lido = _base("S3")
    (r,) = _rebars(lido, _id(e, "S3"), "N2")
    n = _espacar(r, 200.0)
    _aplicar(e, lido)
    projeto.edificios[0] = e
    arquivo.salvar(projeto, tmp_path / "a.estr")
    novo = arquivo.abrir(tmp_path / "a.estr").edificios[0]
    d = novo.documentos[0]
    assert d == e.documentos[0] and sum(b.posicao == "N2" for b in armaduras_do_edificio(novo)[0]) == n
    o = next(o for o in d.objetos if o.ferro is not None and o.ferro.marca == 2)
    cd.HistoricoDocumento(d).executar(cd.editar_ferro(d, o.id, bitola=10.0))
    assert sum(b.posicao == "N2" for b in armaduras_do_edificio(novo)[0]) == 50       # volta ao 3D do próprio detalhe


def test_so_parte_das_barras_ou_outra_forma_nao_vem(_base):
    e, _a, lido = _base("S3")
    (r,) = _rebars(lido, _id(e, "S3"), "N2")
    lido["armaduras"].append({**copy.deepcopy(r), "guid": "x", "bitola": "16", "barras": r["barras"][:10]})
    r["barras"] = r["barras"][10:]
    (q,) = _rebars(lido, _id(e, "S3"), "N1")
    q["barras"] = [[b[0], *b[1:-1], [b[-1][0], b[-1][1], b[-1][2] + 100.0]] for b in q["barras"]]
    antes = copy.deepcopy(e.documentos)
    plano = _aplicar(e, lido)
    assert e.documentos == antes and _resultado(plano) == {"Resultado": 1, "Não veio": 2}
    assert plano.linhas[0][1] == "nada do que mudou no Tekla pode vir"
    assert any("parte das barras" in t for _r, t in plano.linhas) and any("forma ou o comprimento" in t for _r, t in plano.linhas)


def test_apagada_e_feita_no_tekla_sao_listadas(_base):
    e, _a, lido = _base("S3")
    (r,) = _rebars(lido, _id(e, "S3"), "N2")
    lido["armaduras"].remove(r)
    lido["armaduras"].append({**r, "guid": "x", "id": "", "base": "", "nome": "EXTRA"})
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and _resultado(plano) == {"Resultado": 1, "Não veio": 1, "Só no Tekla": 1}


def test_pilar_em_duas_pranchas_muda_nas_duas_e_na_chamada_comum(_base):
    e, _a, lido = _base("P2")
    p2 = _id(e, "P2")
    _bitola(_rebars(lido, p2, "N2"), "6.3")                                     # N2 e N3 têm uma chamada só: uma sem a outra não vem
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and any("também é de N3" in t for _r, t in plano.linhas)
    _bitola(_rebars(lido, p2, "N3"), "6.3")
    _bitola(_rebars(lido, p2, "N5"), "12.5")
    antes = [_tabela(d) for d in e.documentos]
    plano = _aplicar(e, lido)
    assert _resultado(plano) == {"Resultado": 1, "Muda": 3}
    nova = {2: 6.3, 3: 6.3, 5: 12.5}
    assert [_tabela(d) for d in e.documentos] == [{m: (nova.get(m, b), n) for m, (b, n) in t.items()} for t in antes]
    for d in e.documentos:
        assert not any(o.anotacao.texto == "ø 5" for o in d.objetos if o.anotacao is not None)
    assert planejar(e, lido).linhas == [("Resultado", "nada mudou no Tekla")]


def test_detalhe_de_varios_elementos_so_muda_se_todos_mudaram(_base):
    e, _a, lido = _base("P1=P4=P9")
    for k, nome in enumerate(("P1", "P4", "P9")):
        _bitola(_rebars(lido, _id(e, nome), "N2"), "6.3")
        plano = planejar(e, lido)
        assert bool(plano.diferenca.vazia) is (k < 2)
    assert ("Muda", "Armadura de P1=P4=P9 N2: ø5 → ø6,3") in plano.linhas


def test_mudou_nos_dois_lados_e_conflito_e_fica_a_daqui(_base):
    e, _a, lido = _base("S3")
    s3 = _id(e, "S3")
    for r in _rebars(lido, s3, "N1", "N2"):
        r["id"] = "de outro envio"
    (r,) = _rebars(lido, s3, "N1")
    r["base"] = r["base"].replace("|12.5|", "|10|")                             # foi com ø10, e o detalhe daqui passou depois a ø12,5
    _bitola(_rebars(lido, s3, "N1", "N2"), "16")
    plano = _aplicar(e, lido)
    assert plano.conflitos == 1 and _resultado(plano) == {"Resultado": 1, "Muda": 1, "Conflito": 1}
    assert _tabela(e.documentos[0]) == {1: (12.5, 11), 2: (16.0, 50)}


def test_editada_a_mao_no_desenho_nao_e_trocada(_base):
    from estructo.desenho.posicao_inteira import trocar_bitola
    e, _a, lido = _base("S3")
    _bitola(_rebars(lido, _id(e, "S3"), "N1"), "16")
    trocar_bitola(e.documentos[0], {1}, 12.5, 10.0, "50A")
    plano = _aplicar(e, lido)
    assert _resultado(plano) == {"Resultado": 1, "Não veio": 1} and _tabela(e.documentos[0])[1] == (10.0, 11)


def test_duas_voltas_seguidas_sem_reenviar_nao_sao_conflito(_base):
    e, _a, lido = _base("S3")
    s3 = _id(e, "S3")
    for bitola, posicao in (("16", "N1"), ("20", "N1"), ("16", "N2")):
        _bitola(_rebars(lido, s3, posicao), bitola)
        assert _aplicar(e, lido).conflitos == 0
    assert _tabela(e.documentos[0]) == {1: (20.0, 11), 2: (16.0, 50)}


def test_mudou_so_aqui_nao_e_mudanca_do_tekla(_base):
    e, _a, lido = _base("S3")
    s3 = _id(e, "S3")
    (r,), (q,) = _rebars(lido, s3, "N1"), _rebars(lido, s3, "N2")
    r.update(bitola="10", base=r["base"].replace("|12.5|", "|10|"))             # foi com ø10, está com ø10, e o detalhe daqui passou a ø12,5
    r["id"] = q["id"] = "de outro envio"
    assert planejar(e, lido).linhas == [("Resultado", "nada mudou no Tekla")]
    _bitola([q], "16")                                                          # outra posição da mesma peça mudou lá: só ela vem
    assert _resultado(_aplicar(e, lido)) == {"Resultado": 1, "Muda": 1} and _tabela(e.documentos[0]) == {1: (12.5, 11), 2: (16.0, 50)}


def test_reenvio_deixa_o_que_mudou_no_tekla(_base):
    e, armaduras, lido = _base("S3")
    assert sem_as_mudadas(armaduras, lido, {}, False) == (armaduras, [])
    _bitola(_rebars(lido, _id(e, "S3"), "N1"), "16")
    vao, (aviso,) = sem_as_mudadas(armaduras, lido, {}, False)
    assert vao == [] and "S3" in aviso and "Atualizar pelo Tekla" in aviso
    vao, avisos = sem_as_mudadas(armaduras, lido, {}, True)                     # «Refazer também…»
    assert [a["refazer"] for a in vao] == [True] and avisos == []
    _aplicar(e, lido)                                                           # depois de trazer, são as mesmas e o envio segue
    novas, _ = armaduras_para_tekla(armaduras_do_edificio(e)[0], edificio_para_tekla(e))
    assert sem_as_mudadas(novas, lido, {}, False) == (novas, [])


def test_estribos_da_viga_vao_num_grupo_e_voltam_com_outro_espacamento():
    from estructo.aplicacoes import detalhar as dt
    from test_fatia_viga_grelha import caso
    projeto, e, _ter, _v = caso(q=20.0)
    comandos.aplicar(e, dt.detalhar(projeto, e, ("vigas",)).diferenca)
    armaduras, lido = _enviado(e)
    (d,) = e.documentos
    estribo = next(o.ferro for o in d.objetos if o.ferro is not None and o.ferro.uso == "estribo")
    nome, antes = f"N{estribo.marca}", _tabela(d)
    (r,) = [r for r in lido["armaduras"] if r["nome"] == nome]                  # TK.4: iam um a um
    assert len(r["barras"]) == antes[estribo.marca][1]
    n = _espacar(r, 125.0)
    plano = _aplicar(e, lido)
    assert _resultado(plano) == {"Resultado": 1, "Muda": 1}, plano.linhas
    assert _tabela(e.documentos[0]) == {**antes, estribo.marca: (antes[estribo.marca][0], n)}
    textos = _textos(e.documentos[0])
    assert any("12.5" in t for t in textos) and not any("16.5" in t for t in textos)
